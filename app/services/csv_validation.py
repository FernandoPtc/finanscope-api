"""Leitura, validação, normalização e deduplicação dos CSVs financeiros."""

import csv
import hashlib
import io
import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


from app.enums import TipoLancamento


CENTAVO = Decimal("0.01")
CAMPOS_OBRIGATORIOS = {"data", "descricao", "valor", "tipo", "categoria"}
TAMANHO_MAXIMO = 5 * 1024 * 1024
LINHAS_MAXIMAS = 10_000
TAMANHO_LOTE_HASH = 500


class CsvInvalido(ValueError):
    """Indica um CSV que não pode ser processado como arquivo de lançamentos."""


def normalizar_texto(valor: str) -> str:
    texto = unicodedata.normalize("NFKC", valor)
    return " ".join(texto.strip().split())


def normalizar_categoria(valor: str) -> str:
    texto = normalizar_texto(valor)
    if not texto:
        raise ValueError("categoria vazia")
    return texto.title()


def _chave_fingerprint(valor: str) -> str:
    return normalizar_texto(valor).casefold()


def _ler_valor(valor: str) -> Decimal:
    texto = valor.strip().replace("R$", "").replace(" ", "")
    if not texto:
        raise ValueError("valor vazio")
    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        texto = texto.replace(",", ".")
    try:
        numero = Decimal(texto)
    except InvalidOperation as exc:
        raise ValueError("valor não é um número válido") from exc
    if not numero.is_finite() or numero <= 0:
        raise ValueError("valor deve ser positivo")
    if numero > Decimal("9999999999.99"):
        raise ValueError("valor excede o máximo aceito de 9.999.999.999,99")
    try:
        arredondado = numero.quantize(CENTAVO, rounding=ROUND_HALF_UP)
        if arredondado <= 0:
            raise ValueError("valor deve ser de pelo menos 0,01")
        return arredondado
    except InvalidOperation as exc:
        raise ValueError("valor excede o limite de precisão aceito") from exc


def _fingerprint(
    dia: date,
    descricao: str,
    valor: Decimal,
    tipo: TipoLancamento,
    categoria: str,
) -> str:
    partes = (
        dia.isoformat(),
        _chave_fingerprint(descricao),
        format(valor, ".2f"),
        tipo.value,
        _chave_fingerprint(categoria),
    )
    conteudo = "|".join(partes).encode("utf-8")
    return hashlib.sha256(conteudo).hexdigest()


def _parse_linha(row: dict[str, str | None]) -> tuple[dict, str]:
    try:
        dia = date.fromisoformat((row.get("data") or "").strip())
    except ValueError as exc:
        raise ValueError("data inválida; use AAAA-MM-DD") from exc

    descricao = normalizar_texto(row.get("descricao") or "")
    if not descricao or len(descricao) > 180:
        raise ValueError("descrição deve ter entre 1 e 180 caracteres")

    try:
        tipo = TipoLancamento((row.get("tipo") or "").strip().casefold())
    except ValueError as exc:
        raise ValueError("tipo deve ser 'despesa' ou 'receita'") from exc

    categoria = normalizar_categoria(row.get("categoria") or "")
    if len(categoria) > 80:
        raise ValueError("categoria deve ter no máximo 80 caracteres")

    valor = _ler_valor(row.get("valor") or "")
    fingerprint = _fingerprint(dia, descricao, valor, tipo, categoria)
    dados = {
        "data": dia,
        "descricao": descricao,
        "valor": valor,
        "tipo": tipo,
        "categoria": categoria,
        "fingerprint": fingerprint,
    }
    return dados, fingerprint



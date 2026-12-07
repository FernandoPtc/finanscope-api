"""CSV import transaction with per-user deduplication."""
import csv
import io
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import Lancamento
from app.services.csv_validation import (
    CsvInvalido, TAMANHO_MAXIMO, LINHAS_MAXIMAS, TAMANHO_LOTE_HASH,
    CAMPOS_OBRIGATORIOS, _parse_linha, normalizar_categoria,
)


def _linhas_csv(leitor):
    """Convert parser failures to a controlled import error before committing."""
    try:
        yield from leitor
    except csv.Error as exc:
        raise CsvInvalido("CSV malformado ou com campo maior que o limite aceito") from exc


def importar_csv(conteudo: bytes, session: Session, user_id: int) -> dict:
    if len(conteudo) > TAMANHO_MAXIMO:
        raise CsvInvalido("o arquivo excede o limite de 5 MB")
    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CsvInvalido("salve o CSV com codificação UTF-8") from exc

    amostra = texto[:4096]
    try:
        delimitador = csv.Sniffer().sniff(amostra, delimiters=",;").delimiter
    except csv.Error:
        delimitador = ","

    leitor = csv.DictReader(io.StringIO(texto), delimiter=delimitador, strict=True)
    try:
        campos = leitor.fieldnames
    except csv.Error as exc:
        raise CsvInvalido("cabecalho CSV malformado ou maior que o limite aceito") from exc
    if not campos:
        raise CsvInvalido("o arquivo não possui cabeçalho")
    leitor.fieldnames = [campo.strip().casefold() for campo in leitor.fieldnames]
    if len(leitor.fieldnames) != len(set(leitor.fieldnames)):
        raise CsvInvalido("o cabecalho possui colunas repetidas")
    faltando = CAMPOS_OBRIGATORIOS - set(leitor.fieldnames)
    if faltando:
        nomes = ", ".join(sorted(faltando))
        raise CsvInvalido(f"faltam colunas obrigatórias: {nomes}")

    registros: list[dict] = []
    fingerprints_no_arquivo: set[str] = set()
    erros: list[dict[str, int | str]] = []
    erros_total = 0
    duplicados_no_arquivo = 0
    linhas_lidas = 0

    for linha, row in enumerate(_linhas_csv(leitor), start=2):
        if not row or not any(valor and valor.strip() for valor in row.values() if isinstance(valor, str)):
            continue
        linhas_lidas += 1
        if linhas_lidas > LINHAS_MAXIMAS:
            raise CsvInvalido(f"o arquivo excede o limite de {LINHAS_MAXIMAS} linhas")
        try:
            dados, fingerprint = _parse_linha(row)
        except ValueError as exc:
            erros_total += 1
            if len(erros) < 100:
                erros.append({"linha": linha, "mensagem": str(exc)})
            continue

        if fingerprint in fingerprints_no_arquivo:
            duplicados_no_arquivo += 1
            continue
        fingerprints_no_arquivo.add(fingerprint)
        registros.append(dados)

    if linhas_lidas == 0:
        raise CsvInvalido("o CSV não contém linhas de dados")

    fingerprints = [registro["fingerprint"] for registro in registros]
    existentes: set[str] = set()
    for inicio in range(0, len(fingerprints), TAMANHO_LOTE_HASH):
        lote = fingerprints[inicio:inicio + TAMANHO_LOTE_HASH]
        if lote:
            encontrados = session.scalars(
                select(Lancamento.fingerprint).where(Lancamento.user_id == user_id, Lancamento.fingerprint.in_(lote))
            ).all()
            existentes.update(encontrados)

    novos = [
        Lancamento(user_id=user_id, **registro)
        for registro in registros
        if registro["fingerprint"] not in existentes
    ]
    session.add_all(novos)
    session.commit()

    duplicados_banco = len(registros) - len(novos)
    return {
        "linhas_lidas": linhas_lidas,
        "importados": len(novos),
        "duplicados": duplicados_no_arquivo + duplicados_banco,
        "rejeitados": erros_total,
        "erros": erros,
        "erros_omitidos": max(0, erros_total - len(erros)),
    }

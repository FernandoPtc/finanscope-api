# Validação do FinanScope - 07/12/2026

## Resultado executado

- `python -m pytest -q --tb=short --junitxml=test-results/pytest.xml`: **43 passaram**, 1 aviso de depreciação; execução final em 48,44 segundos.
- `python -m unittest discover -s checks -v`: **8 passaram**.
- Total: **51 testes passaram**. Nenhum percentual de cobertura foi medido.

## Verificações

- Cadastro, hash de senhas, login inválido, tokens expirados e revogação no logout.
- Autenticação em todas as rotas financeiras e isolamento de lançamentos, orçamentos e relatórios entre contas.
- CSV com vírgula/ponto e vírgula, BOM, formatos monetários, duplicidades e linhas inválidas.
- Arquivos vazios, extensão incorreta, UTF-8 inválido, limite de 5 MB e de 10.000 linhas.
- Limite da lista de erros, campos CSV gigantes, aspas incompletas e cabeçalhos repetidos.
- Orçamentos, filtros, paginação, totais, percentuais, fronteiras mensais e tendência.
- Migração SQLite: upgrade, comparação com os modelos, downgrade e novo upgrade.
- Servidor Uvicorn real iniciado em porta temporária e banco separado: health, docs, cadastro/login, importação multipart, relatório, logout e recusa do token revogado.

## Correções decorrentes dos testes

Campos CSV maiores que o limite do parser causavam exceção não tratada. Cabeçalhos
com campos gigantes tinham o mesmo problema. Aspas incompletas e nomes de coluna
repetidos eram aceitos. A importação agora converte falhas do parser em HTTP 422,
usa parsing estrito e rejeita cabeçalhos repetidos antes da gravação.

## Limites

Os testes usaram bancos SQLite temporários; o banco normal da aplicação não foi
usado ou alterado. PostgreSQL, Docker/Compose e a CI remota não foram executados.
Não foram realizados testes de carga, auditoria de segurança ou deploy público.
Passar nos testes não garante ausência de todos os defeitos.

Há um aviso da integração Starlette/TestClient sobre o uso de httpx. Ele não
impediu os testes; a compatibilidade deve ser revisada ao atualizar dependências.

## Repetir

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m unittest discover -s checks -v
```

O relatório XML da execução final está em `test-results/pytest.xml`.

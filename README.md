# FinanScope API

Validação local em 07/12/2026: 43 testes pytest e 8 testes unitários passaram com
SQLite, incluindo migrations e um servidor HTTP real. Veja `VALIDACAO.md` para
correções, escopo e limitações. PostgreSQL e Docker ainda não foram executados localmente.

API de portfólio com Python, FastAPI, SQLAlchemy 2, SQLite/PostgreSQL, migrations
Alembic e testes automatizados. Versão 2: acesso autenticado e dados separados por usuário.
Use apenas dados fictícios nas demonstrações.

## Executar com Docker e PostgreSQL

Requisitos: Docker com Compose. No PowerShell:

```powershell
Copy-Item .env.example .env
# Edite .env e substitua a senha de exemplo por uma senha alfanumérica aleatória.
docker compose up --build -d
docker compose logs -f api
```

Abra http://127.0.0.1:8000/docs. A API executa `alembic upgrade head` antes de iniciar.
O banco fica em volume persistente. Use `docker compose down` para parar.
Para executar as duas APIs ao mesmo tempo, configure `API_PORT=8001` na segunda.

## Executar localmente com SQLite

Requisito: Python 3.12 (mesma versão da CI).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload
```

No Linux/macOS use `python3 -m venv .venv` e `source .venv/bin/activate`.
Para PostgreSQL, defina `DATABASE_URL=postgresql+psycopg://usuario:senha@localhost:5432/banco`
antes de executar migrations. O driver psycopg está nas dependências.

## Cadastro, login e documentação

1. Em `/docs`, execute `POST /api/v1/auth/register` com o JSON abaixo.
2. Execute `POST /api/v1/auth/login` com o mesmo JSON.
3. Copie `access_token`, clique em **Authorize** e cole apenas o token.
4. Use as rotas da aplicação. `GET /api/v1/auth/me` confirma a conta autenticada.
5. `POST /api/v1/auth/logout` invalida a sessão atual imediatamente.

```json
{"username":"fernando_demo","password":"uma-senha-longa-de-exemplo"}
```

Senhas: 12 a 128 caracteres, hash scrypt com salt aleatório. Nomes são normalizados
para minúsculas. Tokens opacos aleatórios expiram em uma hora; somente o hash SHA-256
é persistido. Não há JWT: revogação de sessão é feita no banco.
O cadastro retorna somente ID e nome; senhas e hashes nunca são enviados na resposta.

## Fluxo financeiro

Importe `data/exemplo_lancamentos.csv` em `POST /api/v1/importacoes/csv`.
Consulte `/api/v1/lancamentos`, `/api/v1/orcamentos?ano=2026&mes=10`,
`/api/v1/relatorios/mensal?ano=2026&mes=10` e `/api/v1/relatorios/tendencia`.
Todas as rotas exigem Bearer token. A deduplicação é por usuário: dois usuários
podem importar o mesmo arquivo sem compartilhar os registros.

CSV: colunas `data,descricao,valor,tipo,categoria`, UTF-8, vírgula ou ponto e vírgula,
datas AAAA-MM-DD e tipo `receita` ou `despesa`. Valores devem ser positivos e
continuar maiores que zero após arredondamento em centavos. Até 5 MB e 10.000 linhas.
Linhas inválidas são rejeitadas individualmente; linhas válidas são importadas.
Um erro estrutural do arquivo impede a importação inteira.

## Testes e integração contínua

```powershell
python -m pytest -q
python -m unittest discover -s checks -v
alembic check
```

pytest usa SQLite em memória por padrão. Para PostgreSQL, crie um banco dedicado
com nome terminado em `_test` e defina `TEST_DATABASE_URL`. A fixture **recria as
tabelas desse banco** em cada teste: nunca aponte para dados reais.

O workflow `.github/workflows/ci.yml` foi preparado para testar SQLite e PostgreSQL,
verificar upgrade/downgrade das migrations, divergências dos modelos, construção
Docker e inicialização via Compose. O workflow só será executado depois do envio
ao GitHub; sua presença não significa que a CI já passou.

Cobertura funcional: cadastro/login/logout/expiração, rotas protegidas, acesso entre
contas e regras de negócio. Não há percentual de cobertura medido nesta entrega.

## Banco da versão anterior

Esta migration inicial cria um banco **novo** da versão 2. Não execute sobre o
SQLite antigo: os registros antigos não têm proprietário e precisam de uma
migração de dados específica. Faça backup e mantenha o banco anterior separado.
Para demonstrar v2 com SQLite sem alterar v1, defina no PowerShell:

```powershell
$env:DATABASE_URL = "sqlite:///./portfolio-v2.db"
alembic upgrade head
```

Não use `alembic stamp head` para contornar essa incompatibilidade. O aplicativo
não cria tabelas automaticamente no startup: o esquema é controlado pelo Alembic.

## Publicação e limites

Compose expõe a API somente em localhost. Para disponibilizar publicamente, configure
HTTPS, limites de requisições no proxy (especialmente cadastro e login), backup,
segredos e monitoração. Esta entrega não cria hospedagem nem publica a aplicação.
O modelo é de contas individuais; não implementa equipes ou permissões de administrador.
As sessões expiradas são rejeitadas, mas ainda não há rotina de limpeza desses registros.

## Referências

- https://fastapi.tiangolo.com/tutorial/security/
- https://docs.sqlalchemy.org/en/20/
- https://alembic.sqlalchemy.org/en/latest/tutorial.html
- https://docs.python.org/3/library/hashlib.html#hashlib.scrypt

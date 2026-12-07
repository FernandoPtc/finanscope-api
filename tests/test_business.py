from decimal import Decimal
import pytest

CSV = ('data,descricao,valor,tipo,categoria\n'
       '2026-10-01,Salario,1000.00,receita,Trabalho\n'
       '2026-10-02,Mercado,120.50,despesa,Alimentacao\n')

def upload(client, headers, content=CSV):
    return client.post('/api/v1/importacoes/csv', headers=headers,
                       files={'file': ('data.csv', content.encode(), 'text/csv')})

def test_import_duplicates_within_file_and_reimport(client, headers):
    content = CSV + '2026-10-02, mercado ,120.50,despesa,alimentacao\n'
    response = upload(client, headers, content)
    assert response.status_code == 200
    assert response.json()['importados'] == 2
    assert response.json()['duplicados'] == 1
    assert upload(client, headers).json()['duplicados'] == 2
    assert client.get('/api/v1/lancamentos', headers=headers).json()['total'] == 2

def test_rejects_bad_rows_but_commits_valid_rows(client, headers):
    response = upload(client, headers, CSV+'2026-10-03,Invalido,-10,despesa,Teste\n')
    result = response.json()
    assert result['importados'] == 2
    assert result['rejeitados'] == 1
    assert result['erros'][0]['linha'] == 4

@pytest.mark.parametrize('content', ['', 'data,descricao\n2026-10-01,abc', 'data,descricao,valor,tipo,categoria\n'])
def test_invalid_file(client, headers, content):
    assert upload(client, headers, content).status_code == 422

def test_small_amount_rounding_cannot_create_zero(client, headers):
    response = upload(client, headers, 'data,descricao,valor,tipo,categoria\n2026-10-01,Teste,0.001,despesa,Teste\n')
    assert response.json()['rejeitados'] == 1

def test_portuguese_decimal_and_bom(client, headers):
    response = upload(client, headers, '\ufeffdata;descricao;valor;tipo;categoria\n2026-10-01;Mercado;1.234,56;despesa;Alimentacao\n')
    assert response.json()['importados'] == 1
    response = client.get('/api/v1/lancamentos', headers=headers)
    assert Decimal(response.json()['items'][0]['valor']) == Decimal('1234.56')

def test_budget_upsert_and_monthly_totals(client, headers):
    upload(client, headers)
    payload = {'ano': 2026, 'mes': 10, 'categoria': 'Alimentacao', 'limite': '200.00'}
    first = client.put('/api/v1/orcamentos', headers=headers, json=payload).json()
    payload['limite'] = '250.00'
    second = client.put('/api/v1/orcamentos', headers=headers, json=payload).json()
    assert first['id'] == second['id']
    result = client.get('/api/v1/relatorios/mensal?ano=2026&mes=10', headers=headers).json()
    assert Decimal(result['saldo']) == Decimal('879.50')
    food = next(row for row in result['por_categoria'] if row['categoria'] == 'Alimentacao')
    assert Decimal(food['restante']) == Decimal('129.50')
    assert Decimal(food['percentual_usado']) == Decimal('48.20')

def test_all_financial_data_is_private(client, headers, other_headers):
    upload(client, headers)
    item = client.get('/api/v1/lancamentos', headers=headers).json()['items'][0]
    assert client.get(f"/api/v1/lancamentos/{item['id']}", headers=other_headers).status_code == 404
    assert client.get('/api/v1/lancamentos', headers=other_headers).json()['total'] == 0
    client.put('/api/v1/orcamentos', headers=headers, json={'ano':2026,'mes':10,'categoria':'Alimentacao','limite':'200'})
    assert client.get('/api/v1/orcamentos?ano=2026&mes=10', headers=other_headers).json() == []
    report = client.get('/api/v1/relatorios/mensal?ano=2026&mes=10', headers=other_headers).json()
    assert Decimal(report['receitas']) == 0 and report['por_categoria'] == []
    trend = client.get('/api/v1/relatorios/tendencia', headers=other_headers).json()
    assert all(Decimal(row['receitas']) == 0 and Decimal(row['despesas']) == 0 for row in trend)
    # Identical CSVs are valid in separate accounts.
    assert upload(client, other_headers).json()['importados'] == 2

def test_filters_pagination_and_date_validation(client, headers):
    upload(client, headers)
    result = client.get('/api/v1/lancamentos?tipo=despesa&limit=1', headers=headers).json()
    assert result['total'] == 1 and len(result['items']) == 1
    assert client.get('/api/v1/lancamentos?data_de=2026-12-01&data_ate=2026-01-01', headers=headers).status_code == 422
    assert client.get('/api/v1/lancamentos?limit=0', headers=headers).status_code == 422

@pytest.mark.parametrize('method,path', [('post','/api/v1/importacoes/csv'),('get','/api/v1/lancamentos'),('get','/api/v1/lancamentos/1'),('put','/api/v1/orcamentos'),('get','/api/v1/orcamentos?ano=2026&mes=10'),('get','/api/v1/relatorios/mensal?ano=2026&mes=10'),('get','/api/v1/relatorios/tendencia')])
def test_financial_routes_require_authentication(client, method, path):
    assert getattr(client, method)(path).status_code == 401

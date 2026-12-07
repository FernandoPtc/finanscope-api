from datetime import date
from decimal import Decimal

import pytest

HEADER = b'data,descricao,valor,tipo,categoria\n'
ROW = b'2026-10-01,Mercado,10.00,despesa,Alimentacao\n'


def upload(client, headers, content, filename='data.csv'):
    return client.post('/api/v1/importacoes/csv', headers=headers,
                       files={'file': (filename, content, 'text/csv')})


@pytest.mark.parametrize('content', [
    b'\xff\xfe\x00bad',
    b'x' * (5 * 1024 * 1024 + 1),
    HEADER + ROW * 10001,
    HEADER + b'2026-10-01,"' + b'x' * 140000 + b'",10,despesa,Teste\n',
    b'x' * 140000 + b'\n',
    HEADER + b'2026-10-01,"unterminated,10,despesa,Teste\n',
    b'data,descricao,valor,tipo,categoria,valor\n2026-10-01,Teste,10,despesa,Teste,20\n',
])
def test_structurally_invalid_import_is_rejected_without_partial_commit(client, headers, content):
    response = upload(client, headers, content)
    assert response.status_code == 422
    assert client.get('/api/v1/lancamentos', headers=headers).json()['total'] == 0


def test_wrong_extension_is_rejected(client, headers):
    assert upload(client, headers, HEADER + ROW, filename='data.exe').status_code == 400


def test_import_error_list_is_bounded(client, headers):
    response = upload(client, headers, HEADER + b'bad,Teste,-1,despesa,Teste\n' * 110)
    result = response.json()
    assert result['rejeitados'] == 110
    assert len(result['erros']) == 100
    assert result['erros_omitidos'] == 10


def test_budget_updates_are_private(client, headers, other_headers):
    payload = {'ano': 2026, 'mes': 10, 'categoria': 'Alimentacao', 'limite': '200.00'}
    first = client.put('/api/v1/orcamentos', headers=headers, json=payload).json()
    payload['limite'] = '999.00'
    second = client.put('/api/v1/orcamentos', headers=other_headers, json=payload).json()
    assert first['id'] != second['id']
    result = client.get('/api/v1/orcamentos?ano=2026&mes=10', headers=headers).json()
    assert len(result) == 1 and Decimal(result[0]['limite']) == Decimal('200.00')


@pytest.mark.parametrize('changes', [{'mes': 13}, {'ano': 1999}, {'limite': '-1'}, {'categoria': '  '}])
def test_invalid_budget_is_rejected(client, headers, changes):
    payload = {'ano': 2026, 'mes': 10, 'categoria': 'Alimentacao', 'limite': '200.00'}
    assert client.put('/api/v1/orcamentos', headers=headers, json=payload | changes).status_code == 422


def test_month_boundaries_do_not_leak_transactions(client, headers):
    data = HEADER + b'2026-09-30,Anterior,10,receita,Teste\n2026-10-01,Atual,20,receita,Teste\n2026-11-01,Proximo,30,receita,Teste\n'
    assert upload(client, headers, data).json()['importados'] == 3
    report = client.get('/api/v1/relatorios/mensal?ano=2026&mes=10', headers=headers).json()
    assert Decimal(report['receitas']) == Decimal('20.00')
    assert Decimal(report['saldo']) == Decimal('20.00')


def test_trend_includes_current_month_and_empty_months(client, headers):
    current = date.today().replace(day=1).isoformat().encode()
    assert upload(client, headers, HEADER + current + b',Atual,12.30,receita,Teste\n').json()['importados'] == 1
    rows = client.get('/api/v1/relatorios/tendencia?meses=3', headers=headers).json()
    assert len(rows) == 3
    assert Decimal(rows[-1]['saldo']) == Decimal('12.30')
    assert all(Decimal(row['saldo']) == 0 for row in rows[:-1])


def test_api_contract_and_health(client):
    assert client.get('/health').json() == {'status': 'ok'}
    assert client.get('/docs').status_code == 200
    schema = client.get('/openapi.json').json()
    assert schema['paths']['/api/v1/lancamentos']['get']['security']
    assert '/api/v1/auth/login' in schema['paths']

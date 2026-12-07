"""Exercise a real local Uvicorn process using a disposable database."""
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time


def test_real_server_login_import_and_report(tmp_path):
    root = Path(__file__).resolve().parents[1]
    env = os.environ | {'DATABASE_URL': 'sqlite:///' + (tmp_path/'server.db').as_posix()}
    migrated = subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', 'head'],
                              cwd=root, env=env, capture_output=True, text=True, timeout=60)
    assert migrated.returncode == 0, migrated.stdout + migrated.stderr
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1', 0))
        port = reservation.getsockname()[1]

    def request(method, path, body=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    with (tmp_path/'uvicorn.log').open('w+', encoding='utf-8') as log:
        process = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', str(port)],
            cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
        )
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                assert process.poll() is None, 'Server exited before becoming ready'
                try:
                    if request('GET', '/health')[0] == 200:
                        break
                except OSError:
                    pass
                time.sleep(0.1)
            else:
                raise AssertionError('Server did not become ready')

            assert request('GET', '/docs')[0] == 200
            assert request('GET', '/api/v1/lancamentos')[0] == 401
            credentials = json.dumps({'username':'server-test', 'password':'a-long-server-test-password'})
            json_headers = {'Content-Type':'application/json'}
            assert request('POST', '/api/v1/auth/register', credentials, json_headers)[0] == 201
            code, body = request('POST', '/api/v1/auth/login', credentials, json_headers)
            assert code == 200
            auth = {'Authorization':'Bearer ' + json.loads(body)['access_token']}
            boundary = 'portfolio-test-boundary'
            csv = 'data,descricao,valor,tipo,categoria\n2026-10-01,Receita,100.00,receita,Teste\n'
            multipart = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="test.csv"\r\n'
                         f'Content-Type: text/csv\r\n\r\n{csv}\r\n--{boundary}--\r\n').encode()
            code, body = request('POST','/api/v1/importacoes/csv',multipart,
                                 auth | {'Content-Type':f'multipart/form-data; boundary={boundary}'})
            assert code == 200 and json.loads(body)['importados'] == 1
            code, body = request('GET','/api/v1/relatorios/mensal?ano=2026&mes=10',headers=auth)
            assert code == 200 and json.loads(body)['saldo'] == '100.00'
            assert request('POST','/api/v1/auth/logout',headers=auth)[0] == 204
            assert request('GET','/api/v1/lancamentos',headers=auth)[0] == 401
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

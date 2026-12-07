import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app.database import Base, get_session
from app.main import app

@pytest.fixture
def engine():
    url = os.getenv('TEST_DATABASE_URL', 'sqlite://')
    parsed = make_url(url)
    # The fixture recreates tables; reject any non-test persistent database.
    if parsed.get_backend_name() != 'sqlite' and not (parsed.database or '').endswith('_test'):
        raise RuntimeError('TEST_DATABASE_URL must name a database ending in _test')
    if parsed.get_backend_name() == 'sqlite' and parsed.database not in (None, '', ':memory:'):
        raise RuntimeError('SQLite tests use an in-memory database only')
    kwargs = {'connect_args': {'check_same_thread': False}, 'poolclass': StaticPool} if parsed.get_backend_name() == 'sqlite' else {}
    engine = create_engine(url, **kwargs)
    if parsed.get_backend_name() == 'sqlite':
        @event.listens_for(engine, 'connect')
        def sqlite_fk(connection, _):
            connection.execute('PRAGMA foreign_keys=ON')
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()

@pytest.fixture
def client(engine):
    def override_session():
        with Session(engine) as session:
            yield session
    app.dependency_overrides[get_session] = override_session
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()

@pytest.fixture
def credentials():
    return {'username': 'fernando', 'password': 'a-long-test-password-123'}

@pytest.fixture
def headers(client, credentials):
    assert client.post('/api/v1/auth/register', json=credentials).status_code == 201
    response = client.post('/api/v1/auth/login', json=credentials)
    assert response.status_code == 200
    return {'Authorization': 'Bearer ' + response.json()['access_token']}

@pytest.fixture
def other_headers(client):
    credentials = {'username': 'other-user', 'password': 'another-long-password-123'}
    assert client.post('/api/v1/auth/register', json=credentials).status_code == 201
    response = client.post('/api/v1/auth/login', json=credentials)
    return {'Authorization': 'Bearer ' + response.json()['access_token']}

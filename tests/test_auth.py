from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.auth import AuthSession, User
from app.security import token_digest, verify_password

def test_registration_hashes_password_and_hides_secrets(client, credentials, engine):
    response = client.post('/api/v1/auth/register', json=credentials)
    assert response.status_code == 201
    assert set(response.json()) == {'id', 'username'}
    with Session(engine) as session:
        user = session.scalar(select(User))
        assert user.password_hash != credentials['password']
        assert verify_password(credentials['password'], user.password_hash)

def test_case_insensitive_username_conflict(client, headers, credentials):
    credentials['username'] = credentials['username'].upper()
    assert client.post('/api/v1/auth/register', json=credentials).status_code == 409

def test_short_password_rejected(client):
    assert client.post('/api/v1/auth/register', json={'username': 'user', 'password': 'short'}).status_code == 422

def test_wrong_password_and_unknown_user(client, headers, credentials):
    credentials['password'] = 'incorrect-password-123'
    assert client.post('/api/v1/auth/login', json=credentials).status_code == 401
    credentials['username'] = 'does-not-exist'
    assert client.post('/api/v1/auth/login', json=credentials).status_code == 401

def test_missing_and_invalid_token(client):
    assert client.get('/api/v1/auth/me').status_code == 401
    assert client.get('/api/v1/auth/me', headers={'Authorization': 'Bearer bad'}).status_code == 401

def test_logout_revokes_token(client, headers):
    assert client.get('/api/v1/auth/me', headers=headers).status_code == 200
    assert client.post('/api/v1/auth/logout', headers=headers).status_code == 204
    assert client.get('/api/v1/auth/me', headers=headers).status_code == 401

def test_expired_token_is_rejected(client, headers, engine):
    raw = headers['Authorization'].split()[1]
    with Session(engine) as session:
        record = session.get(AuthSession, token_digest(raw))
        assert record.token_hash != raw
        record.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        session.commit()
    assert client.get('/api/v1/auth/me', headers=headers).status_code == 401

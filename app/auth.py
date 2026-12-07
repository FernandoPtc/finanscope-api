"""Registration, expiring bearer sessions and logout."""
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import DateTime, ForeignKey, String, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.database import Base, get_session
from app.security import hash_password, verify_password, token_digest

class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))

class AuthSession(Base):
    __tablename__ = 'auth_sessions'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=80, pattern=r'^[a-zA-Z0-9_.-]+$')
    password: str = Field(min_length=12, max_length=128)

    @field_validator('username')
    @classmethod
    def normalize_username(cls, value):
        return value.casefold()

class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str

class TokenRead(BaseModel):
    access_token: str
    token_type: str = 'bearer'
    expires_in: int = 3600

SessionDep = Annotated[Session, Depends(get_session)]
bearer = HTTPBearer(auto_error=False)
BearerDep = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
router = APIRouter(prefix='/api/v1/auth', tags=['Autenticacao'])

def active_session(credentials: BearerDep, session: SessionDep) -> AuthSession:
    unauthorized = HTTPException(401, 'Sessao ausente, invalida ou expirada.', headers={'WWW-Authenticate': 'Bearer'})
    if credentials is None:
        raise unauthorized
    record = session.scalar(select(AuthSession).where(
        AuthSession.token_hash == token_digest(credentials.credentials),
        AuthSession.expires_at > datetime.now(timezone.utc),
    ))
    if record is None:
        raise unauthorized
    return record

def current_user(record: Annotated[AuthSession, Depends(active_session)], session: SessionDep) -> User:
    user = session.get(User, record.user_id)
    if user is None:
        raise HTTPException(401, 'Usuario nao encontrado.', headers={'WWW-Authenticate': 'Bearer'})
    return user

UserDep = Annotated[User, Depends(current_user)]
# Also hash a password when username is absent to avoid an immediate timing shortcut.
DUMMY_HASH = hash_password('not-a-real-user-password')

@router.post('/register', response_model=UserRead, status_code=201)
def register(payload: Credentials, session: SessionDep):
    user = User(username=payload.username, password_hash=hash_password(payload.password))
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(409, 'Nome de usuario indisponivel.') from exc
    session.refresh(user)
    return user

@router.post('/login', response_model=TokenRead)
def login(payload: Credentials, session: SessionDep, response: Response):
    user = session.scalar(select(User).where(User.username == payload.username))
    valid = verify_password(payload.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not valid:
        raise HTTPException(401, 'Credenciais invalidas.', headers={'WWW-Authenticate': 'Bearer'})
    token = secrets.token_urlsafe(32)
    session.add(AuthSession(token_hash=token_digest(token), user_id=user.id,
                            expires_at=datetime.now(timezone.utc)+timedelta(hours=1)))
    session.commit()
    response.headers['Cache-Control'] = 'no-store'
    return TokenRead(access_token=token)

@router.get('/me', response_model=UserRead)
def me(user: UserDep):
    return user

@router.post('/logout', status_code=204)
def logout(record: Annotated[AuthSession, Depends(active_session)], session: SessionDep):
    session.delete(record)
    session.commit()
    return Response(status_code=204)

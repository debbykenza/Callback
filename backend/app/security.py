"""Hashing de mot de passe et JWT — utilises par le module d'authentification."""

import hashlib
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import User

settings = get_settings()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return pwd_context.verify(password, hashed_password)


def _encode(payload: dict, key: str, minutes: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode({**payload, "exp": expire}, key, algorithm=settings.jwt_algorithm)


def _password_mark(user: User) -> str:
    """Change avec le mot de passe : les sessions ouvertes avant le changement ne valent plus rien."""
    return hashlib.sha256(user.hashed_password.encode()).hexdigest()[:16]


def create_access_token(user: User) -> str:
    return _encode({"sub": user.id, "pwd": _password_mark(user)}, settings.jwt_secret_key, settings.jwt_expire_minutes)


def user_from_access_token(db: Session, token: str) -> User | None:
    """Renvoie l'utilisateur connecte avec ce token, ou None s'il est invalide ou expire."""
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return None
    user = db.get(User, payload.get("sub") or "")
    if user is None or payload.get("pwd") != _password_mark(user):
        return None
    return user


def _reset_key(user: User) -> str:
    # Le hash fait partie de la cle : le lien ne sert qu'une fois, puisque choisir un nouveau
    # mot de passe change le hash. Rien a stocker en base.
    return settings.jwt_secret_key + user.hashed_password


def create_reset_token(user: User) -> str:
    return _encode({"sub": user.id}, _reset_key(user), settings.password_reset_expire_minutes)


def user_from_reset_token(db: Session, token: str) -> User | None:
    try:
        user = db.get(User, jwt.get_unverified_claims(token).get("sub") or "")
        if user is None:
            return None
        jwt.decode(token, _reset_key(user), algorithms=[settings.jwt_algorithm])
    except JWTError:
        return None
    return user

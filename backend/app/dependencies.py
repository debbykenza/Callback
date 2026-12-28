"""Dependance FastAPI partagee : recupere l'utilisateur courant a partir du token JWT."""

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.security import user_from_access_token

# tokenUrl sert uniquement a la doc Swagger (bouton "Authorize") ; le login
# reel se fait en JSON sur /api/auth/login, pas en form-data OAuth2 classique.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

CREDENTIALS_ERROR = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Session invalide ou expiree, reconnecte-toi.",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    user = user_from_access_token(db, token)
    if user is None:
        raise CREDENTIALS_ERROR
    return user

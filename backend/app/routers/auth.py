from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas import (
    ChangePasswordIn,
    DeleteAccountIn,
    ForgotPasswordIn,
    ForgotPasswordOut,
    ResetPasswordIn,
    TokenOut,
    UserCreate,
    UserLogin,
    UserOut,
)
from app.security import (
    create_access_token,
    create_reset_token,
    hash_password,
    user_from_reset_token,
    verify_password,
)
from app.services.account_service import delete_account
from app.services.email_service import send_password_reset

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _token_out(user: User) -> TokenOut:
    return TokenOut(access_token=create_access_token(user), user=UserOut.model_validate(user))


def _set_password(db: Session, user: User, password: str) -> TokenOut:
    user.hashed_password = hash_password(password)
    db.commit()
    return _token_out(user)


@router.post("/register", response_model=TokenOut, status_code=201)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    email = payload.email.lower()
    existing = db.query(User).filter(User.email == email).first()
    if existing is not None:
        raise HTTPException(400, "Un compte existe deja avec cet email.")

    user = User(email=email, hashed_password=hash_password(payload.password), name=payload.name.strip())
    db.add(user)
    db.commit()
    db.refresh(user)
    return _token_out(user)


@router.post("/login", response_model=TokenOut)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    email = payload.email.lower()
    user = db.query(User).filter(User.email == email).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(401, "Email ou mot de passe incorrect.")
    return _token_out(user)


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/forgot-password", response_model=ForgotPasswordOut)
def forgot_password(payload: ForgotPasswordIn, background: BackgroundTasks, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if user is not None:
        # Apres la reponse, pour que sa duree ne revele pas non plus si le compte existe.
        background.add_task(send_password_reset, user.email, create_reset_token(user))
    # Meme reponse que le compte existe ou non : sinon n'importe qui pourrait tester des adresses.
    return ForgotPasswordOut(email_enabled=get_settings().email_enabled)


@router.post("/reset-password", response_model=TokenOut)
def reset_password(payload: ResetPasswordIn, db: Session = Depends(get_db)):
    user = user_from_reset_token(db, payload.token)
    if user is None:
        raise HTTPException(400, "Ce lien a expiré ou a déjà servi. Demandes-en un nouveau.")
    return _set_password(db, user, payload.password)


# 400 et non 401 pour un mauvais mot de passe : le site traite un 401 comme une session expiree.
@router.post("/change-password", response_model=TokenOut)
def change_password(
    payload: ChangePasswordIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(400, "Le mot de passe actuel est incorrect.")
    return _set_password(db, current_user, payload.new_password)


@router.post("/delete-account", status_code=204)
def delete_my_account(
    payload: DeleteAccountIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    if not verify_password(payload.password, current_user.hashed_password):
        raise HTTPException(400, "Mot de passe incorrect. Rien n'a été supprimé.")
    delete_account(db, current_user.id)
    return Response(status_code=204)

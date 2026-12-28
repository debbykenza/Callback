from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas import MatchIn, MatchOut
from app.services.match_service import get_or_create_match

router = APIRouter(prefix="/api/match", tags=["match"])


@router.post("", response_model=MatchOut)
def match(payload: MatchIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Compare un CV et une offre deja envoyes : un appel a l'IA la premiere fois, puis relu en base."""
    try:
        return get_or_create_match(db, payload.cv_id, payload.job_offer_id, user_id=current_user.id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc

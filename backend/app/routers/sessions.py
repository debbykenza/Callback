from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import InterviewSession, User
from app.schemas import AnswerIn, AnswerReviewOut, SessionCreateIn, SessionOut, SummaryOut
from app.services.answer_review_service import get_or_create_review
from app.services.interview_service import clone_session, create_session, submit_answer
from app.services.summary_pdf import build_summary_pdf
from app.services.summary_service import generate_summary

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _get_owned_session_or_404(db: Session, session_id: str, user_id: str) -> InterviewSession:
    session = db.get(InterviewSession, session_id)
    if session is None or session.user_id != user_id:
        raise HTTPException(404, "Entretien introuvable.")
    return session


@router.post("", response_model=SessionOut)
def create(payload: SessionCreateIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    try:
        session = create_session(
            db,
            payload.cv_id,
            payload.job_offer_id,
            payload.persona,
            user_id=current_user.id,
            second_persona=payload.second_persona,
            settings=payload.settings.model_dump(),
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return session


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return _get_owned_session_or_404(db, session_id, current_user.id)


@router.post("/{session_id}/messages", response_model=SessionOut)
def answer(
    session_id: str,
    payload: AnswerIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned_session_or_404(db, session_id, current_user.id)
    try:
        session = submit_answer(db, session, payload.content)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return session


@router.post("/{session_id}/end", response_model=SummaryOut)
def end(session_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    session = _get_owned_session_or_404(db, session_id, current_user.id)
    summary = generate_summary(db, session)
    return summary


@router.get("/{session_id}/summary", response_model=SummaryOut)
def get_summary(session_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    session = _get_owned_session_or_404(db, session_id, current_user.id)
    if session.summary is None:
        raise HTTPException(404, "Pas encore de fiche recapitulative pour cet entretien.")
    return session.summary


@router.post("/{session_id}/answer-review", response_model=AnswerReviewOut)
def answer_review(session_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Reponses donnees et versions ameliorees : generees au premier appel, relues ensuite."""
    session = _get_owned_session_or_404(db, session_id, current_user.id)
    if session.summary is None:
        raise HTTPException(400, "Termine d'abord l'entretien pour voir les réponses améliorées.")
    return get_or_create_review(db, session)


@router.get("/{session_id}/summary.pdf")
def get_summary_pdf(session_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    session = _get_owned_session_or_404(db, session_id, current_user.id)
    if session.summary is None:
        raise HTTPException(404, "Pas encore de fiche récapitulative pour cet entretien.")
    return Response(build_summary_pdf(session), media_type="application/pdf")


@router.post("/{session_id}/retry", response_model=SessionOut)
def retry(session_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    session = _get_owned_session_or_404(db, session_id, current_user.id)
    try:
        return clone_session(db, session)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

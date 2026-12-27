"""Demo sans compte. Aucune de ces routes ne demande de token : voir demo_service.py pour les limites."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import DemoAnswerIn, DemoIntroOut, DemoStartIn, DemoStepOut
from app.services import demo_service

router = APIRouter(prefix="/api/demo", tags=["demo"])


def _clean_answer(content: str) -> str:
    content = content.strip()
    if not content:
        raise HTTPException(400, "Écris une réponse avant de l'envoyer.")
    if len(content) > demo_service.MAX_ANSWER_CHARS:
        raise HTTPException(400, f"Ta réponse dépasse {demo_service.MAX_ANSWER_CHARS} caractères : raccourcis-la un peu.")
    return content


@router.get("", response_model=DemoIntroOut)
def intro():
    return demo_service.demo_intro()


@router.post("", response_model=DemoStepOut)
def start(payload: DemoStartIn, request: Request, db: Session = Depends(get_db)):
    # Derriere un hebergeur, uvicorn doit lire l'adresse du visiteur (--proxy-headers et
    # --forwarded-allow-ips), sinon tous les visiteurs partagent la meme limite.
    ip = request.client.host if request.client else ""
    try:
        return demo_service.start_demo(db, _clean_answer(payload.content), ip)
    except demo_service.DemoLimitError as exc:
        raise HTTPException(429, "Tu as lancé beaucoup de démos aujourd'hui. Crée un compte gratuit pour continuer.") from exc


@router.post("/{demo_id}/answers", response_model=DemoStepOut)
def answer(demo_id: str, payload: DemoAnswerIn, db: Session = Depends(get_db)):
    try:
        return demo_service.answer_demo(db, demo_id, _clean_answer(payload.content), payload.answered)
    except demo_service.DemoStateError as exc:
        raise HTTPException(409, "Cette démo est terminée ou a expiré. Relance-la pour recommencer.") from exc

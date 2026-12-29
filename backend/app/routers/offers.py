from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas import JobOfferIn, JobOfferOut, OfferLinkIn, OfferTextOut
from app.services.offer_import import offer_from_link, offer_from_pdf
from app.services.offer_service import ingest_offer
from app.services.pdf_utils import MAX_PDF_BYTES

router = APIRouter(prefix="/api/offers", tags=["offers"])


@router.post("", response_model=JobOfferOut)
def create_offer(payload: JobOfferIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    try:
        offer = ingest_offer(db, payload.raw_text, user_id=current_user.id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return offer


# Les deux imports renvoient seulement le texte, a relire avant l'envoi : ni base ni IA ici.
@router.post("/read-pdf", response_model=OfferTextOut)
def read_pdf(file: UploadFile, current_user: User = Depends(get_current_user)):
    try:
        return OfferTextOut(text=offer_from_pdf(file.file.read(MAX_PDF_BYTES + 1)))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/read-link", response_model=OfferTextOut)
def read_link(payload: OfferLinkIn, current_user: User = Depends(get_current_user)):
    try:
        return OfferTextOut(text=offer_from_link(payload.url))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

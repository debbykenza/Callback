from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session

from app.llm.factory import get_embedding_provider, get_llm_provider
from app.models import CV, CVChunk, CVOfferMatch, InterviewSession
from app.services.pdf_utils import extract_text_from_pdf

ERASED_FILENAME = "CV supprimé"


def _find_same(db: Session, user_id: str, raw_text: str) -> CV | None:
    return (
        db.query(CV).filter(CV.user_id == user_id, CV.raw_text == raw_text).order_by(desc(CV.created_at)).first()
    )


def ingest_cv(db: Session, filename: str, file_bytes: bytes, user_id: str) -> CV:
    raw_text = extract_text_from_pdf(file_bytes)

    # Meme CV renvoye : on reprend celui qui est enregistre, sans nouvel appel a l'IA.
    existing = _find_same(db, user_id, raw_text)
    if existing is not None:
        existing.filename = filename
        db.commit()
        db.refresh(existing)
        return existing

    llm = get_llm_provider()
    embedder = get_embedding_provider()

    structured = llm.extract_cv_structured(raw_text)

    cv = CV(user_id=user_id, filename=filename, raw_text=raw_text, structured=structured)
    db.add(cv)
    db.flush()  # obtient cv.id avant de creer les chunks

    experiences = structured.get("experiences") or [raw_text[:500]]
    for exp in experiences:
        if not exp.strip():
            continue
        chunk = CVChunk(cv_id=cv.id, content=exp.strip(), embedding=embedder.embed(exp))
        db.add(chunk)

    db.commit()
    db.refresh(cv)
    return cv


def list_cvs(db: Session, user_id: str) -> list[CV]:
    """CV enregistres, le plus recent d'abord. Un CV envoye plusieurs fois (chaque entretien en
    creait un, avant) n'apparait qu'une fois."""
    cvs = db.query(CV).filter(CV.user_id == user_id, CV.raw_text != "").order_by(desc(CV.created_at)).all()
    seen: dict[str, CV] = {}
    for cv in cvs:
        seen.setdefault(cv.raw_text, cv)
    return list(seen.values())


def erase_cv(db: Session, cv_id: str, user_id: str) -> bool:
    """Efface un CV, ses copies et ce qui en a ete tire. Si un entretien s'en est servi, il reste
    une ligne vide (raw_text = "") pour que l'historique et les fiches s'ouvrent encore."""
    cv = db.get(CV, cv_id)
    if cv is None or cv.user_id != user_id or not cv.raw_text:
        return False
    ids = db.scalars(select(CV.id).where(CV.user_id == user_id, CV.raw_text == cv.raw_text)).all()
    db.execute(delete(CVOfferMatch).where(CVOfferMatch.cv_id.in_(ids)))
    db.execute(delete(CVChunk).where(CVChunk.cv_id.in_(ids)))
    used = set(db.scalars(select(InterviewSession.cv_id).where(InterviewSession.cv_id.in_(ids))).all())
    for copy in db.query(CV).filter(CV.id.in_(ids)).all():
        if copy.id in used:
            copy.raw_text, copy.structured, copy.filename = "", {}, ERASED_FILENAME
        else:
            db.delete(copy)
    db.commit()
    return True

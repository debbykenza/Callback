"""Comparaison d'un CV et d'une offre avant l'entretien : competences couvertes, manques et
questions probables. Part des competences deja extraites a l'envoi de l'offre."""

import re

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.llm.errors import LLMError
from app.llm.factory import get_llm_provider
from app.llm.text_match import mentions, strip_accents
from app.models import CV, CVOfferMatch, JobOffer

MAX_SKILLS = 8


def find_match(db: Session, cv_id: str, job_offer_id: str) -> CVOfferMatch | None:
    return db.query(CVOfferMatch).filter_by(cv_id=cv_id, job_offer_id=job_offer_id).first()


def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", strip_accents(text).lower()))


def is_quoted(evidence: str, cv_text: str) -> bool:
    """Vrai si l'extrait figure bien dans le CV : un modele cite parfois une phrase qu'il a inventee."""
    source = f" {_plain(cv_text)} "
    parts = [part for part in map(_plain, re.split(r"\.\.\.|…", evidence)) if part]
    return bool(parts) and all(f" {part} " in source for part in parts)


def get_or_create_match(db: Session, cv_id: str, job_offer_id: str, user_id: str) -> CVOfferMatch:
    cv, offer = db.get(CV, cv_id), db.get(JobOffer, job_offer_id)
    if cv is None or offer is None or cv.user_id != user_id or offer.user_id != user_id or not cv.raw_text:
        raise ValueError("CV ou offre introuvable.")
    existing = find_match(db, cv_id, job_offer_id)
    if existing is not None:
        return existing

    wanted = list(dict.fromkeys(offer.required_skills or []))[:MAX_SKILLS]
    result = get_llm_provider().analyze_match(wanted, cv.raw_text, offer.raw_text, offer.title)
    if not result["questions"] and not any(result["skills"]):
        raise LLMError("L'IA n'a pas réussi à comparer ton CV et l'offre. Réessaie.")

    skills = []
    for skill, found in zip(wanted, result["skills"]):
        if found is None:  # competence oubliee par le modele : simple recherche de mots
            found = {"status": "partial" if mentions(cv.raw_text, skill) else "missing", "evidence": "", "advice": ""}
        evidence = found["evidence"] if found["status"] != "missing" and is_quoted(found["evidence"], cv.raw_text) else ""
        skills.append({"skill": skill, **found, "evidence": evidence})

    match = CVOfferMatch(cv_id=cv_id, job_offer_id=job_offer_id, skills=skills, questions=result["questions"])
    db.add(match)
    try:
        db.commit()
    except IntegrityError:
        # Deux demandes en meme temps : l'autre a deja enregistre la sienne.
        db.rollback()
        return find_match(db, cv_id, job_offer_id)
    db.refresh(match)
    return match

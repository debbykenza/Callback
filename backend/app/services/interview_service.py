"""Coeur de la logique d'entretien : enchainement des questions par 'slot' de
competence, relances adaptatives quand une reponse est trop vague, et RAG leger
(retrieval d'un extrait pertinent du CV pour ancrer chaque question).

Chaque question recoit aussi le texte de l'offre, celui du CV et l'echange deja eu
(voir InterviewContext) : c'est ce qui permet de rebondir sur les reponses.
"""

from sqlalchemy.orm import Session

from app.interview_options import (
    DEFAULT_SETTINGS,
    HR_THEMES,
    MAX_FOLLOWUPS,
    MAX_MIXED_SKILLS,
    MOTIVATION_THEMES,
    SUBJECT_COUNT,
    TECHNICAL_THEMES,
    InterviewSettings,
)
from app.llm.base import InterviewContext
from app.llm.factory import get_embedding_provider, get_llm_provider
from app.llm.text_match import looks_like_list, mentions, stems
from app.models import PERSONAS, CV, CVChunk, CVOfferMatch, InterviewSession, JobOffer, Message, SessionSettings
from app.services.match_service import find_match
from app.services.similarity import most_similar

OPENING = "__opening__"
CLOSING = "__closing__"
END_MESSAGES = {
    "fr": "Merci pour tes reponses, on s'arrete la. Tu peux terminer l'entretien pour voir ta fiche recapitulative.",
    "en": "Thank you for your answers, that's all for today. You can now end the interview to see your summary.",
}
# Valeurs mises par l'extraction quand l'offre ne nomme pas l'entreprise.
COMPANY_PLACEHOLDERS = {"Entreprise", "Entreprise non precisee"}


def _build_slots(
    job_offer: JobOffer, cv: CV, settings: InterviewSettings, match: CVOfferMatch | None = None
) -> list[str]:
    """Choisit les sujets a aborder, selon la duree et le type d'entretien. Si l'offre ne donne pas
    assez de competences, des sujets generaux completent."""
    count = SUBJECT_COUNT[settings["duration"]]
    if settings["focus"] == "hr":
        subjects = [*HR_THEMES]
    elif settings["focus"] == "motivation":
        subjects = [*MOTIVATION_THEMES]
    elif settings["focus"] == "technical":
        subjects = [*_pick_skills(job_offer, cv, count, match), *TECHNICAL_THEMES]
    else:
        subjects = [*_pick_skills(job_offer, cv, min(count, MAX_MIXED_SKILLS), match), *HR_THEMES]
    return [OPENING, *list(dict.fromkeys(subjects))[:count], CLOSING]


def _pick_skills(job_offer: JobOffer, cv: CV, count: int, match: CVOfferMatch | None) -> list[str]:
    """Les competences les plus importantes de l'offre, dont une que le CV ne montre pas (s'il y
    en a une), car c'est la-dessus qu'un recruteur creuserait."""
    skills = list(dict.fromkeys(job_offer.required_skills or []))
    cv_text = f"{cv.raw_text}\n{' '.join((cv.structured or {}).get('skills') or [])}"
    # L'analyse CV / offre, si elle a ete faite, juge mieux qu'une recherche de mots.
    status = {item["skill"]: item["status"] for item in (match.skills if match else [])}
    gaps = [s for s in skills if (status[s] == "missing" if s in status else not mentions(cv_text, s))]
    chosen = skills[:count]
    if gaps and not any(s in gaps for s in chosen):
        chosen[-1] = gaps[0]
    return chosen


def followups_done(session: InterviewSession) -> int:
    """Nombre de relances deja faites sur la question en cours."""
    if not session.awaiting_followup:
        return 0
    asked = [m.is_followup for m in session.messages if m.role == "assistant"]
    count = 0
    while count < len(asked) and asked[-1 - count]:
        count += 1
    return max(1, count)  # une question reposee a l'oral n'est pas marquee comme relance


def _retrieve_cv_context(db: Session, cv_id: str, skill: str) -> str:
    """Extrait du CV le plus proche de `skill`, ou "" si rien ne s'y rapporte.

    Une experience qui cite la competence passe avant la proximite des embeddings, et une
    simple liste de competences ne sert que s'il n'y a rien d'autre."""
    chunks = db.query(CVChunk).filter(CVChunk.cv_id == cv_id).all()
    if not chunks:
        return ""
    embedder = get_embedding_provider()

    matching = [c for c in chunks if mentions(c.content, skill)]
    narrative = [c for c in matching if not looks_like_list(c.content)]
    candidates = narrative or matching
    if not candidates and not embedder.semantic:
        wanted = stems(skill)
        candidates = [c for c in chunks if len(wanted & stems(c.content)) >= 2]
        if not candidates:
            return ""
    if not candidates:
        candidates = [c for c in chunks if not looks_like_list(c.content)] or chunks
    if len(candidates) == 1:
        return candidates[0].content

    query_vec = embedder.embed(skill)
    top = most_similar(query_vec, [(c.content, c.embedding) for c in candidates], top_k=1)
    return top[0] if top else ""


def _build_context(
    job_offer: JobOffer, cv: CV, history: list[dict], settings: InterviewSettings
) -> InterviewContext:
    return {
        "company": "" if job_offer.company in COMPANY_PLACEHOLDERS else job_offer.company,
        "seniority": job_offer.seniority,
        "offer_text": job_offer.raw_text,
        "cv_text": cv.raw_text,
        "history": history,
        "settings": settings,
    }


def create_session(
    db: Session,
    cv_id: str,
    job_offer_id: str,
    persona: str,
    user_id: str,
    settings: InterviewSettings = DEFAULT_SETTINGS,
) -> InterviewSession:
    if persona not in PERSONAS:
        raise ValueError(f"Persona inconnue : {persona}")

    cv = db.get(CV, cv_id)
    job_offer = db.get(JobOffer, job_offer_id)
    if cv is None or job_offer is None:
        raise ValueError("CV ou offre introuvable.")
    if cv.user_id != user_id or job_offer.user_id != user_id:
        raise ValueError("CV ou offre introuvable.")

    slots = _build_slots(job_offer, cv, settings, find_match(db, cv_id, job_offer_id))
    session = InterviewSession(
        user_id=user_id,
        cv_id=cv_id,
        job_offer_id=job_offer_id,
        persona=persona,
        slots=slots,
        current_slot_index=0,
        status="active",
        settings_row=SessionSettings(**settings),
    )
    db.add(session)
    db.flush()

    llm = get_llm_provider()
    persona_meta = PERSONAS[persona]
    question = llm.generate_question(
        persona_name=persona_meta["name"],
        persona_tag=persona_meta["tag"],
        skill=slots[0],
        cv_context="",
        job_title=job_offer.title,
        is_opening=True,
        is_closing=False,
        context=_build_context(job_offer, cv, history=[], settings=settings),
    )
    db.add(Message(session_id=session.id, role="assistant", content=question, is_followup=False))
    db.commit()
    db.refresh(session)
    return session


def submit_answer(db: Session, session: InterviewSession, content: str) -> InterviewSession:
    if session.status != "active":
        raise ValueError("Cet entretien est deja termine.")

    llm = get_llm_provider()
    settings = session.settings
    persona_meta = PERSONAS[session.persona]
    job_offer = db.get(JobOffer, session.job_offer_id)
    cv = db.get(CV, session.cv_id)

    history = [{"role": m.role, "content": m.content} for m in session.messages]
    previous_question = next((m["content"] for m in reversed(history) if m["role"] == "assistant"), "")
    history.append({"role": "user", "content": content})
    context = _build_context(job_offer, cv, history, settings)

    db.add(Message(session_id=session.id, role="user", content=content, is_followup=False))

    current_skill = session.slots[session.current_slot_index]
    needs_check = current_skill not in (OPENING, CLOSING)

    if needs_check and followups_done(session) < MAX_FOLLOWUPS[settings["difficulty"]]:
        followup = llm.follow_up_if_vague(
            persona_name=persona_meta["name"],
            skill=current_skill,
            previous_question=previous_question,
            answer=content,
            job_title=job_offer.title,
            context=context,
        )
        if followup:
            session.awaiting_followup = True
            db.add(Message(session_id=session.id, role="assistant", content=followup, is_followup=True))
            db.commit()
            db.refresh(session)
            return session

    # La reponse est jugee assez concrete (ou il n'y a plus de relance possible) : on avance.
    session.awaiting_followup = False
    session.current_slot_index += 1

    if session.current_slot_index >= len(session.slots):
        session.status = "ready_to_end"
        db.add(
            Message(
                session_id=session.id,
                role="assistant",
                content=END_MESSAGES[settings["language"]],
                is_followup=False,
            )
        )
        db.commit()
        db.refresh(session)
        return session

    next_skill = session.slots[session.current_slot_index]
    is_closing = next_skill == CLOSING
    cv_context = "" if is_closing or next_skill in MOTIVATION_THEMES else _retrieve_cv_context(db, session.cv_id, next_skill)

    question = llm.generate_question(
        persona_name=persona_meta["name"],
        persona_tag=persona_meta["tag"],
        skill=next_skill,
        cv_context=cv_context,
        job_title=job_offer.title,
        is_opening=False,
        is_closing=is_closing,
        context=context,
    )
    db.add(Message(session_id=session.id, role="assistant", content=question, is_followup=False))
    db.commit()
    db.refresh(session)
    return session


def clone_session(db: Session, session: InterviewSession) -> InterviewSession:
    """Utilise pour 'Retenter l'entretien' : meme CV / offre / persona / reglages, nouvelle session vierge."""
    return create_session(
        db, session.cv_id, session.job_offer_id, session.persona, user_id=session.user_id, settings=session.settings
    )

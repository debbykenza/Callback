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
    QUESTIONS,
    SUBJECT_COUNT,
    TECHNICAL_THEMES,
    InterviewSettings,
)
from app.llm.base import InterviewContext
from app.llm.factory import get_embedding_provider, get_llm_provider
from app.llm.text_match import find_questions, looks_like_list, mentions, stems
from app.models import (
    MAX_RECRUITERS,
    PERSONAS,
    CV,
    CVChunk,
    CandidateQuestion,
    CVOfferMatch,
    InterviewSession,
    JobOffer,
    Message,
    MessageSpeaker,
    SessionJury,
    SessionSettings,
)
from app.services.match_service import find_match
from app.services.similarity import most_similar

OPENING = "__opening__"
CLOSING = "__closing__"
# Ce qu'evaluent les etapes sans competence, pour situer une question du candidat.
STEP_SUBJECTS = {OPENING: "la presentation du candidat", CLOSING: "la motivation du candidat pour ce poste"}
END_MESSAGES = {
    "fr": "Merci pour cet échange, c'était un plaisir de te rencontrer. Tu vas découvrir ton bilan dans un instant. Bonne journée, et au revoir !",
    "en": "Thank you for your time, it was a pleasure to meet you. You'll see your summary in a moment. Have a good day, and goodbye!",
}
JURY_END_MESSAGES = {
    "fr": "Merci pour cet échange. {colleagues} et moi avons été ravis de te rencontrer. Tu vas découvrir notre bilan dans un instant. Bonne journée, et au revoir !",
    "en": "Thank you for your time. {colleagues} and I were delighted to meet you. You'll see our summary in a moment. Have a good day, and goodbye!",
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
    return [OPENING, *list(dict.fromkeys(subjects))[:count], CLOSING, QUESTIONS]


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
    asked = []
    previous = None
    for m in session.messages:
        # Repondre a une question du candidat, puis reposer la sienne, n'est pas une nouvelle question.
        if m.role == "assistant" and not (previous and previous.only_asks):
            asked.append(m.is_followup)
        previous = m
    count = 0
    while count < len(asked) and asked[-1 - count]:
        count += 1
    return max(1, count)  # une question reposee a l'oral n'est pas marquee comme relance


def next_speaker(personas: list[str], last_speaker: str | None) -> str:
    """Les membres d'un jury parlent a tour de role : celui qui vient d'ecouter la reponse a son
    collegue relance ou pose la question suivante."""
    if last_speaker not in personas:
        return personas[0]
    return personas[(personas.index(last_speaker) + 1) % len(personas)]


def colleagues_of(personas: list[str], speaker: str, asker: str | None = None) -> list[str]:
    """Les autres membres du jury, en commencant par `asker`, qui a pose la question en cours."""
    return sorted((p for p in personas if p != speaker), key=lambda p: p != asker)


def new_message(session: InterviewSession, content: str, speaker: str | None, is_followup: bool = False) -> Message:
    """Message d'un recruteur, ou du candidat si `speaker` est None."""
    message = Message(
        session_id=session.id, role="assistant" if speaker else "user", content=content, is_followup=is_followup
    )
    if speaker and len(session.personas) > 1:
        message.speaker_row = MessageSpeaker(persona=speaker)
    return message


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
    job_offer: JobOffer, cv: CV, history: list[dict], settings: InterviewSettings, colleagues: list[str]
) -> InterviewContext:
    context: InterviewContext = {
        "company": "" if job_offer.company in COMPANY_PLACEHOLDERS else job_offer.company,
        "seniority": job_offer.seniority,
        "offer_text": job_offer.raw_text,
        "cv_text": cv.raw_text,
        "history": history,
        "settings": settings,
    }
    if colleagues:
        context["colleagues"] = [{"name": PERSONAS[p]["name"], "title": PERSONAS[p]["title"]} for p in colleagues]
    return context


def create_session(
    db: Session,
    cv_id: str,
    job_offer_id: str,
    personas: list[str],
    user_id: str,
    settings: InterviewSettings = DEFAULT_SETTINGS,
) -> InterviewSession:
    """`personas` : un recruteur, ou un jury. Le premier ouvre l'entretien."""
    if not 1 <= len(personas) <= MAX_RECRUITERS:
        raise ValueError(f"Choisis entre un et {MAX_RECRUITERS} recruteurs.")
    for chosen in personas:
        if chosen not in PERSONAS:
            raise ValueError(f"Persona inconnue : {chosen}")
    if len(set(personas)) < len(personas):
        raise ValueError("Choisis des recruteurs différents pour ton jury.")
    first, *others = personas

    cv = db.get(CV, cv_id)
    job_offer = db.get(JobOffer, job_offer_id)
    if cv is None or job_offer is None:
        raise ValueError("CV ou offre introuvable.")
    if cv.user_id != user_id or job_offer.user_id != user_id:
        raise ValueError("CV ou offre introuvable.")
    if not cv.raw_text:
        raise ValueError("Tu as supprimé le CV de cet entretien. Lance un nouvel entretien avec un autre CV.")

    slots = _build_slots(job_offer, cv, settings, find_match(db, cv_id, job_offer_id))
    session = InterviewSession(
        user_id=user_id,
        cv_id=cv_id,
        job_offer_id=job_offer_id,
        persona=first,
        slots=slots,
        current_slot_index=0,
        status="active",
        settings_row=SessionSettings(**settings),
        jury_row=SessionJury(others=",".join(others)) if others else None,
    )
    db.add(session)
    db.flush()

    llm = get_llm_provider()
    persona_meta = PERSONAS[first]
    question = llm.generate_question(
        persona_name=persona_meta["name"],
        persona_tag=persona_meta["tag"],
        skill=slots[0],
        cv_context="",
        job_title=job_offer.title,
        is_opening=True,
        is_closing=False,
        context=_build_context(job_offer, cv, history=[], settings=settings, colleagues=others),
    )
    db.add(new_message(session, question, first))
    db.commit()
    db.refresh(session)
    return session


def history_of(session: InterviewSession) -> list[dict]:
    """Echange pour le modele ; devant un jury, chaque question porte le prenom de qui l'a posee."""
    jury = len(session.personas) > 1
    history = []
    for m in session.messages:
        item = {"role": m.role, "content": m.content, "is_followup": m.is_followup, "only_asks": m.only_asks}
        if jury and m.persona:
            item["speaker"] = PERSONAS[m.persona]["name"]
        history.append(item)
    return history


def _join(reply: str, question: str) -> str:
    """La reponse a la question du candidat, puis la suite de l'entretien dans un autre paragraphe."""
    return "\n\n".join(part for part in (reply, question) if part)


def _ready_goodbye(session: InterviewSession, colleagues: list[str]) -> str:
    language = session.settings["language"]
    if not colleagues:
        return END_MESSAGES[language]
    return JURY_END_MESSAGES[language].format(colleagues=", ".join(PERSONAS[p]["name"] for p in colleagues))


def submit_answer(db: Session, session: InterviewSession, content: str) -> InterviewSession:
    if session.status != "active":
        raise ValueError("Cet entretien est deja termine.")

    llm = get_llm_provider()
    settings = session.settings
    last_speaker = next((m.persona for m in reversed(session.messages) if m.role == "assistant"), None)
    speaker = next_speaker(session.personas, last_speaker)
    colleagues = colleagues_of(session.personas, speaker, last_speaker)
    persona_meta = PERSONAS[speaker]
    job_offer = db.get(JobOffer, session.job_offer_id)
    cv = db.get(CV, session.cv_id)

    history = history_of(session)
    previous_question = next((m["content"] for m in reversed(history) if m["role"] == "assistant"), "")
    history.append({"role": "user", "content": content})
    context = _build_context(job_offer, cv, history, settings, colleagues)

    answer = new_message(session, content, speaker=None)
    db.add(answer)

    current_skill = session.slots[session.current_slot_index]
    their_turn = current_skill == QUESTIONS
    if their_turn:
        answer.question_row = CandidateQuestion()  # rien a juger : ses questions, ou « non merci »

    needs_check = current_skill not in (OPENING, CLOSING, QUESTIONS)
    can_follow_up = needs_check and followups_done(session) < MAX_FOLLOWUPS[settings["difficulty"]]
    reply = ""

    # Sans relance possible, l'appel ne sert que si le candidat semble poser une question.
    if can_follow_up or their_turn or find_questions(content):
        check = llm.check_answer(
            persona_name=persona_meta["name"],
            skill=STEP_SUBJECTS.get(current_skill, current_skill),
            previous_question=previous_question,
            answer=content,
            job_title=job_offer.title,
            context=context,
            can_follow_up=can_follow_up,
        )
        reply = check["reply"]
        if check["only_question"]:
            # On lui repond et on reste sur la meme question, sans compter de relance.
            answer.question_row = answer.question_row or CandidateQuestion()
            pending = check["followup"] or ("" if their_turn else previous_question.split("\n\n")[-1])
            db.add(new_message(session, _join(reply, pending), speaker))
            db.commit()
            db.refresh(session)
            return session
        if can_follow_up and check["followup"]:
            session.awaiting_followup = True
            db.add(new_message(session, _join(reply, check["followup"]), speaker, is_followup=True))
            db.commit()
            db.refresh(session)
            return session

    # La reponse est jugee assez concrete (ou il n'y a plus de relance possible) : on avance.
    session.awaiting_followup = False
    session.current_slot_index += 1

    if session.current_slot_index >= len(session.slots):
        session.status = "ready_to_end"
        goodbye = reply if their_turn and reply else _join(reply, _ready_goodbye(session, colleagues))
        db.add(new_message(session, goodbye, speaker))
        db.commit()
        db.refresh(session)
        return session

    next_skill = session.slots[session.current_slot_index]
    is_closing = next_skill == CLOSING
    no_extract = is_closing or next_skill == QUESTIONS or next_skill in MOTIVATION_THEMES
    cv_context = "" if no_extract else _retrieve_cv_context(db, session.cv_id, next_skill)

    if reply:
        context["reply"] = reply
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
    db.add(new_message(session, _join(reply, question), speaker))
    db.commit()
    db.refresh(session)
    return session


def clone_session(db: Session, session: InterviewSession) -> InterviewSession:
    """Utilise pour 'Retenter l'entretien' : meme CV / offre / recruteurs / reglages, nouvelle session vierge."""
    return create_session(
        db,
        session.cv_id,
        session.job_offer_id,
        session.personas,
        user_id=session.user_id,
        settings=session.settings,
    )

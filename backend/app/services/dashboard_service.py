"""Statistiques du tableau de bord, calculees a la lecture a partir des entretiens et des fiches."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from itertools import groupby

from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload, selectinload

from app.interview_options import QUESTIONS, THEME_QUESTIONS
from app.llm.text_match import strip_accents
from app.models import InterviewSession, Message
from app.services.interview_service import CLOSING, OPENING

# Les criteres portent sur les dernieres fiches seulement, pour montrer le niveau actuel.
RECENT_SUMMARIES = 5
MAX_CRITERIA = 5
MAX_IN_PROGRESS = 3
MAX_SKILLS = 12
# Au-dela, on considere que le candidat a fait une pause : elle ne compte pas comme entrainement.
MAX_THINKING_TIME = timedelta(minutes=5)
# Sujets d'un entretien qui ne sont pas des competences de l'offre.
NOT_SKILLS = {OPENING, CLOSING, QUESTIONS, "ton parcours", *THEME_QUESTIONS}


def _utc(date: datetime) -> datetime:
    """SQLite rend les dates sans fuseau : sans cela, le navigateur les prendrait pour l'heure locale."""
    return date if date.tzinfo else date.replace(tzinfo=timezone.utc)


def _practice(db: Session, user_id: str) -> tuple[int, int]:
    """Temps d'entrainement estime (en secondes) et nombre de reponses, d'apres l'heure des messages."""
    rows = (
        db.query(Message.session_id, Message.role, Message.created_at)
        .join(InterviewSession)
        .filter(InterviewSession.user_id == user_id)
        .order_by(Message.session_id, Message.created_at)
        .all()
    )
    total = timedelta()
    for _, messages in groupby(rows, key=lambda row: row.session_id):
        dates = [m.created_at for m in messages]
        total += sum((min(b - a, MAX_THINKING_TIME) for a, b in zip(dates, dates[1:])), timedelta())
    return round(total.total_seconds()), sum(row.role == "user" for row in rows)


def _skills(sessions: list[InterviewSession]) -> list[dict]:
    """Competences deja abordees (la question a recu une reponse), de la plus a la moins frequente."""
    counts: Counter[str] = Counter()
    labels: dict[str, str] = {}
    for session in sessions:
        for slot in session.slots[: session.current_slot_index]:
            if slot not in NOT_SKILLS:
                key = strip_accents(slot).lower()
                labels.setdefault(key, slot)
                counts[key] += 1
    return [{"label": labels[key], "count": count} for key, count in counts.most_common(MAX_SKILLS)]


def _criteria(recent: list[InterviewSession]) -> list[dict]:
    """Moyenne par critere, du plus faible au plus fort. `recent` va de la fiche la plus recente a
    la plus ancienne. Les intitules viennent de l'IA : un accent ou une majuscule ne les separe pas."""
    groups: dict[str, dict] = {}
    for session in recent:
        for criterion in session.summary.criteria or []:
            label, value = criterion.get("label"), criterion.get("value")
            if not label or not isinstance(value, (int, float)):
                continue
            key = " ".join(strip_accents(str(label)).lower().split())
            groups.setdefault(key, {"label": label, "values": []})["values"].append(value)

    # Un intitule vu une seule fois ne dit rien d'une tendance, sauf s'il n'y a que cela.
    repeated = [g for g in groups.values() if len(g["values"]) > 1]
    if not repeated and recent:
        latest = {c.get("label") for c in recent[0].summary.criteria or []}
        repeated = [g for g in groups.values() if g["label"] in latest]
    result = [
        {"label": g["label"], "average": round(sum(g["values"]) / len(g["values"])), "count": len(g["values"]),
         "values": g["values"][::-1]}
        for g in repeated
    ]
    return sorted(result, key=lambda c: c["average"])[:MAX_CRITERIA]


def _item(session: InterviewSession) -> dict:
    return {
        "id": session.id,
        "persona": session.persona,
        "personas": session.personas,
        "job_title": session.job_offer.title,
        "company": session.job_offer.company,
        "started_at": _utc(session.started_at),
    }


def build_dashboard(db: Session, user_id: str) -> dict:
    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == user_id)
        .options(joinedload(InterviewSession.job_offer), selectinload(InterviewSession.summary),
                 selectinload(InterviewSession.settings_row), selectinload(InterviewSession.jury_row))
        .order_by(desc(InterviewSession.started_at))
        .all()
    )
    # Ordre de fin, et non de debut : un ancien entretien repris aujourd'hui est bien le dernier.
    finished = sorted((s for s in sessions if s.summary), key=lambda s: s.summary.created_at, reverse=True)
    in_progress = [s for s in sessions if not s.summary]
    scores = [s.summary.score for s in finished]
    practice_seconds, answer_count = _practice(db, user_id)

    return {
        "finished_count": len(finished),
        "average_score": round(sum(scores) / len(scores)) if scores else None,
        "best_score": max(scores, default=None),
        "results": [
            {**_item(s), "finished_at": _utc(s.summary.created_at), "score": s.summary.score, "focus": s.settings["focus"]}
            for s in reversed(finished)
        ],
        "criteria": _criteria(finished[:RECENT_SUMMARIES]),
        "criteria_summaries": min(len(finished), RECENT_SUMMARIES),
        "advice": finished[0].summary.improvements if finished else [],
        "practice_seconds": practice_seconds,
        "answer_count": answer_count,
        "activity": [_utc(s.started_at) for s in sessions],
        "skills": _skills(sessions),
        "in_progress_count": len(in_progress),
        "in_progress": [
            {
                **_item(s),
                "step": s.step,
                "steps": s.steps,
                "ready_to_end": s.status == "ready_to_end",
            }
            for s in in_progress[:MAX_IN_PROGRESS]
        ],
    }

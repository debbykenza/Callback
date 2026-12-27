"""Demo sans compte : trois questions sur un CV et une offre fictifs, puis une fiche.

Elle est ouverte a tous, donc le nombre d'appels a l'IA est borne :
- trois appels au plus par demo (deux questions et la fiche), le reste est ecrit d'avance ;
- un nombre limite de demos avec IA par 24 h, au total et par visiteur (voir config.py).
Au-dela, ou si l'IA est en panne, la demo continue avec les textes prepares ci-dessous.
"""

import hashlib
import hmac
import ipaddress
import logging
import threading
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.llm.base import InterviewContext
from app.llm.factory import get_llm_provider
from app.llm.mock_provider import MockLLMProvider
from app.models import PERSONAS, DemoSession

logger = logging.getLogger(__name__)

MAX_ANSWER_CHARS = 1500
QUESTION_COUNT = 3
KEEP_FOR = timedelta(hours=24)
# Evite qu'un robot remplisse la base ; un visiteur normal n'en approche pas.
MAX_DEMOS_PER_VISITOR = 100

PERSONA = "claire"
CANDIDATE = "Camille Morel"
JOB_TITLE = "Chargé(e) de projet digital junior"
COMPANY = "Maison Lumen"
SKILLS = ["Pilotage d'une refonte de site", "Coordination d'une équipe", "Suivi d'un budget", "Analyse d'audience"]

CV_TEXT = """Camille Morel
Assistant(e) de projet digital, Lyon

Expériences
- Alternance, assistanat de projet digital, agence Nord & Co (2 ans) : coordination de la refonte de deux sites vitrines avec quatre intervenants, livrés en cinq mois. Tests avant mise en ligne et formation des clients.
- Stage webmarketing, association Les Vélos Verts (4 mois) : newsletter envoyée à 3 000 abonnés, suivi de l'audience du site.
- Projet d'études : création d'une boutique en ligne pour un artisan.

Formation
- Bachelor chef de projet digital

Compétences
- WordPress, Shopify, Figma, Trello, Google Analytics"""

OFFER_TEXT = """Chargé(e) de projet digital junior
Maison Lumen, Lyon, CDI

Maison Lumen vend des luminaires en ligne et dans six boutiques.

Missions
- Piloter la refonte du site e-commerce
- Coordonner designers, développeurs et équipe marketing
- Suivre le planning et le budget du projet (80 000 €)
- Analyser l'audience et le taux de conversion

Profil
- Première expérience en gestion de projet digital
- Rigueur, sens de l'organisation, aisance à l'écrit"""

OPENING = (
    "Bonjour Camille, je suis Claire, je recrute pour Maison Lumen. Peux-tu te présenter en quelques "
    "phrases et me dire ce qui t'amène vers ce poste de chargé(e) de projet digital ?"
)
EXAMPLE_ANSWER = (
    "Bonjour Claire. Je termine deux ans d'alternance chez Nord & Co, où j'ai coordonné la refonte de deux "
    "sites vitrines. Ce qui m'attire chez Maison Lumen, c'est de suivre un seul site dans la durée et de "
    "mesurer l'effet de mon travail sur les ventes."
)

# (competence visee, extrait du CV, question de secours)
CORE_QUESTION = (
    SKILLS[0],
    "coordination de la refonte de deux sites vitrines avec quatre intervenants, livrés en cinq mois",
    "Chez nous, tu piloterais la refonte du site e-commerce. Dans ton CV, je lis que tu as coordonné la "
    "refonte de deux sites vitrines avec quatre intervenants : quel était ton rôle exact, et quelle "
    "difficulté as-tu dû régler ?",
)
GAP_QUESTION = (
    SKILLS[2],
    "",
    "Le poste demande de suivre un budget de 80 000 €, et je ne vois pas cette expérience dans ton CV. "
    "Comment t'y prendrais-tu pendant tes premières semaines ?",
)
FALLBACK_FOLLOWUP = (
    "J'aimerais un exemple plus précis : quelle était la situation, qu'as-tu fait toi-même, et quel a été "
    "le résultat, si possible avec un chiffre ?"
)

# Un verrou suffit : il evite que des demandes simultanees depassent ensemble la limite.
_quota_lock = threading.Lock()


class DemoLimitError(Exception):
    """Trop de demos lancees par le meme visiteur."""


class DemoStateError(Exception):
    """Reponse deja envoyee, demo terminee ou supprimee."""


def demo_intro() -> dict:
    return {
        "persona": {"id": PERSONA, **PERSONAS[PERSONA]},
        "candidate": CANDIDATE,
        "job_title": JOB_TITLE,
        "company": COMPANY,
        "cv_text": CV_TEXT,
        "offer_text": OFFER_TEXT,
        "question": OPENING,
        "example_answer": EXAMPLE_ANSWER,
        "question_count": QUESTION_COUNT,
        "max_answer_chars": MAX_ANSWER_CHARS,
    }


def _visitor_hash(ip: str) -> str:
    """Empreinte de l'adresse, pour compter les demos sans garder l'adresse elle-meme."""
    try:
        address = ipaddress.ip_address(ip)
        if address.version == 6:  # un abonne dispose de tout un bloc /64
            ip = str(ipaddress.ip_network(f"{ip}/64", strict=False))
    except ValueError:
        pass
    key = get_settings().jwt_secret_key.encode()
    return hmac.new(key, f"demo:{ip}".encode(), hashlib.sha256).hexdigest()


def _count(db: Session, *conditions) -> int:
    return db.scalar(select(func.count()).select_from(DemoSession).where(*conditions)) or 0


def start_demo(db: Session, answer: str, ip: str) -> dict:
    """Enregistre la reponse a la question d'ouverture et renvoie la deuxieme question."""
    settings = get_settings()
    visitor = _visitor_hash(ip)
    with _quota_lock:
        since = datetime.now(timezone.utc) - KEEP_FOR
        db.query(DemoSession).filter(DemoSession.created_at < since).delete()
        if _count(db, DemoSession.visitor_hash == visitor) >= MAX_DEMOS_PER_VISITOR:
            db.commit()
            raise DemoLimitError
        with_ai = (
            settings.llm_provider != "mock"
            and _count(db, DemoSession.used_ai) < settings.demo_daily_ai_sessions
            and _count(db, DemoSession.used_ai, DemoSession.visitor_hash == visitor)
            < settings.demo_ai_sessions_per_visitor
        )
        messages = [_recruiter(OPENING), _candidate(answer)]
        demo = DemoSession(visitor_hash=visitor, used_ai=with_ai, ai_active=with_ai, messages=messages, answered=1)
        db.add(demo)
        db.commit()
        demo_id = demo.id

    question, ai_active = _ask(CORE_QUESTION, messages, with_ai)
    return _save_question(db, demo_id, messages, question, ai_active)


def answer_demo(db: Session, demo_id: str, answer: str, answered: int) -> dict:
    """`answered` est le nombre de reponses deja donnees, vu du navigateur : un double envoi est refuse."""
    # La mise a jour conditionnelle garantit un seul appel a l'IA par reponse.
    claimed = db.execute(
        update(DemoSession)
        .where(
            DemoSession.id == demo_id,
            DemoSession.answered == answered,
            DemoSession.answered < QUESTION_COUNT,
            DemoSession.waiting_answer,
        )
        .values(answered=answered + 1, waiting_answer=False)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    if claimed.rowcount != 1:
        raise DemoStateError
    demo = db.get(DemoSession, demo_id)
    messages = [*demo.messages, _candidate(answer)]
    ai_active = demo.ai_active
    db.commit()  # rend la connexion avant l'appel a l'IA, qui peut durer

    if answered + 1 < QUESTION_COUNT:
        if MockLLMProvider().assess_specificity(answer):
            question, ai_active = _ask(GAP_QUESTION, messages, ai_active)
        else:
            question, ai_active = _follow_up(messages, ai_active)
        return _save_question(db, demo_id, messages, question, ai_active)

    summary = _summarize(messages, ai_active)
    # La fiche est rendue une fois et les reponses sont effacees ; la ligne ne sert plus qu'a compter.
    _update(db, demo_id, messages=[], ai_active=False)
    return {"id": demo_id, "answered": QUESTION_COUNT, "ai": summary["ai"], "question": None, "summary": summary}


def _recruiter(content: str, is_followup: bool = False) -> dict:
    return {"role": "assistant", "content": content, "is_followup": is_followup}


def _candidate(content: str) -> dict:
    return {"role": "user", "content": content, "is_followup": False}


def _update(db: Session, demo_id: str, **values) -> None:
    db.execute(
        update(DemoSession)
        .where(DemoSession.id == demo_id)
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    db.commit()


def _save_question(db: Session, demo_id: str, messages: list[dict], question: dict, ai_active: bool) -> dict:
    _update(db, demo_id, messages=[*messages, question], ai_active=ai_active, waiting_answer=True)
    answered = sum(1 for m in messages if m["role"] == "user")
    return {"id": demo_id, "answered": answered, "ai": ai_active, "question": question, "summary": None}


def _context(messages: list[dict]) -> InterviewContext:
    return {
        "company": COMPANY,
        "seniority": "Junior",
        "offer_text": OFFER_TEXT,
        "cv_text": CV_TEXT,
        "history": [{"role": m["role"], "content": m["content"]} for m in messages],
    }


def _try_ai(call):
    """Resultat de l'appel, ou None : une panne de l'IA ne doit jamais interrompre la demo."""
    try:
        return call(get_llm_provider())
    except Exception:
        logger.exception("Demo : l'IA n'a pas repondu, suite avec les textes prepares.")
        return None


def _ask(target: tuple[str, str, str], messages: list[dict], ai_active: bool) -> tuple[dict, bool]:
    skill, cv_context, fallback = target
    persona = PERSONAS[PERSONA]
    question = ai_active and _try_ai(
        lambda llm: llm.generate_question(
            persona_name=persona["name"],
            persona_tag=persona["tag"],
            skill=skill,
            cv_context=cv_context,
            job_title=JOB_TITLE,
            is_opening=False,
            is_closing=False,
            context=_context(messages),
        )
    )
    return _recruiter(question or fallback), bool(question)


def _follow_up(messages: list[dict], ai_active: bool) -> tuple[dict, bool]:
    question = ai_active and _try_ai(
        lambda llm: llm.generate_followup(
            persona_name=PERSONAS[PERSONA]["name"],
            skill=CORE_QUESTION[0],
            previous_question=messages[-2]["content"],
            answer=messages[-1]["content"],
            job_title=JOB_TITLE,
            context=_context(messages),
        )
    )
    return _recruiter(question or FALLBACK_FOLLOWUP, is_followup=True), bool(question)


def _summarize(messages: list[dict], ai_active: bool) -> dict:
    result = ai_active and _try_ai(lambda llm: _clean_summary(llm.generate_summary(messages, JOB_TITLE, SKILLS)))
    return result or _simple_summary(messages)


def _clean_summary(raw: dict) -> dict:
    criteria = [{"label": str(c["label"]), "value": max(0, min(100, round(c["value"])))} for c in raw["criteria"]]
    score = raw.get("score") or (round(sum(c["value"] for c in criteria) / len(criteria)) if criteria else None)
    return {
        "ai": True,
        "overall_comment": str(raw["overall_comment"]),
        "strengths": [str(s) for s in raw["strengths"]],
        "improvements": [str(s) for s in raw["improvements"]],
        "criteria": criteria,
        "score": score,
    }


def _simple_summary(messages: list[dict]) -> dict:
    """Sans IA : des reperes verifiables sur les reponses, et pas de note inventee."""
    answers = [m["content"] for m in messages if m["role"] == "user"]
    detailed = sum(1 for a in answers if len(a.split()) >= 22)
    has_figure = any(ch.isdigit() for a in answers for ch in a)
    followed_up = any(m["is_followup"] for m in messages)

    strengths = []
    if detailed:
        strengths.append(f"Tu as développé {detailed} réponse{'s' if detailed > 1 else ''} sur {len(answers)}.")
    if has_figure:
        strengths.append("Tu as donné au moins un chiffre, ce qui rend ton propos plus crédible.")
    improvements = []
    if followed_up:
        improvements.append("Donne un exemple précis dès ta première réponse, sans attendre la relance.")
    if not has_figure:
        improvements.append("Appuie-toi sur un chiffre : une durée, un nombre de personnes ou un résultat.")
    improvements.append("Raconte tes exemples dans l'ordre : la situation, ta mission, ce que tu as fait, le résultat.")
    improvements.append("Prépare une réponse sur le budget : l'offre le demande et le CV de Camille n'en parle pas.")
    return {
        "ai": False,
        "overall_comment": (
            "L'analyse par l'IA n'est pas disponible pour cette démo. Voici quelques repères simples, "
            "sans note, à partir de la longueur et du contenu de tes réponses."
        ),
        "strengths": strengths,
        "improvements": improvements,
        "criteria": [],
        "score": None,
    }

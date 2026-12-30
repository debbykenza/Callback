"""Relecture des reponses d'un entretien : ce que le candidat a dit, et une version plus
convaincante qui ne s'appuie que sur son CV et ses propres reponses."""

import re

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.llm.base import AnsweredQuestion
from app.llm.errors import LLMError
from app.llm.factory import get_llm_provider
from app.models import AnswerReview, InterviewSession, Message

# Un entretien ecrit tient en un appel ; un entretien vocal, souvent plus long, en prend plusieurs.
BATCH_SIZE = 6
PLACEHOLDER = "[à compléter]"

# Un nombre isole, avec son unite collee (« 40% », « 3h ») ; pas les noms comme « B2B » ou « 3D ».
_NUMBER = re.compile(r"(?<!\w)\d+(?:[.,\s\u00a0\u202f]\d+)*(?!\d)(?=(?:h|k|K|M|x|j|e|er|ère|ème)?(?!\w))")
_BRACKETS = re.compile(r"\[[^\]]*\]")
_NUMBER_WORDS = {
    "deux": "2", "trois": "3", "quatre": "4", "cinq": "5", "six": "6", "sept": "7", "huit": "8",
    "neuf": "9", "dix": "10", "onze": "11", "douze": "12", "quinze": "15", "vingt": "20",
    "two": "2", "three": "3", "four": "4", "five": "5", "seven": "7", "eight": "8", "nine": "9",
    "ten": "10", "eleven": "11", "twelve": "12", "fifteen": "15", "twenty": "20",
}


def pair_questions(messages: list[Message]) -> list[AnsweredQuestion]:
    """Regroupe chaque question avec sa reponse, et les relances avec la question d'origine.

    A la voix, une meme prise de parole peut etre enregistree en plusieurs messages. Quand le candidat
    a interroge le recruteur, cet apartee est laisse de cote : sa vraie reponse vient ensuite. L'accueil
    presente d'abord le poste : seul son dernier paragraphe est la question."""
    turns: list[dict] = []
    aside = False
    for index, m in enumerate(messages):
        content = m.content.split("\n\n")[-1] if index == 0 else m.content
        if m.role == "user":
            aside = m.only_asks
        if aside:
            continue
        if turns and turns[-1]["role"] == m.role:
            turns[-1]["content"] += f"\n{content}"
        else:
            turns.append({"role": m.role, "content": content, "is_followup": m.is_followup})

    questions: list[AnsweredQuestion] = []
    for asked, answered in zip(turns, turns[1:]):
        if asked["role"] != "assistant" or answered["role"] != "user":
            continue
        exchange = {"question": asked["content"], "answer": answered["content"]}
        if asked["is_followup"] and questions:
            questions[-1]["followups"].append(exchange)
        else:
            questions.append({**exchange, "followups": []})
    return questions


def _digits(number: str) -> str:
    return re.sub(r"\D", "", number)


def hide_unsupported_numbers(text: str, sources: str) -> str:
    """Remplace les nombres absents de `sources` : malgre la consigne, un modele ajoute parfois
    un « 30 % » flatteur que le candidat ne pourrait pas justifier."""
    known = {_digits(n) for n in re.findall(r"\d+(?:[.,\s\u00a0\u202f]\d+)*", sources)}
    known |= set(re.findall(r"\d+", sources))
    words = set(re.findall(r"\w+", sources.lower()))
    known |= {digit for word, digit in _NUMBER_WORDS.items() if word in words}

    def check(match: re.Match) -> str:
        return match.group() if _digits(match.group()) in known else PLACEHOLDER

    # Ce qui est deja entre crochets est un emplacement a completer : on n'y touche pas.
    kept = _BRACKETS.findall(text)
    parts = [_NUMBER.sub(check, part) for part in _BRACKETS.split(text)]
    return "".join(part + bracket for part, bracket in zip(parts, [*kept, ""]))


def get_or_create_review(db: Session, session: InterviewSession) -> AnswerReview:
    if session.answer_review is not None:
        return session.answer_review

    questions = pair_questions(session.messages)
    cv_text = session.cv.raw_text
    job_title = session.job_offer.title
    # Seuls le CV et les reponses font foi : un chiffre de l'offre ou d'une question n'est pas au candidat.
    said = [answer for q in questions for answer in (q["answer"], *(f["answer"] for f in q["followups"]))]
    sources = "\n".join([cv_text, *said])

    llm = get_llm_provider()
    items = []
    for start in range(0, len(questions), BATCH_SIZE):
        batch = questions[start : start + BATCH_SIZE]
        for question, result in zip(batch, llm.improve_answers(batch, cv_text, job_title, session.settings["language"])):
            improved = hide_unsupported_numbers(result["improved"], sources)
            items.append({**question, "improved": improved, "advice": result["advice"]})
    if items and not any(item["improved"] for item in items):
        raise LLMError("L'IA n'a proposé aucune version améliorée. Réessaie.")

    review = AnswerReview(session_id=session.id, items=items)
    db.add(review)
    try:
        db.commit()
    except IntegrityError:
        # La fiche etait ouverte dans deux onglets : l'autre demande a deja enregistre la sienne.
        db.rollback()
        return db.query(AnswerReview).filter(AnswerReview.session_id == session.id).one()
    db.refresh(review)
    return review

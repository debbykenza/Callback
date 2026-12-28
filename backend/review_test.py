"""Teste les reponses ameliorees et le PDF : base creee avant cette fonctionnalite, garde-fou sur
les chiffres inventes, regroupement des relances, panne de l'IA et suppression en cascade.

    python review_test.py
"""

import os
import tempfile
from io import BytesIO
from pathlib import Path

DB = Path(tempfile.mkdtemp()) / "review_test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
os.environ["LLM_PROVIDER"] = "mock"

from fastapi.testclient import TestClient  # noqa: E402
from pypdf import PdfReader  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.dependencies import get_current_user  # noqa: E402
from app.llm import prompts  # noqa: E402
from app.llm.errors import LLMError  # noqa: E402
from app.main import app  # noqa: E402
from app.models import CV, AnswerReview, InterviewSession, InterviewSummary, JobOffer, Message, User  # noqa: E402
from app.services import answer_review_service as service  # noqa: E402

CV_TEXT = "Alex Martin, alex@example.com, 06 12 34 56 78. Alternance chez Acme : suivi de 12 clients pendant 2 ans."
QA = [
    ("assistant", "Présente-toi.", False),
    ("user", "Je travaille chez Acme.", False),
    ("assistant", "Parle-moi du suivi client pour nos 500 comptes.", False),
    ("user", "J'ai suivi des clients.", False),
    ("assistant", "Peux-tu préciser ?", True),
    ("user", "J'ai réduit les retards de 15 % avec trois collègues <b>& co</b> → bravo", False),
    ("assistant", "Merci, on s'arrête là.", False),
]


class FakeLLM:
    """Un modele qui invente des chiffres et oublie la premiere question."""

    calls = 0
    broken = False

    def improve_answers(self, questions, cv_text, job_title, language):
        FakeLLM.calls += 1
        if self.broken:
            raise LLMError("Gemini est surchargé en ce moment. Réessaie dans quelques minutes.")
        prompt = prompts.improve_input(questions, cv_text, job_title)
        assert "alex@example.com" not in prompt and "06 12" not in prompt, "coordonnees envoyees au modele"
        assert "Relance : Peux-tu préciser ?" in prompt
        return prompts.parse_improved(
            {"answers": [{"number": "2", "improved": "J'ai réduit les retards de 15 % avec 3 collègues, sur 500 comptes "
                          "et 40% de ventes [chiffre à compléter, ex. 10].", "advice": "Tu chiffres."}, {"number": 9}, "x"]},
            len(questions),
        )


def add_session(db, user_id="u1"):
    s = InterviewSession(user_id=user_id, cv_id="cv", job_offer_id="offer", persona="lea", status="ended", slots=[])
    db.add(s)
    db.flush()
    for role, content, followup in QA:
        db.add(Message(session_id=s.id, role=role, content=content, is_followup=followup))
        db.flush()
    db.add(InterviewSummary(session_id=s.id, overall_comment="Bon échange.", strengths=["Clair"], improvements=["Chiffres"],
                            criteria=[{"label": "Clarté", "value": 80}], score=80))
    db.commit()
    return s.id


def main():
    # Base d'avant : toutes les tables sauf la nouvelle, avec une fiche deja enregistree.
    Base.metadata.create_all(engine, tables=[t for t in Base.metadata.sorted_tables if t.name != "answer_reviews"])
    db = SessionLocal()
    db.add_all([
        User(id="u1", email="alex@example.com", hashed_password="x"),
        CV(id="cv", user_id="u1", filename="cv.pdf", raw_text=CV_TEXT, structured={}),
        JobOffer(id="offer", user_id="u1", raw_text="Commercial, 500 comptes", title="Commercial <junior> & terrain", company="Acme"),
    ])
    db.flush()
    old = add_session(db)

    app.dependency_overrides[get_current_user] = lambda: db.get(User, "u1")
    with TestClient(app) as client:
        url = f"/api/sessions/{old}"
        assert client.get(f"{url}/summary").status_code == 200, "l'ancienne fiche ne s'ouvre plus"

        before = client.get(f"{url}/summary.pdf")
        assert before.status_code == 200 and before.content.startswith(b"%PDF-")

        service.get_llm_provider = FakeLLM
        FakeLLM.broken = True
        assert client.post(f"{url}/answer-review").status_code == 503
        FakeLLM.broken = False
        items = client.post(f"{url}/answer-review").json()["items"]
        assert client.post(f"{url}/answer-review").json()["items"] == items
        assert FakeLLM.calls == 2, "la relecture enregistree doit etre reutilisee"

        assert len(items) == 2 and len(items[1]["followups"]) == 1
        assert items[0]["improved"] == ""
        assert items[1]["improved"] == (
            "J'ai réduit les retards de 15 % avec 3 collègues, sur [à compléter] comptes et [à compléter]% de ventes "
            "[chiffre à compléter, ex. 10]."
        ), items[1]["improved"]

        pdf = PdfReader(BytesIO(client.get(f"{url}/summary.pdf").content))
        text = " ".join("".join(p.extract_text() for p in pdf.pages).split())
        for expected in ("Commercial <junior> & terrain", "80/100", "Clarté", "Peux-tu préciser", "<b>& co</b> -> bravo", "15 %"):
            assert expected in text, (expected, text)

        app.dependency_overrides[get_current_user] = lambda: User(id="autre", email="b@example.com")
        assert client.post(f"{url}/answer-review").status_code == 404
        assert client.get(f"{url}/summary.pdf").status_code == 404

    db.expire_all()
    db.delete(db.get(InterviewSession, old))
    db.commit()
    assert db.query(AnswerReview).count() == 0

    for text, sources, expected in (
        ("Offre B2B, 3D et 3h", "rien", "Offre B2B, 3D et [à compléter]h"),
        ("Un budget de 10 000 €", "budget 10000 euros", "Un budget de 10 000 €"),
        ("Bac+5 en 2023", "Bac+5 obtenu en 2023", "Bac+5 en 2023"),
    ):
        assert service.hide_unsupported_numbers(text, sources) == expected, service.hide_unsupported_numbers(text, sources)

    print("REVIEW TEST OK")


if __name__ == "__main__":
    main()

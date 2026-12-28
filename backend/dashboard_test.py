"""Teste les statistiques du tableau de bord : compte vide, entretien en cours, moyennes par
critere, ordre de fin et separation des comptes.

    python dashboard_test.py
"""

import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB = Path(tempfile.mkdtemp()) / "dashboard_test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
os.environ["LLM_PROVIDER"] = "mock"

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.dependencies import get_current_user  # noqa: E402
from app.main import app  # noqa: E402
from app.models import CV, InterviewSession, InterviewSummary, JobOffer, Message, SessionSettings, User  # noqa: E402

START = datetime(2026, 12, 1, tzinfo=timezone.utc)


def add_session(db, user_id, day, score=None, criteria=None, finished_day=None, step=0, status="active"):
    s = InterviewSession(
        user_id=user_id, cv_id="cv", job_offer_id="offer", persona="lea", slots=["a", "b", "c"], current_slot_index=step,
        status="ended" if score is not None else status, started_at=START + timedelta(days=day),
    )
    db.add(s)
    db.flush()
    if score is not None:
        db.add(InterviewSummary(
            session_id=s.id, overall_comment="", strengths=[], improvements=[f"conseil {score}"], score=score,
            criteria=[{"label": label, "value": value} for label, value in (criteria or {}).items()],
            created_at=START + timedelta(days=day if finished_day is None else finished_day),
        ))
    db.commit()
    return s.id


def main():
    Base.metadata.create_all(engine)
    db = SessionLocal()
    db.add_all([
        User(id="u1", email="a@example.com", hashed_password="x"),
        User(id="u2", email="b@example.com", hashed_password="x"),
        CV(id="cv", user_id="u1", filename="cv.pdf", raw_text="", structured={}),
        JobOffer(id="offer", user_id="u1", raw_text="", title="Commercial", company="Acme"),
    ])
    db.commit()

    with TestClient(app) as client:
        assert client.get("/api/dashboard").status_code in (401, 403)
        app.dependency_overrides[get_current_user] = lambda: db.get(User, "u1")

        def dashboard():
            response = client.get("/api/dashboard")
            assert response.status_code == 200, response.text
            return response.json()

        add_session(db, "u2", 0, 99, {"Autre compte": 99})
        empty = dashboard()
        assert empty["finished_count"] == empty["in_progress_count"] == 0
        assert empty["practice_seconds"] == empty["answer_count"] == 0 and empty["activity"] == empty["skills"] == []
        assert empty["average_score"] is None and empty["results"] == [] and empty["criteria"] == []

        # Commence le premier, mais termine le dernier : c'est lui, le dernier entretien.
        resumed = add_session(db, "u1", 1, 80, {"Clarté": 90, "Structure": 60}, finished_day=9)
        only = dashboard()
        assert [c["label"] for c in only["criteria"]] == ["Structure", "Clarté"], only["criteria"]

        add_session(db, "u1", 2, 0, {"clarte ": 71, "Vu une seule fois": 10})
        add_session(db, "u1", 3, 61, {"structure": 40, "Clarté": 80})
        data = dashboard()
        assert [r["score"] for r in data["results"]] == [0, 61, 80] and data["results"][-1]["id"] == resumed
        assert (data["average_score"], data["best_score"], data["finished_count"]) == (47, 80, 3)
        assert data["criteria"] == [
            {"label": "Structure", "average": 50, "count": 2, "values": [40, 60]}, {"label": "Clarté", "average": 80, "count": 3, "values": [71, 80, 90]},
        ], data["criteria"]
        assert data["advice"] == ["conseil 80"]

        # Une pause de deux heures ne compte que cinq minutes ; les sujets generaux ne sont pas des competences.
        session = db.get(InterviewSession, resumed)
        session.slots, session.current_slot_index = ["__opening__", "Excel", "travail en équipe", "Vente", "__closing__"], 3
        for minutes, role in ((0, "assistant"), (2, "user"), (3, "assistant"), (123, "user")):
            db.add(Message(session_id=resumed, role=role, content="x", created_at=START + timedelta(minutes=minutes)))
        db.add(SessionSettings(session_id=resumed, duration="short", difficulty="easy", focus="hr", language="fr"))
        db.commit()
        data = dashboard()
        assert (data["practice_seconds"], data["answer_count"]) == (8 * 60, 2), data["practice_seconds"]
        assert data["skills"] == [{"label": "Excel", "count": 1}], data["skills"]
        assert [r["focus"] for r in data["results"]] == ["mixed", "mixed", "hr"]
        assert len(data["activity"]) == 3 and data["activity"][0].endswith(("Z", "+00:00"))

        for day in range(4, 8):
            add_session(db, "u1", day, step=day - 4, status="ready_to_end" if day == 7 else "active")
        data = dashboard()
        assert data["in_progress_count"] == 4
        assert [(s["step"], s["steps"], s["ready_to_end"]) for s in data["in_progress"]] == [
            (3, 3, True), (3, 3, False), (2, 3, False),
        ]

    print("DASHBOARD TEST OK")


if __name__ == "__main__":
    main()

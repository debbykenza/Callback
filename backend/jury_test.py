"""Teste l'entretien devant un jury de deux a quatre recruteurs : base creee avant cette fonctionnalite, tour
de parole, avis de chacun, « Retenter », consignes aux vrais modeles et suppression du compte. La
visio devant un jury est testee dans voice_test.py.

    python jury_test.py
"""

import os
import tempfile
from pathlib import Path

_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp.name).as_posix()}/jury_test.db"
os.environ["LLM_PROVIDER"] = "mock"

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.llm import prompts  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    CV,
    PERSONAS,
    InterviewSession,
    InterviewSummary,
    JobOffer,
    Message,
    MessageSpeaker,
    SessionJury,
    SummaryOpinions,
    User,
)
from app.security import hash_password  # noqa: E402

SAMPLE_CV = Path(__file__).resolve().parent.parent / "sample_data" / "cv_exemple.pdf"
OFFER = "Developpeur Fullstack\nNiji Nantes\nStack : React, FastAPI, PostgreSQL, Docker, Kubernetes."
VAGUE = "Oui, bien sur."
CONCRETE = (
    "Sur le projet LifeCard, j'ai migre l'adapter Vercel et resolu une incompatibilite SQLite en "
    "serverless, ce qui a stabilise le deploiement pour 3 releases."
)
NEW_TABLES = ("session_juries", "message_speakers", "summary_opinions")
PANEL = [{"id": p, **PERSONAS[p]} for p in ("claire", "marc")]


def check_prompts():
    context = {
        "company": "", "seniority": "", "offer_text": "", "cv_text": "",
        "history": [{"role": "assistant", "content": "Q1", "speaker": "Claire"}, {"role": "user", "content": "R1"}],
        "colleagues": [{"name": "Claire", "title": "Ressources humaines"}],
    }
    system, user = prompts.answer_check_prompt("Marc", "React", "Q1", "R1", "Dev", context, True)
    assert "toi et Claire (Ressources humaines)" in system
    assert "A la question de Claire « Q1 »" in user and "Claire : Q1" in user, user
    _, opening = prompts.question_prompt("Marc", "", "", "", "Dev", True, False, {**context, "history": []})
    assert "Presente aussi Claire" in opening and "missions principales" in opening
    trio = {**context, "colleagues": [*context["colleagues"], {"name": "Léa", "title": "Chargée de recrutement"}]}
    system, user = prompts.answer_check_prompt("Marc", "React", "Q1", "R1", "Dev", trio, True)
    assert "Vous etes 3" in system and "toi, Claire (Ressources humaines) et Léa (Chargée de recrutement)" in system
    assert "A la question de Claire « Q1 »" in user, "la premiere de la liste a pose la question"
    alone = {k: v for k, v in context.items() if k != "colleagues"}
    system, user = prompts.answer_check_prompt("Marc", "React", "Q1", "R1", "Dev", alone, True)
    assert "Vous etes" not in system and "A ta question « Q1 »" in user

    system, _ = prompts.summary_prompt([], "Dev", [], None, None)
    assert "opinions" not in system, "la demo n'affiche pas d'avis par recruteur"
    system, _ = prompts.summary_prompt([], "Dev", [], None, PANEL)
    assert "Claire (Ressources humaines" in system and "separe les recruteurs" in system
    system, _ = prompts.summary_prompt([], "Dev", [], None, PANEL[:1])
    assert "retravailler" in system

    good = {"score": "81.6", "quote": "« Il assume. »", "liked": "a", "criteria": [{"label": "Clarté", "value": 140}, "x", {"label": "Y"}]}
    parsed = prompts.parse_summary({"score": 70, "opinions": [good, {**good, "score": 60}], "highlight": " h "}, PANEL)
    first = parsed["opinions"][0]
    assert first == {
        "persona": "claire", "score": 82, "quote": "Il assume.", "liked": "a", "missed": "",
        "criteria": [{"label": "Clarté", "value": 100}],
    }, first
    assert parsed["highlight"] == "h"
    for bad in (None, [good], [good, {"quote": "sans note"}], [good, "texte"], [good, {"score": 50}]):
        assert prompts.parse_summary({"score": 70, "opinions": bad}, PANEL)["opinions"] == [], bad
    print("OK consignes au modele et reponses inutilisables")


def main():
    check_prompts()

    # Base d'avant : ni jury, ni avis ; un entretien commence avec Hugo et une fiche deja redigee.
    Base.metadata.create_all(engine, tables=[t for t in Base.metadata.sorted_tables if t.name not in NEW_TABLES])
    with SessionLocal() as db:
        db.add_all([
            User(id="u1", email="ancien@test.com", hashed_password=hash_password("motdepasse123")),
            CV(id="cv1", user_id="u1", filename="cv.pdf", raw_text="Projet React chez Acme", structured={}),
            JobOffer(id="o1", user_id="u1", raw_text=OFFER, title="Dev", company="Niji", required_skills=["React"]),
        ])
        db.flush()
        for sid, status in (("s1", "active"), ("s2", "ended")):
            db.add(InterviewSession(id=sid, user_id="u1", cv_id="cv1", job_offer_id="o1", persona="hugo", status=status,
                                    slots=["__opening__", "React", "__closing__"]))
        db.flush()
        db.add(InterviewSummary(session_id="s2", overall_comment="Bien.", strengths=["a"], improvements=["b"],
                                criteria=[{"label": "Clarté", "value": 80}], score=80))
        db.execute(Message.__table__.insert().values(
            id="m1", session_id="s1", role="assistant", content="Presente-toi.", is_followup=False))
        db.commit()

    with TestClient(app) as client:
        login = client.post("/api/auth/login", json={"email": "ancien@test.com", "password": "motdepasse123"})
        client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"

        def get(path):
            resp = client.get(path)
            assert resp.status_code == 200, resp.text
            return resp.json()

        def post(path, code=200, **body):
            resp = client.post(path, json=body)
            assert resp.status_code == code, resp.text
            return resp.json()

        def answer(session, content):
            return post(f"/api/sessions/{session['id']}/messages", content=content)

        def speakers(session):
            return [m["persona"] for m in session["messages"] if m["role"] == "assistant"]

        # --- Anciens entretiens ---
        assert [p["id"] for p in get("/api/personas") if not p["retired"]] == ["claire", "marc", "lea", "jade"]
        old = get("/api/sessions/s1")
        assert old["personas"] == ["hugo"] and old["messages"][0]["persona"] == "hugo"
        while old["status"] == "active":
            old = answer(old, VAGUE)
        summary = post("/api/sessions/s1/end")
        assert [o["persona"] for o in summary["opinions"]] == ["hugo"] and summary["opinions"][0]["score"] == summary["score"]
        assert summary["highlight"]
        before = get("/api/sessions/s2/summary")
        assert before["opinions"] == [] and before["highlight"] == ""
        assert client.get("/api/sessions/s2/summary.pdf").status_code == 200
        assert {tuple(h["personas"]) for h in get("/api/history")} == {("hugo",)}
        print("OK ancienne base, anciens entretiens et anciennes fiches")

        cv = client.post("/api/cv", files={"file": ("cv.pdf", SAMPLE_CV.read_bytes(), "application/pdf")}).json()["id"]
        offer = post("/api/offers", raw_text=OFFER)["id"]

        def start(*personas, code=200, **settings):
            return post("/api/sessions", code, cv_id=cv, job_offer_id=offer, personas=list(personas), settings=settings)

        # --- Tour de parole ---
        session = start("claire", "marc")
        assert session["personas"] == ["claire", "marc"] and session["step"] == 1 and session["steps"] == 5
        assert "voici Marc, responsable technique" in session["messages"][0]["content"]
        session = answer(session, CONCRETE)
        session = answer(session, VAGUE)
        assert session["messages"][-1]["is_followup"], "l'autre recruteur relance"
        assert speakers(session) == ["claire", "marc", "claire"]
        while session["status"] == "active":
            session = answer(session, CONCRETE)
        said = speakers(session)
        assert all(a != b for a, b in zip(said, said[1:])), said
        assert "et moi" in session["messages"][-1]["content"]
        assert all(m["persona"] is None for m in session["messages"] if m["role"] == "user")
        assert speakers(start("jade", "lea")) == ["jade"]
        start("claire", "claire", code=400)
        start("claire", "inconnu", code=400)
        start(code=400)
        start("claire", "marc", "lea", "jade", "hugo", code=400)
        # Page ouverte avant la mise a jour.
        former = post("/api/sessions", cv_id=cv, job_offer_id=offer, persona="lea", second_persona="marc")
        assert former["personas"] == ["lea", "marc"]
        assert post("/api/sessions", cv_id=cv, job_offer_id=offer, persona="lea")["personas"] == ["lea"]
        print("OK tour de parole")

        # --- Bilan ---
        summary = post(f"/api/sessions/{session['id']}/end")
        scores = [o["score"] for o in summary["opinions"]]
        assert [o["persona"] for o in summary["opinions"]] == ["claire", "marc"]
        assert summary["score"] == round(sum(scores) / 2), "la note du jury est la moyenne des deux"
        assert VAGUE.rstrip(".") in summary["highlight"], summary["highlight"]
        assert get(f"/api/sessions/{session['id']}/summary") == summary
        assert client.get(f"/api/sessions/{session['id']}/summary.pdf").content.startswith(b"%PDF-")
        assert post(f"/api/sessions/{session['id']}/answer-review")["items"]
        again = post(f"/api/sessions/{session['id']}/retry")
        assert again["personas"] == ["claire", "marc"]
        assert get("/api/history")[0]["personas"] == ["claire", "marc"]
        assert get("/api/dashboard")["in_progress"][0]["personas"] == ["claire", "marc"]

        # --- Jury plus nombreux : chacun parle, dans l'ordre choisi, meme si l'entretien est court ---
        everyone = ["jade", "marc", "claire", "lea"]
        session = start(*everyone, duration="short", difficulty="easy")
        assert session["personas"] == everyone
        assert all(PERSONAS[p]["name"] in session["messages"][0]["content"] for p in everyone)
        while session["status"] == "active":
            session = answer(session, CONCRETE)
        assert speakers(session) == [*everyone, "jade", "marc"]
        assert "Jade, Claire, Léa et moi" in session["messages"][-1]["content"], session["messages"][-1]["content"]
        summary = post(f"/api/sessions/{session['id']}/end")
        assert [o["persona"] for o in summary["opinions"]] == everyone
        assert summary["score"] == round(sum(o["score"] for o in summary["opinions"]) / 4)
        assert client.get(f"/api/sessions/{session['id']}/summary.pdf").content.startswith(b"%PDF-")
        assert post(f"/api/sessions/{session['id']}/retry")["personas"] == everyone
        trio = start("lea", "claire", "marc")
        for _ in range(3):
            trio = answer(trio, VAGUE)
        assert speakers(trio) == ["lea", "claire", "marc", "lea"]
        print("OK jury de trois et de quatre")

        empty = start("claire", "marc")
        assert post(f"/api/sessions/{empty['id']}/end")["opinions"] == [], "rien a juger sans reponse"
        english = start("claire", "marc", language="en")
        assert "this is Marc" in english["messages"][0]["content"]
        print("OK bilan, PDF, nouvel essai et tableau de bord")

        assert client.post("/api/auth/delete-account", json={"password": "motdepasse123"}).status_code == 204
        with SessionLocal() as db:
            for table in (SessionJury, MessageSpeaker, SummaryOpinions, Message):
                assert db.query(table).count() == 0, table
        print("OK suppression du compte")

    engine.dispose()
    print("\nJURY TEST OK")


if __name__ == "__main__":
    main()

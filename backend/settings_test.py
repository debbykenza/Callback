"""Teste les reglages d'entretien et l'analyse CV / offre : base creee avant ces fonctionnalites,
effet de chaque reglage a l'ecrit et dans les consignes vocales, « Retenter », nombre d'appels a
l'IA, citations inventees et suppression du compte.

    python settings_test.py
"""

import os
import tempfile
from pathlib import Path

_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp.name).as_posix()}/settings_test.db"
os.environ["LLM_PROVIDER"] = "mock"

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.interview_options import DEFAULT_SETTINGS, HR_THEMES, MOTIVATION_THEMES, settings_label  # noqa: E402
from app.llm import prompts  # noqa: E402
from app.main import app  # noqa: E402
from app.models import CV, CVOfferMatch, InterviewSession, JobOffer, Message, SessionSettings, User  # noqa: E402
from app.schemas import SettingsModel  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.services import match_service, voice_service  # noqa: E402

SAMPLE_CV = Path(__file__).resolve().parent.parent / "sample_data" / "cv_exemple.pdf"
OFFER = "Developpeur Fullstack\nNiji Nantes\nStack : React, FastAPI, PostgreSQL, Docker, Kubernetes."
VAGUE = "Oui, bien sur."
NEW_TABLES = ("session_settings", "cv_offer_matches")


class FakeLLM:
    calls = 0

    def analyze_match(self, skills, cv_text, offer_text, job_title):
        FakeLLM.calls += 1
        data = {
            "skills": [
                {"number": 1, "status": "covered", "evidence": "Projet React chez Acme", "advice": "a"},
                {"number": 2, "status": "covered", "evidence": "Dix ans chez Google", "advice": "b"},
                {"number": 3, "status": "peut-etre"},
                "n'importe quoi",
            ],
            "questions": [{"question": "Pourquoi nous ?", "advice": "c"}, {"advice": "sans question"}],
        }
        return prompts.parse_match(data, len(skills))


def main():
    assert SettingsModel().model_dump() == DEFAULT_SETTINGS

    # Base d'avant : ni reglages ni analyses, avec un entretien commence.
    Base.metadata.create_all(engine, tables=[t for t in Base.metadata.sorted_tables if t.name not in NEW_TABLES])
    with SessionLocal() as db:
        db.add_all([
            User(id="u1", email="ancien@test.com", hashed_password=hash_password("motdepasse123")),
            CV(id="cv1", user_id="u1", filename="cv.pdf", raw_text="Projet React\nchez Acme. FastAPI, Docker", structured={}),
            JobOffer(id="o1", user_id="u1", raw_text=OFFER, title="Dev", company="Niji", required_skills=["React", "Gestion", "Docker"]),
        ])
        db.flush()
        db.add(InterviewSession(id="s1", user_id="u1", cv_id="cv1", job_offer_id="o1", persona="lea",
                                slots=["__opening__", "React", "__closing__"]))
        db.flush()
        db.add(Message(session_id="s1", role="assistant", content="Presente-toi."))
        db.commit()

    with TestClient(app) as client:
        login = client.post("/api/auth/login", json={"email": "ancien@test.com", "password": "motdepasse123"})
        client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"

        def post(path, code=200, **body):
            resp = client.post(path, json=body)
            assert resp.status_code == code, resp.text
            return resp.json()

        def answer(session, content=VAGUE):
            return post(f"/api/sessions/{session['id']}/messages", content=content)

        # --- Ancien entretien ---
        old = client.get("/api/sessions/s1").json()
        assert old["settings"] == DEFAULT_SETTINGS == client.get("/api/history").json()[0]["settings"]
        while old["status"] == "active":
            old = answer(old)
        assert [m["is_followup"] for m in old["messages"] if m["role"] == "assistant"] == [False, False, True, False, False]
        assert post("/api/sessions/s1/end")["score"]
        assert post("/api/sessions/s1/retry")["settings"] == DEFAULT_SETTINGS
        print("OK ancienne base et ancien entretien")

        files = {"file": ("cv.pdf", SAMPLE_CV.read_bytes(), "application/pdf")}
        cv = client.post("/api/cv", files=files).json()["id"]
        offer = post("/api/offers", raw_text=OFFER)["id"]

        def start(**settings):
            return post("/api/sessions", cv_id=cv, job_offer_id=offer, persona="marc", settings=settings)

        def slots(session):
            with SessionLocal() as db:
                return db.get(InterviewSession, session["id"]).slots[1:-1]

        def instruction(session):
            """Consigne que recevrait Gemini Live si l'entretien passait a l'oral maintenant."""
            relay = voice_service.VoiceInterviewRelay(session["id"])
            return relay._build_live_config(relay._reload_session_info()).system_instruction

        # --- Duree et type ---
        assert len(slots(start())) == 3
        assert len(slots(start(duration="short"))) == 2
        long = slots(start(duration="long"))
        assert len(set(long)) == 6 and long[-1] in HR_THEMES and long[0] == "React", long
        assert set(slots(start(focus="hr", duration="long"))) == set(HR_THEMES)
        assert set(slots(start(focus="motivation"))) <= set(MOTIVATION_THEMES)
        assert len(slots(start(focus="technical", duration="long"))) == 6
        assert "travail en équipe" in instruction(start(focus="hr")) and "entretien RH" in instruction(start(focus="hr"))
        for bad in ({"duration": "10h"}, {"language": "de"}):
            post("/api/sessions", 422, cv_id=cv, job_offer_id=offer, persona="marc", settings=bad)
        print("OK duree et type")

        # --- Difficulte ---
        for difficulty, expected in (("easy", 0), ("standard", 1), ("hard", 2)):
            session = answer(start(difficulty=difficulty))
            for done in range(expected):
                session = answer(session)
                assert session["messages"][-1]["is_followup"], (difficulty, done)
                spoken = instruction(session)
                assert ("ne relance plus" in spoken) == (done + 1 == expected), spoken
            asked = [m["content"] for m in session["messages"] if m["role"] == "assistant"]
            assert len(set(asked)) == len(asked), "une relance est repetee"
            assert not answer(session)["messages"][-1]["is_followup"], difficulty
        assert "Ne relance jamais" in instruction(start(difficulty="easy"))
        assert "DEUX fois" in instruction(start(difficulty="hard"))
        print("OK difficulte")

        # --- Langue, et « Retenter » ---
        english = {"language": "en", "focus": "technical", "difficulty": "hard", "duration": "short"}
        session = start(**english)
        assert "introduce yourself" in session["messages"][0]["content"]
        assert "a l'oral, en anglais" in instruction(session)
        while session["status"] == "active":
            session = answer(session)
        text = " ".join(m["content"] for m in session["messages"] if m["role"] == "assistant")
        assert not any(word in text.lower() for word in (" tu ", " ton ", " poste", "merci")), text
        post(f"/api/sessions/{session['id']}/end")
        assert "The context:" in post(f"/api/sessions/{session['id']}/answer-review")["items"][1]["improved"]
        assert client.get(f"/api/sessions/{session['id']}/summary.pdf").status_code == 200
        again = post(f"/api/sessions/{session['id']}/retry")
        assert again["settings"] == session["settings"] == english and slots(again) == slots(session)
        assert settings_label(english) == "Technique · Court · Difficile · En anglais"
        assert settings_label(DEFAULT_SETTINGS) == ""

        context = {"company": "", "seniority": "", "offer_text": "", "cv_text": "", "history": [], "settings": english}
        system, _ = prompts.answer_check_prompt("Marc", "React", "Q ?", "R", "Dev", context, True)
        assert "mene en anglais" in system and "uniquement en anglais" in system and "Niveau difficile" in system
        assert prompts.summary_note(None) == "" and "en francais" in prompts.summary_note(english)
        print("OK langue et nouvel essai")

        # --- Analyse CV / offre ---
        match = post("/api/match", cv_id=cv, job_offer_id=offer)
        status = {s["skill"]: s["status"] for s in match["skills"]}
        assert status["Kubernetes"] == "missing" and status["React"] != "missing", status
        assert match["questions"] and all(q["question"] and q["advice"] for q in match["questions"])

        match_service.get_llm_provider = FakeLLM
        first = post("/api/match", cv_id="cv1", job_offer_id="o1")
        assert post("/api/match", cv_id="cv1", job_offer_id="o1") == first and FakeLLM.calls == 1
        react, gestion, docker = first["skills"]
        assert react["evidence"] == "Projet React chez Acme", "coupure de ligne du PDF"
        assert gestion["evidence"] == "", "citation absente du CV"
        assert docker["status"] == "partial", "reponse inutilisable : recherche de mots"
        assert len(first["questions"]) == 1
        for quote, found in (("Projet React ... FastAPI", True), ("jet React", False), ("...", False), ("", False)):
            assert match_service.is_quoted(quote, "Projet React\nchez Acme. FastAPI") is found, quote

        other = client.post("/api/auth/register", json={"email": "autre@test.com", "password": "motdepasse123"}).json()
        headers = {"Authorization": f"Bearer {other['access_token']}"}
        refused = client.post("/api/match", json={"cv_id": "cv1", "job_offer_id": "o1"}, headers=headers)
        assert refused.status_code == 404
        print("OK analyse CV / offre")

        assert client.post("/api/auth/delete-account", json={"password": "motdepasse123"}).status_code == 204
        with SessionLocal() as db:
            assert db.query(SessionSettings).count() == db.query(CVOfferMatch).count() == 0
        print("OK suppression du compte")

    engine.dispose()
    print("\nSETTINGS TEST OK")


if __name__ == "__main__":
    main()

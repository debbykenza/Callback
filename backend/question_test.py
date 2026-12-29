"""Teste les questions que le candidat pose au recruteur pendant l'entretien ecrit : le recruteur
repond, puis reprend, sans relance comptee ni etape sautee. La visio est testee dans voice_test.py.

    python question_test.py
"""

import os
import tempfile
from pathlib import Path

_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp.name).as_posix()}/question_test.db"
os.environ["LLM_PROVIDER"] = "mock"

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.interview_options import QUESTIONS  # noqa: E402
from app.llm import prompts  # noqa: E402
from app.llm.mock_provider import MockLLMProvider  # noqa: E402
from app.llm.text_match import find_questions  # noqa: E402
from app.main import app  # noqa: E402
from app.models import CandidateQuestion  # noqa: E402
from app.services import interview_service  # noqa: E402

SAMPLE_CV = Path(__file__).resolve().parent.parent / "sample_data" / "cv_exemple.pdf"
OFFER = (
    "Developpeur Fullstack\nNiji Nantes\nStack : React, FastAPI, PostgreSQL.\n"
    "Le rythme est de trois semaines en entreprise pour une semaine a l'ecole."
)
RHYTHM = "Quel est le rythme en entreprise ?"
SALARY = "Quel est le salaire"  # sans point d'interrogation
CONCRETE = (
    "Sur le projet LifeCard, j'ai migre l'adapter Vercel et resolu une incompatibilite SQLite en "
    "serverless, ce qui a stabilise le deploiement pour 3 releases."
)
VAGUE = "Oui, j'ai fait un peu de tout."
NOTHING = "Non, c'est tres clair, merci."


class CountingLLM(MockLLMProvider):
    calls: list[str] = []

    def check_answer(self, *args, **kwargs):
        self.calls.append("check")
        return super().check_answer(*args, **kwargs)

    def generate_question(self, *args, **kwargs):
        self.calls.append("question")
        self.context = kwargs["context"]
        return super().generate_question(*args, **kwargs)


def check_reading():
    for text in ("Combien de personnes dans l'équipe ?", SALARY, "J'aimerais savoir si le télétravail est possible",
                 "Bonjour. Est-ce que c'est un CDI", "What's the salary", "Bien. Et quelle est la stack ?"):
        assert find_questions(text), text
    for text in (CONCRETE, VAGUE, "Quel que soit le projet, je teste.", "When I joined the team, we had no tests."):
        assert not find_questions(text), text

    parse = prompts.parse_answer_check
    assert parse({"specific": True, "followup": "x"}) == {"only_question": False, "reply": "", "followup": ""}
    assert parse({"specific": False, "followup": " x "})["followup"] == "x"
    assert parse({"only_question": True, "reply": "R", "specific": True, "followup": "Q"}) == {
        "only_question": True, "reply": "R", "followup": "Q"}
    assert not parse({"only_question": True, "reply": None, "followup": None})["only_question"], "sans reponse, on avance"

    context = {"company": "", "seniority": "", "offer_text": OFFER, "cv_text": "", "history": []}
    _, user = prompts.answer_check_prompt("Marc", "React", "Q", "R", "Dev", context, False)
    assert "n'invente aucun fait" in user and "trop vague, generique" not in user
    _, user = prompts.question_prompt("Marc", "", "React", "", "Dev", False, False, context)
    assert "commence par y repondre" in user
    _, user = prompts.question_prompt("Marc", "", "React", "", "Dev", False, False, {**context, "reply": "En CDI."})
    assert "tu viens d'y repondre : « En CDI. »" in user and "commence par y repondre" not in user
    _, user = prompts.summary_prompt(
        [{"role": "user", "content": SALARY, "only_asks": True}, {"role": "user", "content": "R"}], "Dev", [], None, None)
    assert f"user (question au recruteur): {SALARY}\nuser: R" in user
    _, user = prompts.question_prompt("Marc", "", "", "", "Dev", True, False, context)
    assert "presente l'entreprise" in user and "missions principales" in user
    system, user = prompts.question_prompt("Marc", "", QUESTIONS, "", "Dev", False, False, context)
    assert "s'il a des questions" in user and "UNE seule question" not in system
    _, user = prompts.answer_check_prompt("Marc", QUESTIONS, "Q", "Non merci", "Dev", context, False)
    assert "n'invente aucun fait" in user and "dis-lui au revoir" in user and "Tu evalues" not in user
    print("OK reperage des questions et consignes au modele")


def main():
    check_reading()
    llm = CountingLLM()
    interview_service.get_llm_provider = lambda: llm

    with TestClient(app) as client:
        def post(path, **body):
            resp = client.post(path, json=body)
            assert resp.status_code == 200, resp.text
            return resp.json()

        token = client.post("/api/auth/register", json={"email": "q@test.com", "password": "motdepasse123"}).json()
        client.headers["Authorization"] = f"Bearer {token['access_token']}"
        cv = client.post("/api/cv", files={"file": ("cv.pdf", SAMPLE_CV.read_bytes(), "application/pdf")}).json()["id"]
        offer = post("/api/offers", raw_text=OFFER)["id"]

        def start(second=None, **settings):
            return post("/api/sessions", cv_id=cv, job_offer_id=offer, persona="claire", second_persona=second, settings=settings)

        def answer(session, content, calls):
            llm.calls.clear()
            after = post(f"/api/sessions/{session['id']}/messages", content=content)
            assert llm.calls == calls, (content, llm.calls)
            return after, after["messages"][-1]

        # --- Seulement une question : reponse, puis la meme question, a chaque etape ---
        session = start()
        greeting, job, opening = session["messages"][0]["content"].split("\n\n")
        assert "Je suis Claire" in greeting and "Niji Nantes" in job and "React" in job and "trois semaines" in job, job
        session, last = answer(session, RHYTHM, ["check"])
        assert "trois semaines en entreprise" in last["content"] and "Bonjour" not in last["content"], last
        assert last["content"].endswith(f"Revenons à la question : {opening}"), last
        assert session["step"] == 1 and not last["is_followup"] and session["messages"][-2]["only_asks"]
        session, _ = answer(session, CONCRETE, ["question"])
        assert session["step"] == 2
        pending = session["messages"][-1]["content"]
        for _ in range(3):
            session, last = answer(session, SALARY, ["check"])
            assert "ne le précise pas" in last["content"] and last["content"].count(pending) == 1, last
            assert last["content"].count("Revenons") == 1
            assert session["step"] == 2 and not last["is_followup"]
        session, last = answer(session, VAGUE, ["check"])
        assert last["is_followup"], "les questions n'ont pas consomme la relance"
        session, last = answer(session, SALARY, ["check"])
        assert session["step"] == 2 and session["messages"][-2]["only_asks"]
        session, last = answer(session, VAGUE, ["question"])
        assert session["step"] == 3 and not last["is_followup"], "une seule relance en niveau normal"
        print("OK question seule : reponse, meme etape, relances intactes")

        # --- Une reponse et une question ---
        session, last = answer(session, f"{CONCRETE} {RHYTHM}", ["check", "question"])
        assert last["content"].startswith("Bonne question.") and "\n\n" in last["content"] and session["step"] == 4
        assert llm.context["reply"] and not session["messages"][-2]["only_asks"]
        session, last = answer(session, f"{VAGUE} {RHYTHM}", ["check"])
        assert last["is_followup"] and last["content"].startswith("Bonne question.")
        session, _ = answer(session, CONCRETE, ["question"])
        assert session["step"] == session["steps"]
        session, last = answer(session, SALARY, ["check"])
        assert session["status"] == "active", "une question ne termine pas l'entretien"
        assert not session["your_turn"]
        session, last = answer(session, f"{CONCRETE} {RHYTHM}", ["check", "question"])
        assert session["status"] == "active" and session["your_turn"] and session["step"] == session["steps"] == 5
        assert "trois semaines" in last["content"] and "as-tu des questions" in last["content"], last
        assert not session["messages"][-2]["only_asks"]
        print("OK reponse et question ensemble, jusqu'a la fin")

        # --- Fin : le candidat pose autant de questions qu'il veut, puis le recruteur dit au revoir ---
        for asked, expected in ((SALARY, "ne le précise pas"), (RHYTHM, "trois semaines")):
            session, last = answer(session, asked, ["check"])
            assert expected in last["content"] and last["content"].endswith("As-tu une autre question ?"), last
            assert session["status"] == "active" and session["your_turn"] and session["messages"][-2]["only_asks"]
        session, last = answer(session, NOTHING, ["check"])
        assert session["status"] == "ready_to_end" and "au revoir" in last["content"], last
        assert session["messages"][-2]["only_asks"], "« non merci » n'est pas une reponse a juger"
        print("OK questions du candidat a la fin, puis au revoir")

        # --- Fiche ---
        post(f"/api/sessions/{session['id']}/end")
        items = post(f"/api/sessions/{session['id']}/answer-review")["items"]
        said = [a for i in items for a in (i["answer"], *(f["answer"] for f in i["followups"]))]
        assert not {RHYTHM, SALARY, NOTHING} & {*said}, said
        assert len(items) == 5 and items[0]["question"] == opening and items[0]["answer"] == CONCRETE
        assert [len(i["followups"]) for i in items] == [0, 1, 0, 1, 0], items

        def score(with_question):
            session = start()
            while session["status"] == "active":
                if with_question:
                    session = post(f"/api/sessions/{session['id']}/messages", content=SALARY)
                session = post(f"/api/sessions/{session['id']}/messages", content=CONCRETE)
            return post(f"/api/sessions/{session['id']}/end")["score"]

        assert score(True) == score(False), "poser des questions ne change pas la note"
        print("OK fiche et note")

        # --- Autres reglages, jury ---
        session = start(difficulty="hard")
        session, _ = answer(session, CONCRETE, ["question"])
        for _ in range(2):
            session, last = answer(session, VAGUE, ["check"])
            assert last["is_followup"]
            session, last = answer(session, SALARY, ["check"])
        session, last = answer(session, VAGUE, ["question"])
        assert session["step"] == 3, "deux relances au plus en difficile, meme avec des questions"

        session = start(difficulty="easy", language="en")
        session, _ = answer(session, CONCRETE, ["question"])
        session, last = answer(session, "What is the salary?", ["check"])
        assert "The job ad" in last["content"] and "Back to the question" in last["content"] and session["step"] == 2

        session = start("marc")
        session, last = answer(session, SALARY, ["check"])
        assert last["persona"] == "marc" and session["step"] == 1
        session, last = answer(session, CONCRETE, ["question"])
        assert last["persona"] == "claire" and session["step"] == 2
        print("OK difficulte, anglais et jury")

        assert client.post("/api/auth/delete-account", json={"password": "motdepasse123"}).status_code == 204
        with SessionLocal() as db:
            assert db.query(CandidateQuestion).count() == 0
        print("OK suppression du compte")

    engine.dispose()
    print("\nQUESTION TEST OK")


if __name__ == "__main__":
    main()

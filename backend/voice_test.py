"""Test du mode vocal sans cle Gemini ni micro : la session Gemini Live est remplacee
par une fausse, qui joue un scenario. Verifie l'acces (connexion, proprietaire), la
reprise de la conversation dans les deux sens, l'avancement et les coupures.

Lancer : cd backend && source .venv/bin/activate && python voice_test.py
"""

import asyncio
import json
import os
import tempfile
import uuid
from pathlib import Path

_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp.name).as_posix()}/voice_test.db"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["GEMINI_API_KEY"] = "fausse-cle"

from fastapi.testclient import TestClient  # noqa: E402
from google.genai import types  # noqa: E402

from app.main import app  # noqa: E402
from app.services import voice_service  # noqa: E402

SAMPLE_CV = Path(__file__).resolve().parent.parent / "sample_data" / "cv_exemple.pdf"
OFFER = "Developpeur Fullstack\nNiji Nantes\nStack : React, FastAPI, PostgreSQL."


def message(**fields) -> types.LiveServerMessage:
    return types.LiveServerMessage(**fields)


def content(**fields) -> types.LiveServerMessage:
    return message(server_content=types.LiveServerContent(**fields))


def heard(text):
    return content(input_transcription=types.Transcription(text=text))


def says(text):
    return content(
        model_turn=types.Content(role="model", parts=[types.Part(inline_data=types.Blob(data=b"\0\0", mime_type="audio/pcm"))]),
        output_transcription=types.Transcription(text=text),
    )


def step(number):
    return message(
        tool_call=types.LiveServerToolCall(
            function_calls=[types.FunctionCall(id=f"c{number}", name="start_step", args={"step": number})]
        )
    )


def asks():
    return message(
        tool_call=types.LiveServerToolCall(
            function_calls=[types.FunctionCall(id="q", name="candidate_question", args={})]
        )
    )


END_OF_TURN = content(turn_complete=True)


class FakeLiveSession:
    def __init__(self, script):
        self.script = list(script)
        self.history = None
        self.audio = []
        self.tool_results = []

    async def send_client_content(self, turns, turn_complete):
        assert turn_complete is True
        self.history = [(t.role, t.parts[0].text) for t in turns]

    async def send_realtime_input(self, audio):
        self.audio.append(audio.data)

    async def send_tool_response(self, function_responses):
        self.tool_results += [r.response["result"] for r in function_responses]

    async def receive(self):
        while self.script:
            item = self.script.pop(0)
            if isinstance(item, Exception):
                raise item
            yield item
            if item is END_OF_TURN:
                return
        await asyncio.Event().wait()  # Gemini attend que le candidat parle


class FakeGemini:
    """Remplace genai.Client ; une liste de messages par connexion successive."""

    def __init__(self, *scripts):
        self.sessions = [FakeLiveSession(s) for s in scripts]
        self.configs = []
        self.aio = self.live = self

    def connect(self, model, config):
        self.configs.append(config)
        fake = self.sessions[len(self.configs) - 1]

        class Context:
            async def __aenter__(self):
                return fake

            async def __aexit__(self, *_):
                return False

        return Context()


def install(*scripts) -> FakeGemini:
    fake = FakeGemini(*scripts)
    voice_service.genai.Client = lambda api_key: fake
    return fake


def main():
    with TestClient(app) as client:

        def account():
            response = client.post(
                "/api/auth/register",
                json={"email": f"voix-{uuid.uuid4().hex[:8]}@test.com", "password": "motdepasse123"},
            )
            return response.json()["access_token"]

        token = account()
        headers = {"Authorization": f"Bearer {token}"}
        cv = client.post(
            "/api/cv", files={"file": ("cv.pdf", SAMPLE_CV.read_bytes(), "application/pdf")}, headers=headers
        ).json()
        offer = client.post("/api/offers", json={"raw_text": OFFER}, headers=headers).json()

        def new_interview(*colleagues):
            return client.post(
                "/api/sessions",
                json={"cv_id": cv["id"], "job_offer_id": offer["id"], "personas": ["claire", *colleagues]},
                headers=headers,
            ).json()

        def reload(interview):
            return client.get(f"/api/sessions/{interview['id']}", headers=headers).json()

        def answer(interview, text):
            response = client.post(
                f"/api/sessions/{interview['id']}/messages", json={"content": text}, headers=headers
            )
            assert response.status_code == 200, response.text
            return response.json()

        def call(interview):
            return client.websocket_connect(f"/ws/sessions/{interview['id']}/voice")

        def read_until_close(ws):
            """Renvoie (messages JSON, code de fermeture)."""
            received = []
            while True:
                raw = ws.receive()
                if raw["type"] == "websocket.close":
                    return received, raw["code"]
                if raw.get("text"):
                    received.append(json.loads(raw["text"]))

        def read_until(ws, **expected):
            while True:
                raw = ws.receive()
                assert raw["type"] != "websocket.close", f"ferme avant {expected}"
                if raw.get("text"):
                    payload = json.loads(raw["text"])
                    if all(payload.get(k) == v for k, v in expected.items()):
                        return payload

        def refused(interview, first_message, code):
            fake = install([])
            with call(interview) as ws:
                ws.send_json(first_message)
                received, close_code = read_until_close(ws)
            assert close_code == code, (close_code, received)
            assert received[0]["type"] == "error"
            assert fake.configs == [], "Gemini ne doit pas etre appele"

        interview = new_interview()

        # --- Acces ---
        refused(interview, {"type": "auth", "token": "n'importe quoi"}, 4401)
        refused(interview, {"type": "end"}, 4401)
        refused(interview, {"type": "auth", "token": account()}, 4404)
        refused({"id": "inconnu"}, {"type": "auth", "token": token}, 4404)
        print("OK acces refuse sans connexion, avec un autre compte, et si l'entretien n'existe pas")

        # --- De l'ecrit a l'oral ---
        interview = answer(interview, "Je suis en ecole d'ingenieur, apres un diplome de developpement.")
        assert len(interview["messages"]) == 3
        written = [m["content"] for m in interview["messages"]]
        fake = install([says("Je reprends ma question."), END_OF_TURN, heard("J'ai fait du React")])
        with call(interview) as ws:
            ws.send_json({"type": "auth", "token": token})
            read_until(ws, type="status", state="ready")
            read_until(ws, type="transcript", role="assistant")
            ws.send_bytes(b"\1\2")
            ws.send_json({"type": "end"})
            read_until_close(ws)
        gemini = fake.sessions[0]
        assert [text for _, text in gemini.history[1:-1]] == written
        assert [role for role, _ in gemini.history] == ["user", "model", "user", "model", "user"]
        assert "repose-la" in gemini.history[-1][1]
        assert "en est a l'etape 1" in fake.configs[0].system_instruction
        assert gemini.audio == [b"\1\2"]
        interview = reload(interview)
        assert [m["content"] for m in interview["messages"]] == [
            *written,
            "Je reprends ma question.",
            "J'ai fait du React",
        ], "raccrocher doit garder les dernieres paroles"
        print("OK l'oral reprend la conversation ecrite, et raccrocher garde les dernieres paroles")

        # --- De l'oral a l'ecrit : l'avancement est conserve ---
        fake = install([step(2), says("Parlons de la suite."), END_OF_TURN, step(1), step(99), says("Oui ?"), END_OF_TURN])
        with call(interview) as ws:
            ws.send_json({"type": "auth", "token": token})
            read_until(ws, type="transcript", text="Parlons de la suite.")
            read_until(ws, type="transcript", text="Oui ?")
            ws.send_json({"type": "end"})
            read_until_close(ws)
        results = fake.sessions[0].tool_results
        assert "Enchaine" in fake.sessions[0].history[-1][1], "le candidat avait deja repondu"
        assert "deja passee" in results[1] and "inconnue" in results[2], results
        before = len(reload(interview)["messages"])
        interview = answer(
            interview,
            "Sur le projet LifeCard, j'ai migre l'adapter Vercel et resolu une incompatibilite SQLite "
            "en serverless, ce qui a stabilise le deploiement pour 3 releases.",
        )
        assert len(interview["messages"]) == before + 2
        with voice_service.SessionLocal() as db:
            row = db.get(voice_service.InterviewSession, interview["id"])
            assert row.current_slot_index == 3, row.current_slot_index
            last_step = len(row.slots)
        print("OK l'ecrit reprend a l'etape atteinte a l'oral")

        # --- Connexion Gemini limitee a ~10 minutes : reouverture invisible ---
        fake = install(
            [
                message(session_resumption_update=types.LiveServerSessionResumptionUpdate(new_handle="h1", resumable=True)),
                message(go_away=types.LiveServerGoAway(time_left="5s")),
                says("Avant la coupure."),
                RuntimeError("connexion fermee par Google"),
            ],
            [content(interrupted=True), says("Apres la coupure."), END_OF_TURN],
        )
        with call(interview) as ws:
            ws.send_json({"type": "auth", "token": token})
            read_until(ws, type="transcript", text="Avant la coupure.")
            read_until(ws, type="status", state="interrupted")
            read_until(ws, type="transcript", text="Apres la coupure.")
            ws.send_json({"type": "end"})
            read_until_close(ws)
        assert fake.configs[1].session_resumption.handle == "h1"
        assert fake.sessions[1].history is None, "Google a deja la conversation"
        print("OK l'appel continue apres la limite de duree de Google")

        # --- Une vraie erreur Gemini est affichee ---
        install([RuntimeError("quota depasse")])
        with call(interview) as ws:
            ws.send_json({"type": "auth", "token": token})
            received, code = read_until_close(ws)
        assert code == 1011 and "quota depasse" in received[-1]["message"], received

        # --- Fin de l'entretien : Gemini veut conclure, mais le candidat pose d'abord ses questions ---
        fake = install([
            step(last_step), says("As-tu des questions ?"), END_OF_TURN,
            heard("Quel est le rythme ?"), says("L'annonce ne le dit pas. Une autre question ?"), END_OF_TURN,
            # « Bien sur » est dit avant l'appel de l'outil : ce n'est pas encore l'au revoir.
            heard("Non merci."), says("Bien sur."), step(last_step), END_OF_TURN,
            says("Merci, l'entretien est termine."), END_OF_TURN,
        ])
        with call(interview) as ws:
            ws.send_json({"type": "auth", "token": token})
            received, code = read_until_close(ws)
        assert "s'il/elle a des questions" in fake.sessions[0].tool_results[0]
        assert "dis-lui au revoir" in fake.sessions[0].tool_results[1]
        assert "presente l'entreprise" in fake.configs[0].system_instruction
        steps = [(m["step"], m["your_turn"]) for m in received if m["type"] == "step"]
        assert steps == [(5, True)], steps
        asked = [m["only_asks"] for m in reload(interview)["messages"] if m["role"] == "user"]
        assert asked[-2:] == [True, True] and not any(asked[:-2]), asked
        assert code == 1000 and received[-1] == {"type": "status", "state": "finished"}, received
        assert received[-2]["text"] == "Merci, l'entretien est termine."
        assert reload(interview)["status"] == "ready_to_end"
        refused(interview, {"type": "auth", "token": token}, 4409)
        summary = client.post(f"/api/sessions/{interview['id']}/end", headers=headers)
        assert summary.status_code == 200, summary.text
        print("OK la fin est detectee et la fiche se genere")

        # --- Gemini a dit au revoir avant de conclure, puis se tait : l'appel se ferme quand meme ---
        voice_service.GOODBYE_TIMEOUT_SECONDS = 0.2
        silent = new_interview()
        install([step(5), says("Des questions ?"), END_OF_TURN, heard("Non."), says("Au revoir."), step(6), END_OF_TURN])
        with call(silent) as ws:
            ws.send_json({"type": "auth", "token": token})
            received, code = read_until_close(ws)
        assert code == 1000 and received[-1] == {"type": "status", "state": "finished"}, received
        assert reload(silent)["status"] == "ready_to_end"
        voice_service.GOODBYE_TIMEOUT_SECONDS = 5
        print("OK l'appel ne reste pas ouvert si Gemini se tait")

        # --- Le candidat interroge le recruteur ---
        curious = new_interview()
        fake = install([
            says("Bonjour."), END_OF_TURN,
            heard("Quel est le salaire ?"), asks(), says("L'annonce ne le dit pas. Presente-toi."), END_OF_TURN,
            # Il repond et demande : la nouvelle etape prouve qu'il a repondu.
            heard("Je suis etudiant. Et le rythme ?"), asks(), step(1), says("Trois semaines. Parle-moi de React."), END_OF_TURN,
        ])
        with call(curious) as ws:
            ws.send_json({"type": "auth", "token": token})
            read_until(ws, type="transcript", text="Trois semaines. Parle-moi de React.")
            ws.send_json({"type": "end"})
            read_until_close(ws)
        curious = reload(curious)
        assert [m["only_asks"] for m in curious["messages"]] == [False, True, False, False, False], curious["messages"]
        assert curious["step"] == 2
        instruction = fake.configs[0].system_instruction
        assert OFFER in instruction and "candidate_question" in instruction
        assert "n'invente aucun fait" in fake.sessions[0].tool_results[0]

        curious = new_interview("marc")
        fake = install(
            [says("Bonjour."), END_OF_TURN],
            [heard("Je suis etudiant."), step(1), says("Parle-moi de React."), END_OF_TURN],
            [heard("C'est quoi l'equipe ?"), asks(), says("L'annonce ne le dit pas. Et React ?"), END_OF_TURN],
            [heard("Un peu."), says("Un exemple ?"), END_OF_TURN],
            [],
        )
        with call(curious) as ws:
            ws.send_json({"type": "auth", "token": token})
            read_until(ws, type="transcript", text="Un exemple ?")
            ws.send_json({"type": "end"})
            read_until_close(ws)
        said = [m["is_followup"] for m in reload(curious)["messages"] if m["role"] == "assistant"]
        assert said == [False, False, False, True], said
        assert "deja relance" not in fake.configs[3].system_instruction, "repondre n'est pas relancer"
        print("OK le recruteur repond aux questions sans compter de relance ni changer d'etape")

        # --- Jury : chaque recruteur a sa session, donc sa voix, et entend la reponse a son collegue ---
        jury = new_interview("marc")
        fake = install(
            [says("Bonjour, je suis Claire."), END_OF_TURN],
            [heard("Je suis en ecole d'ingenieur."), step(1), says("Parle-moi de React."), END_OF_TURN],
            # Coupee par le candidat, Claire garde la parole.
            [heard("Euh, oui."), says("Un exemple"), content(interrupted=True), END_OF_TURN, says("Un exemple precis ?"), END_OF_TURN],
            [heard("Le projet LifeCard."), step(5), says("As-tu des questions ?"), END_OF_TURN],
            [heard("Et l'equipe ?"), says("L'annonce ne le dit pas. Autre chose ?"), END_OF_TURN],
            [heard("Non merci."), step(6), says("Merci, au revoir."), END_OF_TURN],
        )
        with call(jury) as ws:
            ws.send_json({"type": "auth", "token": token})
            received, code = read_until_close(ws)
        assert code == 1000 and received[-1] == {"type": "status", "state": "finished"}, received
        assert [m["persona"] for m in received if m["type"] == "speaker"] == ["claire", "marc"] * 3
        assert [m["step"] for m in received if m["type"] == "step"] == [2, 5], received
        voices = [c.speech_config.voice_config.prebuilt_voice_config.voice_name for c in fake.configs]
        assert voices == ["Aoede", "Charon"] * 3, voices
        assert "l'appel commence" in fake.sessions[0].history[0][1]
        assert [s.history for s in fake.sessions[1:]] == [None] * 5, "apres un relais, le candidat a la parole"
        assert all(c.session_resumption.handle is None for c in fake.configs)
        third = fake.configs[2].system_instruction
        assert "Tu es Claire" in third and "Marc : Parle-moi de React." in third
        assert "Candidat(e) : Je suis en ecole d'ingenieur." in third
        assert "ne relance plus" in fake.configs[3].system_instruction, "la relance de Claire compte pour Marc"
        jury = reload(jury)
        said = [(m["persona"], m["is_followup"]) for m in jury["messages"] if m["role"] == "assistant"]
        assert said == [("claire", False), ("marc", False), ("claire", True), ("claire", False), ("marc", False),
                        ("claire", False), ("marc", False)], said
        assert jury["messages"][0]["content"] == "Bonjour, je suis Claire.", "l'accueil ecrit n'est pas en double"
        assert jury["status"] == "ready_to_end"
        summary = client.post(f"/api/sessions/{jury['id']}/end", headers=headers).json()
        assert [o["persona"] for o in summary["opinions"]] == ["claire", "marc"]
        print("OK le jury se relaie, chacun avec sa voix")

        # --- A trois, le tour passe toujours au suivant, qui sait qui vient de poser la question ---
        trio = new_interview("lea", "marc")
        fake = install(
            [says("Bonjour."), END_OF_TURN],
            [heard("Je suis etudiant."), step(1), says("Parle-moi de React."), END_OF_TURN],
            [heard("Un projet."), says("Un exemple ?"), END_OF_TURN],
            [],
        )
        with call(trio) as ws:
            ws.send_json({"type": "auth", "token": token})
            read_until(ws, type="transcript", text="Un exemple ?")
            read_until(ws, type="speaker", persona="claire")
            ws.send_json({"type": "end"})
            read_until_close(ws)
        said = [m["persona"] for m in reload(trio)["messages"] if m["role"] == "assistant"]
        assert said == ["claire", "lea", "marc"], said
        for config, asker in zip(fake.configs[1:], ("Claire", "Léa", "Marc")):
            assert f"la question de {asker}. Ensuite" in config.system_instruction, asker
        assert "Vous etes 3" in fake.configs[0].system_instruction
        print("OK un jury de trois se relaie dans l'ordre")

    voice_service.SessionLocal.kw["bind"].dispose()
    print("\nVOICE TEST OK")


if __name__ == "__main__":
    main()

"""Verifie le comportement du parcours ecrit quand Gemini est en panne : nouvel essai si la
panne est passagere, puis modele de secours, sinon message clair en francais et rien d'enregistre a moitie.

Le vrai SDK google-genai est utilise, mais branche sur un faux serveur Gemini local :
ni cle API, ni connexion internet.   python gemini_test.py
"""

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DB_FILE = Path(__file__).resolve().parent / "gemini_test.db"
DB_FILE.unlink(missing_ok=True)


class FakeGemini(BaseHTTPRequestHandler):
    failures: list[int] = []  # codes a renvoyer aux prochains appels, avant de repondre normalement
    always: int | None = None  # code renvoye a tous les appels
    down: dict[str, int] = {}  # modele -> code renvoye a tous ses appels
    empty = False  # repond sans texte
    calls = 0
    models: list[str] = []  # modele demande a chaque appel

    def do_POST(self):
        cls = FakeGemini
        cls.calls += 1
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        model = self.path.split("/models/")[1].split(":")[0]
        cls.models.append(model)
        code = cls.failures.pop(0) if cls.failures else cls.always or cls.down.get(model)
        if code:
            self.reply(code, {"error": {"code": code, "message": "high demand", "status": "UNAVAILABLE"}})
        elif "embed" in self.path.lower():
            vector = {"values": [0.1, 0.2, 0.3]}
            self.reply(200, {"embeddings": [vector], "embedding": vector})
        else:
            answer = "Question posee par le faux Gemini ?"
            if "application/json" in body:
                answer = json.dumps(
                    {
                        "skills": ["React"], "experiences": ["Projet React", "Stage FastAPI"],
                        "title": "Dev", "company": "Niji", "seniority": "Junior",
                        "required_skills": ["React", "FastAPI"], "specific": False,
                        "followup": "Relance du faux Gemini ?",
                        "overall_comment": "Bien.", "strengths": ["a"], "improvements": ["b"],
                        "criteria": [{"label": "Clarte", "value": 70}], "score": 70,
                    }
                )
            parts = [{"text": "" if cls.empty else answer}]
            self.reply(200, {"candidates": [{"content": {"role": "model", "parts": parts}}]})

    def reply(self, code: int, payload: dict):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), FakeGemini)
threading.Thread(target=server.serve_forever, daemon=True).start()

ORIGIN = "http://localhost:5173"
os.environ.update(
    DATABASE_URL=f"sqlite:///{DB_FILE.as_posix()}",
    LLM_PROVIDER="gemini",
    GEMINI_API_KEY="fausse-cle",
    GEMINI_TEXT_MODEL="principal",
    GEMINI_FALLBACK_MODELS="secours-1, secours-2",
    GEMINI_EMBED_MODEL="vecteurs",
    GOOGLE_GEMINI_BASE_URL=f"http://127.0.0.1:{server.server_port}",
    FRONTEND_ORIGIN=ORIGIN,
    NO_PROXY="127.0.0.1",
)

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.llm import gemini_provider  # noqa: E402
from app.llm.factory import get_llm_provider  # noqa: E402
from app.main import app  # noqa: E402
from app.models import CV, InterviewSession, InterviewSummary, JobOffer  # noqa: E402
from app.services import cv_service  # noqa: E402

waits: list[float] = []
gemini_provider.time.sleep = waits.append  # le test n'attend pas pour de vrai
gemini_provider.logger.disabled = True  # ces erreurs sont voulues

# Le meme CV est renvoye pour tester chaque panne : sans cela, il serait repris sans appeler Gemini.
cv_service._find_same = lambda *args: None

SAMPLE_CV = Path(__file__).resolve().parent.parent / "sample_data" / "cv_exemple.pdf"


def main():
    with TestClient(app, headers={"Origin": ORIGIN}) as client:
        resp = client.post("/api/auth/register", json={"email": "panne@test.com", "password": "motdepasse123"})
        client.headers["Authorization"] = f"Bearer {resp.json()['access_token']}"

        def count(model) -> int:
            with SessionLocal() as db:
                return db.query(model).count()

        def fails(send, code: int, expected: str) -> int:
            """Panne `code` permanente : message `expected` attendu. Renvoie le nombre d'appels a Gemini."""
            FakeGemini.always, FakeGemini.calls = code, 0
            resp = send()
            FakeGemini.always = None
            assert resp.status_code == 503, (resp.status_code, resp.text)
            assert expected in resp.json()["detail"], resp.text
            # Sans cet en-tete, le navigateur bloque la reponse : « Failed to fetch ».
            assert resp.headers.get("access-control-allow-origin") == ORIGIN
            return FakeGemini.calls

        def works(send) -> dict:
            """Deux 503 puis une reponse normale : l'utilisateur ne doit rien voir."""
            FakeGemini.failures = [503, 503]
            waits.clear()
            resp = send()
            assert resp.status_code == 200, resp.text
            assert len(waits) == 2 and waits[0] < waits[1], waits
            return resp.json()

        def send_cv():
            return client.post("/api/cv", files={"file": ("cv.pdf", SAMPLE_CV.read_bytes(), "application/pdf")})

        def send_offer():
            return client.post("/api/offers", json={"raw_text": "Developpeur React chez Niji"})

        assert fails(send_cv, 503, "surchargé") == 7, "3 essais du modele principal, 2 par secours"
        assert count(CV) == 0
        cv = works(send_cv)
        fails(send_offer, 503, "surchargé")
        assert count(JobOffer) == 0
        offer = works(send_offer)
        print("OK CV et offre")

        def start():
            return client.post(
                "/api/sessions", json={"cv_id": cv["id"], "job_offer_id": offer["id"], "persona": "claire"}
            )

        fails(start, 503, "surchargé")
        assert count(InterviewSession) == 0
        interview = works(start)
        url = f"/api/sessions/{interview['id']}"
        print("OK debut d'entretien")

        def answer():
            return client.post(f"{url}/messages", json={"content": "Oui j'ai fait ca."})

        for _ in range(3):  # ouverture, competence, relance
            before = client.get(url).json()
            fails(answer, 503, "surchargé")
            assert client.get(url).json() == before, "la reponse ne doit pas etre enregistree a moitie"
            after = works(answer)
            assert len(after["messages"]) == len(before["messages"]) + 2
        print("OK reponses")

        def end():
            return client.post(f"{url}/end")

        fails(end, 503, "surchargé")
        assert count(InterviewSummary) == 0
        assert works(end)["score"] == 70
        fails(lambda: client.post(f"{url}/retry"), 503, "surchargé")
        works(lambda: client.post(f"{url}/retry"))
        print("OK fiche et nouvel entretien")

        # --- Modele de secours ---
        provider = get_llm_provider()

        def offer_with(down: dict[str, int]) -> list[str]:
            """Offre reussie malgre les modeles en panne `down`. Renvoie les modeles appeles."""
            FakeGemini.down, FakeGemini.models = down, []
            resp = send_offer()
            FakeGemini.down = {}
            assert resp.status_code == 200, resp.text
            return FakeGemini.models

        provider._paused_until.clear()
        assert offer_with({"principal": 503}) == ["principal"] * 3 + ["secours-1"]
        assert offer_with({"principal": 503}) == ["secours-1"], "le modele en panne n'est pas reessaye tout de suite"
        provider._paused_until["principal"] = 0  # la pause est finie
        assert offer_with({}) == ["principal"]
        for code in (429, 504):
            provider._paused_until.clear()
            assert offer_with({"principal": code}) == ["principal", "secours-1"]
        provider._paused_until.clear()
        assert offer_with({"principal": 503, "secours-1": 404}) == ["principal"] * 3 + ["secours-1", "secours-2"]
        provider._paused_until.clear()
        FakeGemini.down = {"vecteurs": 503}
        FakeGemini.models = []
        resp = send_cv()
        FakeGemini.down = {}
        assert resp.status_code == 503 and "surchargé" in resp.json()["detail"], resp.text
        assert FakeGemini.models == ["principal"] + ["vecteurs"] * 5, "les vecteurs ne changent pas de modele"
        budget, gemini_provider.TIME_BUDGET = gemini_provider.TIME_BUDGET, -1
        assert fails(send_offer, 504, "surchargé") == 1, "temps ecoule : pas d'autre modele"
        gemini_provider.TIME_BUDGET = budget
        provider._paused_until.clear()
        print("OK modele de secours")

        # Ces erreurs ne passent pas en attendant : pas de nouvel essai.
        assert fails(send_offer, 429, "limite d'utilisation") == 3, "un essai par modele"
        assert fails(send_offer, 403, "clé API") == 1
        assert fails(send_offer, 404, "GEMINI_TEXT_MODEL") == 1
        assert fails(send_offer, 400, "terminal du backend") == 1
        FakeGemini.empty = True
        resp = start()
        assert resp.status_code == 503 and "réponse vide" in resp.json()["detail"], resp.text
        FakeGemini.empty = False
        server.shutdown()
        server.server_close()
        resp = send_offer()
        assert resp.status_code == 503 and "Impossible de joindre Gemini" in resp.json()["detail"], resp.text
        print("OK quota, cle refusee, modele inconnu, reponse vide, pas de connexion")

    engine.dispose()
    DB_FILE.unlink()
    print("\nGEMINI TEST OK")


if __name__ == "__main__":
    main()

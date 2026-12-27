"""Verifie la demo sans compte : parcours, limites d'appels a l'IA, pannes et effacement des reponses.

Ni cle API ni connexion internet : l'IA est remplacee par un faux fournisseur.   python demo_test.py
"""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB_FILE = Path(__file__).resolve().parent / "demo_test.db"
DB_FILE.unlink(missing_ok=True)
os.environ.update(
    DATABASE_URL=f"sqlite:///{DB_FILE.as_posix()}",
    LLM_PROVIDER="gemini",
    GEMINI_API_KEY="fausse-cle",
    DEMO_DAILY_AI_SESSIONS="4",
    DEMO_AI_SESSIONS_PER_VISITOR="2",
)

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.llm.errors import LLMError  # noqa: E402
from app.main import app  # noqa: E402
from app.models import DemoSession  # noqa: E402
from app.services import demo_service  # noqa: E402

demo_service.logger.disabled = True  # ces pannes sont voulues

VAGUE = "Oui, j'ai deja fait ca."
DETAILED = (
    "Je coordonnais quatre personnes et le graphiste avait trois semaines de retard : j'ai revu le planning "
    "avec le client, decoupe la livraison en deux temps et le site est sorti a la date prevue."
)


class FakeAI:
    """Compte les appels. `fail_from` : numero du premier appel qui tombe en panne."""

    def __init__(self, fail_from: int = 1000):
        self.calls: list[str] = []
        self.fail_from = fail_from

    def _call(self, name: str):
        self.calls.append(name)
        if len(self.calls) >= self.fail_from:
            raise LLMError("panne")

    def generate_question(self, **kwargs):
        self._call("question")
        return f"Question IA sur {kwargs['skill']}"

    def generate_followup(self, **kwargs):
        self._call("relance")
        return "Relance IA"

    def generate_summary(self, *args, **kwargs):
        self._call("fiche")
        return {
            "overall_comment": "Bien.", "strengths": ["a"], "improvements": ["b"],
            "criteria": [{"label": "Clarte", "value": 70}], "score": 70,
        }


def use(ai: FakeAI) -> FakeAI:
    demo_service.get_llm_provider = lambda: ai
    return ai


def from_ip(ip: str) -> TestClient:
    async def with_ip(scope, receive, send):
        await app({**scope, "client": (ip, 1)} if scope["type"] == "http" else scope, receive, send)

    return TestClient(with_ip)


def reset():
    with SessionLocal() as db:
        db.query(DemoSession).delete()
        db.commit()


def play(client, second: str = DETAILED) -> list[dict]:
    steps = [client.post("/api/demo", json={"content": "Bonjour, je suis Camille."}).json()]
    url = f"/api/demo/{steps[0]['id']}/answers"
    for answered, content in ((1, second), (2, DETAILED)):
        resp = client.post(url, json={"content": content, "answered": answered})
        assert resp.status_code == 200, resp.text
        steps.append(resp.json())
    return steps


def main():
    # `with` execute create_all ; les autres clients ne servent qu'a changer d'adresse IP.
    with from_ip("1.1.1.1") as client:
        others = [from_ip(f"2.2.2.{i}") for i in range(1, 9)]
        intro = client.get("/api/demo").json()
        assert "Camille" in intro["cv_text"] and intro["question_count"] == 3

        ai = use(FakeAI())
        steps = play(client, VAGUE)
        assert ai.calls == ["question", "relance", "fiche"], ai.calls
        assert steps[1]["question"] == {"content": "Relance IA", "is_followup": True}
        assert steps[2]["summary"]["score"] == 70 and steps[2]["ai"]
        with SessionLocal() as db:
            assert db.query(DemoSession).one().messages == [], "les reponses doivent etre effacees"
        ai.calls.clear()
        steps = play(client)
        assert ai.calls == ["question", "question", "fiche"], ai.calls
        assert not steps[1]["question"]["is_followup"]
        print("OK parcours avec IA : trois appels, reponses effacees")

        ai.calls.clear()
        summary = play(client)[2]["summary"]
        assert ai.calls == [] and not summary["ai"] and summary["score"] is None
        play(others[0]), play(others[1])
        ai.calls.clear()
        play(others[2])
        assert ai.calls == [], "limite totale depassee"
        print("OK limites par visiteur et au total")

        reset()
        use(FakeAI())
        with ThreadPoolExecutor(8) as pool:
            started = list(pool.map(lambda c: c.post("/api/demo", json={"content": "Bonjour"}).json(), others))
        assert sum(s["ai"] for s in started) == 4, started
        demo_id = started[0]["id"]
        with ThreadPoolExecutor(5) as pool:
            codes = list(
                pool.map(
                    lambda _: client.post(
                        f"/api/demo/{demo_id}/answers", json={"content": DETAILED, "answered": 1}
                    ).status_code,
                    range(5),
                )
            )
        assert sorted(codes) == [200, 409, 409, 409, 409], codes
        print("OK demandes simultanees")

        for broken_call in (1, 2, 3):
            reset()
            ai = use(FakeAI(fail_from=broken_call))
            steps = play(client)
            assert len(ai.calls) == broken_call, "plus d'appel apres une panne"
            assert steps[2]["summary"]["score"] is None and not steps[2]["ai"]
        print("OK panne de l'IA a chaque etape")

        use(FakeAI())
        for content in ("   ", "a" * 1501):
            assert client.post("/api/demo", json={"content": content}).status_code == 400
        done = steps[2]["id"]
        for demo_id, answered in ((done, 3), (done, 2), (done, -1), ("inconnu", 1)):
            resp = client.post(f"/api/demo/{demo_id}/answers", json={"content": "x", "answered": answered})
            assert resp.status_code == 409, resp.text
        with SessionLocal() as db:
            db.query(DemoSession).update({"created_at": datetime.now(timezone.utc) - timedelta(hours=25)})
            db.commit()
        assert client.post("/api/demo", json={"content": "Bonjour"}).json()["ai"]
        with SessionLocal() as db:
            assert db.query(DemoSession).count() == 1, "les demos de plus de 24 h doivent etre supprimees"
        demo_service.MAX_DEMOS_PER_VISITOR = 1
        assert client.post("/api/demo", json={"content": "Bonjour"}).status_code == 429
        print("OK reponses refusees, suppression apres 24 h, robots")

    engine.dispose()
    DB_FILE.unlink()
    print("\nDEMO TEST OK")


if __name__ == "__main__":
    main()

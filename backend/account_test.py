"""Test du compte : mot de passe oublie, changement de mot de passe et suppression de toutes
les donnees, avec le fournisseur mock, une base jetable et un faux serveur d'emails.

Lancer : cd backend && source .venv/bin/activate && python account_test.py
"""

import os
import re
import smtplib
import tempfile
from pathlib import Path

_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp.name).as_posix()}/account_test.db"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["SMTP_HOST"] = ""

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database import Base, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.services import email_service  # noqa: E402
from app.services.account_service import _owned_rows  # noqa: E402
from app.services.voice_service import VoiceInterviewRelay  # noqa: E402

SAMPLE_CV = Path(__file__).resolve().parent.parent / "sample_data" / "cv_exemple.pdf"
OFFER = "Developpeur Fullstack\nNiji Nantes\nStack : React, FastAPI, PostgreSQL."
PASSWORD = "motdepasse123"

outbox = []


class FakeSMTP:
    def __init__(self, host, port, timeout):
        self.steps = [(host, port)]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def starttls(self, context):
        self.steps.append("tls")

    def login(self, user, password):
        self.steps.append("login")

    def send_message(self, message):
        assert self.steps[1:] == ["tls", "login"], "identifiants envoyes sans TLS"
        outbox.append(message)


def rows_of(user_id: str) -> dict[str, int]:
    """Nombre de lignes rattachees au compte, dans chaque table qui depend des comptes."""
    with SessionLocal() as db:
        counts = {}
        for table in Base.metadata.sorted_tables:
            owned = _owned_rows(table, user_id)
            if owned is not None:
                counts[table.name] = db.scalar(select(func.count()).select_from(table).where(owned))
        return counts


def total_rows() -> dict[str, int]:
    with SessionLocal() as db:
        return {t.name: db.scalar(select(func.count()).select_from(t)) for t in Base.metadata.sorted_tables}


def main():
    with TestClient(app) as client:

        def post(path, session=None, /, **body):
            headers = {"Authorization": f"Bearer {session}"} if session else {}
            return client.post(path, json=body, headers=headers)

        def me(token):
            return client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code

        def account(email):
            data = post("/api/auth/register", email=email, password=PASSWORD).json()
            return data["user"]["id"], data["access_token"]

        def interview(token):
            headers = {"Authorization": f"Bearer {token}"}
            files = {"file": ("cv.pdf", SAMPLE_CV.read_bytes(), "application/pdf")}
            cv = client.post("/api/cv", files=files, headers=headers).json()
            offer = post("/api/offers", token, raw_text=OFFER).json()
            session = post("/api/sessions", token, cv_id=cv["id"], job_offer_id=offer["id"], persona="claire").json()
            post(f"/api/sessions/{session['id']}/messages", token, content="Je me presente.")
            assert post(f"/api/sessions/{session['id']}/end", token).status_code == 200
            assert post(f"/api/sessions/{session['id']}/answer-review", token).status_code == 200
            assert post(f"/api/sessions/{session['id']}/retry", token).status_code == 200
            return session["id"]

        ana_id, ana = account("ana@test.com")
        _, bob = account("bob@test.com")

        # --- Mot de passe oublie, sans service d'envoi : le message va dans le terminal ---
        printed = []
        email_service.logger.warning = lambda text, *args: printed.append(text % args)
        known = post("/api/auth/forgot-password", email="Ana@test.com")
        unknown = post("/api/auth/forgot-password", email="inconnu@test.com")
        assert (known.status_code, known.json()) == (unknown.status_code, unknown.json()) == (200, {"email_enabled": False})
        assert len(printed) == 1 and "ana@test.com" in printed[0], printed

        # --- Avec un service d'envoi ---
        settings = get_settings()
        settings.smtp_host, settings.email_from = "smtp.exemple.com", "L'entrevue <bonjour@exemple.com>"
        settings.smtp_user, settings.smtp_password = "cle", "secret"
        smtplib.SMTP = FakeSMTP
        assert post("/api/auth/forgot-password", email="ana@test.com").json() == {"email_enabled": True}
        assert outbox[0]["To"] == "ana@test.com" and len(outbox) == 1
        text = outbox[0].get_content()
        assert settings.frontend_origin + "/reset-password#token=" in text
        link = re.search(r"token=(\S+)", text).group(1)
        print("Email OK :", outbox[0]["Subject"])

        # --- Le lien ---
        assert me(link) == 401, "le lien ne doit pas servir de session"

        def reset(token, password):
            return post("/api/auth/reset-password", token=token, password=password)

        assert reset(link, "court").status_code == 422
        for wrong in ("", "abc", ana, link[:-3] + "xyz"):
            assert reset(wrong, "nouveau-mdp-1").status_code == 400, wrong
        settings.password_reset_expire_minutes = -1
        post("/api/auth/forgot-password", email="ana@test.com")
        expired = re.search(r"token=(\S+)", outbox[-1].get_content()).group(1)
        assert reset(expired, "nouveau-mdp-1").status_code == 400, "lien expire"

        done = reset(link, "nouveau-mdp-1")
        assert done.status_code == 200, done.text
        assert me(ana) == 401, "les anciennes sessions doivent etre fermees"
        ana = done.json()["access_token"]
        assert me(ana) == 200 and me(bob) == 200
        assert reset(link, "encore-un-autre").status_code == 400, "le lien ne sert qu'une fois"
        assert post("/api/auth/login", email="ana@test.com", password=PASSWORD).status_code == 401
        print("Mot de passe oublie OK")

        # --- Changement depuis la page compte ---
        change = "/api/auth/change-password"
        assert post(change, ana, current_password="faux", new_password="mdp-final-1").status_code == 400
        changed = post(change, ana, current_password="nouveau-mdp-1", new_password="mdp-final-1")
        assert changed.status_code == 200 and me(ana) == 401
        ana = changed.json()["access_token"]
        print("Changement OK")

        # --- Suppression ---
        interview(bob)
        only_bob = total_rows()
        session_id = interview(ana)
        owned = rows_of(ana_id)
        print("Lignes du compte :", owned)
        for table in ("users", "cvs", "cv_chunks", "job_offers", "interview_sessions", "messages", "interview_summaries", "answer_reviews"):
            assert owned[table] > 0, table

        delete = "/api/auth/delete-account"
        assert post(delete, password="mdp-final-1").status_code == 401
        assert post(delete, ana, password="faux").status_code == 400
        assert rows_of(ana_id) == owned, "un mauvais mot de passe ne doit rien supprimer"
        assert post(delete, ana, password="mdp-final-1").status_code == 204

        # Compte par table, et non via rows_of, qui ne verrait pas une ligne devenue orpheline.
        expected = {**only_bob, "users": only_bob["users"] - 1}
        assert total_rows() == expected, (total_rows(), expected)
        with SessionLocal() as db:
            assert db.get(User, ana_id) is None
        assert me(ana) == 401 and me(bob) == 200
        assert len(client.get("/api/history", headers={"Authorization": f"Bearer {bob}"}).json()) == 2

        # Un appel vocal encore ouvert ne doit rien reecrire apres la suppression.
        VoiceInterviewRelay(session_id)._save_message("user", "trop tard")
        assert total_rows() == expected
        print("Suppression OK")

    print("\nACCOUNT TEST OK")


if __name__ == "__main__":
    main()

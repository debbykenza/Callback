"""Test de l'import d'une offre (PDF, lien) et des CV enregistres, avec le fournisseur mock, une
base jetable et un faux site d'emploi local.

Lancer : cd backend && source .venv/bin/activate && python import_test.py
"""

import gzip
import json
import os
import socket
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp.name).as_posix()}/import_test.db"
os.environ["LLM_PROVIDER"] = "mock"

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import CV, CVChunk, CVOfferMatch  # noqa: E402
from app.services import cv_service, web_fetch  # noqa: E402

SAMPLE_CV = (Path(__file__).resolve().parent.parent / "sample_data" / "cv_exemple.pdf").read_bytes()
MISSIONS = "Tu développes notre site avec React et FastAPI, dans une équipe de cinq personnes. " * 4
POSTING = {
    "@context": "https://schema.org",
    "@graph": [
        {"@type": "WebSite", "name": "Emplois"},
        {
            "@type": "JobPosting",
            "title": "Développeur Fullstack",
            "hiringOrganization": {"@type": "Organization", "name": "Niji"},
            "description": f"<p>{MISSIONS}</p><ul><li>PostgreSQL</li><li>Docker</li></ul>",
        },
    ],
}
PAGES = {
    "/structuree": f'<title>x</title><script type="application/ld+json">{json.dumps(POSTING)}</script><p>Autres offres</p>',
    "/simple": f"<title>Comptable chez Durand</title><nav>Menu du site</nav><main><h1>Comptable</h1><p>{MISSIONS}</p></main>",
    "/vide": '<title>Offre</title><div id="app"></div><script>chargement()</script>',
    "/login": f"<main>Connecte-toi. {MISSIONS}</main>",
}


class JobSite(BaseHTTPRequestHandler):
    def do_GET(self):
        seen_hosts.append(self.headers["Host"])
        redirects = {
            "/redirige": "/simple",
            "/boucle": "/boucle",
            "/prive": "http://169.254.169.254/latest/meta-data",
            "/connexion-requise": "/login",
        }
        if self.path in redirects:
            self.send_response(302)
            self.send_header("Location", redirects[self.path])
            self.end_headers()
            return
        if self.path in ("/bloque", "/absente"):
            self.send_response(403 if self.path == "/bloque" else 404)
            self.end_headers()
            return
        kind, body = "text/html; charset=utf-8", PAGES.get(self.path, "").encode()
        if self.path == "/pdf":
            kind, body = "application/pdf", SAMPLE_CV
        if self.path == "/bombe":
            body = b"a" * (web_fetch.MAX_BYTES * 4)
        self.send_response(200)
        self.send_header("Content-Type", kind)
        if self.path != "/pdf":
            self.send_header("Content-Encoding", "gzip")
            body = gzip.compress(body)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


seen_hosts = []


def main():
    site = HTTPServer(("127.0.0.1", 0), JobSite)
    threading.Thread(target=site.serve_forever, daemon=True).start()

    with TestClient(app) as client:

        def account(email):
            body = {"email": email, "password": "motdepasse123"}
            return {"Authorization": f"Bearer {client.post('/api/auth/register', json=body).json()['access_token']}"}

        ana, bob = account("ana@test.com"), account("bob@test.com")

        def link(url):
            return client.post("/api/offers/read-link", json={"url": url}, headers=ana)

        def read_pdf(data):
            return client.post("/api/offers/read-pdf", files={"file": ("o.pdf", data, "application/pdf")}, headers=ana)

        # --- Adresses internes refusees, avant toute connexion ---
        port = site.server_port
        for url in (
            f"http://127.0.0.1:{port}/simple",
            "http://127.0.0.1/",
            "http://localhost/",
            "http://2130706433/",
            "http://10.0.0.1/",
            "http://192.168.1.1/",
            "http://169.254.169.254/latest/meta-data",
            "http://100.64.0.1/",
            "http://0.0.0.0/",
            "http://[::1]/",
            "http://8.8.8.8:6379/",
            "http://moi:secret@8.8.8.8/",
            "file:///etc/passwd",
            "ftp://8.8.8.8/",
            "pas un lien",
        ):
            res = link(url)
            assert res.status_code == 400, (url, res.status_code, res.text)
        assert not seen_hosts, "le serveur a contacte une adresse interne"
        assert client.post("/api/offers/read-link", json={"url": "https://exemple.com"}).status_code == 401
        print("Adresses internes refusees OK")

        # --- Un faux site public : seul son nom est accepte, les vrais controles restent en place ---
        real_public_ip = web_fetch._public_ip
        web_fetch._public_ip = lambda host, p: "127.0.0.1" if host == "emplois.test" else real_public_ip(host, p)
        web_fetch.PORTS = {"http": port, "https": 443}

        def page(path):
            return link(f"http://emplois.test:{port}{path}")

        text = page("/structuree").json()["text"]
        assert text.startswith("Développeur Fullstack\nNiji\n\nTu développes"), text
        assert "PostgreSQL\n" in text and "<li>" not in text and "Autres offres" not in text, text
        for path in ("/simple", "/redirige"):
            text = page(path).json()["text"]
            assert "Comptable chez Durand" in text and "React et FastAPI" in text and "Menu" not in text, text
        assert "React" in page("/pdf").json()["text"]
        assert set(seen_hosts) == {"emplois.test"}, seen_hosts
        expected = {
            "/vide": "n'apparaît pas",
            "/bloque": "ne laisse pas",
            "/absente": "n'existe pas",
            "/connexion-requise": "se connecter",
            "/boucle": "Impossible",
            "/prive": "pas valide",
            "/bombe": "trop lourde",
        }
        for path, message in expected.items():
            res = page(path)
            assert res.status_code == 400 and message in res.json()["detail"], (path, res.text)
        real_getaddrinfo = socket.getaddrinfo
        socket.getaddrinfo = lambda *a, **k: (_ for _ in ()).throw(socket.gaierror())
        assert "Impossible" in link("https://inconnu.test/offre").json()["detail"]
        socket.getaddrinfo = real_getaddrinfo
        print("Lecture d'un lien OK")

        # --- Offre en PDF ---
        assert "React" in read_pdf(SAMPLE_CV).json()["text"]
        assert "Impossible de lire" in read_pdf(b"pas un pdf").json()["detail"]
        assert "5 Mo" in read_pdf(b"%PDF-" + b"0" * (5 * 1024 * 1024)).json()["detail"]
        print("Offre en PDF OK")

        # --- CV enregistres ---
        def upload(name, headers=ana, data=SAMPLE_CV):
            return client.post("/api/cv", files={"file": (name, data, "application/pdf")}, headers=headers)

        def cvs(headers=ana):
            return client.get("/api/cv", headers=headers).json()

        assert cvs() == [] and client.get("/api/cv").status_code == 401
        assert upload("faux.pdf", data=b"abc").status_code == 400
        first = upload("cv.pdf").json()
        real_provider = cv_service.get_llm_provider
        cv_service.get_llm_provider = None  # un CV deja connu ne doit plus passer par l'IA
        again = upload("cv-2026.pdf").json()
        cv_service.get_llm_provider = real_provider
        assert again["id"] == first["id"] and [c["filename"] for c in cvs()] == ["cv-2026.pdf"]
        other = upload("cv.pdf", bob).json()
        assert other["id"] != first["id"]

        # Une copie creee par une ancienne version du site.
        with SessionLocal() as db:
            old = db.get(CV, first["id"])
            db.add(CV(user_id=old.user_id, filename="vieux.pdf", raw_text=old.raw_text, structured={}))
            db.commit()
        assert len(cvs()) == 1

        offer = client.post("/api/offers", json={"raw_text": "Développeur React, FastAPI, PostgreSQL"}, headers=ana).json()
        ids = {"cv_id": first["id"], "job_offer_id": offer["id"]}
        assert client.post("/api/match", json=ids, headers=ana).status_code == 200
        started = client.post("/api/sessions", json={**ids, "persona": "claire"}, headers=ana).json()
        assert client.post("/api/sessions", json={**ids, "persona": "claire"}, headers=bob).status_code == 400

        url = f"/api/cv/{first['id']}"
        assert client.delete(url, headers=bob).status_code == 404 and len(cvs()) == 1
        assert client.delete(url, headers=ana).status_code == 204 and cvs() == []
        assert client.delete(url, headers=ana).status_code == 404
        with SessionLocal() as db:
            mine = db.query(CV).filter(CV.id != other["id"]).all()
            assert [(c.raw_text, c.structured, c.filename) for c in mine] == [("", {}, "CV supprimé")]
            assert db.query(CVChunk).filter(CVChunk.cv_id != other["id"]).count() == 0
            assert db.query(CVOfferMatch).count() == 0
        assert len(cvs(bob)) == 1, "le CV d'un autre compte a ete touche"

        # L'historique et la fiche restent, l'entretien en cours va jusqu'au bout.
        assert client.get("/api/history", headers=ana).json()[0]["cv_filename"] == "CV supprimé"
        session = f"/api/sessions/{started['id']}"
        for _ in range(3):
            assert client.post(f"{session}/messages", json={"content": "J'ai migré un projet React."}, headers=ana).status_code == 200
        assert client.post(f"{session}/end", headers=ana).status_code == 200
        assert client.post(f"{session}/answer-review", headers=ana).status_code == 200
        retry = client.post(f"{session}/retry", headers=ana)
        assert retry.status_code == 400 and "supprimé le CV" in retry.json()["detail"]
        assert client.post("/api/match", json=ids, headers=ana).status_code == 404

        assert upload("cv.pdf").json()["id"] != first["id"] and len(cvs()) == 1
        unused = cvs()[0]["id"]
        assert client.delete(f"/api/cv/{unused}", headers=ana).status_code == 204
        with SessionLocal() as db:
            assert db.get(CV, unused) is None
        print("CV enregistres OK")

    print("\nIMPORT TEST OK")


if __name__ == "__main__":
    main()

import logging

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import Base, engine
from app.llm.errors import LLMError
from app.models import PERSONAS
from app.routers import auth, cv, dashboard, demo, history, match, offers, sessions, voice

logger = logging.getLogger(__name__)

settings = get_settings()

app = FastAPI(title="API de L'entrevue", description="Coach d'entretien IA — backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_methods=["*"],
    allow_headers=["*"],
)


# Sans ces deux gestionnaires, l'erreur sortirait du middleware CORS : le navigateur bloquerait
# la reponse et le site n'afficherait que « Failed to fetch ».
@app.exception_handler(LLMError)
def llm_error(request: Request, exc: LLMError):
    return JSONResponse({"detail": str(exc)}, status_code=503)


@app.exception_handler(httpx.HTTPError)
def provider_http_error(request: Request, exc: httpx.HTTPError):
    """Ollama et OpenAI sont appeles directement avec httpx."""
    logger.error("Appel au fournisseur d'IA en echec : %s", exc)
    return JSONResponse(
        {"detail": f"Le fournisseur d'IA ({settings.llm_provider}) ne répond pas correctement. Réessaie dans quelques minutes."},
        status_code=503,
    )


@app.on_event("startup")
def on_startup():
    # Pour un vrai projet en production on utiliserait Alembic pour les migrations ;
    # create_all suffit largement pour ce projet local / portfolio.
    Base.metadata.create_all(bind=engine)


@app.get("/api/health")
def health():
    return {"status": "ok", "llm_provider": settings.llm_provider}


@app.get("/api/personas")
def list_personas():
    """"retired" : a ne plus proposer, mais encore utile pour afficher d'anciens entretiens."""
    return [{"id": pid, "retired": False, **meta} for pid, meta in PERSONAS.items()]


app.include_router(auth.router)
app.include_router(cv.router)
app.include_router(offers.router)
app.include_router(match.router)
app.include_router(sessions.router)
app.include_router(history.router)
app.include_router(dashboard.router)
app.include_router(voice.router)
app.include_router(demo.router)

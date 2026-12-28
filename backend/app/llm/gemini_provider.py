"""Fournisseur LLM utilisant l'API Gemini "standard" (generation de texte, pas la voix).

Contrairement au fournisseur `mock` (heuristiques de mots-cles, voir mock_provider.py,
biaisees vers le developpement web), celui-ci appelle un vrai modele de langage : il
comprend le CV/l'offre quel que soit le domaine (data, marketing, mecanique...) plutot
que de chercher des mots dans une liste fixe.

Reutilise le SDK `google-genai` deja present dans requirements.txt pour le mode vocal
(app/services/voice_service.py), mais via ses methodes de generation de texte "classiques"
(`Models.generate_content` / `Models.embed_content`), pas l'API Live voix-a-voix.
"""

import logging
import random
import time

import httpx
from google import genai
from google.genai import errors, types

from app.interview_options import InterviewSettings, Language
from app.llm import prompts
from app.llm.base import (
    AnsweredQuestion,
    CVStructured,
    EmbeddingProvider,
    ImprovedAnswer,
    InterviewContext,
    LLMProvider,
    MatchResult,
    OfferStructured,
    SummaryResult,
)
from app.llm.errors import LLMError
from app.llm.json_utils import parse_json_response

logger = logging.getLogger(__name__)

# Pannes passageres cote Google. Le 429 (quota) n'y est pas : attendre quelques secondes n'y
# change rien, et chaque nouvel essai compterait dans le quota.
RETRYABLE_CODES = {500, 502, 503}
RETRY_DELAYS = (1, 2, 4, 8)  # secondes d'attente avant chaque nouvel essai
TIMEOUT_MS = 60_000


def _make_client(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_MS))


def _explain(exc: Exception) -> str:
    if isinstance(exc, httpx.TimeoutException):
        return "Gemini met trop de temps à répondre. Réessaie dans quelques minutes."
    if isinstance(exc, httpx.HTTPError):
        return "Impossible de joindre Gemini. Vérifie ta connexion internet, puis réessaie."
    if exc.code == 429:
        return (
            "La limite d'utilisation de ta clé Gemini est atteinte. Réessaie dans une minute ; "
            "si ça continue, c'est sans doute la limite du jour, et il faudra attendre demain."
        )
    if exc.code in (401, 403) or "api key" in (exc.message or "").lower():
        return "Gemini refuse la clé API. Vérifie GEMINI_API_KEY dans backend/.env, puis relance le backend."
    if exc.code == 404:
        return (
            "Le modèle Gemini demandé n'existe pas ou plus. Vérifie GEMINI_TEXT_MODEL et "
            "GEMINI_EMBED_MODEL dans backend/.env, puis relance le backend."
        )
    if exc.code >= 500:
        return "Gemini est surchargé en ce moment. Réessaie dans quelques minutes."
    return "Gemini a refusé la demande. Le détail est affiché dans le terminal du backend."


def _call(method, **kwargs):
    """Appelle Gemini, en reessayant pendant une quinzaine de secondes si la panne est passagere."""
    for delay in (*RETRY_DELAYS, None):
        try:
            return method(**kwargs)
        except (errors.APIError, httpx.HTTPError) as exc:
            if isinstance(exc, errors.APIError):
                retryable = exc.code in RETRYABLE_CODES
            else:
                retryable = not isinstance(exc, httpx.TimeoutException)  # deja attendu TIMEOUT_MS
            if delay is None or not retryable:
                logger.error("Appel a Gemini en echec : %s", exc)
                raise LLMError(_explain(exc)) from exc
            logger.warning("Gemini indisponible, nouvel essai dans environ %s s : %s", delay, exc)
            # Un peu de hasard pour ne pas reessayer en meme temps que tout le monde.
            time.sleep(delay + random.uniform(0, 0.5))


class GeminiLLMProvider(LLMProvider):
    def __init__(self, api_key: str, model: str):
        self.client = _make_client(api_key)
        self.model = model

    def _generate(self, system: str, user: str, json_mode: bool = False) -> str:
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json" if json_mode else None,
        )
        resp = _call(self.client.models.generate_content, model=self.model, contents=user, config=config)
        if not (resp.text or "").strip():
            raise LLMError("Gemini a renvoyé une réponse vide. Réessaie.")
        return resp.text

    def _generate_json(self, system: str, user: str) -> dict:
        text = self._generate(system, user, json_mode=True)
        return parse_json_response(text)

    def extract_cv_structured(self, raw_text: str) -> CVStructured:
        data = self._generate_json(prompts.EXTRACT_CV, raw_text[:6000])
        return {
            "skills": prompts.clean_list(data.get("skills")),
            "experiences": prompts.clean_list(data.get("experiences")),
        }

    def extract_offer_structured(self, raw_text: str) -> OfferStructured:
        data = self._generate_json(prompts.EXTRACT_OFFER, raw_text[:6000])
        return {
            "title": data.get("title") or "Poste",
            "company": data.get("company") or "Entreprise",
            "seniority": data.get("seniority") or "Non precise",
            "required_skills": prompts.clean_list(data.get("required_skills")),
        }

    def analyze_match(self, skills: list[str], cv_text: str, offer_text: str, job_title: str) -> MatchResult:
        data = self._generate_json(prompts.MATCH, prompts.match_input(skills, cv_text, offer_text, job_title))
        return prompts.parse_match(data, len(skills))

    def generate_question(
        self,
        persona_name: str,
        persona_tag: str,
        skill: str,
        cv_context: str,
        job_title: str,
        is_opening: bool,
        is_closing: bool,
        context: InterviewContext,
    ) -> str:
        system, user = prompts.question_prompt(
            persona_name, persona_tag, skill, cv_context, job_title, is_opening, is_closing, context
        )
        return self._generate(system, user).strip()

    def generate_followup(
        self,
        persona_name: str,
        skill: str,
        previous_question: str,
        answer: str,
        job_title: str,
        context: InterviewContext,
    ) -> str:
        system, user = prompts.followup_prompt(persona_name, skill, previous_question, answer, job_title, context)
        return self._generate(system, user).strip()

    def follow_up_if_vague(
        self,
        persona_name: str,
        skill: str,
        previous_question: str,
        answer: str,
        job_title: str,
        context: InterviewContext,
    ) -> str:
        system, user = prompts.vague_check_prompt(persona_name, skill, previous_question, answer, job_title, context)
        return prompts.parse_vague_check(self._generate_json(system, user))

    def generate_summary(
        self,
        transcript: list[dict],
        job_title: str,
        required_skills: list[str],
        settings: InterviewSettings | None = None,
    ) -> SummaryResult:
        transcript_text = "\n".join(f"{m['role']}: {m['content']}" for m in transcript)
        data = self._generate_json(
            "Tu es coach d'entretien. A partir du transcript fourni, renvoie un JSON avec les cles "
            '"overall_comment" (2-3 phrases), "strengths" (liste de 2-3 points forts precis), '
            '"improvements" (liste de 2-3 points a travailler precis), "criteria" (liste de 3 objets '
            f'{{"label", "value"}} avec value entre 0 et 100, et pour label exactement : {prompts.CRITERIA_LIST}) et "score" (entier 0-100, moyenne ponderee).',
            f"{prompts.summary_note(settings)}Poste : {job_title}\nCompetences attendues : {', '.join(required_skills)}\n\nTranscript :\n{transcript_text}",
        )
        return {
            "overall_comment": data.get("overall_comment", ""),
            "strengths": data.get("strengths", []),
            "improvements": data.get("improvements", []),
            "criteria": data.get("criteria", []),
            "score": int(data.get("score", 0)),
        }

    def improve_answers(
        self, questions: list[AnsweredQuestion], cv_text: str, job_title: str, language: Language = "fr"
    ) -> list[ImprovedAnswer]:
        data = self._generate_json(prompts.improve_system(language), prompts.improve_input(questions, cv_text, job_title))
        return prompts.parse_improved(data, len(questions))


class GeminiEmbeddingProvider(EmbeddingProvider):
    def __init__(self, api_key: str, model: str):
        self.client = _make_client(api_key)
        self.model = model

    def embed(self, text: str) -> list[float]:
        resp = _call(self.client.models.embed_content, model=self.model, contents=text)
        return list(resp.embeddings[0].values)

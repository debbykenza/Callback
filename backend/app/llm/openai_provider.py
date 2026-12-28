"""Fournisseur LLM utilisant l'API OpenAI (necessite OPENAI_API_KEY, facture a l'usage).

Utilise httpx directement (pas de dependance au SDK openai) pour rester leger.
"""

import httpx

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
from app.llm.json_utils import parse_json_response

API_BASE = "https://api.openai.com/v1"


class OpenAILLMProvider(LLMProvider):
    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def _chat(self, system: str, user: str, json_mode: bool = False) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        resp = httpx.post(f"{API_BASE}/chat/completions", json=payload, headers=self._headers(), timeout=60)
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def _chat_json(self, system: str, user: str) -> dict:
        text = self._chat(system, user, json_mode=True)
        return parse_json_response(text)

    def extract_cv_structured(self, raw_text: str) -> CVStructured:
        data = self._chat_json(prompts.EXTRACT_CV, raw_text[:6000])
        return {
            "skills": prompts.clean_list(data.get("skills")),
            "experiences": prompts.clean_list(data.get("experiences")),
        }

    def extract_offer_structured(self, raw_text: str) -> OfferStructured:
        data = self._chat_json(prompts.EXTRACT_OFFER, raw_text[:6000])
        return {
            "title": data.get("title") or "Poste",
            "company": data.get("company") or "Entreprise",
            "seniority": data.get("seniority") or "Non precise",
            "required_skills": prompts.clean_list(data.get("required_skills")),
        }

    def analyze_match(self, skills: list[str], cv_text: str, offer_text: str, job_title: str) -> MatchResult:
        data = self._chat_json(prompts.MATCH, prompts.match_input(skills, cv_text, offer_text, job_title))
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
        return self._chat(system, user).strip()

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
        return self._chat(system, user).strip()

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
        return prompts.parse_vague_check(self._chat_json(system, user))

    def generate_summary(
        self,
        transcript: list[dict],
        job_title: str,
        required_skills: list[str],
        settings: InterviewSettings | None = None,
    ) -> SummaryResult:
        transcript_text = "\n".join(f"{m['role']}: {m['content']}" for m in transcript)
        data = self._chat_json(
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
        data = self._chat_json(prompts.improve_system(language), prompts.improve_input(questions, cv_text, job_title))
        return prompts.parse_improved(data, len(questions))


class OpenAIEmbeddingProvider(EmbeddingProvider):
    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    def embed(self, text: str) -> list[float]:
        resp = httpx.post(
            f"{API_BASE}/embeddings",
            json={"model": self.model, "input": text},
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["data"][0]["embedding"]

from abc import ABC, abstractmethod
from typing import Literal, NotRequired, TypedDict

from app.interview_options import InterviewSettings, Language


class CVStructured(TypedDict):
    skills: list[str]
    experiences: list[str]


class OfferStructured(TypedDict):
    title: str
    company: str
    seniority: str
    required_skills: list[str]


class PanelMember(TypedDict):
    id: str
    name: str
    tag: str
    title: str


class Opinion(TypedDict):
    persona: str
    score: int
    quote: str
    liked: str
    missed: str
    criteria: list[dict]


class SummaryResult(TypedDict):
    overall_comment: str
    strengths: list[str]
    improvements: list[str]
    criteria: list[dict]
    score: int
    opinions: NotRequired[list[Opinion]]  # un par recruteur, si `panel` est fourni
    highlight: NotRequired[str]  # ce qui a departage le jury, ou la reponse a retravailler


class Exchange(TypedDict):
    question: str
    answer: str


class AnsweredQuestion(Exchange):
    """Une question, la reponse donnee, et les relances eventuelles avec leur reponse."""

    followups: list[Exchange]


class ImprovedAnswer(TypedDict):
    improved: str
    advice: str


class SkillMatch(TypedDict):
    status: Literal["covered", "partial", "missing"]
    evidence: str  # passage du CV, recopie tel quel
    advice: str


class LikelyQuestion(TypedDict):
    question: str
    advice: str


class MatchResult(TypedDict):
    skills: list[SkillMatch | None]  # dans l'ordre demande ; None si le modele en a oublie une
    questions: list[LikelyQuestion]


class AnswerCheck(TypedDict):
    """Lecture d'un message du candidat. Avec `only_question`, `followup` repose la question en cours.

    A l'etape QUESTIONS, `followup` demande s'il a une autre question ; quand il n'en a plus,
    `only_question` est faux et `reply` est l'au revoir ("" : un au revoir tout pret est utilise)."""

    only_question: bool  # il interroge le recruteur sans repondre a la question posee
    reply: str  # reponse du recruteur a la question du candidat ; "" s'il n'en pose pas
    followup: str  # relance ; "" si la reponse est assez concrete


class Colleague(TypedDict):
    name: str
    title: str


class InterviewContext(TypedDict):
    """Tout ce qu'un recruteur aurait sous les yeux au moment de poser sa question."""

    company: str
    seniority: str
    offer_text: str
    cv_text: str
    # [{"role": "assistant" | "user", "content": "..."}], du plus ancien au plus recent. Devant un
    # jury, "speaker" est le prenom du recruteur qui a parle.
    history: list[dict]
    settings: NotRequired[InterviewSettings]  # DEFAULT_SETTINGS si absent (demo)
    # Les autres membres du jury, en commencant par celui qui a pose la derniere question.
    colleagues: NotRequired[list[Colleague]]
    reply: NotRequired[str]  # ce que le recruteur vient de repondre a une question du candidat


class LLMProvider(ABC):
    """Interface commune a tous les fournisseurs de langage (mock, Ollama, OpenAI...).

    Chaque implementation encapsule sa propre facon d'appeler le modele ; le reste de
    l'application ne connait jamais le fournisseur concret (voir app/llm/factory.py).
    """

    @abstractmethod
    def extract_cv_structured(self, raw_text: str) -> CVStructured:
        """Extrait competences et experiences-cles d'un CV brut (texte issu du PDF)."""

    @abstractmethod
    def extract_offer_structured(self, raw_text: str) -> OfferStructured:
        """Extrait poste / entreprise / seniorite / competences requises d'une offre."""

    @abstractmethod
    def analyze_match(self, skills: list[str], cv_text: str, offer_text: str, job_title: str) -> MatchResult:
        """Compare le CV aux competences de l'offre et prevoit les questions du recruteur."""

    @abstractmethod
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
        """Genere la question d'entretien pour un 'slot' donne, a partir de l'offre, du CV
        (`cv_context` est l'extrait le plus proche de `skill`) et des reponses precedentes."""

    @abstractmethod
    def generate_followup(
        self,
        persona_name: str,
        skill: str,
        previous_question: str,
        answer: str,
        job_title: str,
        context: InterviewContext,
    ) -> str:
        """Genere une relance a partir de la reponse trop vague que le candidat vient de donner."""

    @abstractmethod
    def check_answer(
        self,
        persona_name: str,
        skill: str,
        previous_question: str,
        answer: str,
        job_title: str,
        context: InterviewContext,
        can_follow_up: bool,
    ) -> AnswerCheck:
        """En un seul appel : repond a la question que le candidat pose peut-etre, juge sa reponse
        et, si `can_follow_up`, redige la relance quand elle est trop vague."""

    @abstractmethod
    def generate_summary(
        self,
        transcript: list[dict],
        job_title: str,
        required_skills: list[str],
        settings: InterviewSettings | None = None,
        panel: list[PanelMember] | None = None,
    ) -> SummaryResult:
        """Genere la fiche recapitulative (points forts / a travailler / criteres notes), avec
        l'avis de chaque recruteur de `panel`."""

    @abstractmethod
    def improve_answers(
        self, questions: list[AnsweredQuestion], cv_text: str, job_title: str, language: Language = "fr"
    ) -> list[ImprovedAnswer]:
        """Propose une version plus convaincante de chaque reponse, dans le meme ordre, sans
        ajouter de fait absent du CV et des reponses (ce qui manque reste entre crochets)."""


class EmbeddingProvider(ABC):
    # False si la proximite entre deux vecteurs ne dit rien du sens (fournisseur mock).
    semantic: bool = True

    @abstractmethod
    def embed(self, text: str) -> list[float]:
        """Renvoie le vecteur d'embedding d'un texte."""

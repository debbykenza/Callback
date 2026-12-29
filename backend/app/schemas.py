from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.interview_options import Difficulty, Duration, Focus, Language


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    name: str = ""


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    name: str

    model_config = {"from_attributes": True}


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ForgotPasswordOut(BaseModel):
    email_enabled: bool


class ResetPasswordIn(BaseModel):
    token: str
    password: str = Field(min_length=8)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)


class DeleteAccountIn(BaseModel):
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CVOut(BaseModel):
    id: str
    filename: str
    structured: dict
    created_at: datetime

    model_config = {"from_attributes": True}


class JobOfferIn(BaseModel):
    raw_text: str


class OfferLinkIn(BaseModel):
    url: str = Field(min_length=4, max_length=2000)


class OfferTextOut(BaseModel):
    text: str


class JobOfferOut(BaseModel):
    id: str
    title: str
    company: str
    seniority: str
    required_skills: list[str]

    model_config = {"from_attributes": True}


class MatchIn(BaseModel):
    cv_id: str
    job_offer_id: str


class SkillMatchOut(BaseModel):
    skill: str
    status: Literal["covered", "partial", "missing"]
    evidence: str
    advice: str


class LikelyQuestionOut(BaseModel):
    question: str
    advice: str


class MatchOut(BaseModel):
    skills: list[SkillMatchOut]
    questions: list[LikelyQuestionOut]

    model_config = {"from_attributes": True}


class SettingsModel(BaseModel):
    """Memes valeurs par defaut que DEFAULT_SETTINGS (app/interview_options.py)."""

    duration: Duration = "standard"
    difficulty: Difficulty = "standard"
    focus: Focus = "mixed"
    language: Language = "fr"


class SessionCreateIn(BaseModel):
    cv_id: str
    job_offer_id: str
    personas: list[str]  # un recruteur, ou un jury : le premier ouvre l'entretien
    settings: SettingsModel = SettingsModel()

    @model_validator(mode="before")
    @classmethod
    def _former_fields(cls, data):
        """Une page ouverte avant la mise a jour envoie encore persona et second_persona."""
        if isinstance(data, dict) and "personas" not in data and "persona" in data:
            return {**data, "personas": [p for p in (data["persona"], data.get("second_persona")) if p]}
        return data


class MessageOut(BaseModel):
    role: str
    persona: str | None  # recruteur qui parle ; None pour le candidat
    content: str
    is_followup: bool
    only_asks: bool  # le candidat interroge le recruteur, sans repondre a sa question
    created_at: datetime

    model_config = {"from_attributes": True}


class SessionOut(BaseModel):
    id: str
    persona: str
    personas: list[str]
    job_title: str
    status: str
    step: int
    steps: int
    your_turn: bool  # toutes les questions sont posees : le candidat pose les siennes
    cv_id: str
    job_offer_id: str
    settings: SettingsModel
    messages: list[MessageOut]

    model_config = {"from_attributes": True}


class AnswerIn(BaseModel):
    content: str


class CriterionOut(BaseModel):
    label: str
    value: int


class OpinionOut(BaseModel):
    persona: str
    score: int
    quote: str
    liked: str
    missed: str
    criteria: list[CriterionOut]


class SummaryOut(BaseModel):
    overall_comment: str
    strengths: list[str]
    improvements: list[str]
    criteria: list[CriterionOut]
    score: int
    opinions: list[OpinionOut]
    highlight: str

    model_config = {"from_attributes": True}


class ExchangeOut(BaseModel):
    question: str
    answer: str


class ReviewedAnswerOut(ExchangeOut):
    followups: list[ExchangeOut]
    improved: str
    advice: str


class AnswerReviewOut(BaseModel):
    items: list[ReviewedAnswerOut]

    model_config = {"from_attributes": True}


class HistoryItemOut(BaseModel):
    id: str
    persona: str
    personas: list[str]
    status: str
    started_at: datetime
    job_title: str
    company: str
    cv_filename: str
    settings: SettingsModel
    score: int | None = None


class DashboardSessionOut(BaseModel):
    id: str
    persona: str
    personas: list[str]
    job_title: str
    company: str
    started_at: datetime


class DashboardResultOut(DashboardSessionOut):
    finished_at: datetime
    score: int
    focus: str


class DashboardInProgressOut(DashboardSessionOut):
    step: int
    steps: int
    ready_to_end: bool


class DashboardCriterionOut(BaseModel):
    label: str
    average: int
    count: int
    values: list[float]  # du plus ancien au plus recent


class DashboardSkillOut(BaseModel):
    label: str
    count: int


class DashboardOut(BaseModel):
    finished_count: int
    average_score: int | None
    best_score: int | None
    results: list[DashboardResultOut]
    criteria: list[DashboardCriterionOut]
    criteria_summaries: int
    advice: list[str]
    practice_seconds: int
    answer_count: int
    activity: list[datetime]
    skills: list[DashboardSkillOut]
    in_progress_count: int
    in_progress: list[DashboardInProgressOut]


class DemoPersonaOut(BaseModel):
    id: str
    name: str
    tag: str


class DemoIntroOut(BaseModel):
    persona: DemoPersonaOut
    candidate: str
    job_title: str
    company: str
    cv_text: str
    offer_text: str
    question: str
    example_answer: str
    question_count: int
    max_answer_chars: int


class DemoStartIn(BaseModel):
    content: str


class DemoAnswerIn(BaseModel):
    content: str
    answered: int


class DemoQuestionOut(BaseModel):
    content: str
    is_followup: bool


class DemoSummaryOut(BaseModel):
    ai: bool
    overall_comment: str
    strengths: list[str]
    improvements: list[str]
    criteria: list[CriterionOut]
    score: int | None


class DemoStepOut(BaseModel):
    id: str
    answered: int
    ai: bool
    question: DemoQuestionOut | None
    summary: DemoSummaryOut | None

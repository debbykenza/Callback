import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.interview_options import DEFAULT_SETTINGS, QUESTIONS, InterviewSettings


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String, unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String)
    name: Mapped[str] = mapped_column(String, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class CV(Base):
    __tablename__ = "cvs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    filename: Mapped[str] = mapped_column(String)
    raw_text: Mapped[str] = mapped_column(Text)
    # Competences / experiences extraites par le LLM, ex: {"skills": [...], "experiences": [...]}
    structured: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    chunks: Mapped[list["CVChunk"]] = relationship(back_populates="cv", cascade="all, delete-orphan")


class CVChunk(Base):
    """Un fragment du CV (une experience, un projet) + son embedding, pour la recherche RAG."""

    __tablename__ = "cv_chunks"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    cv_id: Mapped[str] = mapped_column(ForeignKey("cvs.id"))
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list] = mapped_column(JSON)  # liste de floats

    cv: Mapped["CV"] = relationship(back_populates="chunks")


class JobOffer(Base):
    __tablename__ = "job_offers"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    raw_text: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(String, default="")
    company: Mapped[str] = mapped_column(String, default="")
    seniority: Mapped[str] = mapped_column(String, default="")
    # Liste de competences-cles extraites de l'offre, ex: ["React", "FastAPI", "PostgreSQL"]
    required_skills: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


# "retired" : n'est plus propose, mais les anciens entretiens l'utilisent encore.
PERSONAS = {
    "claire": {"name": "Claire", "tag": "Bienveillante, structurée", "title": "Ressources humaines"},
    "marc": {"name": "Marc", "tag": "Direct, technique", "title": "Responsable technique"},
    "lea": {"name": "Léa", "tag": "Style RH, comportemental", "title": "Chargée de recrutement"},
    "jade": {"name": "Jade", "tag": "Startup, décontractée", "title": "Cofondatrice"},
    "hugo": {"name": "Hugo", "tag": "Startup, décontracté", "title": "Cofondateur", "retired": True},
}


# Il faut au moins une question par membre : l'entretien le plus court en a quatre.
MAX_RECRUITERS = 4


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    cv_id: Mapped[str] = mapped_column(ForeignKey("cvs.id"))
    job_offer_id: Mapped[str] = mapped_column(ForeignKey("job_offers.id"))
    persona: Mapped[str] = mapped_column(String)

    status: Mapped[str] = mapped_column(String, default="active")  # active | ready_to_end | ended

    # Sequence des "slots" de question (competence visee pour chaque tour), decidee a la creation
    slots: Mapped[list] = mapped_column(JSON, default=list)
    current_slot_index: Mapped[int] = mapped_column(Integer, default=0)
    awaiting_followup: Mapped[bool] = mapped_column(Boolean, default=False)

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    cv: Mapped["CV"] = relationship()
    job_offer: Mapped["JobOffer"] = relationship()
    messages: Mapped[list["Message"]] = relationship(back_populates="session", cascade="all, delete-orphan", order_by="Message.created_at")
    summary: Mapped["InterviewSummary | None"] = relationship(back_populates="session", cascade="all, delete-orphan", uselist=False)
    answer_review: Mapped["AnswerReview | None"] = relationship(back_populates="session", cascade="all, delete-orphan", uselist=False)
    settings_row: Mapped["SessionSettings | None"] = relationship(cascade="all, delete-orphan", uselist=False)
    jury_row: Mapped["SessionJury | None"] = relationship(cascade="all, delete-orphan", uselist=False)

    @property
    def settings(self) -> InterviewSettings:
        row = self.settings_row
        return {key: getattr(row, key) for key in DEFAULT_SETTINGS} if row else {**DEFAULT_SETTINGS}

    @property
    def personas(self) -> list[str]:
        """Un recruteur, ou les membres du jury dans l'ordre de parole : le premier ouvre l'entretien."""
        return [self.persona, *self.jury_row.others.split(",")] if self.jury_row else [self.persona]

    @property
    def job_title(self) -> str:
        return self.job_offer.title

    @property
    def step(self) -> int:
        """Numero de la question en cours, a partir de 1."""
        return min(self.current_slot_index + 1, self.steps)

    @property
    def steps(self) -> int:
        return len(self.slots) - (QUESTIONS in self.slots)

    @property
    def your_turn(self) -> bool:
        """Le recruteur a fini : c'est au candidat de poser ses questions."""
        return QUESTIONS in self.slots[: self.current_slot_index + 1]


class SessionSettings(Base):
    """Reglages d'un entretien. Table a part : create_all n'ajoute pas de colonne a une base
    existante. Un entretien plus ancien n'a pas de ligne ici et suit DEFAULT_SETTINGS."""

    __tablename__ = "session_settings"

    session_id: Mapped[str] = mapped_column(ForeignKey("interview_sessions.id"), primary_key=True)
    duration: Mapped[str] = mapped_column(String)
    difficulty: Mapped[str] = mapped_column(String)
    focus: Mapped[str] = mapped_column(String)
    language: Mapped[str] = mapped_column(String)


class SessionJury(Base):
    """Les autres recruteurs d'un entretien devant un jury ; pas de ligne pour un entretien a un seul
    recruteur. Table a part pour la meme raison que SessionSettings."""

    __tablename__ = "session_juries"

    session_id: Mapped[str] = mapped_column(ForeignKey("interview_sessions.id"), primary_key=True)
    # « marc » ou « marc,lea ». La colonne garde le nom qu'elle avait quand un jury comptait deux
    # personnes : create_all ne renomme rien dans une base existante.
    others: Mapped[str] = mapped_column("second_persona", String)


class CVOfferMatch(Base):
    """Comparaison d'un CV et d'une offre, calculee une fois puis reutilisee."""

    __tablename__ = "cv_offer_matches"
    __table_args__ = (UniqueConstraint("cv_id", "job_offer_id"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    cv_id: Mapped[str] = mapped_column(ForeignKey("cvs.id"))
    job_offer_id: Mapped[str] = mapped_column(ForeignKey("job_offers.id"))
    # [{"skill": ..., "status": "covered" | "partial" | "missing", "evidence": ..., "advice": ...}]
    skills: Mapped[list] = mapped_column(JSON, default=list)
    # [{"question": ..., "advice": ...}]
    questions: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("interview_sessions.id"))
    role: Mapped[str] = mapped_column(String)  # assistant | user
    content: Mapped[str] = mapped_column(Text)
    is_followup: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    session: Mapped["InterviewSession"] = relationship(back_populates="messages")
    speaker_row: Mapped["MessageSpeaker | None"] = relationship(cascade="all, delete-orphan", uselist=False, lazy="joined")
    question_row: Mapped["CandidateQuestion | None"] = relationship(
        cascade="all, delete-orphan", uselist=False, lazy="joined"
    )

    @property
    def only_asks(self) -> bool:
        """Vrai si le candidat a seulement pose une question au recruteur, sans repondre a la sienne."""
        return self.question_row is not None

    @property
    def persona(self) -> str | None:
        """Recruteur qui parle ; None pour le candidat."""
        if self.role != "assistant":
            return None
        return self.speaker_row.persona if self.speaker_row else self.session.persona


class MessageSpeaker(Base):
    """Membre du jury qui a dit un message. Sans ligne, c'est le recruteur de l'entretien."""

    __tablename__ = "message_speakers"

    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id"), primary_key=True)
    persona: Mapped[str] = mapped_column(String)


class CandidateQuestion(Base):
    """Marque un message ou le candidat interroge le recruteur : ce n'est pas une reponse a juger."""

    __tablename__ = "candidate_questions"

    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id"), primary_key=True)


class InterviewSummary(Base):
    __tablename__ = "interview_summaries"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("interview_sessions.id"), unique=True)
    overall_comment: Mapped[str] = mapped_column(Text)
    strengths: Mapped[list] = mapped_column(JSON, default=list)
    improvements: Mapped[list] = mapped_column(JSON, default=list)
    # [{"label": "Clarte technique", "value": 82}, ...]
    criteria: Mapped[list] = mapped_column(JSON, default=list)
    score: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    session: Mapped["InterviewSession"] = relationship(back_populates="summary")
    opinions_row: Mapped["SummaryOpinions | None"] = relationship(cascade="all, delete-orphan", uselist=False)

    @property
    def opinions(self) -> list[dict]:
        return self.opinions_row.items if self.opinions_row else []

    @property
    def highlight(self) -> str:
        return self.opinions_row.highlight if self.opinions_row else ""


class SummaryOpinions(Base):
    """Avis de chaque recruteur sur l'entretien. Les fiches plus anciennes n'en ont pas."""

    __tablename__ = "summary_opinions"

    summary_id: Mapped[str] = mapped_column(ForeignKey("interview_summaries.id"), primary_key=True)
    # [{"persona": ..., "score": ..., "quote": ..., "liked": ..., "missed": ..., "criteria": [{"label", "value"}]}]
    items: Mapped[list] = mapped_column(JSON, default=list)
    # Jury : ce qui a departage les deux recruteurs. Un seul recruteur : la reponse a retravailler.
    highlight: Mapped[str] = mapped_column(Text, default="")


class AnswerReview(Base):
    """Versions ameliorees des reponses d'un entretien, generees a la premiere consultation.

    Table a part, et non colonne de InterviewSummary : create_all cree les tables manquantes
    mais n'ajoute pas de colonne a une base existante."""

    __tablename__ = "answer_reviews"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("interview_sessions.id"), unique=True)
    # [{"question": ..., "answer": ..., "followups": [{"question", "answer"}], "improved": ..., "advice": ...}]
    items: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    session: Mapped["InterviewSession"] = relationship(back_populates="answer_review")


class DemoSession(Base):
    """Demo sans compte (voir demo_service.py). Les reponses sont effacees avec la fiche, la ligne apres 24 h."""

    __tablename__ = "demo_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    visitor_hash: Mapped[str] = mapped_column(String, index=True)
    used_ai: Mapped[bool] = mapped_column(Boolean, default=False)  # compte dans la limite du jour
    ai_active: Mapped[bool] = mapped_column(Boolean, default=False)  # False des que l'IA tombe en panne
    messages: Mapped[list] = mapped_column(JSON, default=list)
    answered: Mapped[int] = mapped_column(Integer, default=0)
    waiting_answer: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)

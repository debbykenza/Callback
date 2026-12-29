from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.llm.factory import get_llm_provider
from app.models import PERSONAS, InterviewSession, InterviewSummary, JobOffer, SummaryOpinions
from app.services.interview_service import history_of


def generate_summary(db: Session, session: InterviewSession) -> InterviewSummary:
    if session.summary is not None:
        return session.summary

    job_offer = db.get(JobOffer, session.job_offer_id)
    panel = [{"id": pid, **PERSONAS[pid]} for pid in session.personas]

    llm = get_llm_provider()
    result = llm.generate_summary(
        history_of(session), job_offer.title, job_offer.required_skills, session.settings, panel
    )
    opinions = result.get("opinions") or []
    if len(opinions) > 1:
        # La note du jury est la moyenne de ses membres : la fiche les affiche cote a cote.
        result["score"] = round(sum(o["score"] for o in opinions) / len(opinions))

    summary = InterviewSummary(
        session_id=session.id,
        overall_comment=result["overall_comment"],
        strengths=result["strengths"],
        improvements=result["improvements"],
        criteria=result["criteria"],
        score=result.get("score") or (
            round(sum(c["value"] for c in result["criteria"]) / len(result["criteria"])) if result["criteria"] else 0
        ),
    )
    if len(opinions) == 1:
        opinions[0]["score"] = summary.score
    if opinions:
        summary.opinions_row = SummaryOpinions(items=opinions, highlight=result.get("highlight", ""))
    db.add(summary)
    session.status = "ended"
    session.ended_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(summary)
    return summary

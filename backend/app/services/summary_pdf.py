"""Fiche recapitulative en PDF (reportlab) : bilan, notes, puis chaque reponse avec sa version
amelioree si elle a deja ete generee."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import CondPageBreak, Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.interview_options import settings_label
from app.llm.text_match import join_names
from app.models import PERSONAS, InterviewSession
from app.services.answer_review_service import pair_questions

MARGIN = 18 * mm
WIDTH = A4[0] - 2 * MARGIN
FRAME_PADDING = 6  # marge interieure que SimpleDocTemplate ajoute autour du contenu
DARK, TEAL, TEXT, MUTED = (HexColor(c) for c in ("#0b3d3a", "#0d9488", "#334f4b", "#5b7d78"))
TRACK, TINT, LINE, ORANGE = (HexColor(c) for c in ("#e6f1ef", "#f0fdfa", "#dde9e7", "#8a4415"))

BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=10, leading=14.5, textColor=TEXT)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=9, leading=12.5, textColor=MUTED)
TITLE = ParagraphStyle("title", parent=BODY, fontName="Helvetica-Bold", fontSize=19, leading=24, textColor=DARK)
SCORE = ParagraphStyle("score", parent=TITLE, fontSize=24, leading=28, alignment=TA_RIGHT)
HEADING = ParagraphStyle("heading", parent=TITLE, fontSize=13, leading=17, spaceBefore=16, spaceAfter=7)
GOOD = ParagraphStyle("good", parent=HEADING, fontSize=10.5, leading=14, spaceBefore=0, spaceAfter=3, textColor=TEAL)
TODO = ParagraphStyle("todo", parent=GOOD, textColor=ORANGE)
QUESTION = ParagraphStyle("question", parent=BODY, fontName="Helvetica-Bold", textColor=DARK, spaceBefore=12, spaceAfter=5)
LABEL = ParagraphStyle("label", parent=SMALL, fontName="Helvetica-Bold", spaceBefore=3, spaceAfter=1)
IMPROVED = ParagraphStyle(
    "improved", parent=BODY, backColor=TINT, borderColor=TEAL, borderWidth=0.5, borderPadding=7,
    leftIndent=8, rightIndent=8, spaceBefore=10, spaceAfter=11,
)

# Les polices standard du PDF couvrent le francais, mais pas ces signes que les modeles ecrivent souvent.
_REPLACEMENTS = str.maketrans({
    "\u202f": "\u00a0", "\u2009": " ", "\u2011": "-", "\u2212": "-", "\u2192": "->",
    "\u2264": "<=", "\u2265": ">=", "\u2248": "~", "\u2032": "'",
})


def _text(value) -> str:
    """Texte pret pour Paragraph, qui interprete les balises : tout est echappe."""
    text = str(value or "").translate(_REPLACEMENTS).encode("cp1252", "ignore").decode("cp1252")
    return escape(text).replace("\n", "<br/>")


class _Bar(Flowable):
    def __init__(self, value, width: float):
        super().__init__()
        self.width, self.height = width, 5
        self.ratio = max(0.0, min(1.0, value / 100))

    def draw(self):
        self.canv.setFillColor(TRACK)
        self.canv.roundRect(0, 0, self.width, self.height, 2.5, stroke=0, fill=1)
        if self.ratio > 0.03:
            self.canv.setFillColor(TEAL)
            self.canv.roundRect(0, 0, self.width * self.ratio, self.height, 2.5, stroke=0, fill=1)


def _table(rows: list, widths: list[float], *extra) -> Table:
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]
    return Table(rows, colWidths=widths, style=TableStyle([*style, *extra]))


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(MARGIN, 10 * mm, "L'entrevue - entretien simulé, notes données par une IA à titre indicatif")
    canvas.drawRightString(A4[0] - MARGIN, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_summary_pdf(session: InterviewSession) -> bytes:
    summary, offer = session.summary, session.job_offer
    recruiters = join_names([PERSONAS.get(p, {}).get("name", p) for p in session.personas])
    details = " · ".join(
        _text(part) for part in (offer.company, f"avec {recruiters}", session.started_at.strftime("%d/%m/%Y"), settings_label(session.settings)) if part
    )
    story = [
        _table(
            [[
                [Paragraph("Fiche récapitulative", SMALL), Paragraph(_text(offer.title), TITLE), Paragraph(details, SMALL)],
                Paragraph(f'{summary.score}<font size="11">/100</font>', SCORE),
            ]],
            [WIDTH - 32 * mm, 32 * mm],
            ("LINEBELOW", (0, 0), (-1, 0), 0.75, LINE),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 10),
        ),
        Spacer(1, 10),
        Paragraph(_text(summary.overall_comment), BODY),
        Spacer(1, 12),
    ]
    for opinion in summary.opinions:
        persona = PERSONAS[opinion["persona"]]
        story += [
            CondPageBreak(35 * mm),
            Paragraph(f"{_text(persona['name'])}, {_text(persona['title'].lower())} : {opinion['score']}/100", GOOD),
            Paragraph(f"« {_text(opinion['quote'])} »", BODY),
        ]
        for label, key in (("Ce qui a plu", "liked"), ("Ce qui a manqué", "missed")):
            if opinion[key]:
                story.append(Paragraph(f"<b>{label} :</b> {_text(opinion[key])}", BODY))
        story.append(Spacer(1, 10))
    if summary.highlight:
        title = "Ce qui les a départagés" if len(summary.opinions) > 1 else "La réponse à retravailler"
        story += [Paragraph(title, TODO), Paragraph(_text(summary.highlight), BODY), Spacer(1, 12)]
    for title, style, points in (
        ("Points forts", GOOD, summary.strengths),
        ("À travailler", TODO, summary.improvements),
    ):
        if points:
            story.append(Paragraph(title, style))
            bullet = ParagraphStyle("bullet", parent=BODY, leftIndent=11, bulletIndent=1, spaceAfter=3)
            story += [Paragraph(_text(p), bullet, bulletText="•") for p in points]
            story.append(Spacer(1, 8))

    if summary.criteria:
        story += [CondPageBreak(35 * mm), Paragraph("Évaluation par critère", HEADING)]
        rows = [
            [Paragraph(_text(c["label"]), BODY), _Bar(c["value"], 80 * mm), Paragraph(f"{c['value']}/100", BODY)]
            for c in summary.criteria
        ]
        story.append(_table(rows, [WIDTH - 104 * mm, 86 * mm, 18 * mm], ("VALIGN", (0, 0), (-1, -1), "MIDDLE")))

    review = session.answer_review
    items = review.items if review else pair_questions(session.messages)
    if items:
        story += [CondPageBreak(60 * mm), Paragraph("Tes réponses, question par question", HEADING)]
        if review:
            story.append(Paragraph(
                "Les versions améliorées s'appuient sur ton CV et tes réponses. Complète les passages entre "
                "crochets et vérifie que tout est exact avant de t'en servir.", SMALL,
            ))
    for number, item in enumerate(items, start=1):
        story += [
            CondPageBreak(35 * mm),
            Paragraph(f"{number}. {_text(item['question'])}", QUESTION),
            Paragraph("Ta réponse", LABEL),
            Paragraph(_text(item["answer"]), BODY),
        ]
        for followup in item["followups"]:
            story += [
                Paragraph(f"Relance : {_text(followup['question'])}", LABEL),
                Paragraph(_text(followup["answer"]), BODY),
            ]
        if item.get("improved"):
            story += [
                CondPageBreak(30 * mm),
                Paragraph("Version plus convaincante", LABEL),
                Paragraph(_text(item["improved"]), IMPROVED),
            ]
            if item["advice"]:
                story.append(Paragraph(f"Conseil : {_text(item['advice'])}", SMALL))

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=MARGIN - FRAME_PADDING, rightMargin=MARGIN - FRAME_PADDING, topMargin=16 * mm, bottomMargin=18 * mm,
        title=f"Fiche récapitulative - {offer.title}", author="L'entrevue",
    )
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()

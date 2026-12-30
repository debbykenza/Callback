"""Reglages d'un entretien (duree, difficulte, type, langue) et ce qu'ils changent.

Un entretien cree avant l'ajout des reglages n'en a pas en base : il suit DEFAULT_SETTINGS, qui
reproduit le comportement d'origine."""

from typing import Literal, TypedDict

Duration = Literal["short", "standard", "long"]
Difficulty = Literal["easy", "standard", "hard"]
Focus = Literal["mixed", "hr", "technical", "motivation"]
Language = Literal["fr", "en"]


class InterviewSettings(TypedDict):
    duration: Duration
    difficulty: Difficulty
    focus: Focus
    language: Language


DEFAULT_SETTINGS: InterviewSettings = {
    "duration": "standard",
    "difficulty": "standard",
    "focus": "mixed",
    "language": "fr",
}

# Derniere etape : le candidat pose ses questions au recruteur. Elle ne compte pas comme une question
# de l'entretien, et les entretiens plus anciens ne l'ont pas.
QUESTIONS = "__questions__"

# Nombre de sujets abordes entre la presentation et la question de cloture.
SUBJECT_COUNT = {"short": 2, "standard": 3, "long": 6}
# Dans un entretien mixte long, le reste des sujets est comportemental.
MAX_MIXED_SKILLS = 4
# Relances possibles quand une reponse reste vague.
MAX_FOLLOWUPS = {"easy": 0, "standard": 1, "hard": 2}

# Sujets propres a chaque type d'entretien : libelle -> (question en francais, question en anglais).
# Les questions servent au fournisseur mock ; un vrai modele part du libelle, de l'offre et du CV.
HR_THEMES = {
    "travail en équipe": (
        "Raconte-moi un projet mené à plusieurs : quel était ton rôle, et qu'as-tu apporté au groupe ?",
        "Tell me about a project you worked on with other people. What was your role, and what did you bring to the team?",
    ),
    "organisation et priorités": (
        "Décris une période où tu avais plusieurs urgences en même temps. Comment as-tu choisi tes priorités ?",
        "Describe a time when several things were urgent at once. How did you decide what to do first?",
    ),
    "gestion d'un désaccord": (
        "Parle-moi d'un désaccord avec un collègue ou un responsable. Comment en êtes-vous sortis ?",
        "Tell me about a disagreement with a colleague or a manager. How did you resolve it?",
    ),
    "erreur et remise en question": (
        "Raconte-moi une erreur que tu as faite. Comment l'as-tu réparée, et qu'as-tu changé ensuite ?",
        "Tell me about a mistake you made. How did you fix it, and what did you change afterwards?",
    ),
    "autonomie et initiative": (
        "Donne-moi un exemple d'initiative que tu as prise sans qu'on te le demande. Qu'est-ce que ça a changé ?",
        "Give me an example of something you started without being asked. What difference did it make?",
    ),
    "adaptation au changement": (
        "Raconte-moi un changement imprévu dans ton travail ou tes études. Comment t'es-tu adapté ?",
        "Tell me about an unexpected change at work or in your studies. How did you adapt?",
    ),
}
TECHNICAL_THEMES = {
    "résolution d'un problème difficile": (
        "Quel est le problème le plus difficile que tu aies résolu dans ton métier ? Explique ta démarche étape par étape.",
        "What is the hardest problem you have solved in your field? Walk me through your approach step by step.",
    ),
    "choix d'une méthode ou d'un outil": (
        "Parle-moi d'un choix de méthode ou d'outil que tu as fait. Quelles étaient les autres options ?",
        "Tell me about a method or tool you chose. What were the alternatives?",
    ),
    "contrôle de la qualité de ton travail": (
        "Comment vérifies-tu que ton travail est correct avant de le livrer ? Prends un cas précis.",
        "How do you check that your work is right before you deliver it? Take a specific case.",
    ),
    "explication d'un sujet technique à un non-spécialiste": (
        "Explique-moi un sujet technique de ton métier comme si je n'y connaissais rien.",
        "Explain a technical topic from your field as if I knew nothing about it.",
    ),
    "travail sous contrainte de temps ou de moyens": (
        "Raconte-moi un travail réalisé avec peu de temps ou de moyens. Quels compromis as-tu faits ?",
        "Tell me about work you did with little time or few resources. What trade-offs did you make?",
    ),
    "apprentissage d'une nouvelle compétence": (
        "Quelle est la dernière compétence technique que tu as apprise, et comment l'as-tu mise en pratique ?",
        "What is the last technical skill you learned, and how did you put it into practice?",
    ),
}
MOTIVATION_THEMES = {
    "projet professionnel": (
        "Où veux-tu en être dans trois ans, et en quoi ce poste t'en rapproche-t-il ?",
        "Where do you want to be in three years, and how does this job get you closer?",
    ),
    "connaissance de l'entreprise": (
        "Que sais-tu de notre entreprise, et qu'est-ce qui te donne envie de nous rejoindre ?",
        "What do you know about our company, and what makes you want to join us?",
    ),
    "choix de ce métier": (
        "Comment as-tu choisi ce métier ? Raconte-moi ce qui a compté dans ta décision.",
        "How did you choose this line of work? Tell me what mattered in your decision.",
    ),
    "environnement de travail recherché": (
        "Dans quel type d'équipe travailles-tu le mieux ? Appuie-toi sur une expérience.",
        "What kind of team do you work best in? Use one of your experiences.",
    ),
    "ce que tu veux apprendre à ce poste": (
        "Que veux-tu apprendre à ce poste pendant ta première année, et pourquoi ?",
        "What do you want to learn in this job during your first year, and why?",
    ),
    "ce qui te distingue des autres candidats": (
        "Pourquoi te choisir, toi, plutôt qu'un autre candidat au profil proche ?",
        "Why should we choose you rather than another candidate with a similar background?",
    ),
}
THEME_QUESTIONS = {**HR_THEMES, **TECHNICAL_THEMES, **MOTIVATION_THEMES}

_LABELS = {
    "duration": {"short": "Court", "long": "Long"},
    "difficulty": {"easy": "Facile", "hard": "Difficile"},
    "focus": {"hr": "RH", "technical": "Technique", "motivation": "Motivation"},
    "language": {"en": "En anglais"},
}


def settings_label(settings: InterviewSettings) -> str:
    """« Technique · Difficile · En anglais » ; vide avec les reglages par defaut."""
    order = ("focus", "duration", "difficulty", "language")
    return " · ".join(label for key in order if (label := _LABELS[key].get(settings[key])))

"""Fournisseur LLM 'mock' : aucune dependance externe, aucune cle API.

Il simule des reponses structurellement realistes avec de simples heuristiques,
pour que tout le projet tourne immediatement en local. Remplace-le par
OllamaProvider ou OpenAIProvider (voir factory.py) des que tu veux de vraies
reponses generees par un modele.
"""

import hashlib
import re

from app.llm.base import (
    AnsweredQuestion,
    CVStructured,
    EmbeddingProvider,
    ImprovedAnswer,
    InterviewContext,
    LLMProvider,
    OfferStructured,
    SummaryResult,
)
from app.llm.text_match import (
    find_skills,
    is_known_skill,
    looks_like_list,
    mentions,
    shorten,
    split_sentences,
    strip_accents,
)

MAX_REQUIRED = 6
MAX_EXPERIENCES = 12
_BULLET = re.compile(r"^\s*[-•*–·]\s*(.+)$")
_MISSION_HEADING = re.compile(r"\b(missions?|responsabilites?|activites|role|taches)\b", re.IGNORECASE)
_CONTACT = re.compile(r"@|https?://|www\.|(?:\d[ .]?){9,}")


def _find_missions(offer_text: str) -> list[str]:
    """Missions listees par l'offre : puces sous un titre « Missions », ou commencant par un verbe."""
    missions = []
    under_heading = False
    for line in re.sub(r"\n[ \t]+(?=[a-zà-ÿ])", " ", offer_text).splitlines():
        if not line.strip():
            continue
        bullet = _BULLET.match(line)
        if bullet is None:
            under_heading = len(line) < 60 and bool(_MISSION_HEADING.search(strip_accents(line)))
            continue
        text = bullet.group(1).strip().rstrip(".;,")
        first_word = strip_accents(text.split()[0]).lower() if text else ""
        if len(text.split()) >= 3 and (under_heading or re.fullmatch(r"[a-z]{2,}(er|ir|dre|ire|tre)", first_word)):
            missions.append(shorten(text, 110))
    return missions


def _find_seniority(title: str, text: str) -> str:
    for source in (title, text):
        plain = strip_accents(source).lower()
        # Un CDI qui accepte « une premiere experience (stage ou alternance) » n'est pas un stage.
        permanent = source is text and re.search(r"\bcdi\b", plain)
        for pattern, label in (
            (r"stage|stagiaire", "Stage"),
            (r"alternance|alternante?|apprentissage", "Alternance"),
            (r"junior|debutante?", "Junior"),
            (r"senior|confirmee?", "Senior"),
        ):
            if permanent and label in ("Stage", "Alternance"):
                continue
            if re.search(rf"\b(?:{pattern})\b", plain):
                return label
    return "Non precise"


def _find_experiences(cv_text: str) -> list[str]:
    sentences = [s for s in split_sentences(cv_text) if len(s) > 40 and not _CONTACT.search(s)]
    return sentences[:MAX_EXPERIENCES] or [cv_text[:200]]


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:] if text[1:2].islower() else text


class MockLLMProvider(LLMProvider):
    def extract_cv_structured(self, raw_text: str) -> CVStructured:
        return {"skills": find_skills(raw_text), "experiences": _find_experiences(raw_text)}

    def extract_offer_structured(self, raw_text: str) -> OfferStructured:
        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
        title = lines[0] if lines else "Poste non precise"
        company = lines[1] if len(lines) > 1 and len(lines[1]) <= 60 and lines[1][-1] not in ".:," else ""
        # Les missions completent les competences reconnues : une offre hors du catalogue
        # (metier non technique, outil rare) donne quand meme des questions qui lui sont propres.
        skills = find_skills(raw_text)[:MAX_REQUIRED]
        missions = [m for m in _find_missions(raw_text) if not any(mentions(m, s) for s in skills)]
        required = (skills + missions)[:MAX_REQUIRED]
        return {
            "title": title[:120],
            "company": company or "Entreprise non precisee",
            "seniority": _find_seniority(title, raw_text),
            "required_skills": required,
        }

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
        answers = [m["content"] for m in context["history"] if m["role"] == "user"]
        asked = " ".join(m["content"] for m in context["history"] if m["role"] == "assistant")
        job = self._job_label(job_title)
        if is_opening:
            return (
                f"Bonjour, merci de prendre le temps. Je suis {persona_name}. Peux-tu commencer par te "
                f"presenter et me dire ce qui, dans ton parcours, t'amene vers le poste {job} ?"
            )
        if is_closing:
            return self._closing_question(job, context, asked)

        # Le candidat en a deja parle : on rebondit sur ses mots plutot que de repartir de zero.
        said = self._already_said(skill, answers, asked)
        if said:
            return (
                f"Tout a l'heure, tu disais « {shorten(said)} ». Sur {self._topic(skill)}, quelle a ete "
                "la principale difficulte, et comment l'as-tu resolue ?"
            )

        if not is_known_skill(skill) and len(skill.split()) > 3:
            question = f"Ce poste demande notamment de « {_lower_first(skill)} »."
            if cv_context:
                return (
                    f"{question} Ton CV indique « {shorten(cv_context)} » : qu'est-ce que cette "
                    "experience t'a appris d'utile pour cette mission ?"
                )
            if "quelque chose de comparable" not in asked:
                return f"{question} Raconte-moi une situation ou tu as fait quelque chose de comparable."
            return f"{question} Comment t'y prendrais-tu concretement pendant tes premieres semaines ?"

        mission = self._offer_sentence(skill, context["offer_text"])
        topic = self._topic(skill)
        need = f"L'offre precise « {shorten(mission)} »." if mission else f"Ce poste demande {topic}."
        if cv_context and mentions(cv_context, skill) and not looks_like_list(cv_context):
            return (
                f"{need} Dans ton CV, je lis « {shorten(cv_context)} » : quel etait ton role exact, "
                f"et qu'as-tu fait precisement en lien avec {topic} ?"
            )
        if mentions(context["cv_text"], skill):
            return (
                f"{need} Tu cites {topic} dans ton CV, sans detailler : quelle experience "
                "l'illustre le mieux, et qu'y as-tu fait concretement ?"
            )
        return (
            f"{need} Je ne vois pas {topic} dans ton CV : quelle experience proche peux-tu mobiliser, "
            "et comment t'y prendrais-tu pour etre a l'aise rapidement ?"
        )

    @staticmethod
    def _topic(skill: str) -> str:
        is_name = is_known_skill(skill) and any(ch.isupper() for ch in skill)
        return skill if is_name else f"« {_lower_first(skill)} »"

    @staticmethod
    def _job_label(job_title: str) -> str:
        title = re.sub(r"\s*\(?\b[HF]\s*/\s*[HF]\b\)?", "", job_title).strip(" -") or job_title
        return f"« {title} »"

    @staticmethod
    def _already_said(skill: str, answers: list[str], asked: str) -> str:
        for answer in reversed(answers):
            for sentence in split_sentences(answer):
                if shorten(sentence) in asked:
                    continue  # deja citee dans une question precedente
                if len(sentence.split()) >= 5 and not looks_like_list(sentence) and mentions(sentence, skill):
                    return sentence
        return ""

    @staticmethod
    def _offer_sentence(skill: str, offer_text: str) -> str:
        """Phrase de l'offre qui parle de la competence, sauf titre et simple enumeration."""
        body = offer_text.strip().partition("\n")[2]
        for sentence in split_sentences(body):
            if len(sentence.split()) >= 5 and not looks_like_list(sentence) and mentions(sentence, skill):
                return sentence
        return ""

    @staticmethod
    def _closing_question(job: str, context: InterviewContext, asked: str) -> str:
        company = context["company"]
        where = f" chez {company}" if company else ""
        # Une mission pas encore evoquee, sinon la question serait la meme pour toutes les offres.
        mission = next(
            (
                m
                for m in _find_missions(context["offer_text"])
                if _lower_first(m) not in asked and not any(mentions(asked, s) for s in find_skills(m))
            ),
            "",
        )
        if mission:
            return (
                f"Pour finir, le poste {job}{where} prevoit aussi de « {_lower_first(mission)} ». "
                "Qu'est-ce qui t'attire dans ce poste, et cette mission en fait-elle partie ?"
            )
        return f"Pour finir, qu'est-ce qui t'attire particulierement dans le poste {job}{where} ?"

    def assess_specificity(self, answer: str, question: str = "") -> bool:
        words = answer.strip().split()
        has_digit = any(ch.isdigit() for ch in answer)
        has_marker = any(m in strip_accents(answer).lower() for m in ["j'ai", "j’ai", "nous avons", "nous avions", "resultat"])
        return len(words) >= 22 or (has_digit and has_marker)

    def generate_followup(
        self,
        persona_name: str,
        skill: str,
        previous_question: str,
        answer: str,
        job_title: str,
        context: InterviewContext,
    ) -> str:
        quoted = f"Tu me dis « {shorten(answer.strip().rstrip('.'), 90)} ». " if answer.strip() else ""
        missing = "ton role exact" if any(ch.isdigit() for ch in answer) else "un resultat ou un chiffre a l'appui"
        return (
            f"{quoted}Peux-tu donner un exemple plus concret sur {self._topic(skill)} : "
            f"le contexte, ce que tu as fait, et {missing} ?"
        )

    def generate_summary(self, transcript: list[dict], job_title: str, required_skills: list[str]) -> SummaryResult:
        user_answers = [m for m in transcript if m["role"] == "user"]
        followups_asked = sum(1 for m in transcript if m["role"] == "assistant" and m.get("is_followup"))
        avg_len = (sum(len(a["content"].split()) for a in user_answers) / len(user_answers)) if user_answers else 0

        clarity = max(45, min(95, round(60 + avg_len * 1.1 - followups_asked * 4)))
        structure = max(40, min(92, round(70 - followups_asked * 6)))
        followup_handling = max(35, min(90, round(85 - followups_asked * 12)))
        score = round((clarity + structure + followup_handling) / 3)

        skills_mentioned = [s for s in required_skills if any(mentions(a["content"], s) for a in user_answers)]

        strengths = [
            f"Tu as relie tes reponses a une attente du poste : {skills_mentioned[0]}."
            if skills_mentioned
            else "Tu es alle au bout de l'entretien et tu as repondu a chaque question.",
            "Discours globalement clair et bien relie a des projets reels.",
        ]
        improvements = []
        if followups_asked > 0:
            improvements.append("Anticipe l'exemple concret des la premiere reponse, sans attendre la relance.")
        else:
            improvements.append("Continue a structurer tes reponses avec la methode STAR pour aller encore plus vite a l'essentiel.")
        improvements.append(f"Prepare une reponse assumee sur l'ecart eventuel avec les attentes du poste ({job_title}).")

        return {
            "overall_comment": (
                f"Entretien globalement solide pour le poste de {job_title}. "
                f"{'Quelques relances ont ete necessaires pour obtenir des exemples precis.' if followups_asked else 'Tu es alle assez vite au concret.'}"
            ),
            "strengths": strengths,
            "improvements": improvements,
            "criteria": [
                {"label": "Clarte technique", "value": clarity},
                {"label": "Structure des reponses", "value": structure},
                {"label": "Gestion des relances", "value": followup_handling},
            ],
            "score": score,
        }

    def improve_answers(
        self, questions: list[AnsweredQuestion], cv_text: str, job_title: str
    ) -> list[ImprovedAnswer]:
        return [self._improve(q) for q in questions]

    @staticmethod
    def _improve(question: AnsweredQuestion) -> ImprovedAnswer:
        """Sans modele, on ne sait pas reformuler : on reprend les mots du candidat et on
        marque entre crochets ce qu'il lui reste a dire."""
        parts = [question["answer"], *(f["answer"] for f in question["followups"])]
        said = " ".join(p.strip() if p.strip()[-1:] in ".!?" else f"{p.strip()}." for p in parts if p.strip())
        plain = strip_accents(said).lower()
        missing = []
        if len(said.split()) < 22:
            missing.append("Le contexte : [où, quand et avec qui].")
            missing.append("Mon rôle : [ce que tu as fait, toi].")
        if not any(ch.isdigit() for ch in said) and "resultat" not in plain:
            missing.append("Le résultat : [un chiffre ou un effet que tu peux prouver].")
        return {
            "improved": " ".join([said, *missing]),
            "advice": (
                "Complète les passages entre crochets avec tes propres faits, puis dis-les dès la première réponse."
                if missing
                else "Ta réponse est déjà concrète : commence par le résultat, puis explique comment tu y es arrivé."
            ),
        }


class MockEmbeddingProvider(EmbeddingProvider):
    """Embedding deterministe (hash -> vecteur) : pas de vraie semantique, mais stable
    et suffisant pour que le pipeline de retrieval tourne sans dependance externe."""

    DIM = 64
    semantic = False

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.DIM
        for i, word in enumerate(re.findall(r"\w+", text.lower())):
            h = int(hashlib.sha256(word.encode()).hexdigest(), 16)
            vec[h % self.DIM] += 1.0 + (i % 3) * 0.01
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        return [v / norm for v in vec]

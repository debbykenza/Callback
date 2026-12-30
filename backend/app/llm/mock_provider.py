"""Fournisseur LLM 'mock' : aucune dependance externe, aucune cle API.

Il simule des reponses structurellement realistes avec de simples heuristiques,
pour que tout le projet tourne immediatement en local. Remplace-le par
OllamaProvider ou OpenAIProvider (voir factory.py) des que tu veux de vraies
reponses generees par un modele.
"""

import hashlib
import re

from app.interview_options import (
    DEFAULT_SETTINGS,
    QUESTIONS,
    THEME_QUESTIONS,
    InterviewSettings,
    Language,
)
from app.llm.base import (
    AnswerCheck,
    AnsweredQuestion,
    CVStructured,
    EmbeddingProvider,
    ImprovedAnswer,
    InterviewContext,
    LLMProvider,
    MatchResult,
    SkillMatch,
    OfferStructured,
    PanelMember,
    SummaryResult,
)
from app.llm.prompts import SUMMARY_CRITERIA
from app.llm.text_match import (
    find_questions,
    find_skills,
    is_known_skill,
    join_names,
    looks_like_list,
    mentions,
    shorten,
    split_sentences,
    stems,
    strip_accents,
)

MAX_REQUIRED = 6
MAX_EXPERIENCES = 12
_BULLET = re.compile(r"^\s*[-•*–·]\s*(.+)$")
_MISSION_HEADING = re.compile(r"\b(missions?|responsabilites?|activites|role|taches)\b", re.IGNORECASE)
# Ajoute aux questions selon la difficulte : le mock ne sait pas en ecrire de plus dures.
_DIFFICULTY_HINTS = {
    "fr": {"easy": " Un exemple simple suffit.", "hard": " Sois précis sur tes choix et leurs limites."},
    "en": {"easy": " A simple example is enough.", "hard": " Be precise about your choices and their limits."},
}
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

    def analyze_match(self, skills: list[str], cv_text: str, offer_text: str, job_title: str) -> MatchResult:
        sentences = _find_experiences(cv_text)
        results: list[SkillMatch] = []
        questions = []
        order = {"missing": 0, "partial": 1, "covered": 2}
        for skill in skills:
            proof = next((s for s in sentences if mentions(s, skill) and not looks_like_list(s)), "")
            if proof:
                results.append({
                    "status": "covered", "evidence": shorten(proof),
                    "advice": "Prépare cet exemple : le contexte, ce que tu as fait, et un résultat chiffré.",
                })
                expects = "Un exemple vécu, avec ton rôle exact et le résultat obtenu."
            elif mentions(cv_text, skill):
                results.append({
                    "status": "partial", "evidence": "",
                    "advice": "Ton CV la cite sans la détailler : prépare une expérience précise qui la montre.",
                })
                expects = "Une expérience concrète, car ton CV cite cette compétence sans la détailler."
            else:
                results.append({
                    "status": "missing", "evidence": "",
                    "advice": "Dis-le simplement, puis cite l'expérience la plus proche et comment tu te formerais.",
                })
                expects = "Une réponse honnête sur ce manque, et ce que tu ferais pour le combler."
            question = self._skill_question(skill, proof, {"offer_text": offer_text, "cv_text": cv_text}, [], "")
            questions.append((order[results[-1]["status"]], {"question": question, "advice": expects}))
        # Les manques d'abord : c'est la-dessus qu'un recruteur insiste.
        questions.sort(key=lambda item: item[0])
        motivation = {
            "question": f"Qu'est-ce qui t'attire dans le poste {self._job_label(job_title)} ?",
            "advice": "Un lien précis entre l'offre et ton projet, plutôt qu'un compliment général.",
        }
        return {"skills": results, "questions": [*(q for _, q in questions[:4]), motivation]}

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
        settings = context.get("settings") or DEFAULT_SETTINGS
        language = settings["language"]
        if skill == QUESTIONS:
            if language == "en":
                return "Thank you, I have everything I need. Now it's your turn: do you have any questions about the job, the team or the company?"
            return "Merci, j'ai fait le tour de mes questions. À toi maintenant : as-tu des questions sur le poste, l'équipe ou l'entreprise ?"
        hint = "" if is_opening or is_closing else _DIFFICULTY_HINTS[language].get(settings["difficulty"], "")
        if not is_opening and not is_closing and skill in THEME_QUESTIONS:
            return THEME_QUESTIONS[skill][language == "en"] + hint
        if language == "en":
            return self._english_question(persona_name, skill, job_title, is_opening, is_closing, context) + hint
        answers = [m["content"] for m in context["history"] if m["role"] == "user"]
        # Sans l'accueil, qui cite deja les missions en presentant le poste.
        asked = " ".join(m["content"] for m in context["history"][1:] if m["role"] == "assistant")
        job = self._job_label(job_title)
        if is_opening:
            colleagues = [f"{c['name']}, {_lower_first(c['title'])}" for c in context.get("colleagues", [])]
            beside = f", et voici {' ; '.join(colleagues)}" if colleagues else ""
            return (
                f"Bonjour, merci de prendre le temps. Je suis {persona_name}{beside}.\n\n"
                f"{self._presentation(job, context)}\n\n"
                "Peux-tu te présenter et me dire ce qui, dans ton parcours, t'amène vers ce poste ?"
            )
        if is_closing:
            return self._closing_question(job, context, asked)

        return self._skill_question(skill, cv_context, context, answers, asked) + hint

    @staticmethod
    def _presentation(job: str, context: InterviewContext) -> str:
        """Le poste en quelques phrases, avec les mots de l'offre."""
        company, offer = context["company"], context["offer_text"]
        lines = [f"Avant de t'écouter, quelques mots sur le poste. Nous recrutons pour le poste {job}{f' chez {company}' if company else ''}."]
        body = "\n".join(line for line in offer.strip().splitlines()[1:] if not _BULLET.match(line) and line.strip() != company)
        about = next((s for s in split_sentences(body) if len(s.split()) >= 6 and not looks_like_list(s)), "")
        if about:
            lines.append(f"Voici comment l'annonce en parle : « {shorten(about, 200).rstrip('.')} ».")
        if missions := _find_missions(offer)[:3]:
            lines.append(f"Tes principales missions : {' ; '.join(_lower_first(m) for m in missions)}.")
        elif skills := find_skills(offer)[:4]:
            lines.append(f"Au quotidien, tu travaillerais avec {join_names(skills)}.")
        return " ".join(lines)

    def _english_question(
        self, persona_name: str, skill: str, job_title: str, is_opening: bool, is_closing: bool, context: InterviewContext
    ) -> str:
        job = self._job_label(job_title).replace("« ", "“").replace(" »", "”")
        if is_opening:
            names = [c["name"] for c in context.get("colleagues", [])]
            skills = find_skills(context["offer_text"])[:4]
            daily = f" Day to day, you would work with {join_names(skills, 'and')}." if skills else ""
            beside = f", and this is {join_names(names, 'and')}, who will also be asking you questions" if names else ""
            return (
                f"Hello, thank you for your time. I'm {persona_name}{beside}.\n\n"
                f"First, a few words about the job. We are hiring for the {job} position"
                f"{' at ' + context['company'] if context['company'] else ''}.{daily}\n\n"
                "Could you introduce yourself and tell me what in your background brings you to this job?"
            )
        if is_closing:
            where = f" at {context['company']}" if context["company"] else ""
            return f"One last question: what attracts you most to the {job} position{where}?"
        topic = skill if is_known_skill(skill) else f"“{skill}”"
        if mentions(context["cv_text"], skill):
            return f"This job requires {topic}, and your CV mentions it. Which experience shows it best, and what exactly did you do?"
        return (
            f"This job requires {topic}, and I can't find it in your CV. What similar experience do you have, "
            "and how would you get up to speed?"
        )

    def _skill_question(self, skill: str, cv_context: str, context: dict, answers: list[str], asked: str) -> str:
        # Le candidat en a deja parle : on rebondit sur ses mots plutot que de repartir de zero.
        said = self._already_said(skill, answers, asked)
        if said:
            return (
                f"Tout à l'heure, tu disais « {shorten(said)} ». Sur {self._topic(skill)}, quelle a été "
                "la principale difficulté, et comment l'as-tu résolue ?"
            )

        if not is_known_skill(skill) and len(skill.split()) > 3:
            question = f"Ce poste demande notamment de « {_lower_first(skill)} »."
            if cv_context:
                return (
                    f"{question} Ton CV indique « {shorten(cv_context)} » : qu'est-ce que cette "
                    "expérience t'a appris d'utile pour cette mission ?"
                )
            if "quelque chose de comparable" not in asked:
                return f"{question} Raconte-moi une situation où tu as fait quelque chose de comparable."
            return f"{question} Comment t'y prendrais-tu concrètement pendant tes premières semaines ?"

        mission = self._offer_sentence(skill, context["offer_text"])
        topic = self._topic(skill)
        need = f"L'offre précise « {shorten(mission)} »." if mission else f"Ce poste demande {topic}."
        if cv_context and mentions(cv_context, skill) and not looks_like_list(cv_context):
            return (
                f"{need} Dans ton CV, je lis « {shorten(cv_context)} » : quel était ton rôle exact, "
                f"et qu'as-tu fait précisément en lien avec {topic} ?"
            )
        if mentions(context["cv_text"], skill):
            return (
                f"{need} Tu cites {topic} dans ton CV, sans détailler : quelle expérience "
                "l'illustre le mieux, et qu'y as-tu fait concrètement ?"
            )
        return (
            f"{need} Je ne vois pas {topic} dans ton CV : quelle expérience proche peux-tu mobiliser, "
            "et comment t'y prendrais-tu pour être à l'aise rapidement ?"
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
        has_marker = any(
            m in f" {strip_accents(answer).lower()}"
            for m in ["j'ai", "j’ai", "nous avons", "nous avions", "resultat", " i ", " we ", "result"]
        )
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
        settings = context.get("settings") or DEFAULT_SETTINGS
        # Deuxieme relance (niveau difficile) : la premiere demandait deja un exemple.
        again = "exemple plus concret" in previous_question or "more specific example" in previous_question
        if settings["language"] == "en":
            if again:
                return "Thank you. One thing is still missing: what was the result, and how did you measure it?"
            return "Could you give a more specific example: the context, what you did yourself, and the result?"
        if again:
            return "Merci. Il me manque encore un point : quel a été le résultat, et comment l'as-tu mesuré ?"
        quoted = f"Tu me dis « {shorten(answer.strip().rstrip('.'), 90)} ». " if answer.strip() else ""
        missing = "ton role exact" if any(ch.isdigit() for ch in answer) else "un resultat ou un chiffre a l'appui"
        return (
            f"{quoted}Peux-tu donner un exemple plus concret sur {self._topic(skill)} : "
            f"le contexte, ce que tu as fait, et {missing} ?"
        )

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
        questions = find_questions(answer)
        rest = answer
        for question in questions:
            rest = rest.replace(question, " ")
        reply = self._reply(questions, context) if questions else ""
        if skill == QUESTIONS:
            english = (context.get("settings") or DEFAULT_SETTINGS)["language"] == "en"
            more = "Do you have any other questions?" if english else "As-tu une autre question ?"
            return {"only_question": bool(questions), "reply": reply, "followup": more if questions else ""}
        if questions and len(rest.split()) < 6:
            english = (context.get("settings") or DEFAULT_SETTINGS)["language"] == "en"
            back = "Back to the question: " if english else "Revenons à la question : "
            pending = previous_question.split("\n\n")[-1].removeprefix(back)
            return {"only_question": True, "reply": reply, "followup": f"{back}{pending}"}
        followup = ""
        if can_follow_up and not self.assess_specificity(rest, previous_question):
            followup = self.generate_followup(persona_name, skill, previous_question, rest, job_title, context)
        return {"only_question": False, "reply": reply, "followup": followup}

    @staticmethod
    def _reply(questions: list[str], context: InterviewContext) -> str:
        """Le mock ne comprend pas la question : il cite la phrase de l'offre qui partage ses mots."""
        english = (context.get("settings") or DEFAULT_SETTINGS)["language"] == "en"
        wanted = stems(" ".join(questions))
        body = split_sentences(context["offer_text"].strip().partition("\n")[2])
        found = max(body, key=lambda s: len(wanted & stems(s)), default="")
        if not wanted & stems(found):
            return (
                "Good question. The job ad doesn't say, so I'd rather not guess."
                if english
                else "Bonne question. L'annonce ne le précise pas, et je préfère ne rien inventer."
            )
        return f"Good question. The job ad says: “{shorten(found)}”." if english else f"Bonne question. L'annonce indique : « {shorten(found)} »."

    def generate_summary(
        self,
        transcript: list[dict],
        job_title: str,
        required_skills: list[str],
        settings: InterviewSettings | None = None,
        panel: list[PanelMember] | None = None,
    ) -> SummaryResult:
        user_answers = [m for m in transcript if m["role"] == "user" and not m.get("only_asks")]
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
                {"label": SUMMARY_CRITERIA[0], "value": clarity},
                {"label": SUMMARY_CRITERIA[1], "value": structure},
                {"label": SUMMARY_CRITERIA[2], "value": followup_handling},
            ],
            "score": score,
            **self._opinions(transcript, panel or [], clarity, structure, followup_handling, score),
        }

    @staticmethod
    def _opinions(
        transcript: list[dict], panel: list[PanelMember], clarity: int, structure: int, followups: int, score: int
    ) -> dict:
        """Le mock ne comprend pas les reponses : il cite la plus longue, et celle qui a appele une relance."""
        answers = [m["content"] for m in transcript if m["role"] == "user" and not m.get("only_asks")]
        if not panel or not answers:
            return {}
        best = shorten(max(answers, key=len), 110)
        weak = next(
            (
                shorten(before["content"], 110).rstrip(".")
                for before, after in zip(transcript, transcript[1:])
                if before["role"] == "user" and after["role"] == "assistant" and after.get("is_followup")
            ),
            "",
        )
        # Deux regards en alternance : la clarte du discours, puis la precision des reponses.
        opinions = []
        for index, member in enumerate(panel):
            again = index > 1
            if index % 2 == 0:
                opinion = {
                    "score": round((clarity + structure) / 2) if len(panel) > 1 else score,
                    "quote": "On suit bien son parcours." if again else "Le discours est clair, et je vois le lien avec le poste.",
                    "liked": f"Tu as pris le temps d'expliquer : « {best} »",
                    "missed": "Dis plus tôt ce que tu cherches dans ce poste, et pourquoi chez nous.",
                    "criteria": [{"label": "Communication", "value": clarity}, {"label": "Structure", "value": structure}],
                }
            else:
                opinion = {
                    "score": round((followups + structure) / 2) if weak else followups,
                    "quote": (
                        ("Certaines réponses restent trop générales." if again else "J'ai dû demander des précisions.")
                        if weak
                        else ("Les exemples sont précis." if again else "Les réponses vont assez vite au concret.")
                    ),
                    "liked": f"Cette réponse donne de quoi creuser : « {best} »",
                    "missed": (
                        f"« {weak} » ne me suffit pas : il me faut un exemple et un résultat."
                        if weak
                        else "Ajoute un résultat chiffré quand tu en as un."
                    ),
                    "criteria": [{"label": "Précision des réponses", "value": followups}],
                }
            opinions.append({"persona": member["id"], **opinion})
        names = join_names([m["name"] for m in panel])
        if weak:
            highlight = f"Ta réponse « {weak} ». Donne tout de suite le contexte, ce que tu as fait, puis le résultat."
        elif len(panel) > 1:
            highlight = f"{names} sont d'accord : tes réponses étaient assez concrètes pour se passer de relance."
        else:
            highlight = f"« {best} » : c'est ta réponse la plus complète. Ajoute-lui un résultat chiffré si tu en as un."
        return {"opinions": opinions, "highlight": highlight}

    def improve_answers(
        self, questions: list[AnsweredQuestion], cv_text: str, job_title: str, language: Language = "fr"
    ) -> list[ImprovedAnswer]:
        return [self._improve(q, language) for q in questions]

    @staticmethod
    def _improve(question: AnsweredQuestion, language: Language) -> ImprovedAnswer:
        """Sans modele, on ne sait pas reformuler : on reprend les mots du candidat et on
        marque entre crochets ce qu'il lui reste a dire."""
        parts = [question["answer"], *(f["answer"] for f in question["followups"])]
        said = " ".join(p.strip() if p.strip()[-1:] in ".!?" else f"{p.strip()}." for p in parts if p.strip())
        plain = strip_accents(said).lower()
        missing = []
        if len(said.split()) < 22:
            missing.append(
                "The context: [where, when and with whom]." if language == "en" else "Le contexte : [où, quand et avec qui]."
            )
            missing.append("My role: [what you did yourself]." if language == "en" else "Mon rôle : [ce que tu as fait, toi].")
        if not any(ch.isdigit() for ch in said) and "resultat" not in plain:
            missing.append(
                "The result: [a figure or an effect you can prove]."
                if language == "en"
                else "Le résultat : [un chiffre ou un effet que tu peux prouver]."
            )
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

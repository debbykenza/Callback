"""Reperage de competences dans un texte (CV, offre, reponse), par mots entiers.

Une simple recherche de sous-chaine trouve « IA » dans « commercial », « Java » dans
« JavaScript » ou « SQL » dans « PostgreSQL ». Ici, un terme doit etre isole, et les
termes ambigus (REST, Vue, IA...) doivent respecter la casse.
"""

import re
import unicodedata

# Competences repondant a leur propre nom, casse et accents ignores.
_SIMPLE = [
    # Developpement
    "React", "Remix", "Svelte", "SvelteKit", "Angular", "Next.js", "Nuxt", "TypeScript",
    "JavaScript", "Python", "FastAPI", "Django", "Flask", "PHP", "Laravel", "Symfony", "Java",
    "Kotlin", "C#", "C++", ".NET", "MySQL", "SQL", "Kubernetes", "AWS", "GCP", "Azure",
    "CI/CD", "GraphQL", "MongoDB", "Redis", "Figma", "Ollama", "n8n", "Linux", "HTML",
    "CSS", "Tailwind", "WordPress", "Docker", "Terraform", "tests unitaires",
    # Data
    "Power BI", "Tableau Software", "Pandas", "Spark", "Airflow", "dbt", "Snowflake", "BigQuery",
    # Industrie
    "SolidWorks", "CATIA", "AutoCAD", "Revit", "Matlab", "Lean", "maintenance preventive",
    # Commerce, marketing, gestion
    "Excel", "Salesforce", "HubSpot", "Photoshop", "Illustrator", "InDesign", "Canva",
    "Google Analytics", "Google Ads", "prospection", "negociation", "merchandising",
    "relation client", "service client", "portefeuille clients", "reseaux sociaux",
    "content marketing", "e-commerce", "community management", "comptabilite",
    "controle de gestion", "tresorerie", "recrutement", "gestion de projet", "gestion de stock",
    "management d'equipe", "encaissement", "logistique", "HACCP", "anglais",
]

# Nom affiche -> (expression, sensible a la casse)
_SPECIAL = {
    "Vue": (r"Vue(?:\.?js| ?[23])?(?! d['’])", True),
    "Node.js": (r"node(?:\.?js)?", False),
    "Spring Boot": (r"spring ?boot", False),
    "PostgreSQL": (r"postgres(?:ql)?", False),
    "Git": (r"git(?:hub|lab)?", False),
    "REST": (r"REST|RESTful|(?:api|API)s? rest|rest (?:api|API)s?", True),
    "Machine Learning": (r"machine learning|apprentissage automatique", False),
    "IA": (r"IA|[Ii]ntelligence artificielle", True),
    "LLM": (r"LLMs?", True),
    "SEO": (r"SEO|[Rr]eferencement naturel", True),
    "SEA": (r"SEA", True),
    "SAP": (r"SAP", True),
    "ERP": (r"ERP", True),
    "CRM": (r"CRM", True),
    "Sage": (r"Sage", True),
    "Scrum": (r"scrum|methodes? agiles?", False),
}


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _compile(pattern: str, case_sensitive: bool) -> re.Pattern:
    return re.compile(rf"(?<!\w)(?:{pattern})(?!\w)", 0 if case_sensitive else re.IGNORECASE)


def _literal(term: str) -> re.Pattern:
    return _compile(re.escape(strip_accents(term.strip())).replace(r"\ ", r"\s+"), False)


_CATALOG = {name: _literal(name) for name in _SIMPLE}
_CATALOG.update({name: _compile(*spec) for name, spec in _SPECIAL.items()})
_BY_LOWER_NAME = {name.lower(): pattern for name, pattern in _CATALOG.items()}

_STOPWORDS = {
    "avec", "dans", "pour", "plus", "nous", "vous", "votre", "notre", "leur", "leurs", "cette",
    "sont", "etre", "avoir", "afin", "ainsi", "entre", "sous", "chez", "tout", "tous", "toutes",
    "maitrise", "connaissance", "connaissances", "experience", "competence", "competences",
    "bonne", "bonnes", "capacite", "notions", "pratique", "niveau", "participer", "contribuer",
    "assurer", "realiser", "effectuer", "poste", "entreprise",
}


def is_known_skill(term: str) -> bool:
    return strip_accents(term).strip().lower() in _BY_LOWER_NAME


def find_skills(text: str) -> list[str]:
    """Competences du catalogue presentes dans le texte, dans leur ordre d'apparition."""
    plain = strip_accents(text)
    hits = []
    for name, pattern in _CATALOG.items():
        match = pattern.search(plain)
        if match:
            hits.append((match.start(), name))
    return [name for _, name in sorted(hits)]


def stems(text: str) -> set[str]:
    """Mots porteurs de sens, tronques pour rapprocher « client » et « clients »."""
    words = re.findall(r"[a-z0-9+#]+", strip_accents(text).lower())
    return {w[:6] for w in words if len(w) > 3 and w not in _STOPWORDS}


def mentions(text: str, term: str) -> bool:
    """Vrai si `text` parle de `term`, qui peut etre une competence ou une courte formule."""
    if not text or not term.strip():
        return False
    pattern = _BY_LOWER_NAME.get(strip_accents(term).strip().lower()) or _literal(term)
    if pattern.search(strip_accents(text)):
        return True
    if is_known_skill(term):
        return False
    # « Maitrise de Python » doit etre reconnu dans un CV qui cite seulement « Python ».
    inner = find_skills(term)
    if inner:
        return any(_CATALOG[name].search(strip_accents(text)) for name in inner)
    wanted = stems(term)
    return bool(wanted) and len(wanted & stems(text)) / len(wanted) >= 0.6


def looks_like_list(text: str) -> bool:
    """Vrai pour une enumeration (« Competences : React, SQL, Docker »), qui ne raconte rien."""
    if re.match(r"\s*(competences?|skills|langages|outils|stack|langues)\b[^.]{0,25}:", strip_accents(text), re.IGNORECASE):
        return True
    parts = [p for p in re.split(r"[,;|•]", text) if p.strip()]
    return len(parts) >= 4 and sum(len(p.split()) for p in parts) / len(parts) <= 2.5


def split_sentences(text: str) -> list[str]:
    """Decoupe en phrases sans casser « Node.js » ni les lignes coupees par le PDF."""
    joined = re.sub(r"[ \t]*\n[ \t]*(?=[a-zà-ÿ(])", " ", text)
    parts = re.split(r"\n+|(?<=[.!?])\s+", joined)
    return [p.strip(" \t-•*–·").rstrip(".").strip() for p in parts if p.strip(" \t-•*–·.")]


# Debuts de phrase qui annoncent une question, meme quand le « ? » a ete oublie.
_ASKS = re.compile(
    r"\W*(?:(?:et|sinon|mais|and|so)\W+)?(?:quel(?:le)?s?(?! que\b)|combien|est[- ]ce que?|qu'est[- ]ce|peux[- ]tu|"
    r"pouvez[- ]vous|pourrai[st]?[- ]tu|pourriez[- ]vous|y a[- ]t[- ]il|(?:j'aimerais|je voudrais|je souhaite) savoir|"
    r"je me demand|what(?:'s| is| are)|how (?:much|many|big|long)|(?:can|could|do|would) you|(?:is|are) there|"
    r"i(?:'d| would) like to know|i was wondering)",
    re.IGNORECASE,
)


def find_questions(text: str) -> list[str]:
    """Phrases du candidat qui semblent interroger le recruteur. Sert a savoir s'il faut demander
    au modele de regarder de plus pres : une fausse alerte ne coute qu'un appel."""
    sentences = (s.strip() for s in re.split(r"\n+|(?<=[.!?])\s+", text) if s.strip())
    return [s for s in sentences if "?" in s or _ASKS.match(strip_accents(s).replace("’", "'"))]


def join_names(names: list[str], word: str = "et") -> str:
    """« Claire », « Claire et Marc », « Claire, Marc et Léa »."""
    return f" {word} ".join(part for part in (", ".join(names[:-1]), names[-1]) if part)


def shorten(text: str, limit: int = 140) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;: ") + "..."

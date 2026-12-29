"""Texte d'une offre a partir d'un PDF ou d'un lien. Rien n'est enregistre ici : le texte revient
dans le formulaire, ou le candidat le relit avant de lancer l'analyse."""

import json
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from app.services import web_fetch
from app.services.pdf_utils import extract_text_from_pdf

MIN_CHARS = 200  # en dessous, la page n'a pas montre l'offre
MAX_CHARS = 20_000
NOISE = ["script", "style", "noscript", "template", "svg", "nav", "footer", "aside", "iframe", "button", "select"]
BLOCKS = ["p", "div", "li", "br", "tr", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6", "dt", "dd", "ul", "ol"]
LOGIN_PATH = re.compile(r"/(login|signin|sign-in|authwall|uas|checkpoint|connexion)\b", re.IGNORECASE)
UNREADABLE = f"Le texte de l'offre n'apparaît pas sur cette page. {web_fetch.FALLBACK}"


def _tidy(text: str) -> str:
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.replace("\x00", "").splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _text_of(node: BeautifulSoup) -> str:
    for tag in node.find_all(BLOCKS):
        tag.insert_before("\n")
        tag.insert_after("\n")
    return _tidy(node.get_text())


def _html_to_text(html: str) -> str:
    """Certains sites echappent le HTML de la description deux fois."""
    text = _text_of(BeautifulSoup(html, "html.parser"))
    return _text_of(BeautifulSoup(text, "html.parser")) if re.search(r"</?(p|li|ul|br|div)\b", text) else text


def _find_posting(data) -> dict | None:
    if isinstance(data, list):
        return next((found for item in data if (found := _find_posting(item))), None)
    if not isinstance(data, dict):
        return None
    kind = data.get("@type")
    if "JobPosting" in (kind if isinstance(kind, list) else [kind]) and isinstance(data.get("description"), str):
        return data
    return _find_posting(data.get("@graph"))


def _posting_text(posting: dict) -> str:
    company = posting.get("hiringOrganization")
    company = company.get("name") if isinstance(company, dict) else company
    head = "\n".join(_html_to_text(part) for part in (posting.get("title"), company) if isinstance(part, str))
    parts = [head] if head else []
    for key in ("description", "responsibilities", "qualifications", "experienceRequirements", "skills"):
        value = posting.get(key)
        value = "\n".join(v for v in value if isinstance(v, str)) if isinstance(value, list) else value
        # Ces champs repetent souvent la description.
        if isinstance(value, str) and (text := _html_to_text(value)) and text not in "\n".join(parts):
            parts.append(text)
    return "\n\n".join(parts)


def offer_from_html(html: bytes, charset: str | None = None) -> str:
    """La fiche JobPosting que la plupart des sites d'emploi publient pour les moteurs de
    recherche, sinon le texte principal de la page. "" si rien d'assez long."""
    page = BeautifulSoup(html, "html.parser", from_encoding=charset)
    for script in page.find_all("script", type=re.compile(r"^application/ld\+json", re.IGNORECASE)):
        try:
            posting = _find_posting(json.loads(script.get_text(), strict=False))
        except (ValueError, RecursionError):
            continue
        if posting and len(text := _tidy(_posting_text(posting))) >= MIN_CHARS:
            return text

    title = _tidy(page.title.get_text()) if page.title else ""
    for tag in page.find_all(NOISE):
        tag.decompose()
    for main in (page.find("main"), page.find(attrs={"role": "main"}), page.find("article"), page.body, page):
        if main and len(text := _text_of(main)) >= MIN_CHARS:
            return text if title in text else f"{title}\n\n{text}"
    return ""


def offer_from_pdf(file_bytes: bytes) -> str:
    return _tidy(extract_text_from_pdf(file_bytes))[:MAX_CHARS]


def offer_from_link(url: str) -> str:
    page = web_fetch.fetch(url)
    if LOGIN_PATH.search(urlsplit(page.url).path):
        raise ValueError(f"Ce site demande de se connecter pour voir l'offre. {web_fetch.FALLBACK}")
    if page.content_type == "application/pdf" or page.body.startswith(b"%PDF-"):
        return offer_from_pdf(page.body)
    if page.content_type == "text/plain":
        text = _tidy(page.body.decode(page.charset or "utf-8", errors="replace"))
    elif page.content_type in ("text/html", "application/xhtml+xml", ""):
        text = offer_from_html(page.body, page.charset)
    else:
        raise ValueError(f"Ce lien ne mène pas à une page web ni à un PDF. {web_fetch.FALLBACK}")
    if len(text) < MIN_CHARS:
        raise ValueError(UNREADABLE)
    return text[:MAX_CHARS]

"""Lecture d'une page web dont l'adresse est donnee par un utilisateur.

Le serveur ne doit pas servir a atteindre son propre reseau (SSRF) : on resout le nom nous-memes,
on refuse toute adresse non publique, puis on se connecte a l'adresse verifiee, sans nouvelle
resolution. Chaque redirection repasse par les memes controles."""

import ipaddress
import logging
import socket
import time
import zlib
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import httpx

logger = logging.getLogger(__name__)

MAX_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 5
STEP_TIMEOUT = 8  # secondes, pour chaque connexion ou lecture
TIME_BUDGET = 20  # secondes, redirections comprises
PORTS = {"http": 80, "https": 443}
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LEntrevue/1.0)",
    "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,text/plain;q=0.8",
    "Accept-Language": "fr,en;q=0.7",
    "Accept-Encoding": "gzip",
}

FALLBACK = "Copie plutôt le texte de l'offre, ou importe-la en PDF."
BAD_LINK = "Ce lien n'est pas valide. Il doit commencer par https:// et mener à la page de l'offre."
UNREACHABLE = f"Impossible d'ouvrir ce lien. {FALLBACK}"
BLOCKED = f"Ce site ne laisse pas L'entrevue lire l'offre. {FALLBACK}"


@dataclass
class Page:
    url: str  # adresse finale, apres les redirections
    content_type: str
    charset: str | None
    body: bytes


def _public_ip(host: str, port: int) -> str:
    """Adresse IPv4 publique de `host`. Leve ValueError si une seule de ses adresses ne l'est pas."""
    try:
        found = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
    except (OSError, UnicodeError) as exc:
        raise ValueError(UNREACHABLE) from exc
    addresses = [ipaddress.ip_address(item[4][0]) for item in found]
    if not addresses or not all(a.is_global and not a.is_multicast for a in addresses):
        raise ValueError(BAD_LINK)
    return str(addresses[0])


def _target(url: str) -> tuple[httpx.URL, str]:
    """L'adresse a appeler (avec l'IP verifiee) et le nom du site."""
    try:
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port
        if parts.scheme not in PORTS or not host or parts.username is not None:
            raise ValueError(BAD_LINK)
        if port not in (None, PORTS[parts.scheme]):
            raise ValueError(BAD_LINK)
        host = host.encode("idna").decode() if not host.isascii() else host
        parsed = httpx.URL(url)
    except (ValueError, httpx.InvalidURL) as exc:
        raise ValueError(BAD_LINK) from exc
    return parsed.copy_with(host=_public_ip(host, PORTS[parts.scheme])), host


def _read(response: httpx.Response, deadline: float) -> bytes:
    body = b""
    for chunk in response.iter_raw():
        body += chunk
        if len(body) > MAX_BYTES:
            raise ValueError(f"Cette page est trop lourde. {FALLBACK}")
        if time.monotonic() > deadline:
            raise ValueError(f"Ce site met trop de temps à répondre. {FALLBACK}")
    if "gzip" in response.headers.get("content-encoding", ""):
        # Taille limitee aussi une fois decompressee.
        unzip = zlib.decompressobj(wbits=47)
        body = unzip.decompress(body, MAX_BYTES)
        if unzip.unconsumed_tail:
            raise ValueError(f"Cette page est trop lourde. {FALLBACK}")
    return body


def fetch(url: str) -> Page:
    """Ouvre un lien public. Leve ValueError, au message affichable, en cas d'echec."""
    url = url.strip()
    if "://" not in url:
        url = f"https://{url}"
    deadline = time.monotonic() + TIME_BUDGET
    try:
        # trust_env : un proxy de l'environnement referait la resolution a notre place.
        with httpx.Client(timeout=STEP_TIMEOUT, trust_env=False) as client:
            for _ in range(MAX_REDIRECTS + 1):
                if time.monotonic() > deadline:
                    raise ValueError(f"Ce site met trop de temps à répondre. {FALLBACK}")
                target, host = _target(url)
                # Le certificat est verifie pour le nom du site, pas pour l'IP.
                request = client.build_request(
                    "GET", target, headers={**HEADERS, "Host": host}, extensions={"sni_hostname": host}
                )
                response = client.send(request, stream=True)
                try:
                    if response.has_redirect_location:
                        url = urljoin(url, response.headers["location"])
                        client.cookies.clear()  # sinon melanges entre sites
                        continue
                    if response.status_code in (404, 410):
                        raise ValueError(f"Cette page n'existe pas ou plus. {FALLBACK}")
                    if response.status_code != 200:  # LinkedIn repond par exemple 999
                        raise ValueError(UNREACHABLE if 500 <= response.status_code < 600 else BLOCKED)
                    content_type = response.headers.get("content-type", "").split(";")[0].strip().lower()
                    return Page(url, content_type, response.charset_encoding, _read(response, deadline))
                finally:
                    response.close()
    except httpx.TimeoutException as exc:
        raise ValueError(f"Ce site met trop de temps à répondre. {FALLBACK}") from exc
    except (httpx.HTTPError, httpx.InvalidURL, zlib.error) as exc:
        logger.info("Lien d'offre illisible : %s", type(exc).__name__)
        raise ValueError(UNREACHABLE) from exc
    raise ValueError(UNREACHABLE)

import io

from pypdf import PdfReader

MAX_PDF_BYTES = 5 * 1024 * 1024


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Texte du PDF. Leve ValueError, au message affichable, s'il n'y a rien a lire."""
    if len(file_bytes) > MAX_PDF_BYTES:
        raise ValueError("Ce PDF dépasse 5 Mo. Choisis un fichier plus léger.")
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as exc:  # pypdf leve des erreurs tres variees sur un fichier abime ou protege
        raise ValueError("Impossible de lire ce fichier. Vérifie que c'est un PDF, sans mot de passe.") from exc
    text = text.replace("\x00", "").strip()  # Postgres refuse ce caractere
    if not text:
        raise ValueError("Ce PDF ne contient pas de texte : c'est sans doute une image ou un document scanné.")
    return text

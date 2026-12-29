"""Envoi d'emails par SMTP, le protocole que proposent tous les services d'envoi.

Sans configuration (SMTP_HOST et EMAIL_FROM vides), le message s'affiche dans le terminal du
backend : le parcours « mot de passe oublie » se teste ainsi en local.
"""

import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.config import get_settings

logger = logging.getLogger(__name__)


def send_email(to: str, subject: str, body: str) -> None:
    settings = get_settings()
    if not settings.email_enabled:
        logger.warning("Email non envoye (SMTP non configure)\nA : %s\nObjet : %s\n\n%s", to, subject, body)
        return

    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    tls = ssl.create_default_context()
    try:
        if settings.smtp_port == 465:
            smtp = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20, context=tls)
        else:
            smtp = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)
        with smtp:
            if settings.smtp_port != 465:
                smtp.starttls(context=tls)
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        # Envoi fait apres la reponse au navigateur : l'erreur n'est visible qu'ici.
        logger.exception("Envoi d'email en echec")


def send_password_reset(to: str, token: str) -> None:
    settings = get_settings()
    # Apres un « # », le token n'est transmis a aucun serveur : il n'apparait dans aucun journal.
    link = f"{settings.frontend_origin}/reset-password#token={token}"
    send_email(
        to,
        "Choisis un nouveau mot de passe pour L'entrevue",
        "Bonjour,\n\n"
        "Tu as demandé un nouveau mot de passe pour ton compte L'entrevue. Ouvre ce lien pour le choisir :\n\n"
        f"{link}\n\n"
        f"Il fonctionne une seule fois, pendant {settings.password_reset_expire_minutes} minutes. "
        "Si tu n'as rien demandé, ignore cet email : ton mot de passe ne change pas.\n",
    )

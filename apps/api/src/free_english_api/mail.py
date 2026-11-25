"""Sending the sign-in mail. Locally it goes to Mailpit (compose.yaml); in production to a real SMTP account."""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from typing import Protocol

from free_english_api.settings import Settings


class Mailer(Protocol):
    def send(self, to: str, subject: str, text: str) -> None: ...


class SmtpMailer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def send(self, to: str, subject: str, text: str) -> None:
        s = self.settings
        message = EmailMessage()
        message["From"] = s.mail_from
        message["To"] = to
        message["Subject"] = subject
        message.set_content(text)
        with smtplib.SMTP(s.smtp_host or "", s.smtp_port, timeout=15) as smtp:
            if s.smtp_starttls:
                smtp.starttls(context=ssl.create_default_context())
            if s.smtp_user and s.smtp_password:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(message)


def sign_in_mail(link: str) -> tuple[str, str]:
    subject = "Tu enlace para entrar en free english"
    text = "\n\n".join(
        [
            "Hola:",
            "Pulsa este enlace para entrar en free english. Sirve una sola vez y caduca en 15 minutos.",
            link,
            "Si no lo has pedido tú, no hagas nada: sin el enlace nadie entra en tu cuenta.",
            "free english · gratis y libre para todos\n",
        ]
    )
    return subject, text

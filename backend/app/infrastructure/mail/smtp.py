"""Plain-text e-mail over SMTP, so any provider works (Brevo, SendGrid, Resend, Mailgun...)."""

import smtplib
import ssl
from email.message import EmailMessage

from app.application.services.notification_service import Send
from app.core.config.settings import Settings


def smtp_sender(settings: Settings) -> Send | None:
    """None when SMTP is not configured: the e-mails then wait in the database."""

    if not settings.smtp_host:
        return None

    def send(to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = settings.mail_from, to, subject
        message.set_content(body)
        context = ssl.create_default_context()
        # 465 (and Resend's 2465) speak TLS from the start; the others upgrade with STARTTLS.
        if settings.smtp_port in (465, 2465):
            server: smtplib.SMTP = smtplib.SMTP_SSL(
                settings.smtp_host, settings.smtp_port, timeout=20, context=context
            )
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)
            server.starttls(context=context)
        with server:
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password.get_secret_value())
            server.send_message(message)

    return send

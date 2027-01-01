"""Sending email. Without a mail server, development keeps messages to read on this computer.

Read them with: python scripts/dev.py mail
"""

import html
import smtplib
import ssl
import sys
from email.message import EmailMessage

import structlog

from app.core.config import get_settings
from app.core.rate_limit import get_redis

log = structlog.get_logger()
KEEP_SECONDS = 3600


def _outbox() -> str:
    return f"mail:{get_settings().environment}"


def _page(text: str, code: str | None) -> str:
    """The same words as the plain text, with the code large enough to read at a glance."""
    paragraphs = "".join(
        f'<p style="margin:0 0 16px">{html.escape(part)}</p>' for part in text.split("\n\n")
    )
    shown = (
        '<p style="margin:0 0 24px;padding:18px;border-radius:12px;background:#dcefe9;'
        'font-size:34px;font-weight:700;letter-spacing:8px;text-align:center">'
        f"{html.escape(code)}</p>"
        if code
        else ""
    )
    return (
        '<div style="max-width:480px;margin:0 auto;padding:32px 20px;color:#10262b;'
        'font:16px/1.6 system-ui,Segoe UI,Arial,sans-serif">'
        '<p style="margin:0 0 24px;font-size:20px;font-weight:700;color:#0c3a38">PulseIQ</p>'
        f"{shown}{paragraphs}</div>"
    )


def send(to: str, subject: str, text: str, code: str | None = None) -> None:
    """Never raises: whoever caused the email must not learn from an error whether it was sent."""
    settings = get_settings()
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = settings.mail_from, to, subject
    message.set_content(text)
    message.add_alternative(_page(text, code), subtype="html")
    try:
        # ".example" addresses belong to the sample accounts and have no mailbox.
        if settings.smtp_host and not to.endswith(".example"):
            _deliver(message, settings.smtp_host)
        elif settings.environment == "production":
            log.error("email_not_set_up")
        else:
            with get_redis().pipeline() as pipe:
                pipe.lpush(_outbox(), f"To: {to}\nSubject: {subject}\n\n{text}")
                pipe.ltrim(_outbox(), 0, 19)
                pipe.expire(_outbox(), KEEP_SECONDS)
                pipe.execute()
    except Exception as exc:
        log.error("email_failed", error_type=type(exc).__name__)


def _deliver(message: EmailMessage, host: str) -> None:
    settings = get_settings()
    # Port 465 is encrypted from the start; any other port must switch to encryption first.
    secure = ssl.create_default_context()
    server = (
        smtplib.SMTP_SSL(host, settings.smtp_port, timeout=15, context=secure)
        if settings.smtp_port == 465
        else smtplib.SMTP(host, settings.smtp_port, timeout=15)
    )
    with server:
        if settings.smtp_port != 465:
            server.starttls(context=secure)
        if settings.smtp_username and settings.smtp_password:
            server.login(settings.smtp_username, settings.smtp_password.get_secret_value())
        server.send_message(message)


def check(to: str) -> str:
    """Sends a test email and says plainly what went wrong, for whoever sets the server up."""
    settings = get_settings()
    if not settings.smtp_host:
        return "No mail server is set. Run scripts\\set-email.ps1, then: python scripts/dev.py up"
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = settings.mail_from, to, "PulseIQ test"
    message.set_content("PulseIQ can send email.")
    try:
        _deliver(message, settings.smtp_host)
    except smtplib.SMTPAuthenticationError:
        return "The mail server refused the login. Create a new app password and save it again."
    except (OSError, smtplib.SMTPException) as exc:
        return f"The email was not sent: {type(exc).__name__}."
    return "Sent. Check the inbox, and the spam folder."


def outbox() -> list[str]:
    """Undelivered development messages, newest first."""
    rows: list[bytes] = get_redis().lrange(_outbox(), 0, -1)  # type: ignore[assignment]
    return [row.decode() for row in rows]


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(check(sys.argv[1]))
    else:
        print("\n\n-----\n\n".join(outbox()) or "No messages in the last hour.")

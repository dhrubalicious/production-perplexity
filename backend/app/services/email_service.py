import logging
from email.message import EmailMessage
from pathlib import Path
from typing import Literal

import aiosmtplib
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from app.core.config import get_settings

logger = logging.getLogger(__name__)
Purpose = Literal["verify", "reset"]
templates = Environment(
    loader=FileSystemLoader(Path(__file__).resolve().parents[1] / "templates" / "email"),
    autoescape=select_autoescape(["html"]),
    undefined=StrictUndefined,
)


async def send_email(recipient: str, purpose: Purpose, token: str) -> None:
    settings = get_settings()
    path, subject = ("verify-email", "Verify your email") if purpose == "verify" else ("reset-password", "Reset your password")
    link = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/{path}#token={token}"
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(f"{subject}: {link}\nIf you did not request this, ignore this email.")
    message.add_alternative(templates.get_template(f"{purpose}.html").render(link=link), subtype="html")
    await aiosmtplib.send(
        message,
        hostname=settings.SMTP_HOST,
        port=settings.SMTP_PORT,
        username=settings.SMTP_USER or None,
        password=settings.SMTP_PASSWORD.get_secret_value() if settings.SMTP_PASSWORD else None,
        start_tls=settings.SMTP_STARTTLS,
        timeout=10,
    )

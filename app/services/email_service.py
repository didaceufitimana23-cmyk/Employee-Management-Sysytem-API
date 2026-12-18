"""Synchronous / asynchronous helpers for sending e‑mails via FastAPI‑Mail.

The functions are **async** so they can be called from FastAPI background tasks
or from an ``async def`` route.  If you prefer a fully synchronous sending
you can replace the body with a plain ``smtplib`` call.
"""

from __future__ import annotations

from typing import List

from fastapi_mail import FastMail, ConnectionConfig, MessageType, MessageSchema
from pydantic import BaseModel, EmailStr

from app.core.config import settings
from app.utils import email_templates as _templates


# ------------------------------------------------------------------
# 1️⃣  Connection configuration – read once from ``settings`` (loaded from .env)
# ------------------------------------------------------------------
# fastapi_mail expects these parameter names (not SMTP_*).  We map them
# from the .env values so the config stays “email‑only, no fallbacks”.
_mail_conf = ConnectionConfig(
    MAIL_SERVER=settings.SMTP_HOST,          # smtp host
    MAIL_PORT=settings.SMTP_PORT,            # e.g. 587
    MAIL_USERNAME=settings.SMTP_USER,        # user for auth
    MAIL_PASSWORD=settings.SMTP_PASSWORD,    # password / app‑password
    MAIL_FROM=settings.FROM_EMAIL or "noreply@example.com",           # sender address
    MAIL_FROM_NAME=settings.FROM_NAME,       # sender name
    MAIL_STARTTLS=settings.SMTP_TLS,         # True for port‑587 STARTTLS
    MAIL_SSL_TLS=False,                      # keep False when using STARTTLS
    USE_CREDENTIALS=True,
    VALIDATE_CERTS=False,                    # set True in production with a real cert
)


# ------------------------------------------------------------------
# 2️⃣  Pydantic model that the fastapi‑mail library expects
# ------------------------------------------------------------------
class EmailSchema(BaseModel):
    subject: str
    recipients: List[EmailStr]          # one or many addresses
    body: str
    subtype: MessageType = MessageType.html   # or "plain"


# ------------------------------------------------------------------
# 3️⃣  Core sending function – you can reuse this everywhere
# ------------------------------------------------------------------
async def send_email(**kwargs) -> dict:
    """
    Send an e‑mail.

    Accept the same keys as ``EmailSchema`` plus any extra keyword arguments
    that ``fastapi_mail`` may need (e.g. ``template_name`` when using
    templates, but we pass the ready‑made ``body`` here).

    Returns a simple status dict.
    """
    # Build the schema – we coerce everything to the expected types.
    # Recipients must be a real Python list, not a generic alias.
    recipients: list[EmailStr] = kwargs.get("recipients", [])
    schema = MessageSchema(
        subject=str(kwargs.get("subject", "")),
        recipients=recipients,
        body=str(kwargs.get("body", "")),
        subtype=MessageType(kwargs.get("subtype", "html")),
    )

    fm = FastMail(_mail_conf)
    try:
        await fm.send_message(schema)
        return {"status": "sent", "recipients": recipients}
    except Exception as exc:  # pragma: no cover – depends on SMTP setup
        # In a real deployment you would log this somewhere (Sentry, etc.)
        return {"status": "error", "detail": str(exc)}


# ------------------------------------------------------------------
# 4️⃣  Handy wrappers that use the templates defined in ``email_templates``
# ------------------------------------------------------------------
async def send_welcome_email(email: EmailStr, username: str, login_url: str) -> dict:
    html, _ = _templates.welcome_template(username, login_url)
    return await send_email(subject="Welcome to Money Landing API!", recipients=[email], body=html)


async def send_company_approved_email(
    email: EmailStr,
    admin_name: str,
    company_name: str,
    login_url: str,
) -> dict:
    html, _ = _templates.company_approved_template(admin_name, company_name, login_url)
    return await send_email(
        subject="Your company has been approved",
        recipients=[email],
        body=html,
    )


async def send_loan_decision_email(
    email: EmailStr,
    applicant_name: str,
    loan_number: str,
    decision: str,          # "APPROVED" or "REJECTED"
    amount: str,
    reason: str | None = None,
    login_url: str | None = None,
) -> dict:
    html, _ = _templates.loan_decision_template(
        applicant_name, loan_number, decision, amount, reason, login_url
    )
    return await send_email(
        subject=f"Loan {decision} – {loan_number}",
        recipients=[email],
        body=html,
    )


async def send_pin_locked_email(email: EmailStr, locked_until_str: str, login_url: str) -> dict:
    html, _ = _templates.pin_locked_template(locked_until_str, login_url)
    return await send_email(
        subject="Your PIN is locked",
        recipients=[email],
        body=html,
    )


async def send_password_reset_email(email: EmailStr, reset_url: str, expiry_minutes: int = 60) -> dict:
    html, _ = _templates.password_reset_template(reset_url, expiry_minutes)
    return await send_email(
        subject="Password reset request",
        recipients=[email],
        body=html,
    )
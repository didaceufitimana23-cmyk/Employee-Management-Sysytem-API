"""Static email templates used throughout the project.

Each function returns a tuple ``(html, plain)`` so that callers can
choose whether to send plain‑text, HTML, or both.
"""

from jinja2 import Environment, FileSystemLoader, select_autoescape


def _env():
    """Jinja2 environment that loads templates from this package's ``templates`` dir."""
    return Environment(
        loader=FileSystemLoader(
            searchpath=str(__file__).replace("/utils/email_templates.py", "/templates")
        ),
        autoescape=select_autoescape(enabled_extensions=("html",)),
    )


# ------------------------------------------------------------------
# 1️⃣  Welcome e‑mail (sent to a newly registered user)
# ------------------------------------------------------------------
def welcome_template(username: str, login_url: str) -> tuple[str, str]:
    html = (
        f"<p>Hello <strong>{username}</strong>,</p>"
        "<p>Welcome to the Money Landing API! 🎉</p>"
        "<p>Your account has been created successfully.</p>"
        f'<p>You can log in here: <a href="{login_url}">{login_url}</a></p>'
        "<p>If you have any questions, reply to this e‑mail.</p>"
        "<br/><hr/>"
        "<p>Best regards,<br/>The Money Landing Team</p>"
    )
    plain = (
        f"Hello {username},\n\n"
        "Welcome to the Money Landing API!\n"
        "Your account has been created successfully.\n"
        f"You can log in here: {login_url}\n"
        "If you have any questions, reply to this e‑mail.\n"
        "Best regards,\nThe Money Landing Team"
    )
    return html, plain


# ------------------------------------------------------------------
# 2️⃣  Company approval e‑mail (sent to the new admin after a company is approved)
# ------------------------------------------------------------------
def company_approved_template(admin_name: str, company_name: str, login_url: str) -> tuple[str, str]:
    html = (
        f"<p>Hello <strong>{admin_name}</strong>,</p>"
        f"<p>Congratulations! Your company <strong>{company_name}</strong> has been <strong>approved</strong>.</p>"
        "<p>You now have full administrative access to the platform.</p>"
        f'<p>Log in here: <a href="{login_url}">{login_url}</a></p>'
        "<p>You can start setting up bank accounts, loan rules, and inviting users.</p>"
        "<br/><hr/>"
        "<p>Best regards,<br/>The Money Landing Team</p>"
    )
    plain = (
        f"Hello {admin_name},\n\n"
        f"Congratulations! Your company {company_name} has been approved.\n"
        "You now have full administrative access to the platform.\n"
        f"Log in here: {login_url}\n"
        "You can start setting up bank accounts, loan rules, and inviting users.\n"
        "Best regards,\nThe Money Landing Team"
    )
    return html, plain


# ------------------------------------------------------------------
# 3️⃣  PIN lock‑out e‑mail (sent when a user's PIN is locked after 5 failures)
# ------------------------------------------------------------------
def pin_locked_template(locked_until_str: str, login_url: str) -> tuple[str, str]:
    html = (
        f"<p>Hello,</p>"
        f"<p>Your transaction PIN has been <strong>locked</strong> due to 5 failed attempts.</p>"
        f"<p>You will be able to use it again after <strong>{locked_until_str}</strong>.</p>"
        f'<p>Log in here: <a href="{login_url}">{login_url}</a></p>'
        "<br/><hr/>"
        "<p>If you believe this is a mistake, please contact support.</p>"
        "<p>Best regards,<br/>The Money Landing Team</p>"
    )
    plain = (
        "Your transaction PIN has been locked due to 5 failed attempts.\n"
        f"You will be able to use it again after {locked_until_str}.\n"
        f"Log in here: {login_url}\n"
        "If you believe this is a mistake, please contact support.\n"
        "Best regards,\nThe Money Landing Team"
    )
    return html, plain


# ------------------------------------------------------------------
# 4️⃣  Password reset e‑mail (sent when a user requests a reset)
# ------------------------------------------------------------------
def password_reset_template(reset_url: str, expiry_minutes: int = 60) -> tuple[str, str]:
    html = (
        "<p>Hello,</p>"
        "<p>We received a request to reset your password.</p>"
        f'<p>Click the link below to set a new password: <a href="{reset_url}">{reset_url}</a></p>'
        f"<p>This link will expire in <strong>{expiry_minutes}</strong> minutes.</p>"
        "<br/><hr/>"
        "<p>If you did not request this, please ignore this e‑mail or contact support.</p>"
        "<p>Best regards,<br/>The Money Landing Team</p>"
    )
    plain = (
        "We received a request to reset your password.\n"
        f"Click the link below to set a new password: {reset_url}\n"
        f"This link will expire in {expiry_minutes} minutes.\n"
        "If you did not request this, please ignore this e‑mail or contact support.\n"
        "Best regards,\nThe Money Landing Team"
    )
    return html, plain

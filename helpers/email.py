from __future__ import annotations

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

import markdown as md


def _build_html(body: str) -> str:
    html_body = md.markdown(body, extensions=["nl2br"])
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family:sans-serif;max-width:680px;margin:0 auto;padding:24px 16px;color:#222;line-height:1.6">
{html_body}
</body>
</html>"""


def send_digest(subject: str, body: str, email_cfg: dict[str, Any] | None) -> bool:
    """
    Send digest via SMTP when email.enabled is true.
    Password may come from email.password, GMAIL_APP_PASSWORD, or EMAIL_PASSWORD.
    Returns True if mail was sent; False if email is disabled or not configured.
    Raises ValueError if enabled but required fields are missing.
    """
    if not email_cfg or not email_cfg.get("enabled", False):
        return False

    recipients = email_cfg.get("recipients") or []
    if isinstance(recipients, str):
        recipients = [recipients]
    recipients = [r for r in recipients if r]

    sender = email_cfg.get("sender")
    smtp_block = email_cfg.get("smtp") or {}
    server = smtp_block.get("server")
    port = int(smtp_block.get("port", 587))

    password = email_cfg.get("password")
    if password is None or password == "":
        password = os.environ.get("GMAIL_APP_PASSWORD") or os.environ.get("EMAIL_PASSWORD")

    missing: list[str] = []
    if not recipients:
        missing.append("recipients")
    if not sender:
        missing.append("sender")
    if not password:
        missing.append("password (or GMAIL_APP_PASSWORD / EMAIL_PASSWORD env)")
    if not server:
        missing.append("smtp.server")

    if missing:
        raise ValueError(
            "email.enabled is true but configuration is incomplete: " + ", ".join(missing)
        )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg.attach(MIMEText(body, "plain", "utf-8"))
    msg.attach(MIMEText(_build_html(body), "html", "utf-8"))

    with smtplib.SMTP(server, port, timeout=60) as smtp:
        smtp.starttls()
        smtp.login(sender, str(password))
        smtp.sendmail(sender, recipients, msg.as_string())

    return True

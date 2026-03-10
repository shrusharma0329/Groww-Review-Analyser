import logging
import os
import re
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)


def _strip_markdown(text: str) -> str:
    """Convert markdown to plain text while keeping emojis and basic structure."""
    # Remove horizontal rules
    text = re.sub(r"^---+$", "", text, flags=re.MULTILINE)
    # Convert headers: ## Heading → HEADING
    text = re.sub(r"^#{1,6}\s+(.+)$", lambda m: m.group(1).upper(), text, flags=re.MULTILINE)
    # Remove bold/italic markers but keep content
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"\*(.+?)\*", r"\1", text)
    # Blockquotes: > text → "  text"
    text = re.sub(r"^>\s*", "  ", text, flags=re.MULTILINE)
    # Remove trailing spaces and collapse multiple blank lines
    text = re.sub(r" +$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def generate_email_draft(weekly_note: str, week_label: str) -> dict:
    """
    Build an email draft dict from the weekly pulse note.

    Returns:
        {
            "to": str,
            "subject": str,
            "body": str   # plain text, markdown stripped, emojis kept
        }
    """
    body = _strip_markdown(weekly_note)
    return {
        "to": os.getenv("EMAIL_TO", "pm-team@groww.in"),
        "subject": f"[Groww Weekly Pulse] App Review Insights – {week_label}",
        "body": body,
    }


def send_email(draft: dict) -> dict:
    """
    Attempt to send the email via Gmail SMTP.
    If EMAIL_USER or EMAIL_PASSWORD are missing, logs a warning and returns the draft.
    Never raises an exception.
    """
    email_user = os.getenv("EMAIL_USER")
    email_password = os.getenv("EMAIL_PASSWORD")

    if not email_user or not email_password:
        logger.warning(
            "EMAIL_USER or EMAIL_PASSWORD not set — skipping send, returning draft only."
        )
        return draft

    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = email_user
        msg["To"] = draft["to"]
        msg["Subject"] = draft["subject"]
        msg.attach(MIMEText(draft["body"], "plain", "utf-8"))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(email_user, email_password)
            server.sendmail(email_user, draft["to"], msg.as_string())

        logger.info("Email sent to %s", draft["to"])
        draft["sent"] = True
    except Exception as exc:
        logger.warning("Email send failed: %s — returning draft only.", exc)
        draft["sent"] = False
        draft["send_error"] = str(exc)

    return draft

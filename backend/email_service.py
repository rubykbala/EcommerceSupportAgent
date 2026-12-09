"""Gmail SMTP escalation with a safe local preview mode."""
from email.message import EmailMessage
import logging
import smtplib

from .config import SMTP_APP_PASSWORD, SMTP_HOST, SMTP_PORT, SMTP_USER, SUPPORT_EMAIL
from .escalation_store import create_escalation_ticket, new_escalation_ticket_id

logger = logging.getLogger(__name__)


def create_escalation_email(payload: dict) -> dict:
    """Build and send an escalation email when SMTP is configured, then save the ticket either way."""
    ticket_id = payload.get("ticket_id") or new_escalation_ticket_id()
    subject = payload.get("subject") or f"Customer support escalation: {payload['customer_name']}"
    subject = f"[{ticket_id}] {subject}"
    body = "\n".join([
        "A customer support escalation needs review.",
        f"Ticket number: {ticket_id}",
        "",
        f"Customer: {payload['customer_name']}",
        f"Customer email: {payload['customer_email']}",
        f"Order ID: {payload.get('order_id') or 'Not identified'}",
        f"Products: {', '.join(payload.get('product_names') or []) or 'Not identified'}",
        f"Reported issue: {payload['issue']}",
        "",
        "Recent chat context:",
        payload.get("chat_context", ""),
    ])
    preview = {
        "to": SUPPORT_EMAIL,
        "subject": subject,
        "body": body,
        "sent": False,
        "mode": "preview",
        "ticket_id": ticket_id,
    }
    payload = {**payload, "ticket_id": ticket_id}
    if SMTP_USER and SMTP_APP_PASSWORD:
        preview["mode"] = "smtp"
        message = EmailMessage()
        message["From"] = SMTP_USER
        message["To"] = SUPPORT_EMAIL
        message["Subject"] = subject
        message.set_content(body)
        try:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as server:
                server.starttls()
                server.login(SMTP_USER, SMTP_APP_PASSWORD.replace(" ", ""))
                server.send_message(message)
            preview.update({"sent": True, "mode": "smtp"})
        except (OSError, smtplib.SMTPException) as exc:
            logger.exception("SMTP escalation failed")
            preview["error"] = str(exc)
            preview["mode"] = "smtp_failed"
    ticket = create_escalation_ticket(payload, preview)
    preview["ticket_id"] = ticket["ticket_id"]
    if preview["mode"] == "preview":
        logger.info("Escalation %s saved in local preview mode", ticket["ticket_id"])
    return preview


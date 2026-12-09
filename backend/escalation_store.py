"""Persistent local ticket register and audit log for support escalations."""

import json
import logging
import re
from datetime import datetime, timezone
from threading import RLock
from uuid import uuid4

from .config import DATA_DIR, ESCALATION_LOG, ESCALATION_TICKETS_FILE

logger = logging.getLogger(__name__)
_lock = RLock()
_RESOLUTION_STATUSES = {"Open", "In Progress", "Resolved"}


def _now() -> str:
    """Return the current UTC time in a consistent ISO format."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_escalation_ticket_id() -> str:
    """Create a customer-shareable tracking number for a support request."""
    return f"ESC-{datetime.now(timezone.utc):%Y%m%d}-{uuid4().hex[:6].upper()}"


def _field_from_body(body: str, label: str, default: str = "") -> str:
    """Read a labeled value from an older email body while importing legacy tickets."""
    match = re.search(rf"^{re.escape(label)}:\s*(.*)$", body, re.MULTILINE)
    return match.group(1).strip() if match else default


def _legacy_tickets() -> list[dict]:
    """Import older preview-only records so they appear in the new inbox."""
    if not ESCALATION_LOG.exists():
        return []
    tickets = []
    for index, line in enumerate(ESCALATION_LOG.read_text(encoding="utf-8").splitlines(), start=1):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            logger.warning("Skipping an invalid legacy escalation log line %s", index)
            continue
        body = record.get("body", "")
        context = body.partition("Recent chat context:\n")[2].strip()
        products = _field_from_body(body, "Products", "Not identified")
        email_status = "SMTP accepted" if record.get("sent") else "Failed" if record.get("mode") in {"smtp", "smtp_failed"} else "Preview"
        tickets.append({
            "ticket_id": f"ESC-LEGACY-{index:04d}",
            "created_at": record.get("created_at") or _now(),
            "updated_at": record.get("created_at") or _now(),
            "customer_name": _field_from_body(body, "Customer", "Unknown customer"),
            "customer_email": _field_from_body(body, "Customer email"),
            "order_id": _field_from_body(body, "Order ID"),
            "product_names": [] if products == "Not identified" else [item.strip() for item in products.split(",") if item.strip()],
            "issue": _field_from_body(body, "Reported issue"),
            "chat_context": context,
            "email_to": record.get("to", ""),
            "email_subject": record.get("subject", ""),
            "email_status": email_status,
            "email_error": record.get("error", ""),
            "resolution_status": "Open",
            "resolution_notes": "",
        })
    return tickets


def _read_tickets() -> list[dict]:
    """Load the ticket register or migrate older JSONL escalation records on first use."""
    if ESCALATION_TICKETS_FILE.exists():
        try:
            data = json.loads(ESCALATION_TICKETS_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            logger.exception("Could not read the escalation ticket register")
            return []
    tickets = _legacy_tickets()
    _write_tickets(tickets)
    return tickets


def _write_tickets(tickets: list[dict]) -> None:
    """Safely replace the JSON ticket register with the latest ticket list."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temporary_file = ESCALATION_TICKETS_FILE.with_suffix(".tmp")
    temporary_file.write_text(json.dumps(tickets, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary_file.replace(ESCALATION_TICKETS_FILE)


def _append_audit_event(event: dict) -> None:
    """Append one ticket-created or ticket-updated event to the audit log."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with ESCALATION_LOG.open("a", encoding="utf-8") as file:
        file.write(json.dumps(event, ensure_ascii=False) + "\n")


def create_escalation_ticket(payload: dict, email_result: dict) -> dict:
    """Save the ticket regardless of whether SMTP sent, failed, or previewed it."""
    with _lock:
        tickets = _read_tickets()
        created_at = _now()
        ticket_id = payload.get("ticket_id") or new_escalation_ticket_id()
        if email_result.get("sent"):
            # SMTP accepting the message does not prove it reached the recipient's inbox.
            email_status = "SMTP accepted"
        elif email_result.get("error"):
            email_status = "Failed"
        else:
            email_status = "Preview"
        ticket = {
            "ticket_id": ticket_id,
            "created_at": created_at,
            "updated_at": created_at,
            "customer_name": payload.get("customer_name", "Unknown customer"),
            "customer_email": payload.get("customer_email", ""),
            "order_id": payload.get("order_id") or "",
            "product_names": payload.get("product_names") or [],
            "issue": payload.get("issue", ""),
            "chat_context": payload.get("chat_context", ""),
            "email_to": email_result.get("to", ""),
            "email_subject": email_result.get("subject", ""),
            "email_status": email_status,
            "email_error": email_result.get("error", ""),
            "resolution_status": "Open",
            "resolution_notes": "",
        }
        tickets.append(ticket)
        _write_tickets(tickets)
        _append_audit_event({
            **email_result,
            "event": "ticket_created",
            "ticket_id": ticket_id,
            "created_at": created_at,
            "resolution_status": "Open",
        })
        return ticket


def list_escalation_tickets() -> list[dict]:
    """Return support tickets newest first for the staff inbox."""
    with _lock:
        tickets = _read_tickets()
        return sorted(tickets, key=lambda item: item.get("created_at", ""), reverse=True)


def update_escalation_ticket(ticket_id: str, resolution_status: str, resolution_notes: str) -> dict | None:
    """Update a ticket's resolution status and notes, and record the change in the audit log."""
    if resolution_status not in _RESOLUTION_STATUSES:
        raise ValueError("Resolution status must be Open, In Progress, or Resolved.")
    with _lock:
        tickets = _read_tickets()
        ticket = next((item for item in tickets if item.get("ticket_id") == ticket_id), None)
        if not ticket:
            return None
        ticket["resolution_status"] = resolution_status
        ticket["resolution_notes"] = resolution_notes.strip()
        ticket["updated_at"] = _now()
        _write_tickets(tickets)
        _append_audit_event({
            "event": "ticket_updated",
            "ticket_id": ticket_id,
            "updated_at": ticket["updated_at"],
            "resolution_status": resolution_status,
            "resolution_notes": ticket["resolution_notes"],
        })
        return ticket

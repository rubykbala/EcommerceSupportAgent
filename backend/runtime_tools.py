"""Lightweight runtime helpers shared by FastAPI and the MCP client."""
from contextvars import ContextVar
import json

from .email_service import create_escalation_email
from .rag import get_faq_store

_customer: ContextVar[dict] = ContextVar("customer", default={})
_history: ContextVar[list] = ContextVar("history", default=[])
_current_message: ContextVar[str] = ContextVar("current_message", default="")
_last_escalation: ContextVar[dict] = ContextVar("last_escalation", default={})
_tool_trace: ContextVar[list] = ContextVar("tool_trace", default=[])


def set_request_context(customer: dict, history: list, current_message: str):
    """Store customer and current-message data for tools used during this request."""
    return (
        _customer.set(customer),
        _history.set(history),
        _current_message.set(current_message),
        _last_escalation.set({}),
        _tool_trace.set([]),
    )


def reset_request_context(tokens):
    """Restore the previous context-variable values after a request finishes."""
    _customer.reset(tokens[0])
    _history.reset(tokens[1])
    _current_message.reset(tokens[2])
    _last_escalation.reset(tokens[3])
    _tool_trace.reset(tokens[4])


def get_last_escalation() -> dict:
    """Return the escalation email details created during the current request."""
    return _last_escalation.get()


def get_tool_trace() -> list[dict]:
    """Return the tools called during the current request for the assessment view."""
    return list(_tool_trace.get())


def record_tool(name: str, summary: str = ""):
    """Add a concise tool-call record to the current request's trace."""
    _tool_trace.get().append({"name": name, "summary": summary})


def _json(data) -> str:
    """Serialize data returned by runtime tools into JSON text."""
    return json.dumps(data, default=str, ensure_ascii=False)


def search_faq(query: str) -> str:
    """Search FAQ passages with semantic FAISS and keyword BM25 retrieval."""
    record_tool("retrieve_faq", "Combined FAISS semantic search and BM25 keyword search for FAQ passages")
    hits = get_faq_store().search(query, limit=3)
    # Keep semantically close matches and strong exact-term matches from BM25.
    hits = [
        hit for hit in hits
        if (hit.get("distance") is not None and hit["distance"] <= 0.8)
        or hit.get("bm25_score", 0.0) >= 0.5
    ]
    return _json(hits)


def create_escalation(issue: str, order_id: str | None = None, product_name: str | None = None) -> str:
    """Create a support ticket and email using the verified customer and current complaint."""
    record_tool("create_escalation", "Prepared support escalation email")
    customer = _customer.get()
    # Keep the ticket focused on the complaint that triggered this escalation.
    # Related order and product details are stored in their own fields below.
    current_message = _current_message.get().strip()
    product_names = [product_name] if product_name else []
    payload = {
        "customer_name": customer.get("name", "Unknown customer"),
        "customer_email": customer.get("email", ""),
        "order_id": order_id,
        "product_names": sorted(set(product_names)),
        "issue": issue,
        "chat_context": f"user: {current_message}" if current_message else issue,
        "subject": f"Customer support escalation: {customer.get('name', 'Customer')}",
    }
    preview = create_escalation_email(payload)
    # asyncio.to_thread copies context variables into the CrewAI worker thread,
    # but replacing a ContextVar value there does not copy it back. Update the
    # shared dictionary in place so the API can return this ticket ID to chat.
    _last_escalation.get().update(preview)
    return _json({"ticket_id": preview["ticket_id"], "sent": preview["sent"], "mode": preview["mode"], "to": preview["to"], "subject": preview["subject"]})

"""Pydantic models that validate requests, agent decisions, responses, and ticket updates."""
from typing import Literal
import re

from pydantic import BaseModel, Field, field_validator


class CustomerProfile(BaseModel):
    """Validate and store the sample customer's ID, name, and email."""
    customer_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    email: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        """Reject an email value that does not have a basic valid address format."""
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("A valid customer email address is required.")
        return value


class ChatRequest(BaseModel):
    """Validate the latest customer message, selected customer profile, and recent chat history."""
    message: str = Field(min_length=1, max_length=2000)
    customer: CustomerProfile
    history: list[dict[str, str]] = Field(default_factory=list, max_length=20)


class ToolCall(BaseModel):
    """Represent one tool name and its short explanation in the response trace."""
    name: str
    summary: str = ""


class ChatResponse(BaseModel):
    """Define the answer and routing details returned by the chat endpoint."""
    answer: str
    manager_decision: Literal["order", "support"]
    process_type: str
    agent: str
    tool_calls: list[ToolCall]
    escalation_sent: bool = False
    email_preview: dict | None = None


class IntentDecision(BaseModel):
    """Validate the manager agent's chosen process type, route, reason, and confidence."""
    process_type: Literal["product_search", "order_lookup", "cart_update", "place_order", "faq", "escalation"]
    route: Literal["order", "support"]
    reason: str
    confidence: float = Field(ge=0, le=1)
    escalation_required: bool = False


class EscalationDraft(BaseModel):
    """Define the customer, order, issue, and context fields saved for an escalation."""
    customer_name: str
    customer_email: str
    order_id: str | None = None
    product_names: list[str] = Field(default_factory=list)
    issue: str
    chat_context: str
    subject: str


class EscalationUpdate(BaseModel):
    """Validate allowed status changes and resolution notes for a support ticket."""
    resolution_status: Literal["Open", "In Progress", "Resolved"]
    resolution_notes: str = Field(default="", max_length=4000)

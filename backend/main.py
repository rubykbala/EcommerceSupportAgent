"""FastAPI entry point. HTTP endpoints are async and schemas are validated by Pydantic."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .agents import handle_message
from .data_store import ensure_workbooks, list_customers
from .escalation_store import list_escalation_tickets, update_escalation_ticket
from .mcp_client import call_excel_tool, parse_mcp_json
from .rag import get_faq_store
from .schemas import ChatRequest, ChatResponse, EscalationUpdate

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Prepare the workbooks and FAQ vector store when FastAPI starts, then release app resources on shutdown."""
    ensure_workbooks()
    try:
        count = get_faq_store().rebuild()
        logger.info("FAQ vector store ready with %s passages", count)
    except Exception:
        logger.exception("FAQ vector store initialization failed")
    yield


app = FastAPI(
    title="E-commerce Support Agent API",
    description="Streamlit chat API with CrewAI routing, Excel tools, FAQ RAG, and Gmail escalation.",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    """Expose a small endpoint that confirms the FastAPI service is running."""
    return {"status": "ok", "service": "ecommerce-support-agent"}


@app.get("/customers")
async def customers():
    """Return the sample customer accounts for the Streamlit selector."""
    return list_customers()


@app.get("/products")
async def products(query: str = "", max_price: float | None = None):
    """Search the product workbook through the Excel MCP server."""
    result = await call_excel_tool("search_products", {"query": query, "max_price": max_price})
    return parse_mcp_json(result)


@app.get("/cart/{customer_id}")
async def cart(customer_id: str):
    """Verify the sample customer, then read their active cart through the Excel MCP server."""
    customer = next((c for c in list_customers() if c["customer_id"] == customer_id), None)
    if not customer:
        raise HTTPException(status_code=404, detail="Sample customer not found")
    result = await call_excel_tool("read_cart_items", {"customer_id": customer_id, "customer_email": customer["email"]})
    return parse_mcp_json(result)


@app.get("/orders/{customer_id}")
async def orders(customer_id: str):
    """Verify the sample customer, then read their order history through the Excel MCP server."""
    customer = next((c for c in list_customers() if c["customer_id"] == customer_id), None)
    if not customer:
        raise HTTPException(status_code=404, detail="Sample customer not found")
    result = await call_excel_tool("lookup_customer_orders", {"customer_id": customer_id, "customer_email": customer["email"]})
    return parse_mcp_json(result)


@app.get("/escalations")
async def escalations():
    """Return the local support inbox for the assignment's staff view."""
    return list_escalation_tickets()


@app.get("/customers/{customer_id}/escalations")
async def customer_escalations(customer_id: str):
    """Return only the ticket tracking fields for the selected sample customer."""
    # Resolve the sample profile first so a customer cannot request another profile's tickets by email.
    customer = next((item for item in list_customers() if item["customer_id"] == customer_id), None)
    if not customer:
        raise HTTPException(status_code=404, detail="Sample customer not found")

    # Restrict this customer-facing response to tickets registered under the profile email.
    tickets = [
        ticket for ticket in list_escalation_tickets()
        if ticket.get("customer_email", "").lower() == customer["email"].lower()
    ]

    # Return only the information needed to track progress, not internal email/chat details.
    visible_fields = (
        "ticket_id", "created_at", "updated_at", "order_id", "product_names",
        "issue", "resolution_status", "resolution_notes",
    )
    return [{field: ticket.get(field) for field in visible_fields} for ticket in tickets]


@app.patch("/escalations/{ticket_id}")
async def update_escalation(ticket_id: str, payload: EscalationUpdate):
    """Update resolution status and notes for a tracked support ticket."""
    ticket = update_escalation_ticket(ticket_id, payload.resolution_status, payload.resolution_notes)
    if not ticket:
        raise HTTPException(status_code=404, detail="Escalation ticket not found")
    return ticket


@app.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest):
    """Validate the customer profile, run the agent workflow, and return its answer and trace."""
    try:
        known_customer = next((customer for customer in list_customers() if customer["customer_id"] == payload.customer.customer_id), None)
        if not known_customer or known_customer["email"].lower() != payload.customer.email.lower():
            raise HTTPException(status_code=403, detail="The sample customer profile is not recognized.")
        logger.info("Chat request accepted for customer_id=%s", payload.customer.customer_id)
        result = await handle_message(
            message=payload.message.strip(),
            customer=known_customer,
            history=payload.history,
        )
        return ChatResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Chat handling failed")
        raise HTTPException(status_code=500, detail="The assistant could not process this request. Check backend logs.") from exc


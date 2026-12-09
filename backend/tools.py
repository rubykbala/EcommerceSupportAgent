"""Custom Python tools exposed to CrewAI agents."""
from contextvars import ContextVar
import json
import re
from typing import Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from .data_store import append_cart_item, checkout_cart, get_product, list_products, lookup_orders, read_cart, remove_cart_item, update_cart_item
from .email_service import create_escalation_email
from .rag import get_faq_store

_customer: ContextVar[dict] = ContextVar("customer", default={})
_history: ContextVar[list] = ContextVar("history", default=[])
_last_escalation: ContextVar[dict] = ContextVar("last_escalation", default={})
_tool_trace: ContextVar[list] = ContextVar("tool_trace", default=[])


def set_request_context(customer: dict, history: list):
    """Store customer and conversation history for the legacy CrewAI tool classes."""
    return (_customer.set(customer), _history.set(history), _last_escalation.set({}), _tool_trace.set([]))


def reset_request_context(tokens):
    """Restore the prior context after a legacy tool request completes."""
    _customer.reset(tokens[0])
    _history.reset(tokens[1])
    _last_escalation.reset(tokens[2])
    _tool_trace.reset(tokens[3])


def get_last_escalation() -> dict:
    """Return the last escalation created by a legacy tool."""
    return _last_escalation.get()


def get_tool_trace() -> list[dict]:
    """Return the legacy tool-call trace for the current request."""
    return list(_tool_trace.get())


def record_tool(name: str, summary: str = ""):
    """Add a tool name and explanation to the legacy request trace."""
    _tool_trace.get().append({"name": name, "summary": summary})


def _json(data) -> str:
    """Serialize a legacy tool result as JSON text."""
    return json.dumps(data, default=str, ensure_ascii=False)


class SearchProductsInput(BaseModel):
    """Define the search terms and optional price limit accepted by the product-search tool."""
    query: str = Field(default="", description="Product, category, or feature to search for")
    max_price: float | None = Field(default=None, ge=0, description="Optional maximum price")


class SearchProductsTool(BaseTool):
    """Search the Excel product catalog for matching products."""
    name: str = "search_products"
    description: str = "Search the sample product Excel sheet for matching products and optional maximum price."
    args_schema: Type[BaseModel] = SearchProductsInput

    def _run(self, query: str = "", max_price: float | None = None) -> str:
        """Read matching products and return their details as JSON."""
        record_tool(self.name, "Read the Products sheet")
        products = list_products(query, max_price)
        return _json([{k: p[k] for k in ("ProductID", "ProductName", "Category", "Description", "Price", "Stock")} for p in products])


class AddCartInput(BaseModel):
    """Define the product name and quantity accepted by the add-to-cart tool."""
    product_name: str = Field(description="Exact or close product name from the product list")
    quantity: int = Field(default=1, ge=1, le=20)


class AddCartTool(BaseTool):
    """Add one or more validated products to the customer's Excel cart."""
    name: str = "append_cart_item"
    description: str = "Validate a product and quantity, then append a cart row in product_cart.xlsx for the signed-in customer."
    args_schema: Type[BaseModel] = AddCartInput

    def _run(self, product_name: str, quantity: int = 1) -> str:
        """Validate the customer and product, then append the requested quantity to the cart."""
        record_tool(self.name, "Validated product and appended a Cart row")
        product = get_product(product_name)
        if not product:
            return "Product not found. Search the product list first and ask the customer to choose an available item."
        already_in_cart = sum(int(item["Quantity"]) for item in read_cart(_customer.get().get("customer_id", "")) if item["ProductID"] == product["ProductID"])
        if already_in_cart + quantity > int(product["Stock"]):
            return "Validation error: the requested quantity exceeds the available sample stock."
        try:
            return _json(append_cart_item(_customer.get(), product, quantity))
        except ValueError as exc:
            return f"Validation error: {exc}"


class ReadCartInput(BaseModel):
    """Define the confirmation value accepted before cart checkout."""
    confirm: bool = Field(default=True, description="Set true to read the signed-in customer's cart")


class ReadCartTool(BaseTool):
    """Read the customer's active cart and optionally start checkout."""
    name: str = "read_cart"
    description: str = "Read the signed-in customer's current cart from product_cart.xlsx."
    args_schema: Type[BaseModel] = ReadCartInput

    def _run(self, confirm: bool = True) -> str:
        """Read cart contents and check whether checkout was explicitly confirmed."""
        record_tool(self.name, "Read the signed-in customer's Cart rows")
        return _json(read_cart(_customer.get().get("customer_id", "")))


class UpdateCartInput(BaseModel):
    """Define the product and replacement quantity for a cart update."""
    product_name: str = Field(description="Exact product name already in the signed-in customer's cart")
    quantity: int = Field(ge=1, le=20)


class UpdateCartTool(BaseTool):
    """Change the quantity of a product already in the customer's active cart."""
    name: str = "update_cart_quantity"
    description: str = "Update the quantity of an existing cart item after validating sample stock."
    args_schema: Type[BaseModel] = UpdateCartInput

    def _run(self, product_name: str, quantity: int) -> str:
        """Validate the profile and update the selected cart item's quantity."""
        record_tool(self.name, "Updated an existing Cart row quantity")
        try:
            return _json(update_cart_item(_customer.get().get("customer_id", ""), product_name, quantity))
        except ValueError as exc:
            return f"Validation error: {exc}"


class RemoveCartInput(BaseModel):
    """Define which product should be removed from the active cart."""
    product_name: str = Field(description="Exact product name to remove from the signed-in customer's cart")


class RemoveCartTool(BaseTool):
    """Remove a product from the customer's active cart."""
    name: str = "remove_cart_item"
    description: str = "Remove a product row from the signed-in customer's cart workbook."
    args_schema: Type[BaseModel] = RemoveCartInput

    def _run(self, product_name: str) -> str:
        """Validate the profile and remove the selected product from the cart."""
        record_tool(self.name, "Removed the matching active Cart row")
        try:
            return _json(remove_cart_item(_customer.get().get("customer_id", ""), product_name))
        except ValueError as exc:
            return f"Validation error: {exc}"


class PlaceOrderInput(BaseModel):
    """Define the explicit confirmation required to place an order."""
    confirm: bool = Field(description="Must be true only when the customer explicitly asked to place or checkout the order")


class PlaceOrderTool(BaseTool):
    """Convert the customer's active cart into a confirmed order."""
    name: str = "place_order"
    description: str = "Create an order from the signed-in customer's cart only after the customer explicitly requests checkout."
    args_schema: Type[BaseModel] = PlaceOrderInput

    def _run(self, confirm: bool) -> str:
        """Require confirmation, verify the profile, and write the order to Excel."""
        record_tool(self.name, "Created order rows from the signed-in customer's cart")
        if not confirm:
            return "Order was not placed. Ask the customer to confirm checkout."
        try:
            return _json(checkout_cart(_customer.get()))
        except ValueError as exc:
            return f"Validation error: {exc}"


class LookupOrdersInput(BaseModel):
    """Define optional order ID and product filters for order lookup."""
    order_id: str | None = Field(default=None, description="Optional order ID, for example ORD-1042")


class LookupOrdersTool(BaseTool):
    """Find the signed-in customer's matching orders."""
    name: str = "lookup_orders"
    description: str = "Look up orders for the signed-in customer's email only. Never accept a different customer's email."
    args_schema: Type[BaseModel] = LookupOrdersInput

    def _run(self, order_id: str | None = None) -> str:
        """Verify the sample profile and return the requested order records."""
        record_tool(self.name, "Read Orders rows scoped to the signed-in customer's email")
        email = _customer.get().get("email", "")
        orders = lookup_orders(email, order_id)
        return _json(orders or {"message": "No matching orders found for the signed-in customer."})


class FAQSearchInput(BaseModel):
    """Define the customer's FAQ search question."""
    query: str = Field(description="Customer question to search in the FAQ knowledge base")


class FAQSearchTool(BaseTool):
    """Retrieve relevant answers using the local FAISS and BM25 hybrid index."""
    name: str = "retrieve_faq"
    description: str = "Retrieve relevant passages from FAQ PDFs using semantic FAISS and keyword BM25 search. Answer only from retrieved passages."
    args_schema: Type[BaseModel] = FAQSearchInput

    def _run(self, query: str) -> str:
        """Run hybrid FAISS and BM25 retrieval and serialize matching FAQ passages."""
        record_tool(self.name, "Combined FAISS semantic search and BM25 keyword search")
        hits = get_faq_store().search(query, limit=3)
        hits = [
            hit for hit in hits
            if (hit.get("distance") is not None and hit["distance"] <= 0.8)
            or hit.get("bm25_score", 0.0) >= 0.5
        ]
        return _json(hits)


class EscalationInput(BaseModel):
    """Define the issue and any known order or product for a support escalation."""
    issue: str = Field(description="Concise issue reported by the customer")
    order_id: str | None = Field(default=None, description="Order ID if identified")
    product_name: str | None = Field(default=None, description="Ordered product if identified")


class EscalateTool(BaseTool):
    """Create a tracked support escalation and prepare its email."""
    name: str = "create_escalation"
    description: str = "Prepare a customer-service escalation with customer identity, related order/product, issue, and recent chat."
    args_schema: Type[BaseModel] = EscalationInput

    def _run(self, issue: str, order_id: str | None = None, product_name: str | None = None) -> str:
        """Combine the customer profile and complaint details, then save the escalation."""
        record_tool(self.name, "Prepared support escalation email")
        customer = _customer.get()
        recent = _history.get()[-8:]
        context = "\n".join(f"{item.get('role', 'user')}: {item.get('content', '')}" for item in recent)
        product_names = [product_name] if product_name else []
        payload = {
            "customer_name": customer.get("name", "Unknown customer"),
            "customer_email": customer.get("email", ""),
            "order_id": order_id,
            "product_names": sorted(set(product_names)),
            "issue": issue,
            "chat_context": context or issue,
            "subject": f"Customer support escalation: {customer.get('name', 'Customer')}",
        }
        preview = create_escalation_email(payload)
        _last_escalation.set(preview)
        return _json({"sent": preview["sent"], "mode": preview["mode"], "to": preview["to"], "subject": preview["subject"]})


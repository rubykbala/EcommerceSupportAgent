"""Local stdio MCP server that exposes the sample Excel workbooks as tools."""
import json
import os
from datetime import date, datetime
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .data_store import (
    SAMPLE_CUSTOMERS,
    append_cart_item,
    checkout_cart,
    get_product,
    list_products,
    lookup_orders,
    read_cart,
    remove_cart_item,
    update_cart_item,
)

mcp = FastMCP("ecommerce-excel")


def _json(value) -> str:
    """Convert tool results to JSON text so they can travel through the MCP protocol."""
    return json.dumps(value, default=lambda item: item.isoformat() if isinstance(item, (date, datetime)) else str(item), ensure_ascii=False)


def _get_customer(customer_id: str, customer_email: str) -> dict:
    """Verify that a supplied customer ID and email belong to a known sample account."""
    customer = next((item for item in SAMPLE_CUSTOMERS if item["customer_id"] == customer_id), None)
    if not customer or customer["email"].lower() != customer_email.lower():
        raise ValueError("Customer profile did not match a known sample account.")
    return customer


def _record_tool(name: str):
    """Write tool names only so the parent app can show a real MCP trace."""
    trace_file = os.getenv("EXCEL_MCP_TRACE_FILE")
    if trace_file:
        path = Path(trace_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as file:
            file.write(json.dumps({"name": name, "summary": "Called the Excel MCP server"}) + "\n")


@mcp.tool()
def search_products(query: str = "", max_price: float | None = None) -> str:
    """Search the catalog and return customer-safe details without stock counts or internal identifiers."""
    _record_tool("search_products")
    products = list_products(query, max_price)
    # Keep inventory and internal catalog fields in Excel; the agent only needs details it can show customers.
    return _json([{key: item[key] for key in ("ProductName", "Category", "ProductType", "Description", "Price")} for item in products])


@mcp.tool()
def read_cart_items(customer_id: str, customer_email: str) -> str:
    """Read cart rows from product_cart.xlsx for the verified sample customer."""
    _record_tool("read_cart_items")
    _get_customer(customer_id, customer_email)
    return _json(read_cart(customer_id))


@mcp.tool()
def append_cart_item_mcp(customer_id: str, customer_email: str, product_name: str, quantity: int = 1) -> str:
    """Validate a product and append a cart row for the verified sample customer."""
    _record_tool("append_cart_item_mcp")
    customer = _get_customer(customer_id, customer_email)
    product = get_product(product_name)
    if not product:
        raise ValueError("Product not found. Search the Products sheet and choose a listed product.")
    active_quantity = sum(int(item["Quantity"]) for item in read_cart(customer_id) if item["ProductID"] == product["ProductID"])
    if active_quantity + quantity > int(product["Stock"]):
        raise ValueError("Requested quantity exceeds available sample stock.")
    return _json(append_cart_item(customer, product, quantity))


@mcp.tool()
def update_cart_quantity_mcp(customer_id: str, customer_email: str, product_name: str, quantity: int) -> str:
    """Update an existing cart quantity after validating stock and customer ownership."""
    _record_tool("update_cart_quantity_mcp")
    _get_customer(customer_id, customer_email)
    return _json(update_cart_item(customer_id, product_name, quantity))


@mcp.tool()
def remove_cart_item_mcp(customer_id: str, customer_email: str, product_name: str) -> str:
    """Remove a product from the verified sample customer's cart."""
    _record_tool("remove_cart_item_mcp")
    _get_customer(customer_id, customer_email)
    return _json(remove_cart_item(customer_id, product_name))


@mcp.tool()
def lookup_customer_orders(
    customer_id: str,
    customer_email: str,
    order_id: str | None = None,
    product_name: str | None = None,
) -> str:
    """Read verified customer orders, optionally filtering by order ID or product name/keyword."""
    _record_tool("lookup_customer_orders")
    customer = _get_customer(customer_id, customer_email)
    orders = lookup_orders(customer["email"], order_id, product_name)
    return _json(orders or {"message": "No matching orders found for this sample customer."})


@mcp.tool()
def place_customer_order(customer_id: str, customer_email: str, confirm: bool) -> str:
    """Append the verified customer's cart to orders.xlsx only after explicit checkout confirmation."""
    _record_tool("place_customer_order")
    if not confirm:
        raise ValueError("Checkout was not confirmed. Ask the customer before placing the order.")
    customer = _get_customer(customer_id, customer_email)
    return _json(checkout_cart(customer))


if __name__ == "__main__":
    # MCP stdio reserves stdout for JSON-RPC; log output should go to stderr.
    mcp.run(transport="stdio")

"""Excel persistence layer. Agents call tools; tools call this module."""
from datetime import datetime, timedelta
from pathlib import Path
import re
from threading import RLock

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.table import Table, TableStyleInfo

from .config import DATA_DIR, PRODUCT_CART_FILE, ORDERS_FILE

_lock = RLock()

PRODUCT_HEADERS = ["ProductID", "ProductName", "Category", "Description", "HowToUse", "Price", "Stock", "SKU", "ProductType", "SearchTerms"]
CART_HEADERS = ["CartItemID", "CustomerID", "CustomerName", "CustomerEmail", "ProductID", "ProductName", "Quantity", "UnitPrice", "AddedAt", "Status"]
ORDER_HEADERS = ["OrderID", "CreatedAt", "CustomerID", "CustomerName", "CustomerEmail", "ProductID", "ProductName", "Quantity", "UnitPrice", "LineTotal", "Status", "EstimatedDelivery"]

SAMPLE_PRODUCTS = [
    ["P-1001", "Aloe Daily Moisturizer", "Skincare", "Lightweight aloe moisturizer for daily hydration.", "Apply a small amount to clean skin morning and evening. Patch test before first use.", 2220.00, 48, "ALOE-24", "Moisturizer", "face moisturizer, moisturizing, hydration, dry skin"],
    ["P-1002", "Vitamin C Serum", "Skincare", "Brightening serum with vitamin C for a simple morning routine.", "Use 2 to 3 drops after cleansing in the morning. Follow with moisturizer and sunscreen.", 3010.00, 35, "VITC-32", "Serum", "vitamin c, brightening, antioxidant, morning routine"],
    ["P-1003", "Gentle Foaming Cleanser", "Skincare", "A mild, fragrance-free face cleanser.", "Massage onto wet skin for about 30 seconds and rinse. Use morning and evening.", 1670.00, 64, "CLN-18", "Cleanser", "face wash, gentle cleanser, cleansing, fragrance free"],
    ["P-1004", "Mineral Sunscreen SPF 50", "Sun Care", "Broad-spectrum mineral sunscreen for daily use.", "Apply generously 15 minutes before sun exposure. Reapply every 2 hours when outdoors.", 2500.00, 52, "SUN-27", "Sunscreen", "sun protection, spf, mineral sunblock, outdoors"],
    ["P-1005", "Calming Night Cream", "Skincare", "A richer evening moisturizer for dry or sensitive-feeling skin.", "Apply a thin layer as the final step of your evening routine.", 2690.00, 21, "NIGHT-29", "Night Cream", "night moisturizer, moisturizer, dry skin, evening cream"],
    ["P-1006", "Hyaluronic Hydration Mist", "Skincare", "A refreshing mist for a quick hydration boost.", "Mist over clean skin or makeup as needed. Keep eyes closed during application.", 1530.00, 70, "MIST-16", "Hydration Mist", "hydration, hydrating, face mist, moisturizer alternative"],
    ["P-1007", "Shea Hand Balm", "Body Care", "Concentrated hand balm with shea butter.", "Massage a pea-sized amount into hands whenever they feel dry.", 1110.00, 90, "HAND-12", "Hand Balm", "hand cream, dry hands, shea butter, hand moisturizer"],
    ["P-1008", "Tea Tree Spot Gel", "Skincare", "Targeted spot-care gel for occasional blemishes.", "Dab a small amount onto the affected area once daily. Stop if irritation occurs.", 1340.00, 28, "SPOT-14", "Spot Gel", "blemish gel, spot treatment, targeted gel, breakouts"],
    ["P-1009", "Oat Barrier Body Lotion", "Body Care", "Unscented lotion for everyday body hydration.", "Apply to clean, dry skin after bathing or whenever needed.", 2040.00, 43, "OAT-22", "Body Lotion", "moisturizer, body moisturizer, moisturizing lotion, dry skin, body hydration"],
    ["P-1010", "Rosewater Toner", "Skincare", "A gentle hydrating toner for use after cleansing.", "Apply with clean hands or a cotton pad after cleansing. Avoid direct contact with eyes.", 1810.00, 31, "ROSE-19", "Toner", "face toner, hydrating toner, rosewater, after cleansing"],
]

SAMPLE_CUSTOMERS = [
    {"customer_id": "C-2001", "name": "Asha Kumar", "email": "asha.kumar@example.com"},
    {"customer_id": "C-2002", "name": "Ravi Shah", "email": "ravi.shah@example.com"},
    {"customer_id": "C-2003", "name": "Maya Patel", "email": "maya.patel@example.com"},
]


def _style_sheet(ws, headers: list[str], rows: list[list]):
    """Write headers and rows to a workbook sheet, then apply readable formatting and currency formats."""
    ws.append(headers)
    for row in rows:
        ws.append(row)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for cell in ws[1]:
        cell.font = Font(name="Aptos", bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="233B50")
        cell.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 24
    for column in ws.columns:
        letter = column[0].column_letter
        max_len = max((len(str(cell.value or "")) for cell in column[:80]), default=10)
        ws.column_dimensions[letter].width = min(max(max_len + 2, 13), 42)
    if len(rows) > 0:
        end = ws.cell(row=ws.max_row, column=ws.max_column).coordinate
        table_name = re.sub(r"\W", "", ws.title) + "Table"
        table = Table(displayName=table_name, ref=f"A1:{end}")
        table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True, showColumnStripes=False)
        ws.add_table(table)
    currency_columns = {"Price": "₹#,##0.00", "UnitPrice": "₹#,##0.00", "LineTotal": "₹#,##0.00"}
    for column_index, header in enumerate(headers, start=1):
        if header in currency_columns:
            for row_index in range(2, ws.max_row + 1):
                ws.cell(row_index, column_index).number_format = currency_columns[header]


def ensure_workbooks():
    """Create the sample product/cart and order workbooks when they are missing."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with _lock:
        if not PRODUCT_CART_FILE.exists():
            wb = Workbook()
            products = wb.active
            products.title = "Products"
            _style_sheet(products, PRODUCT_HEADERS, SAMPLE_PRODUCTS)
            cart = wb.create_sheet("Cart")
            _style_sheet(cart, CART_HEADERS, [])
            wb.save(PRODUCT_CART_FILE)
        if not ORDERS_FILE.exists():
            wb = Workbook()
            ws = wb.active
            ws.title = "Orders"
            now = datetime.now().replace(microsecond=0)
            sample_rows = [
                ["ORD-1042", now - timedelta(days=2), "C-2001", "Asha Kumar", "asha.kumar@example.com", "P-1001", "Aloe Daily Moisturizer", 1, 2220.00, 2220.00, "Shipped", (now + timedelta(days=2)).date()],
                ["ORD-1043", now - timedelta(days=1), "C-2002", "Ravi Shah", "ravi.shah@example.com", "P-1003", "Gentle Foaming Cleanser", 2, 1670.00, 3340.00, "Processing", (now + timedelta(days=4)).date()],
                ["ORD-1043", now - timedelta(days=1), "C-2002", "Ravi Shah", "ravi.shah@example.com", "P-1007", "Shea Hand Balm", 1, 1110.00, 1110.00, "Processing", (now + timedelta(days=4)).date()],
                ["ORD-1044", now - timedelta(hours=5), "C-2003", "Maya Patel", "maya.patel@example.com", "P-1002", "Vitamin C Serum", 1, 3010.00, 3010.00, "Confirmed", (now + timedelta(days=5)).date()],
                ["ORD-1045", now - timedelta(days=6), "C-2001", "Asha Kumar", "asha.kumar@example.com", "P-1004", "Mineral Sunscreen SPF 50", 1, 2500.00, 2500.00, "Delivered", (now - timedelta(days=3)).date()],
                ["ORD-1046", now - timedelta(days=4), "C-2002", "Ravi Shah", "ravi.shah@example.com", "P-1006", "Hyaluronic Hydration Mist", 1, 1530.00, 1530.00, "Shipped", (now + timedelta(days=1)).date()],
                ["ORD-1047", now - timedelta(days=8), "C-2003", "Maya Patel", "maya.patel@example.com", "P-1003", "Gentle Foaming Cleanser", 1, 1670.00, 1670.00, "Delivered", (now - timedelta(days=4)).date()],
                ["ORD-1048", now - timedelta(days=9), "C-2001", "Asha Kumar", "asha.kumar@example.com", "P-1005", "Calming Night Cream", 1, 2690.00, 2690.00, "Processing", (now + timedelta(days=1)).date()],
                ["ORD-1049", now - timedelta(days=11), "C-2002", "Ravi Shah", "ravi.shah@example.com", "P-1009", "Oat Barrier Body Lotion", 1, 2040.00, 2040.00, "Delivered", (now - timedelta(days=6)).date()],
                ["ORD-1050", now - timedelta(days=5), "C-2003", "Maya Patel", "maya.patel@example.com", "P-1010", "Rosewater Toner", 2, 1810.00, 3620.00, "Shipped", (now + timedelta(days=1)).date()],
                ["ORD-1051", now - timedelta(days=3), "C-2001", "Asha Kumar", "asha.kumar@example.com", "P-1008", "Tea Tree Spot Gel", 1, 1340.00, 1340.00, "Confirmed", (now + timedelta(days=3)).date()],
            ]
            _style_sheet(ws, ORDER_HEADERS, sample_rows)
            for r in range(2, ws.max_row + 1):
                ws.cell(r, 2).number_format = "yyyy-mm-dd hh:mm"
                ws.cell(r, 9).number_format = "₹#,##0.00"
                ws.cell(r, 10).number_format = "₹#,##0.00"
                ws.cell(r, 12).number_format = "yyyy-mm-dd"
            wb.save(ORDERS_FILE)


def list_products(query: str = "", max_price: float | None = None) -> list[dict]:
    """Read products from Excel and optionally filter them by search terms and maximum price."""
    ensure_workbooks()
    with _lock:
        ws = load_workbook(PRODUCT_CART_FILE, data_only=True)["Products"]
        headers = [c.value for c in ws[1]]
        products = [dict(zip(headers, row)) for row in ws.iter_rows(min_row=2, values_only=True) if row[0]]
    terms = [t.lower() for t in re.findall(r"[a-z0-9]+", query) if len(t) > 2]
    terms = list(dict.fromkeys(terms + [t[:-1] for t in terms if t.endswith("s") and len(t) > 3]))
    if terms:
        products = [p for p in products if any(t in " ".join(str(p.get(k, "")) for k in ("ProductName", "Category", "ProductType", "SearchTerms", "Description")).lower() for t in terms)]
    if max_price is not None:
        products = [p for p in products if float(p.get("Price", 0)) <= max_price]
    return products


def get_product(product_id: str) -> dict | None:
    """Find one product by its ID, name, or SKU."""
    matches = list_products()
    key = product_id.strip().lower()
    for product in matches:
        if key in (str(product["ProductID"]).lower(), str(product["ProductName"]).lower(), str(product["SKU"]).lower()):
            return product
    return None


def list_customers() -> list[dict]:
    """Return copies of the sample customer profiles used by the demo."""
    return SAMPLE_CUSTOMERS.copy()


def read_cart(customer_id: str) -> list[dict]:
    """Read only the selected customer's active cart rows from the workbook."""
    ensure_workbooks()
    with _lock:
        ws = load_workbook(PRODUCT_CART_FILE, data_only=True)["Cart"]
        headers = [c.value for c in ws[1]]
        return [dict(zip(headers, row)) for row in ws.iter_rows(min_row=2, values_only=True) if row[0] and str(row[1]) == customer_id and row[-1] == "In Cart"]


def append_cart_item(customer: dict, product: dict, quantity: int) -> dict:
    """Validate a product and quantity, then append a new active cart row to Excel."""
    if not isinstance(quantity, int) or quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be a whole number from 1 to 20.")
    if not product or quantity > int(product["Stock"]):
        raise ValueError("The selected product is unavailable in that quantity.")
    ensure_workbooks()
    with _lock:
        wb = load_workbook(PRODUCT_CART_FILE)
        ws = wb["Cart"]
        item_id = f"CART-{datetime.now():%y%m%d%H%M%S}-{ws.max_row:03d}"
        ws.append([item_id, customer["customer_id"], customer["name"], customer["email"], product["ProductID"], product["ProductName"], quantity, float(product["Price"]), datetime.now().replace(microsecond=0), "In Cart"])
        wb.save(PRODUCT_CART_FILE)
    return {"cart_item_id": item_id, "product_name": product["ProductName"], "quantity": quantity, "unit_price": float(product["Price"])}


def update_cart_item(customer_id: str, product_name: str, quantity: int) -> dict:
    """Validate and update the quantity of an existing active cart item."""
    if not isinstance(quantity, int) or quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be a whole number from 1 to 20.")
    ensure_workbooks()
    product = get_product(product_name)
    if not product:
        raise ValueError("Product not found. Search products and use the exact product name.")
    with _lock:
        wb = load_workbook(PRODUCT_CART_FILE)
        ws = wb["Cart"]
        rows = [r for r in range(2, ws.max_row + 1) if str(ws.cell(r, 2).value) == customer_id and ws.cell(r, 5).value == product["ProductID"] and ws.cell(r, 10).value == "In Cart"]
        if not rows:
            raise ValueError("That product is not in your cart.")
        if quantity > int(product["Stock"]):
            raise ValueError("The requested quantity exceeds available sample stock.")
        ws.cell(rows[-1], 7).value = quantity
        wb.save(PRODUCT_CART_FILE)
    return {"product_name": product["ProductName"], "quantity": quantity}


def remove_cart_item(customer_id: str, product_name: str) -> dict:
    """Remove matching active cart rows while preserving already-ordered history."""
    ensure_workbooks()
    product = get_product(product_name)
    if not product:
        raise ValueError("Product not found. Search products and use the exact product name.")
    with _lock:
        wb = load_workbook(PRODUCT_CART_FILE)
        ws = wb["Cart"]
        rows = [r for r in range(2, ws.max_row + 1) if str(ws.cell(r, 2).value) == customer_id and ws.cell(r, 5).value == product["ProductID"] and ws.cell(r, 10).value == "In Cart"]
        if not rows:
            raise ValueError("That product is not in your cart.")
        for row in reversed(rows):
            ws.delete_rows(row, 1)
        wb.save(PRODUCT_CART_FILE)
    return {"product_name": product["ProductName"], "removed_rows": len(rows)}


def checkout_cart(customer: dict) -> dict:
    """Copy active cart rows into the Orders workbook and mark their cart rows as ordered."""
    items = read_cart(customer["customer_id"])
    if not items:
        raise ValueError("Your cart is empty. Add a product before placing an order.")
    ensure_workbooks()
    with _lock:
        wb_orders = load_workbook(ORDERS_FILE)
        ws_orders = wb_orders["Orders"]
        prior_ids = [str(row[0]) for row in ws_orders.iter_rows(min_row=2, values_only=True) if row[0]]
        max_id = max([int(i.split("-")[1]) for i in prior_ids if re.fullmatch(r"ORD-\d+", i)] or [1041])
        order_id = f"ORD-{max_id + 1}"
        created = datetime.now().replace(microsecond=0)
        eta = (created + timedelta(days=4)).date()
        rows = []
        total = 0.0
        for item in items:
            line_total = round(float(item["UnitPrice"]) * int(item["Quantity"]), 2)
            total += line_total
            rows.append([order_id, created, customer["customer_id"], customer["name"], customer["email"], item["ProductID"], item["ProductName"], int(item["Quantity"]), float(item["UnitPrice"]), line_total, "Confirmed", eta])
        for row in rows:
            ws_orders.append(row)
        wb_orders.save(ORDERS_FILE)

        wb_cart = load_workbook(PRODUCT_CART_FILE)
        ws_cart = wb_cart["Cart"]
        for row_idx in range(2, ws_cart.max_row + 1):
            if str(ws_cart.cell(row_idx, 2).value) == customer["customer_id"] and ws_cart.cell(row_idx, 10).value == "In Cart":
                ws_cart.cell(row_idx, 10).value = f"Ordered {order_id}"
        wb_cart.save(PRODUCT_CART_FILE)
    return {"order_id": order_id, "item_count": len(rows), "total": round(total, 2), "estimated_delivery": eta.isoformat(), "items": [r[6] for r in rows]}


def _order_product_terms(product_name: str | None) -> list[str]:
    """Keep meaningful product words and discard common order-status wording."""
    ignored = {
        "a", "an", "and", "are", "arrive", "arrived", "been", "can", "check",
        "details", "delivery", "did", "do", "for", "from", "have", "i", "is",
        "know", "me", "my", "of", "on", "order", "orders", "please", "received",
        "status", "the", "this", "to", "track", "tracking", "update", "waiting", "was",
        "where", "when", "with", "yet", "not",
    }
    return [word for word in re.findall(r"[a-z0-9]+", (product_name or "").casefold()) if word not in ignored]


def lookup_orders(
    customer_email: str,
    order_id: str | None = None,
    product_name: str | None = None,
) -> list[dict]:
    """Find and group one customer's orders, with optional order-ID or product-name filtering."""
    ensure_workbooks()
    with _lock:
        ws = load_workbook(ORDERS_FILE, data_only=True)["Orders"]
        headers = [c.value for c in ws[1]]
        matches = [dict(zip(headers, row)) for row in ws.iter_rows(min_row=2, values_only=True) if row[0] and str(row[4]).lower() == customer_email.lower()]
    if order_id:
        matches = [row for row in matches if str(row["OrderID"]).lower() == order_id.lower()]
    product_terms = _order_product_terms(product_name)
    if product_name:
        if not product_terms:
            return []
        matching_order_ids = {
            str(row["OrderID"])
            for row in matches
            if all(term in str(row.get("ProductName", "")).casefold() for term in product_terms)
        }
        # Keep the complete order total/status, but only include matching product lines.
        matches = [row for row in matches if str(row["OrderID"]) in matching_order_ids]
    grouped = {}
    for row in matches:
        group = grouped.setdefault(row["OrderID"], {k: row[k] for k in ("OrderID", "CreatedAt", "CustomerName", "Status", "EstimatedDelivery")} | {"items": [], "total": 0.0})
        group["items"].append({"name": row["ProductName"], "quantity": row["Quantity"], "line_total": row["LineTotal"]})
        group["total"] += float(row["LineTotal"] or 0)
    if product_name and product_terms:
        for order in grouped.values():
            order["items"] = [
                item for item in order["items"]
                if all(term in str(item["name"]).casefold() for term in product_terms)
            ]
    return sorted(grouped.values(), key=lambda group: group["CreatedAt"], reverse=True)


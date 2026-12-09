# E-commerce Support Agent

A beginner-friendly sample customer-support engine with a Streamlit chat UI, FastAPI backend, two Excel workbooks, and FAQ retrieval using hybrid BM25 keyword search and a local FAISS vector index.

## What happens when a customer sends a message

1. Streamlit sends the message and the signed-in customer's profile to FastAPI.
2. The **manager agent** selects a process type: `product_search`, `order_lookup`, `cart_update`, `place_order`, `faq`, or `escalation`.
3. The manager hands the request to the **order agent** or **support agent**. Each agent can use only its relevant tools.
4. The order agent connects to the local **Excel MCP server**. MCP tools validate inputs and read or update the workbooks. The support agent searches the FAQ vector database or prepares an escalation email.
5. The result and tool trace are returned to Streamlit. Excel changes are immediately visible in the sample data files.

This is an educational sample engine. It does not connect to Shopify. The workbook columns are modeled after common store data. A later Shopify integration can replace the Excel tools while preserving the agent boundaries.

## Agents and tools

| Component | Responsibility | Tools |
|---|---|---|
| Manager agent | Classify intent and choose a process type | `order_queries`, `support_queries` |
| Order agent | Answer product/order questions and manage cart/orders | Excel MCP tools: `search_products`, `read_cart_items`, `append_cart_item_mcp`, `update_cart_quantity_mcp`, `remove_cart_item_mcp`, `lookup_customer_orders`, `place_customer_order` |
| Support agent | Answer usage and policy questions; route complaints | `retrieve_faq`, `create_escalation` |

The manager's system prompt and routing rules are in `backend/agents.py`. The Excel MCP server is `backend/excel_mcp_server.py`; it exposes only the sample catalog, cart, and order actions. CrewAI starts it over local stdio when the order agent runs. In no-key learning mode, the FastAPI app calls the same MCP tools directly. `backend/runtime_tools.py` holds lightweight FAQ/email helpers; `backend/crew_tools.py` wraps those helpers for CrewAI. The selected process type and tool calls appear in the chat so the flow is easy to demonstrate.

The Streamlit interface defaults to a customer-facing storefront. After an assistant reply, customers can say whether it resolved their question. They can also open **Track my ticket** in the sidebar to review the status of their own escalations. Enable **Assessment / demo controls** to switch sample customers, inspect agent routes and MCP/RAG tool calls, and open the staff **Support inbox** to review all tickets and update their resolution status.

## Data files

- `data/product_cart.xlsx`: `Products` and `Cart` sheets. The Products sheet includes broad `Category`, specific `ProductType`, and comma-separated `SearchTerms` fields so MCP search can match common customer wording. Cart rows stay in the workbook after checkout with a status such as `Ordered ORD-1052`; the customer-facing cart shows only rows still marked `In Cart`. Prices are displayed in INR.
- `data/orders.xlsx`: `Orders` sheet. New orders are appended here and receive a generated `ORD-...` ID; amounts are in INR.
- `data/escalation_tickets.json`: the persistent support ticket register, including the issue, related order/product, email recipient/status, and resolution status/notes. `data/escalations.jsonl` keeps the ticket audit events.
- These demo prices were converted from the earlier USD sample values using a reference rate of ₹92.631076 per USD on 9 December 2026, then rounded to the nearest ₹10. They are illustrative sample prices, not live store pricing.
- `data/faq/faq.pdf`: sample FAQ document. The support agent extracts and chunks the text, searches it with both BM25 keyword ranking and FAISS semantic vectors, and combines the ranked results. FAISS vectors and source metadata are saved under `data/faiss/`; BM25 statistics are built in memory from those same passages at startup. The embedding model is cached in `data/hf_cache/`. Add more PDFs to the FAQ folder to expand the knowledge base. `faq.md` is the readable editable source used to prepare the sample PDF.

Adding to cart appends a row to the Cart sheet. Checkout appends order line items to the separate Orders workbook and marks those cart rows as ordered. The chat confirms the generated order ID; the active cart is then empty, while both workbook records remain available for review.

## Run locally

Use Python 3.10 or newer. CrewAI calls OpenAI when `OPENAI_API_KEY` is set. Without a key, a deterministic local learning mode still demonstrates routing and workbook actions. On its first FAQ indexing run, Sentence Transformers downloads the small embedding model; FAISS stores semantic vectors locally, while BM25 keyword statistics are calculated from the FAQ passages without an additional package.

```cmd
py -m venv .venv
.venv\Scripts\activate.bat
pip install -r requirements.txt
copy .env.example .env
```

To use CrewAI with OpenAI, open `.env` and add your OpenAI API key. Keep it private. Leave it blank to use the local learning mode.

Start the API in one terminal:

```cmd
uvicorn backend.main:app --reload
```

Start Streamlit in another terminal:

```cmd
streamlit run streamlit_app.py
```

The API is documented at `http://127.0.0.1:8000/docs`. Streamlit uses `http://127.0.0.1:8000` by default. For the MCP connection pattern, see [CrewAI's MCP integration guide](https://docs.crewai.com/en/mcp/overview).

## Try these sample messages

- `Show me moisturizers under ₹3,000`
- `Add the Aloe Daily Moisturizer to my cart`
- `What is in my cart?`
- `Place my order`
- `Where is order ORD-1042?`
- `How do I use the Vitamin C Serum?`
- `I have asked twice and still have a problem. I want to speak to customer service.`

Use the customer selector in the sidebar to switch between sample accounts. Order lookups are scoped to the selected customer's email.

## Gmail escalation setup

Escalations are saved as tracked tickets whether email is in preview mode or SMTP mode. To send email, enable Google's two-step verification, create a 16-character App Password, and set `SMTP_USER`, `SMTP_APP_PASSWORD`, and `SUPPORT_EMAIL` in `.env`; the sample setup currently uses `rubykbala@gmail.com` as both sender and support recipient. Keep the App Password only in `.env` and never commit that file. A ticket marked **SMTP accepted** means Gmail's SMTP server accepted the message; it does not confirm that the message reached the recipient's inbox. Older tickets are not automatically resent when settings change.

## How to extend the project

1. Add or edit products in the Products sheet and FAQ content in `data/faq/faq.md`.
2. After editing the FAQ source, run `python scripts/build_faq_pdf.py`, then restart FastAPI so the local vector collection refreshes.
3. Read `backend/agents.py` to understand process types and manager routing.
4. Read `backend/crew_tools.py` to see the active CrewAI tools created with `@tool`; read `backend/excel_mcp_server.py` to follow the MCP boundary for Excel actions. `backend/tools.py` contains older `BaseTool` examples and is not the active CrewAI tool module.
5. To integrate Shopify later, implement the same tool functions against Shopify's API and keep the agent process types stable.

See [`LEARNING_GUIDE.md`](LEARNING_GUIDE.md) for how each feature maps to the CrewAI topics in your course and for extension ideas.

Sample names, orders, email addresses, and FAQ policies are fictional and are only for demonstrating the workflow.

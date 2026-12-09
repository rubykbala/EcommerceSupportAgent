"""CrewAI agents, task prompts, process types, and offline learning mode."""
import json
import logging
import os
import re
import sys
import uuid
from typing import Any

from .config import DATA_DIR, OPENAI_API_KEY, OPENAI_MODEL
from .schemas import IntentDecision
logger = logging.getLogger(__name__)

MANAGER_SYSTEM_PROMPT = """You are the manager agent for a sample e-commerce support system.
Your main responsibility is intent classification. Choose exactly one process type:
product_search, cart_update, place_order, order_lookup, faq, or escalation.
Route product_search, cart_update, place_order, and order_lookup to order. Route faq and escalation to support.
Use the customer message and recent conversation history. For an order inquiry without an order ID, keep the order_lookup route and let the order agent ask whether the customer has the ID before searching. If the customer does not have it, the order agent can search only after receiving a product clue; never list every order as a substitute. Select escalation for a direct human/support request, a complaint or clear frustration, or a clearly repeated unresolved issue. Repeating a neutral product/order question by itself is not a complaint and must not trigger escalation. Do not invent an order ID or customer details. A checkout requires an explicit request to place or submit the order. Return a concise reason and a confidence from 0 to 1.
"""

ORDER_AGENT_PROMPT = """You are the order and shopping agent for a Shopify-like sample store.
Use only the Excel MCP tools for product, cart, and order facts. All prices and totals are in Indian rupees (INR); display them with ₹ and never use $. Never invent stock, price, status, delivery dates, or order IDs. Never show stock counts, SKU values, or internal product IDs to customers, even if a tool returns them. For product search, show only relevant catalog details: product name, type, price, and a short description. Include usage instructions only when the customer asks how to use a product. If a product search returns no results, explain that Turiya Naturals' sample catalog focuses on skincare and personal care; do not ask for more details about an unrelated product category. Offer to help search for an in-catalog product instead. Order lookups must stay scoped to the signed-in customer. Return only the order identified by the customer's order ID or matching product clue; never list unrelated orders. If an order inquiry has no ID and the conversation does not show that you already asked for it, do not call lookup_customer_orders yet. First ask whether the customer has the order ID handy, and explain that you can search by product name if they do not. If they say they lack the ID, use a product name from their reply or the earlier order question to search the signed-in customer's records. If no product clue is available, ask what product they ordered; do not return all orders. If an order ID is present, pass it to lookup_customer_orders. Append a cart row only after a clear add request. Place an order only when the customer explicitly asks to checkout or place it. After a successful action, state what changed and include the new order ID when present. If a requested product is ambiguous, ask the customer to choose from search results. When returning multiple products, cart items, orders, or steps, format them as a clean Markdown bullet list with one item per bullet and consistent concise wording.
"""

SUPPORT_AGENT_PROMPT = """You are the product support agent for a sample store.
For product-use and policy questions, call retrieve_faq and answer only from its returned FAQ passages. Give only the answer relevant to the customer’s question in 1–3 sentences; do not dump full passages or unrelated FAQ entries. If those passages do not answer the question, say so and offer customer service. Do not diagnose medical conditions. For complaints, repeated issues, or requests for a human, call create_escalation and include the reported issue plus any relevant order or product details. Tell the customer whether an email was sent or saved as a local preview, and always include the returned ticket ID so they can track the request.
"""


def _manager_tools():
    """Create the manager agent tools that classify a request as order-related or support-related."""
    from crewai.tools import tool

    @tool("order_queries")
    def order_queries(reason: str) -> str:
        """Select the order agent for product, cart, checkout, or order-status requests. Include a brief reason."""
        from .runtime_tools import record_tool
        record_tool("order_queries", "Manager routed the request to the order agent")
        return f"Route to order agent. Reason: {reason}"

    @tool("support_queries")
    def support_queries(reason: str) -> str:
        """Select the support agent for FAQ, complaints, repeated issues, or requests for a person. Include a brief reason."""
        from .runtime_tools import record_tool
        record_tool("support_queries", "Manager routed the request to the support agent")
        return f"Route to support agent. Reason: {reason}"

    return [order_queries, support_queries]


def _crew_decision(message: str, history: list[dict]) -> IntentDecision:
    """Ask the manager agent to classify the latest message using recent conversation context."""
    from crewai import Agent, Crew, LLM, Process, Task

    llm = LLM(model=OPENAI_MODEL, api_key=OPENAI_API_KEY, temperature=0)
    manager = Agent(
        role="E-commerce intent manager",
        goal="Classify customer intent into one process type and route to exactly one specialist agent.",
        backstory="You reduce customer friction by choosing the narrowest correct workflow before any tool changes customer data.",
        tools=_manager_tools(),
        llm=llm,
        allow_delegation=False,
        verbose=False,
        max_iter=3,
    )
    task = Task(
        description=(
            f"{MANAGER_SYSTEM_PROMPT}\nRecent conversation: {json.dumps(history[-8:], ensure_ascii=False)}\n"
            f"Classify this latest customer message: {message!r}. Call exactly one routing tool and return the required structured decision."
        ),
        expected_output="One IntentDecision with process_type, route, reason, confidence, and escalation_required.",
        agent=manager,
        output_pydantic=IntentDecision,
    )
    result = Crew(agents=[manager], tasks=[task], process=Process.sequential, verbose=False).kickoff()
    decision = getattr(result, "pydantic", None)
    if isinstance(decision, IntentDecision):
        return decision
    if decision:
        return IntentDecision.model_validate(decision)
    return IntentDecision.model_validate_json(str(result))


def _specialist_crew(decision: IntentDecision, message: str, history: list[dict], customer: dict, order_context: dict | None, mcp_trace_file: str) -> str:
    """Run the selected specialist agent and let it use its assigned tools to answer the request."""
    from crewai import Agent, Crew, LLM, Process, Task

    llm = LLM(model=OPENAI_MODEL, api_key=OPENAI_API_KEY, temperature=0.2)
    if decision.route == "order":
        from crewai.mcp import MCPServerStdio
        excel_mcp = MCPServerStdio(
            command=sys.executable,
            args=["-m", "backend.excel_mcp_server"],
            env={**os.environ, "DATA_DIR": os.getenv("DATA_DIR", "data"), "EXCEL_MCP_TRACE_FILE": mcp_trace_file},
        )
        agent = Agent(
            role="Order and shopping specialist",
            goal="Resolve the selected product, cart, checkout, or order query using validated tools.",
            backstory="You help customers complete shopping tasks accurately using the sample store workbooks.",
            mcps=[excel_mcp],
            llm=llm,
            allow_delegation=False,
            verbose=False,
            max_iter=5,
        )
        prompt = ORDER_AGENT_PROMPT
    else:
        from .crew_tools import create_escalation_tool, retrieve_faq_tool
        agent = Agent(
            role="Customer support specialist",
            goal="Resolve FAQs from the knowledge base or prepare an accurate escalation for a human team.",
            backstory="You use grounded FAQ evidence and preserve the customer's context when a human needs to follow up.",
            tools=[retrieve_faq_tool, create_escalation_tool],
            llm=llm,
            allow_delegation=False,
            verbose=False,
            max_iter=4,
        )
        prompt = SUPPORT_AGENT_PROMPT
    task = Task(
        description=(
            f"{prompt}\nProcess type: {decision.process_type}. Manager reason: {decision.reason}.\n"
            f"Signed-in sample customer: {json.dumps({key: customer[key] for key in ('customer_id', 'name', 'email')}, ensure_ascii=False)}. Pass the exact customer_id and customer_email to MCP tools.\n"
            f"Recent order context, if supplied: {json.dumps(order_context or {}, default=str, ensure_ascii=False)}\n"
            f"Recent conversation: {json.dumps(history[-8:], ensure_ascii=False)}\n"
            f"Latest message: {message!r}\nUse the relevant tool(s), validate before side effects, and respond plainly to the customer."
        ),
        expected_output="A concise, accurate customer-facing response based on the tools used.",
        agent=agent,
    )
    result = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False).kickoff()
    return str(getattr(result, "raw", result)).strip()


def _fallback_decision(message: str, history: list[dict]) -> IntentDecision:
    """Classify the request with local rules when the OpenAI-powered manager is unavailable."""
    text = message.lower()
    human = any(phrase in text for phrase in ("speak to", "talk to", "customer service", "customer support", "human", "agent please", "escalate"))
    angry = any(phrase in text for phrase in ("angry", "frustrated", "irritated", "upset", "unhappy", "disappointed", "unacceptable", "complaint", "complain", "bad experience", "not satisfied"))
    repeat_signal = any(phrase in text for phrase in (
        "again", "still", "same issue", "same problem", "asked before", "already asked",
        "not resolved", "not fixed", "keeps happening", "still having trouble",
    ))
    issue_signal = any(phrase in text for phrase in (
        "issue", "problem", "not working", "not resolved", "not fixed", "broken", "damaged",
        "missing", "wrong item", "late", "not delivered", "hasn't arrived", "has not arrived",
        "complaint", "complain",
    ))
    repeated = repeat_signal and issue_signal
    order_id = re.search(r"\bORD-\d+\b", message, re.I)
    # Treat replies to the optional order-ID question as part of the pending order lookup.
    last_message = history[-1] if history else {}
    last_assistant_text = str(last_message.get("content", "")).casefold() if last_message.get("role") == "assistant" else ""
    awaiting_order_reference = "order id" in last_assistant_text and any(
        word in last_assistant_text for word in ("handy", "share", "provide", "available")
    )
    if human or angry or repeated:
        return IntentDecision(process_type="escalation", route="support", reason="Customer requested a person or described a frustrating/repeated issue.", confidence=0.88, escalation_required=True)
    if any(p in text for p in (
        "place my order", "place this order", "place the order", "place an order", "place order",
        "checkout", "check out", "complete my order", "submit my order", "submit this order",
        "submit order", "confirm this order", "confirm my order", "buy these", "buy this",
    )):
        return IntentDecision(process_type="place_order", route="order", reason="Customer explicitly asked to place the order.", confidence=0.9)
    if any(p in text for p in ("add ", "put ")) and any(p in text for p in ("cart", "basket")):
        return IntentDecision(process_type="cart_update", route="order", reason="Customer asked to add a product to the cart.", confidence=0.84)
    if any(p in text for p in ("cart", "basket")):
        return IntentDecision(process_type="cart_update", route="order", reason="Customer asked about their cart.", confidence=0.8)
    if order_id or awaiting_order_reference or re.search(r"\border\b", text) or any(p in text for p in ("where is my order", "when will it arrive", "track my order")):
        return IntentDecision(process_type="order_lookup", route="order", reason="Customer asked about an order.", confidence=0.83)
    if any(p in text for p in ("use", "routine", "apply", "ingredient", "return", "refund", "cancel", "faq", "how do i", "how can i")):
        return IntentDecision(process_type="faq", route="support", reason="Customer asked a product-use or store-policy question.", confidence=0.78)
    return IntentDecision(process_type="product_search", route="order", reason="The request appears to concern products or shopping discovery.", confidence=0.68)


async def _fallback_answer(decision: IntentDecision, message: str, customer: dict, order_context: dict | None, history: list[dict] | None = None) -> str:
    """Answer the request with local tools when the specialist agent cannot run."""
    from .mcp_client import call_excel_tool, parse_mcp_json
    from .runtime_tools import create_escalation, search_faq

    text = message.lower()
    history = history or []
    profile_args = {"customer_id": customer["customer_id"], "customer_email": customer["email"]}
    if decision.process_type == "product_search":
        max_match = re.search(r"(?:under|below|less than)\s*(?:₹\s*|rs\.?\s*)?(\d[\d,]*(?:\.\d+)?)", text)
        query = re.sub(r"(?:show|find|search|looking for|products?|under|below|less than|₹|rs\.?|\$?\d[\d,]*(?:\.\d+)?|in stock|available|please)", " ", text, flags=re.I).strip()
        max_price = float(max_match.group(1).replace(",", "")) if max_match else None
        raw = await call_excel_tool("search_products", {"query": query, "max_price": max_price})
        products = parse_mcp_json(raw)
        if not products:
            products = parse_mcp_json(await call_excel_tool("search_products", {"query": "", "max_price": max_price}))
        return "Here are matching products:\n" + "\n".join(f"- {p['ProductName']} · {p['ProductType']} (₹{float(p['Price']):,.2f}) — {p['Description']}" for p in products[:5]) if products else "I couldn’t find that in Turiya Naturals’ skincare and personal-care catalog. I can help you find a skincare product, answer a product-care question, or check an order."
    if decision.process_type == "cart_update":
        if any(x in text for x in ("what is", "show", "view", "my cart", "my basket")) and not any(x in text for x in ("add ", "put ", "remove ", "delete ", "change ", "update ")):
            items = parse_mcp_json(await call_excel_tool("read_cart_items", profile_args))
            if not items:
                return "Your cart is empty. Tell me which product you would like to add."
            return "Your cart contains:\n" + "\n".join(f"- {x['ProductName']} × {x['Quantity']} (₹{float(x['UnitPrice']):,.2f} each)" for x in items)
        if any(word in text for word in ("remove", "delete")):
            name = re.sub(r"(?i)\b(remove|delete|from|my|the|cart|basket|please)\b", " ", message).strip(" .,!?" )
            return await call_excel_tool("remove_cart_item_mcp", {**profile_args, "product_name": name})
        quantity_match = re.search(r"\b(\d+)\b", message)
        if any(word in text for word in ("change", "update", "quantity")) and quantity_match:
            name = re.sub(r"(?i)\b(change|update|quantity|to|my|the|cart|basket|please|of|for|in|\d+)\b", " ", message).strip(" .,!?" )
            return await call_excel_tool("update_cart_quantity_mcp", {**profile_args, "product_name": name, "quantity": int(quantity_match.group(1))})
        qty_match = re.search(r"\b(\d+)\b", message)
        quantity = int(qty_match.group(1)) if qty_match else 1
        product_name = re.sub(r"(?i)\b(add|put|place|to|in|into|my|the|cart|basket|please|\d+)\b", " ", message).strip(" .,!?")
        raw = await call_excel_tool("append_cart_item_mcp", {**profile_args, "product_name": product_name, "quantity": quantity})
        try:
            result = json.loads(raw)
            return f"Added {result['quantity']} × {result['product_name']} to your cart."
        except (json.JSONDecodeError, KeyError):
            return raw
    if decision.process_type == "place_order":
        try:
            result = parse_mcp_json(await call_excel_tool("place_customer_order", {**profile_args, "confirm": True}))
            return f"Order {result['order_id']} was added to the order workbook. Total: ₹{result['total']:,.2f}. Estimated delivery: {result['estimated_delivery']}."
        except (json.JSONDecodeError, KeyError):
            return await call_excel_tool("place_customer_order", {**profile_args, "confirm": True})
    if decision.process_type == "order_lookup":
        match = re.search(r"\bORD-\d+\b", message, re.I)
        last_message = history[-1] if history else {}
        last_assistant_text = str(last_message.get("content", "")).casefold() if last_message.get("role") == "assistant" else ""
        awaiting_order_reference = "order id" in last_assistant_text and any(
            word in last_assistant_text for word in ("handy", "share", "provide", "available")
        )
        if not match and not awaiting_order_reference:
            return "I can help with that. Do you have the order ID handy? If not, tell me the product name and I can search the orders linked to your account."
        product_terms = {
            "a", "an", "and", "are", "arrive", "arrived", "been", "can", "check", "details",
            "delivery", "did", "do", "don", "dont", "for", "from", "have", "i", "id", "is", "it", "know", "me", "my",
            "no", "not", "of", "on", "order", "orders", "please", "received", "s", "status", "t", "the", "this", "to", "ve",
            "track", "tracking", "update", "waiting", "was", "where", "when", "with", "yet",
        }
        def find_product_hint(candidate: str) -> str:
            """Strip order-question wording and keep only a possible product clue."""
            return " ".join(
                word for word in re.findall(r"[a-z0-9]+", candidate.casefold()) if word not in product_terms
            )

        product_hint = find_product_hint(message)
        if awaiting_order_reference and not product_hint:
            # If the customer replies that they lack the ID, reuse the product clue from their original question.
            prompt_index = len(history) - 1
            prior_user_message = next(
                (item.get("content", "") for item in reversed(history[:prompt_index]) if item.get("role") == "user"),
                "",
            )
            product_hint = find_product_hint(prior_user_message)
        if not match and not product_hint:
            return "No problem. What product did you order? I can use that to search the orders linked to your account."
        raw = await call_excel_tool("lookup_customer_orders", {
            **profile_args,
            "order_id": match.group(0) if match else None,
            "product_name": None if match else product_hint,
        })
        orders = parse_mcp_json(raw)
        if isinstance(orders, dict):
            return orders.get("message", "I couldn't find that order for your account.")
        if not orders:
            return "I couldn't find a matching order with that product clue. If you can share the order ID, I can narrow the search."
        return "Here are the matching order details:\n\n" + "\n".join(
            f"- **{o['OrderID']}** — {', '.join(i['name'] for i in o['items'])} · {o['Status']} · Estimated delivery: {o['EstimatedDelivery']} · Order total: ₹{o['total']:,.2f}"
            for o in orders
        )
    if decision.process_type == "faq":
        hits = json.loads(search_faq(message))
        if not hits:
            return "I couldn't find that in the FAQ. I can prepare a support escalation if you need help from the team."
        passage = hits[0]["text"]
        _, question_mark, answer = passage.partition("?")
        return answer.strip() if question_mark and answer.strip() else passage
    order_match = re.search(r"\bORD-\d+\b", message, re.I)
    product = None
    recent_order = order_context or {}
    chosen_order = order_match.group(0) if order_match else recent_order.get("OrderID")
    if not product and recent_order.get("items"):
        product = recent_order["items"][0].get("name")
    raw = create_escalation(issue=message, order_id=chosen_order, product_name=product)
    result = json.loads(raw)
    if result.get("sent"):
        return f"I sent your request to customer service at {result['to']}. They have your name, email, order/product details, and the reported issue."
    return f"I've prepared a support escalation for {result['to']}. The sample email is saved locally for review."


async def handle_message(message: str, customer: dict, history: list[dict]) -> dict[str, Any]:
    """Run manager classification then one specialist, using CrewAI when an API key is configured."""
    from .runtime_tools import get_tool_trace, set_request_context, get_last_escalation, reset_request_context
    tokens = set_request_context(customer, history, message)
    mcp_trace_file = DATA_DIR / "mcp_traces" / f"{uuid.uuid4().hex}.jsonl"
    try:
        if OPENAI_API_KEY:
            import asyncio
            try:
                decision = await asyncio.to_thread(_crew_decision, message, history)
            except Exception:
                logger.exception("CrewAI request failed; using local deterministic fallback for this turn")
                decision = _fallback_decision(message, history)
        else:
            decision = _fallback_decision(message, history)
            from .runtime_tools import record_tool
            route_tool = "order_queries" if decision.route == "order" else "support_queries"
            record_tool(route_tool, f"Local manager rules selected {decision.route} for {decision.process_type}")
        order_context = None
        if decision.process_type == "escalation":
            try:
                from .mcp_client import call_excel_tool, parse_mcp_json
                recent_orders = parse_mcp_json(await call_excel_tool("lookup_customer_orders", {
                    "customer_id": customer["customer_id"],
                    "customer_email": customer["email"],
                }))
                order_context = recent_orders[0] if isinstance(recent_orders, list) and recent_orders else None
            except Exception:
                logger.exception("Could not enrich escalation with recent order details from Excel MCP")
        if OPENAI_API_KEY:
            try:
                answer = await asyncio.to_thread(_specialist_crew, decision, message, history, customer, order_context, str(mcp_trace_file))
            except Exception:
                logger.exception("CrewAI specialist failed; using local learning mode for this turn")
                answer = await _fallback_answer(decision, message, customer, order_context, history)
        else:
            answer = await _fallback_answer(decision, message, customer, order_context, history)
        escalation = get_last_escalation()
        # Add a deterministic ticket reference if the language model omitted it.
        if decision.process_type == "escalation" and escalation.get("ticket_id"):
            ticket_id = escalation["ticket_id"]
            if ticket_id not in answer:
                answer = f"{answer.rstrip()}\n\nTrack your request using ticket **{ticket_id}**."
        trace = get_tool_trace()
        from .mcp_client import collect_mcp_trace
        trace.extend(collect_mcp_trace(mcp_trace_file))
        trace.insert(0, {"name": "manager_agent", "summary": f"Selected {decision.process_type}: {decision.reason}"})
        return {
            "answer": answer,
            "manager_decision": decision.route,
            "process_type": decision.process_type,
            "agent": "order_agent" if decision.route == "order" else "support_agent",
            "tool_calls": trace,
            "escalation_sent": bool(escalation.get("sent")),
            "email_preview": escalation or None,
        }
    finally:
        reset_request_context(tokens)


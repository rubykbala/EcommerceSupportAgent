"""Customer-facing Streamlit storefront support UI for the sample engine."""
from datetime import date
import os

import requests
import streamlit as st

try:
    # Load local project settings such as the FastAPI address from .env.
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


API_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
STORE_NAME = "Turiya Naturals"
TULIP_ICON = """<svg viewBox="0 0 64 64" role="img" aria-label="Three tulips" xmlns="http://www.w3.org/2000/svg">
<path d="M31 25c-.2 11 .2 20 .8 30M18 29c2 9 6 17 13 25M46 29c-2 9-6 17-13 25" fill="none" stroke="#e9f2d8" stroke-width="2.6" stroke-linecap="round"/>
<path d="M31.5 43c-7-4-11-3-13 1 4 5 8 6 13 4M33 48c5-6 10-7 13-4-3 6-7 8-13 7M24 39c-5-5-9-5-12-2 2 5 6 7 11 6" fill="#d8edc5"/>
<path d="M18 30c-7-2-11-7-9-13 3-4 7-2 9 2 2-6 7-7 10-3 2 7-2 12-10 14Z" fill="#fff8fb"/>
<path d="M32 24c-8-2-12-8-9-16 3-4 7-1 9 4 3-7 8-7 11-2 2 7-3 12-11 14Z" fill="#ffe4ed"/>
<path d="M46 30c-7-2-11-7-9-13 3-4 7-2 9 2 2-6 7-7 10-3 2 7-2 12-10 14Z" fill="#fff8fb"/>
<path d="M13 18c2 2 3 4 4 7M29 12c1 2 2 4 3 7M42 18c2 2 3 4 4 7" fill="none" stroke="#efb7cc" stroke-width="1.2" stroke-linecap="round"/>
</svg>"""
st.set_page_config(page_title=f"{STORE_NAME} · Care", page_icon="🌿", layout="wide")

# Style the Streamlit page so the customer view has a consistent storefront design.
st.markdown("""
<style>
:root {
  --ink: #321d29;
  --muted: #69545e;
  --sage: #cf4e7b;
  --sage-dark: #963354;
  --cream: #fff9fb;
  --panel: #ffffff;
  --line: #e8c2d1;
  --peach: #f8dfe8;
  --plum: #482238;
}
.stApp { background:radial-gradient(ellipse at 82% 0%, #f9e2eb 0, transparent 38rem), #fff8fa; color:var(--ink); font-family:Inter, ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif; }
[data-testid="stMainBlockContainer"], .block-container { width:100% !important; max-width:1420px !important; padding:1.55rem 2.5rem 4rem !important; }
[data-testid="stSidebar"] { min-width:280px !important; max-width:280px !important; background:linear-gradient(180deg,#fff0f5 0%,#fff7fa 58%,#fffafd 100%); border-right:1px solid #e8c2d1; }
[data-testid="stSidebar"] > div:first-child { padding:1.35rem 1rem 1.6rem; }
.brand-lockup { display:flex; align-items:center; gap:.85rem; padding:.25rem 0 .65rem; }
.brand-mark { display:flex; width:3.65rem; height:3.65rem; flex:0 0 3.65rem; align-items:center; justify-content:center; border-radius:1.15rem; background:linear-gradient(145deg,#d96b93,#9f315b); box-shadow:0 9px 22px #8b294a35; }
.brand-mark svg { width:2.9rem; height:2.9rem; filter:drop-shadow(0 1px 1px #74385238); }
.brand-title { color:var(--plum); font-family:Georgia,serif; font-size:1.78rem; font-weight:700; line-height:1.08; letter-spacing:-.025em; }
.brand-subtitle { color:#815c6b; font-size:.76rem; font-weight:700; letter-spacing:.11em; margin-top:.4rem; }
.eyebrow { color:var(--sage-dark); font-size:.82rem; font-weight:750; letter-spacing:.18em; text-transform:uppercase; margin-bottom:.55rem; }
h1, h2, h3 { color:var(--ink) !important; font-family:Georgia, 'Times New Roman', serif !important; }
h1 { font-size:3.2rem !important; letter-spacing:-.045em; line-height:1.05 !important; }
h2 { font-size:2.2rem !important; letter-spacing:-.035em; }
h3 { font-size:1.35rem !important; }
[data-testid="stMarkdownContainer"] h4 { color:var(--plum) !important; font-size:1.55rem !important; letter-spacing:-.02em; }
.hero { position:sticky; top:4.1rem; z-index:20; overflow:hidden; display:flex; align-items:center; justify-content:space-between; gap:2rem; padding:1.8rem 2.35rem; margin:.25rem 0 1.25rem; border:1px solid #7d294c; border-radius:26px; background:linear-gradient(118deg,#4b1f37 0%,#762844 54%,#a93c63 100%); box-shadow:0 20px 48px #5b203c32; }
.hero:before { content:""; position:absolute; width:25rem; height:25rem; right:4%; top:-15rem; border:1px solid #ffffff20; border-radius:50%; box-shadow:0 0 0 2.5rem #ffffff08,0 0 0 5rem #ffffff06; }
.hero-content { position:relative; z-index:1; flex:1 1 auto; min-width:0; }
.hero-art { position:relative; z-index:1; flex:0 0 220px; min-height:220px; display:flex; flex-direction:column; align-items:center; justify-content:center; border:1px solid #ffffff30; border-radius:50%; background:radial-gradient(circle at 48% 42%,#ffffff25,#ffffff0b 68%); box-shadow:inset 0 0 35px #ffffff0b; }
.hero-art svg { width:146px; height:146px; filter:drop-shadow(0 9px 16px #2b102633); }
.hero-art-label { color:#fff5f8; font-size:.68rem; font-weight:750; letter-spacing:.16em; text-transform:uppercase; margin-top:-.2rem; }
.hero-kicker { color:#ffd5e2; font-size:.74rem; font-weight:800; letter-spacing:.2em; text-transform:uppercase; margin-bottom:.52rem; }
.hero-title { position:relative; z-index:1; max-width:850px; color:#fff9fb; font-family:Georgia,'Times New Roman',serif; font-size:3.35rem; font-weight:700; letter-spacing:-.05em; line-height:1.02; }
.hero-tagline { position:relative; z-index:1; color:#ffd0df; font-family:Georgia,'Times New Roman',serif; font-size:1.55rem; font-weight:650; letter-spacing:-.02em; margin-top:.25rem; }
.hero-kural { position:relative; z-index:1; width:fit-content; max-width:100%; color:#fff5f8; font-family:Georgia,serif; font-size:clamp(.8rem,1.4vw,.94rem); line-height:1.5; border-left:3px solid #ffb3cc; padding:.08rem 0 .08rem .8rem; margin:.72rem 0 .55rem; }
.hero-kural-line { display:block; white-space:nowrap; }
.hero-kural-note { color:#f6dce5; font-family:Inter,ui-sans-serif,system-ui,sans-serif; font-size:.86rem; line-height:1.5; margin-top:.32rem; }
.hero-copy { position:relative; z-index:1; max-width:760px; color:#fff4f7; font-size:1rem; line-height:1.6; border-top:1px solid #ffffff35; padding-top:.68rem; margin-top:.7rem; }
.welcome-name { color:#fff; font-size:1.08em; font-weight:800; }
.assistant-presence { display:flex; align-items:center; gap:.8rem; padding:.75rem 1rem; margin:0 0 1.2rem; border:1px solid #ead1dc; border-radius:16px; background:linear-gradient(110deg,#fff 0%,#fff7fa 100%); box-shadow:0 8px 22px #53263a0c; }
.assistant-presence-icon { display:flex; align-items:center; justify-content:center; width:2.6rem; height:2.6rem; flex:0 0 2.6rem; border:1px solid #f0c5d4; border-radius:13px; background:#ffedf3; font-size:1.25rem; }
.assistant-presence-copy { display:flex; flex-direction:column; gap:.08rem; min-width:0; }
.assistant-presence-copy strong { color:#552039; font-size:.96rem; }
.assistant-presence-copy span { color:#735a66; font-size:.83rem; }
.assistant-online { margin-left:auto; color:#356c50; font-size:.76rem; font-weight:750; white-space:nowrap; }
.assistant-online:before { content:""; display:inline-block; width:.48rem; height:.48rem; margin-right:.38rem; border-radius:50%; background:#50a875; box-shadow:0 0 0 3px #50a87520; vertical-align:1px; }
.assistant-reply-label { color:#8c3458; font-size:.7rem; font-weight:800; letter-spacing:.1em; text-transform:uppercase; margin-bottom:.2rem; }
.page-intro { color:var(--muted); font-size:1.06rem; line-height:1.65; margin-top:-.45rem; margin-bottom:1.6rem; }
[data-testid="stChatMessage"] { background:#fff; border:1px solid #ead5de; border-radius:18px; padding:.8rem 1rem; margin:.3rem 0 !important; box-shadow:0 8px 24px #53263a0c; }
.st-key-chat_history [data-testid="stVerticalBlock"] { gap:.55rem !important; }
[data-testid="stChatMessage"] p { font-size:.98rem; line-height:1.58; }
[data-testid="stChatMessage"] ul, [data-testid="stChatMessage"] ol { margin:.55rem 0 .7rem; padding-left:1.55rem; }
[data-testid="stChatMessage"] li { padding-left:.2rem; margin:.3rem 0; font-size:.97rem; line-height:1.55; }
[data-testid="stChatMessage"] li::marker { color:var(--sage-dark); font-weight:750; }
[data-testid="stChatInput"] { background:#fff; border:1px solid #d8a2b7; border-radius:17px; box-shadow:0 10px 28px #67324a18; }
[data-testid="stChatInput"]:focus-within { border-color:#a8325b; box-shadow:0 0 0 3px #cf4e7b2e,0 10px 28px #67324a18; }
[data-testid="stChatInput"] textarea { font-size:1rem !important; }
.st-key-chat_feedback_buttons [data-testid="stButton"] > button { min-height:2.45rem; padding:.4rem .8rem; font-size:.9rem !important; }
.stButton > button { min-height:3.35rem; border-radius:14px; border:1px solid #a8325b; color:#fff; background:linear-gradient(135deg,#c94b76,#a8325b); font-size:1.02rem !important; font-weight:700; transition:all .18s ease; box-shadow:0 8px 20px #9e365c2b; }
.stButton > button:hover { border-color:#812445; color:#fff; background:linear-gradient(135deg,#b33a66,#842647); transform:translateY(-2px); box-shadow:0 11px 24px #9e365c3a; }
div[class*="st-key-quick_"] button { min-height:4.2rem; border-radius:16px; border-color:#ebc5d3; color:#702743; background:linear-gradient(145deg,#fff 0%,#fff5f8 100%); box-shadow:0 8px 22px #53263a0c; font-size:.98rem !important; }
div[class*="st-key-quick_"] button:hover { border-color:#c9577c; color:#fff; background:linear-gradient(135deg,#c94b76,#a8325b); }
[data-testid="stMetric"] { background:linear-gradient(145deg,#fff,#fff5f8); padding:1.2rem 1.3rem; border:1px solid var(--line); border-radius:20px; box-shadow:0 8px 22px #53263a0a; }
[data-testid="stMetricLabel"] { font-size:.9rem; }
[data-testid="stMetricValue"] { color:var(--sage-dark); font-family:Georgia,serif; }
.soft-note { color:var(--muted); font-size:.95rem; }
.account-label { color:#95737f; font-size:.7rem; font-weight:750; letter-spacing:.12em; text-transform:uppercase; }
[data-testid="stSidebar"] [data-testid="stSelectbox"] label { color:var(--plum); font-size:1.08rem !important; font-weight:750; }
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] > div { min-height:3.15rem; border-radius:12px; border-color:#d7a0b5; background:#fff; font-size:1.04rem; }
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] span { font-size:1.02rem !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label p, [data-testid="stSidebar"] [data-testid="stCheckbox"] label p { color:var(--plum); font-size:1.08rem !important; font-weight:550; }
[data-testid="stSidebar"] [data-testid="stRadio"] > div { gap:.25rem; }
.sidebar-foot { color:#69545e; font-size:1.02rem; line-height:1.65; border-top:1px solid #e4bfce; padding-top:1rem; margin-top:1.35rem; }
div[data-testid="stExpander"] { border:1px solid var(--line); border-radius:16px; background:#fff; box-shadow:0 5px 17px #53263a08; }
[data-testid="stAlert"] { border-radius:16px; }
@media (max-width: 900px) { .hero { gap:1rem; padding:1.5rem; } .hero-art { flex-basis:160px; min-height:160px; } .hero-art svg { width:112px; height:112px; } }
@media (max-width: 700px) { [data-testid="stMainBlockContainer"], .block-container { padding:1rem 1rem 3rem !important; } .hero { padding:1.35rem 1.15rem; border-radius:21px; } .hero-art { display:none; } .hero-title { font-size:2.55rem; } .hero-tagline { font-size:1.28rem; } .hero-kural { padding-left:.6rem; } h1 { font-size:2.5rem !important; } }
</style>
""", unsafe_allow_html=True)


def api_get(path):
    # Ask FastAPI for read-only data such as customers, cart items, and orders.
    """Fetch JSON data from a FastAPI endpoint, such as customers, cart items, or orders."""
    response = requests.get(f"{API_URL}{path}", timeout=10)
    response.raise_for_status()
    return response.json()


def api_post(path, payload):
    # Send a customer action or chat message to FastAPI and return its response.
    """Send a customer action to FastAPI and return the JSON response."""
    response = requests.post(f"{API_URL}{path}", json=payload, timeout=120)
    response.raise_for_status()
    return response.json()


def api_patch(path, payload):
    # Update a support ticket's resolution status and notes in FastAPI.
    """Save a support ticket status or resolution-note update through FastAPI."""
    response = requests.patch(f"{API_URL}{path}", json=payload, timeout=20)
    response.raise_for_status()
    return response.json()


def render_diagnostics(metadata):
    # Keep agent decisions and tool details available for assignment review.
    """Display manager decisions, agent routing, tool calls, and optional email previews."""
    with st.expander("Assessment details · agent and tool trace"):
        st.write(f"**Process type:** `{metadata.get('process_type')}`")
        st.write(f"**Agent:** `{metadata.get('agent')}`")
        st.write(f"**Route:** `{metadata.get('manager_decision')}`")
        for call in metadata.get("tool_calls", []):
            st.write(f"- `{call['name']}` — {call.get('summary', '')}")
        preview = metadata.get("email_preview")
        if preview:
            with st.expander("Escalation email preview"):
                st.write(f"To: {preview.get('to')}")
                st.write(f"Subject: {preview.get('subject')}")
                st.text(preview.get("body", ""))
        if metadata.get("diagnostic_error"):
            st.code(metadata["diagnostic_error"])


def customer_answer(message):
    """Keep local demo plumbing out of the normal customer conversation."""
    # Translate the internal email status into a clear customer-facing message.
    metadata = message.get("metadata") or {}
    preview = metadata.get("email_preview")
    if preview:
        ticket_id = preview.get("ticket_id", "")
        ticket_reference = f" Track it with ticket **{ticket_id}**." if ticket_id else ""
        if preview.get("sent"):
            return f"Your request is recorded, and the support mail server accepted the notification. Inbox delivery is not confirmed.{ticket_reference}"
        if preview.get("error") or preview.get("mode") == "smtp_failed":
            return f"Your request has been recorded, but the email could not be sent.{ticket_reference}"
        return f"Your support request has been recorded for customer care. In this demo, the email is saved for review and hasn’t been sent yet.{ticket_reference}"
    return message.get("content", "")


def formatted_date(value):
    # Display workbook dates in a compact, easy-to-read format.
    """Format a workbook date for a compact customer-facing display."""
    if not value:
        return "Not available"
    try:
        return date.fromisoformat(str(value)[:10]).strftime("%d %b %Y")
    except ValueError:
        return str(value)


def render_escalation_inbox():
    """Show support staff the consolidated ticket list and resolution controls."""
    st.markdown('<div class="eyebrow">CUSTOMER CARE</div>', unsafe_allow_html=True)
    st.title("Support inbox")
    st.markdown('<div class="page-intro">Review escalations, track email delivery, and record resolutions.</div>', unsafe_allow_html=True)
    try:
        tickets = api_get("/escalations")
    except requests.RequestException:
        st.error("We couldn’t load the support inbox. Please check that FastAPI is running.")
        return

    open_count = sum(item.get("resolution_status") == "Open" for item in tickets)
    progress_count = sum(item.get("resolution_status") == "In Progress" for item in tickets)
    resolved_count = sum(item.get("resolution_status") == "Resolved" for item in tickets)
    metric_cols = st.columns(3)
    metric_cols[0].metric("Open", open_count)
    metric_cols[1].metric("In progress", progress_count)
    metric_cols[2].metric("Resolved", resolved_count)

    if not tickets:
        st.info("No escalations have been raised yet.")
        return

    table_rows = [{
        "Ticket": item.get("ticket_id", ""),
        "Created": formatted_date(item.get("created_at")),
        "Customer": item.get("customer_name", ""),
        "Customer email": item.get("customer_email", ""),
        "Order": item.get("order_id") or "—",
        "Products": ", ".join(item.get("product_names") or []) or "—",
        "Issue": item.get("issue", ""),
        "Email status": "SMTP accepted · delivery unconfirmed" if item.get("email_status") == "Sent" else item.get("email_status", "Unknown"),
        "Resolution": item.get("resolution_status", "Open"),
    } for item in tickets]
    st.dataframe(table_rows, use_container_width=True, hide_index=True)

    ticket_labels = {
        f"{item['ticket_id']} · {item.get('customer_name', 'Customer')} · {item.get('issue', '')[:55]}": item
        for item in tickets
    }
    selected_label = st.selectbox("Select a ticket to review", list(ticket_labels))
    ticket = ticket_labels[selected_label]
    with st.container(border=True):
        st.markdown(f"### {ticket['ticket_id']}")
        st.write(f"**Customer:** {ticket.get('customer_name', 'Unknown')} · {ticket.get('customer_email', '')}")
        st.write(f"**Order:** {ticket.get('order_id') or 'Not identified'}")
        st.write(f"**Products:** {', '.join(ticket.get('product_names') or []) or 'Not identified'}")
        st.write(f"**Reported issue:** {ticket.get('issue', '')}")
        email_status = ticket.get("email_status", "Unknown")
        if email_status == "Sent":  # Older ticket records used this less precise label.
            email_status = "SMTP accepted · delivery unconfirmed"
        st.write(f"**Escalation email:** {email_status} · To {ticket.get('email_to', '')}")
        if ticket.get("email_error"):
            st.warning("The email could not be sent. Check the backend log and Gmail SMTP configuration.")
        with st.expander("Recent chat context"):
            st.text(ticket.get("chat_context") or "No chat context was saved.")

    with st.form(f"update_ticket_{ticket['ticket_id']}"):
        status_options = ["Open", "In Progress", "Resolved"]
        current_status = ticket.get("resolution_status", "Open")
        new_status = st.selectbox("Resolution status", status_options, index=status_options.index(current_status) if current_status in status_options else 0)
        resolution_notes = st.text_area("Resolution notes", value=ticket.get("resolution_notes", ""), max_chars=4000, placeholder="Record the action taken or the outcome for the customer.")
        submitted = st.form_submit_button("Save ticket update")
        if submitted:
            try:
                api_patch(f"/escalations/{ticket['ticket_id']}", {"resolution_status": new_status, "resolution_notes": resolution_notes})
                st.success("Ticket updated.")
                st.rerun()
            except requests.RequestException:
                st.error("We couldn’t save the ticket update. Please try again.")


try:
    # Load the sample customer accounts before rendering the storefront.
    customers = api_get("/customers")
except requests.RequestException:
    st.error("We can’t reach customer care right now. Please try again shortly.")
    st.stop()

customer_labels = {f"{c['name']} ({c['email']})": c for c in customers}

# Show the brand mark and customer account selector in the sidebar.
st.sidebar.markdown(
    f'<div class="brand-lockup"><div class="brand-mark">{TULIP_ICON}</div><div><div class="brand-title">{STORE_NAME}</div><div class="brand-subtitle">SKINCARE · CARE · COMFORT</div></div></div>',
    unsafe_allow_html=True,
)
selected_label = st.sidebar.selectbox("Select customer", list(customer_labels))
customer = customer_labels[selected_label]
# Agent traces are optional so the normal chat stays focused on the customer.
assessment_view = st.sidebar.checkbox("Assessment / demo controls", value=False, help="Show internal agent traces for reviewing the assignment.")

# Show ticket tracking to customers; reserve the consolidated staff inbox for demo mode.
page_options = ["💬  Chat", "🛍️  My cart", "📦  My orders", "🎟️  Track my ticket"]
if assessment_view:
    page_options.append("🎟️  Support inbox")
page_choice = st.sidebar.radio(
    "",
    page_options,
    label_visibility="collapsed",
)
# Remove the leading icon so the existing page-routing checks stay easy to read.
page = page_choice.split(maxsplit=1)[1]
st.sidebar.markdown('<div class="sidebar-foot">Here for product questions, order updates, and a little extra care.</div>', unsafe_allow_html=True)

# Preserve the conversation as Streamlit reruns after each interaction.
if "messages" not in st.session_state:
    st.session_state.messages = []
if "chat_feedback" not in st.session_state:
    # Keep feedback alongside the current in-session conversation only.
    st.session_state.chat_feedback = {}
if "active_customer" not in st.session_state:
    st.session_state.active_customer = customer["customer_id"]
if st.session_state.active_customer != customer["customer_id"]:
    st.session_state.messages = []
    st.session_state.chat_feedback = {}
    st.session_state.active_customer = customer["customer_id"]


if page == "Chat":
    # Personalize the welcome using the currently selected sample account.
    first_name = customer["name"].split()[0]
    # Lead with the brand and its message, using the tulip artwork as a visual counterweight.
    st.markdown(
        f'<div class="hero"><div class="hero-content"><div class="hero-kicker">PERSONAL CARE · MADE THOUGHTFULLY</div>'
        f'<div class="hero-title">{STORE_NAME}</div>'
        '<div class="hero-tagline">Care that feels like you.</div>'
        '<div class="hero-kural"><span class="hero-kural-line">புறத்துறுப் பெல்லாம் எவன் செய்யும் யாக்கை</span>'
        '<span class="hero-kural-line">அகத்துறுப்பு அன்பி லவர்க்கு.</span>'
        '<div class="hero-kural-note">திருக்குறள் 79 · “What use is outward beauty without love within?”</div></div>'
        f'<div class="hero-copy">Welcome, <strong class="welcome-name">{first_name}</strong>. I’m here to help you find your routine, answer product questions, and make order care feel easy.</div></div>'
        f'<div class="hero-art">{TULIP_ICON}<div class="hero-art-label">Thoughtful care</div></div></div>',
        unsafe_allow_html=True,
    )

    # Show a separate assistant identity so customers recognize this as an interactive helper.
    st.markdown(
        '<div class="assistant-presence"><div class="assistant-presence-icon">🌷</div>'
        '<div class="assistant-presence-copy"><strong>Turiya Care Assistant</strong>'
        '<span>Personalized help with product care, orders, and support.</span></div>'
        '<div class="assistant-online">Here to help</div></div>',
        unsafe_allow_html=True,
    )

    # Read submitted input before rendering suggestions so they disappear as soon
    # as the customer starts a conversation.
    prompt = st.chat_input("Write a message…")
    if not prompt and st.session_state.get("pending_prompt"):
        prompt = st.session_state.pop("pending_prompt")

    has_customer_messages = any(message["role"] == "user" for message in st.session_state.messages)
    if not has_customer_messages and not prompt:
        st.markdown("#### A little help, right when you need it.")
        st.markdown('<p class="soft-note">Choose a suggestion or type your question below.</p>', unsafe_allow_html=True)
        quick_prompts = [
            ("🌿  Find a moisturizer", "Show me moisturizers under ₹3,000"),
            ("📦  Track an order", "Where is order ORD-1042?"),
            ("✨  Product care", "How should I use Vitamin C Serum?"),
        ]
        columns = st.columns(3)
        for column, (label, prompt_text) in zip(columns, quick_prompts):
            with column:
                if st.button(label, key=f"quick_{prompt_text.split()[0]}", use_container_width=True):
                    st.session_state.pending_prompt = prompt_text
                    st.rerun()

    # Keep the brand and welcome banner outside this fixed-height message scroller.
    if st.session_state.messages or prompt:
        with st.container(height=460, border=False, key="chat_history", autoscroll=True):
            latest_assistant_index = next(
                (index for index in range(len(st.session_state.messages) - 1, -1, -1)
                 if st.session_state.messages[index]["role"] == "assistant"),
                None,
            )
            for index, message in enumerate(st.session_state.messages):
                # Keep the customer's face and use a tulip to identify Turiya's replies.
                avatar = "🙂" if message["role"] == "user" else "🌷"
                with st.chat_message(message["role"], avatar=avatar):
                    if message["role"] == "assistant":
                        st.markdown('<div class="assistant-reply-label">Turiya Care Assistant</div>', unsafe_allow_html=True)
                    st.markdown(customer_answer(message) if message["role"] == "assistant" else message["content"])
                    if assessment_view and message.get("metadata"):
                        render_diagnostics(message["metadata"])

                # Ask for feedback only under the latest successful assistant reply.
                if (
                    message["role"] == "assistant"
                    and index == latest_assistant_index
                    and not prompt
                    and message.get("feedback_eligible", True)
                ):
                    feedback = st.session_state.chat_feedback.get(index)
                    if feedback == "resolved":
                        st.caption(f"Thanks for your feedback, {first_name}. I’m glad I could help.")
                    elif feedback == "needs_help":
                        st.info("Thanks for letting me know. Tell me what still needs attention and I’ll keep helping.")
                    else:
                        with st.container(key="chat_feedback_buttons"):
                            st.caption(f"Thanks for reaching out, {first_name}. Did this take care of your question?")
                            feedback_yes, feedback_no = st.columns(2)
                            if feedback_yes.button("Yes, that helped", key=f"feedback_yes_{index}"):
                                st.session_state.chat_feedback[index] = "resolved"
                                st.rerun()
                            if feedback_no.button("I still need help", key=f"feedback_no_{index}"):
                                st.session_state.chat_feedback[index] = "needs_help"
                                st.rerun()

            if prompt:
                # Render the submitted message inside the scroller before the API call waits.
                st.session_state.messages.append({"role": "user", "content": prompt})
                with st.chat_message("user", avatar="🙂"):
                    st.markdown(prompt)

                # Give the agent recent conversation, excluding the just-submitted turn.
                history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages[:-1][-12:]]
                with st.spinner("A moment while we find the right help…"):
                    try:
                        result = api_post("/chat", {"message": prompt, "customer": customer, "history": history})
                        st.session_state.messages.append({"role": "assistant", "content": result["answer"], "metadata": result})
                    except requests.RequestException as exc:
                        error_message = "I’m having trouble connecting to customer care right now. Please try again shortly."
                        metadata = {"diagnostic_error": str(exc)} if assessment_view else None
                        st.session_state.messages.append({"role": "assistant", "content": error_message, "metadata": metadata, "feedback_eligible": False})
                st.rerun()

elif page == "My cart":
    # Read cart rows from the API and calculate a customer-visible INR total.
    st.markdown('<div class="eyebrow">YOUR SELECTIONS</div>', unsafe_allow_html=True)
    st.title("Your cart")
    st.markdown('<div class="page-intro">A quick look at what you’ve picked out.</div>', unsafe_allow_html=True)
    try:
        items = api_get(f"/cart/{customer['customer_id']}")
        if not items:
            st.info("Your cart is empty. Visit chat and tell us what you’d like to add.")
        else:
            total = 0.0
            for item in items:
                item_total = float(item["UnitPrice"]) * int(item["Quantity"])
                total += item_total
                with st.container(border=True):
                    product_col, quantity_col, price_col = st.columns([5, 1.4, 2])
                    with product_col:
                        st.markdown(f"**{item['ProductName']}**")
                        st.caption("Selected for you")
                    with quantity_col:
                        st.caption("Quantity")
                        st.write(int(item["Quantity"]))
                    with price_col:
                        st.caption("Price · INR")
                        st.markdown(f"**₹{item_total:,.2f}**")
            st.metric("Cart total", f"₹{total:,.2f}")
            st.caption("Ready when you are—ask in chat to place your order.")
    except requests.RequestException:
        st.error("We couldn’t load your cart right now. Please try again shortly.")

elif page == "My orders":
    # Read and display this customer's order history from the API.
    st.markdown('<div class="eyebrow">YOUR PURCHASES</div>', unsafe_allow_html=True)
    st.title("Your orders")
    st.markdown('<div class="page-intro">Order updates, all in one place.</div>', unsafe_allow_html=True)
    try:
        orders = api_get(f"/orders/{customer['customer_id']}")
        if not orders:
            st.info("You don’t have any orders yet. We’ll be happy to help you find something.")
        else:
            for order in orders:
                label = f"{order['OrderID']}   ·   {order['Status']}   ·   ₹{order['total']:,.2f}"
                with st.expander(label):
                    left, right = st.columns(2)
                    with left:
                        st.caption("Estimated delivery")
                        st.markdown(f"**{formatted_date(order.get('EstimatedDelivery'))}**")
                    with right:
                        st.caption("Order total")
                        st.markdown(f"**₹{order['total']:,.2f}**")
                    st.divider()
                    for item in order["items"]:
                        st.write(f"{item['name']}  ×  {item['quantity']}")
                    if assessment_view:
                        st.caption("Order details are read from the sample Orders workbook via Excel MCP.")
    except requests.RequestException:
        st.error("We couldn’t load your orders right now. Please try again shortly.")

elif page == "Track my ticket":
    # Let a customer review only tickets associated with the selected sample account.
    st.markdown('<div class="eyebrow">CUSTOMER CARE</div>', unsafe_allow_html=True)
    st.title("Track my ticket")
    st.markdown('<div class="page-intro">Follow the progress of a request sent to our support team.</div>', unsafe_allow_html=True)
    try:
        tickets = api_get(f"/customers/{customer['customer_id']}/escalations")
        if not tickets:
            st.info("You don’t have any support tickets yet. Ask in chat if you need help from our team.")
        else:
            for ticket in tickets:
                created = formatted_date(ticket.get("created_at"))
                with st.container(border=True):
                    heading_col, status_col = st.columns([4, 1.4])
                    with heading_col:
                        st.markdown(f"### {ticket['ticket_id']}")
                        st.caption(f"Submitted {created}")
                    with status_col:
                        st.metric("Status", ticket.get("resolution_status", "Open"))
                    st.write(f"**Issue:** {ticket.get('issue') or 'Not available'}")
                    if ticket.get("order_id"):
                        st.write(f"**Related order:** {ticket['order_id']}")
                    products = ticket.get("product_names") or []
                    if products:
                        st.write(f"**Products:** {', '.join(products)}")
                    if ticket.get("resolution_notes"):
                        st.info(f"Support update: {ticket['resolution_notes']}")
    except requests.RequestException:
        st.error("We couldn’t load your ticket status right now. Please check that FastAPI is running.")

elif page == "Support inbox":
    # Keep customer escalation records and resolution controls in the staff view.
    render_escalation_inbox()

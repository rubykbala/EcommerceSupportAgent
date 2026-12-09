"""Application settings and local paths loaded from the project's environment file."""
from pathlib import Path
import os

ROOT_DIR = Path(__file__).resolve().parents[1]
try:
    from dotenv import load_dotenv
    # The project-local .env is the source of truth for this demo. In particular,
    # let SUPPORT_EMAIL in .env replace a stale value inherited by CMD/VS Code.
    load_dotenv(ROOT_DIR / ".env", override=True)
except ImportError:
    # The requirements file installs python-dotenv for normal setup; keeping
    # this fallback makes workbook preparation possible in a lean Python env.
    pass

DATA_DIR = (ROOT_DIR / os.getenv("DATA_DIR", "data")).resolve()
PRODUCT_CART_FILE = DATA_DIR / "product_cart.xlsx"
ORDERS_FILE = DATA_DIR / "orders.xlsx"
FAQ_DIR = DATA_DIR / "faq"
FAISS_DIR = DATA_DIR / "faiss"
ESCALATION_LOG = DATA_DIR / "escalations.jsonl"
ESCALATION_TICKETS_FILE = DATA_DIR / "escalation_tickets.json"

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_APP_PASSWORD = os.getenv("SMTP_APP_PASSWORD", "")
SUPPORT_EMAIL = os.getenv("SUPPORT_EMAIL", "rubykbala@gmail.com")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "openai/gpt-4o-mini")

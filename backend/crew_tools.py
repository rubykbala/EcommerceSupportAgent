"""Small CrewAI tools built with the @tool decorator."""

from crewai.tools import tool

from .runtime_tools import (
    create_escalation as prepare_escalation,
    search_faq as search_faq_passages,
)


@tool("retrieve_faq")
def retrieve_faq_tool(query: str) -> str:
    """Search FAQ passages using both FAISS semantic similarity and BM25 keyword matching.

    Args:
        query: The customer's product-use or store-policy question.
    """
    return search_faq_passages(query)


@tool("create_escalation")
def create_escalation_tool(
    issue: str,
    order_id: str | None = None,
    product_name: str | None = None,
) -> str:
    """Prepare a support escalation with customer and recent order context.

    Args:
        issue: A concise description of the issue reported by the customer.
        order_id: The related order ID, when one is available.
        product_name: The related product name, when one is available.
    """
    return prepare_escalation(issue, order_id, product_name)

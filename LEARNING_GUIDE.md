# Project learning guide

This project applies the CrewAI concepts from the course to one small store workflow. Start the API and UI first, then follow one customer message through the steps below.

## How a message moves through the agents

```text
Customer chat
    -> Manager agent classifies intent and process type
        -> Order agent -> product/cart/order Excel tools
        -> Support agent -> FAQ RAG tool or escalation email tool
    -> Streamlit shows the answer and tool trace
```

The manager owns the main problem: **intent classification**. It uses the `order_queries` and `support_queries` routing tools, then selects one explicit process type. The specialist agents have separate goals, backstories, prompts, and tool sets. This keeps the growing product/order workflow apart from support knowledge and escalations.

## Concepts applied in this project

| Concept | Where it appears |
|---|---|
| Agents, roles, goals, backstories | `backend/agents.py` |
| Tasks and multi-step workflows | Manager classification followed by a specialist task in `backend/agents.py` |
| Process types | `IntentDecision` in `backend/schemas.py` |
| Custom Python tools | Active FAQ and escalation tools use CrewAI's `@tool` decorator in `backend/crew_tools.py`; Excel actions are exposed separately by `backend/excel_mcp_server.py` |
| Pydantic | Chat requests, customer profiles, process decisions, responses, and ticket updates are validated in `backend/schemas.py`; CrewAI derives tool argument schemas from the decorated functions |
| Python async | FastAPI chat endpoint in `backend/main.py`; blocking CrewAI calls run in a worker thread |
| File and document processing | `backend/data_store.py` handles Excel; `backend/rag.py` extracts text from the FAQ PDF |
| RAG and retrieval | FAQ chunks are searched with BM25 keyword ranking and Sentence Transformer embeddings in FAISS; Reciprocal Rank Fusion combines both ranked lists before support answers are generated |
| MCP | CrewAI connects the order agent to a local stdio Excel server; FastAPI's no-key mode uses the same MCP tool contract |
| Short-term memory | Streamlit retains the current chat and sends recent turns with each request |
| Human in the loop | Escalations create a trackable ticket and email the current issue with available order/product details to support; staff review and resolve it in the Support inbox. The assistant does not approve refunds, diagnose conditions, or change an existing order |
| Logging and debugging | FastAPI logs failures; each response can show the selected process type, agent, and tool trace. The Support inbox stores email and resolution status for each ticket |
| LLM integration | CrewAI uses OpenAI when `OPENAI_API_KEY` is configured |

The normal Streamlit view is styled for customers and includes a feedback prompt after the latest assistant reply, plus **Track my ticket**, which shows only the selected customer's escalation status and support update. Enable **Assessment / demo controls** to inspect sample accounts, process types, agent routes, tool calls, escalation previews, and the staff Support inbox. The customer chat keeps the latest submitted message visible while the agent is working; the chat history is in its own scroll area.

### What happens in FAQ RAG

1. `backend/rag.py` extracts text from each FAQ PDF and splits it into small chunks.
2. Sentence Transformers turns each chunk into a numeric embedding (a vector that represents its meaning).
3. FAISS stores the vectors in a local `IndexFlatIP` index. The vectors are normalized first, so the inner-product search ranks them by cosine similarity.
4. BM25 builds keyword statistics from the same FAQ chunks at startup. It gives more weight to meaningful terms that appear in fewer passages and adjusts for passage length.
5. FastAPI builds the FAISS index from the PDFs at startup and saves it as `data/faiss/faq.index`; matching source text is saved in `data/faiss/faq_metadata.json`. BM25 statistics are recreated in memory from that metadata, so no second index file or package is needed.
6. For a customer question, FAISS finds semantically similar FAQ chunks and BM25 finds keyword matches. Reciprocal Rank Fusion combines their rankings, and the support agent answers from the strongest passages.

The first startup downloads `sentence-transformers/all-MiniLM-L6-v2` and caches it in `data/hf_cache/`. Later runs reuse the cached model.

## Why the sample uses these boundaries

- Product and cart facts change often, so the Excel MCP tools read or append the product/cart workbook. They do not use RAG for current prices, stock, cart contents, or order status.
- Product discovery searches the Excel `ProductName`, `Category`, `ProductType`, `SearchTerms`, and `Description` fields. `SearchTerms` is plain comma-separated wording customers might use (for example, "moisturizer, dry skin"); it is not a separate AI model or vector database.
- `Category` stays broad (such as Skincare or Body Care), while `ProductType` is one clear product form (such as Serum, Body Lotion, or Hydration Mist). Add or edit these values in the Products sheet; no RAG re-index is needed for catalog changes.
- The separate order workbook stores the sample order rows and is the source for order status and checkout confirmation.
- FAQ content benefits from both semantic matching and exact terms such as product names or policy words. Hybrid retrieval can find paraphrases through FAISS and direct wording through BM25; the support agent sees the combined passages before answering.
- Short-term conversation history helps the manager identify repeated complaints. Escalation emails include the current reported message plus the related order/product fields, rather than copying unrelated older chat turns. Persistent long-term customer memory is out of scope for this sample and avoids storing extra customer history.
- The local MCP server is a clear boundary around Excel operations. A Shopify API or connected service can replace the implementation behind the MCP tools later. Web search is not used because the sample catalog and FAQ documents are the intended sources of truth.

## Explore the workflows

1. Ask for a product and price range. Expand **How the assistant handled this** to see the manager route and product search tool.
2. Add a product, change its quantity, remove it, and confirm each change in **My cart** and `product_cart.xlsx`.
3. Ask about an order without including its ID. The assistant asks whether you have the ID; if not, provide a product name so it can search only matching orders for the signed-in customer. Try another customer's order ID to see that the email-scoped lookup does not return it.
4. Ask a product-use question. Open the trace to see the FAQ retrieval tool and the supporting passages.
5. Say that you are frustrated or want customer service. Use **Track my ticket** to find the ticket ID and follow its resolution status. In assessment mode, open **Support inbox** to inspect email status and update the ticket's resolution notes. The email includes the current reported message and available order/product details.
6. Configure Gmail only after the preview flow is clear. The SMTP App Password belongs in `.env`, never in code. **SMTP accepted** records that Gmail's server accepted the message, not that inbox delivery was confirmed.

## Workflow design

The manager classifies each message first. A single specialist agent then handles the request: the order agent manages product, cart, and order workflows, while the support agent handles FAQ retrieval and escalations. This sequential flow makes the routing decision explicit and keeps each specialist's tools focused on its responsibilities.

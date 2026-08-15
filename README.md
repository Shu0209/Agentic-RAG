# Agentic RAG Chatbot

A production-style Retrieval-Augmented Generation chatbot built with **FastAPI**, **LangGraph**, **Qdrant**, **NeMo Guardrails**, and **Portkey**. The system answers technical/ML questions grounded in an ingested knowledge base while handling casual conversation from memory, and gates every request through a guardrails layer before it reaches the agent graph.

## Architecture

```
User → NeMo Guardrails (gate) → LangGraph Agent → Response
                                      │
                    ┌─────────────────┼─────────────────┐
                    ▼                 ▼                 ▼
                Planner          Retriever          Responder
             (intent router)  (Qdrant + FlashRank)  (LLM synthesis)
```

**Request flow (`/query`):**
1. **Guardrails gate** (`app/guardrails`) — NeMo Guardrails, backed by a Groq LLM (`llama-3.1-8b-instant`) and Colang-defined flows, screens every message for greetings, farewells, off-topic requests, and jailbreak/prompt-injection attempts. If a rail fires, the canned response is returned immediately and the LangGraph pipeline is skipped entirely.
2. **Planner node** (`app/agents/nodes/planner.py`) — classifies the (guarded) message as `CONVERSATIONAL` (answerable from chat history) or technical, in which case it rewrites the query into a refined search string.
3. **Retriever node** (`app/agents/nodes/retriever.py`) — only runs for technical queries. Embeds the query, searches Qdrant for the top 15 candidates, then reranks them with FlashRank (local ONNX cross-encoder) down to the top 5.
4. **Responder node** (`app/agents/nodes/responder.py`) — synthesizes the final answer, either from conversation history alone (conversational path) or from the retrieved context + history (technical path).
5. Conversation state is persisted per `thread_id` via a LangGraph checkpointer, so multi-turn memory works out of the box.

## Tech Stack

| Layer | Technology |
|---|---|
| API | FastAPI |
| Orchestration | LangGraph (`StateGraph`, conditional routing, checkpointing) |
| Guardrails | NeMo Guardrails (Colang flows) + Groq for gate classification |
| Vector store | Qdrant (cosine similarity) |
| Embeddings | Google `gemini-embedding-001` (3072-dim), with automatic fallback to `sentence-transformers/all-mpnet-base-v2` (768-dim) if Gemini is unavailable |
| Reranking | FlashRank (local ONNX cross-encoder, `ms-marco-MiniLM-L-6-v2`) |
| LLM Gateway | Portkey (routing, retries, caching, fallback across providers) |
| LLM providers | Groq (`llama-3.1-8b-instant`), OpenRouter (free-tier models) |
| UI | Streamlit chat interface |
| Observability | Logfire (structured tracing/spans across ingestion, retrieval, guardrails, and generation) |
| Document parsing | pypdf/pdfplumber (PDF), BeautifulSoup (HTML), `unstructured` (DOCX/PPTX), plain text |

## Project Structure

```
app/
├── main.py                      # FastAPI app: /query, /graph, / endpoints
├── config.py                    # Environment-driven settings
├── agents/
│   ├── graph.py                 # LangGraph StateGraph wiring + checkpointer
│   ├── state.py                 # AgentState TypedDict
│   └── nodes/
│       ├── planner.py           # Intent routing (conversational vs. technical)
│       ├── retriever.py         # Qdrant search + FlashRank reranking
│       └── responder.py         # Final answer synthesis
├── guardrails/
│   ├── rails.py                 # NeMo Guardrails init + guard() gate function
│   └── colang_rules.py          # Colang flows, YAML config, rail indicators
├── gateways/
│   └── client.py                # Portkey-backed LangChain LLM factory
├── services/retrieval/
│   ├── embeddings.py            # Gemini embeddings w/ ST fallback + batching/backoff
│   ├── qdrant_service.py        # Vector search against Qdrant
│   └── ranking_service.py       # FlashRank cross-encoder reranking
└── ingestion/
    ├── processor.py             # CLI: parse → chunk → embed → upsert to Qdrant
    ├── chunking/splitter.py     # Paragraph-based chunking (1500 chars)
    └── loaders/                 # PDF, HTML, Office, and text loaders

ui/
└── app.py                       # Streamlit chat client

knowledge_base/                  # Source documents for ingestion
requirements.txt
```

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=
OPENROUTER_API_KEY=
QDRANT_API_KEY=
QDRANT_CLUSTER_ENDPOINT=
GROQ_API_KEY=
PORTKEY_API_KEY=
PORTKEY_CONFIG_ID=
LOGFIRE_TOKEN=
```

### 3. Ingest documents into Qdrant

Place source files (PDF, HTML, DOCX, PPTX, TXT, MD) under a data directory (default `DATA/`, or point at `knowledge_base/`), then run:

```bash
python -m app.ingestion.processor DATA
```

Add `--wipe` to drop and recreate the Qdrant collection first:

```bash
python -m app.ingestion.processor DATA --wipe
```

The ingestion pipeline parses each file, cleans invalid unicode, chunks it by paragraph, embeds it in batches (with rate-limit backoff for Gemini), and upserts it into Qdrant with deterministic point IDs (safe to re-run without creating duplicates).

### 4. Run the API

```bash
uvicorn app.main:app --reload
```

- `GET /` — health check
- `POST /query` — `{ "q": "your question", "thread_id": "optional-session-id" }`
- `GET /graph` — returns a PNG diagram of the LangGraph workflow

### 5. Run the UI

```bash
streamlit run ui/app.py
```

## Key Design Notes

- **Guardrails-first gating**: every request passes through NeMo Guardrails before touching the LangGraph pipeline, keeping the agent scoped to its intended domain and blocking jailbreak attempts cheaply (Groq 8B model) before invoking heavier retrieval/generation.
- **Graceful embedding fallback**: if the Gemini embedding API is unreachable, the system automatically falls back to a local sentence-transformers model rather than failing ingestion or query-time embedding.
- **Two-stage retrieval**: an initial wide vector search (top 15) is narrowed by a local cross-encoder reranker (top 5) to improve precision without depending on an external reranking API.
- **Conversational short-circuit**: the planner node avoids unnecessary retrieval calls for greetings/memory-answerable questions, routing straight to the responder.
- **LLM gateway abstraction**: LLM calls route through Portkey, centralizing retry, caching, and provider fallback behavior outside application code.

## Known Gaps / Follow-ups

- `requirements.txt` still lists `unstructured`, `ragas`, `deepeval`, and `langfuse` without pinned versions — worth pinning for reproducible builds.
- `qdrant_client` search errors are caught and swallowed to an empty list (`qdrant_service.py`), which silently degrades to "no context found" — consider surfacing this failure mode to logs/alerts more visibly at the API layer.
- `MemorySaver` is used for LangGraph checkpointing (in-memory only) — conversation memory will not survive a process restart; swap in a persistent checkpointer (e.g., SQLite) for production use.
- `responder.py` returns a `"message"` key instead of `"messages"` (mismatched with `AgentState`), which likely means assistant turns aren't being appended to state correctly — worth verifying.
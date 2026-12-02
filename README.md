# Orbit Tech — Agentic RAG Chatbot

A multi-layer Retrieval-Augmented Generation (RAG) system built with **FastAPI**, **LangGraph**, **Qdrant**, **NeMo Guardrails**, **Qwen3 Embeddings**, **FlashRank**, and **Portkey AI Gateway**. Incoming requests pass through a NeMo Guardrails security and intent gate before entering a stateful LangGraph agent graph with conversational/technical routing, Qdrant vector retrieval, FlashRank cross-encoder reranking, and persistent SQLite multi-turn memory.

---

## Architecture Overview

```text
User / Streamlit UI (Frontend/app.py)
        │
        ▼ (POST /query)
FastAPI Backend (src.agentic_rag.main)
        │
        ▼
[Gate 1] NeMo Guardrails (rails.py + colang_rules.py)
        ├── Rail Fired (Greeting / Farewell / Capabilities / Off-topic / Jailbreak)
        │       └──► Immediate Response (LangGraph Skipped)
        │
        ▼ (Allowed Query)
[Gate 2] LangGraph Multi-Agent Workflow (StateGraph + SqliteSaver Checkpointer)
        │
        ▼
   Planner Node (planner.py: CONVERSATIONAL vs. standalone search query)
        │
   ┌────┴────────────────────────────────────────┐
   ▼                                             ▼
[CONVERSATIONAL]                           [TECHNICAL]
   │                                             ▼
   │                                      Retriever Node (retriever.py)
   │                                      ├── Embed query (Qwen/Qwen3-Embedding-0.6B, 1024-dim)
   │                                      ├── Vector Search in Qdrant (Top 7)
   │                                      └── Cross-Encoder Rerank via FlashRank (Top 5)
   │                                             │
   └─────────────────────┬───────────────────────┘
                         ▼
                   Responder Node (responder.py)
                   (Synthesizes answer via Portkey Gateway LLM + conversation history)
                         │
                         ▼
                   Final Answer (Persisted to Backend/checkpoints.db)
```

### Request Flow (`/query`)
1. **NeMo Guardrails Gate (`src/agentic_rag/guardrails/`)**: Screens incoming queries using Colang flows (`COLANG_CONTENT` + `YAML_CONTENT`) backed by a Portkey-routed Groq model (`@groq_agenticrag/qwen/qwen3.8-27b`). Greetings, farewells, capability inquiries, off-topic requests, and prompt-injection/jailbreak attempts are handled immediately without running the agent graph.
2. **Planner Node (`src/agentic_rag/agents/nodes/planner.py`)**: Inspects conversation history and the latest user message. Returns `CONVERSATIONAL` for conversational/memory turns, or rewrites technical/company questions into standalone search queries.
3. **Retriever Node (`src/agentic_rag/agents/nodes/retriever.py`)**: Embeds the search query with `Qwen/Qwen3-Embedding-0.6B` (`prompt_name="query"`), fetches the top 7 candidates from Qdrant, and reranks them locally with FlashRank (`ms-marco-MiniLM-L-6-v2`) to keep the top 5 passages.
4. **Responder Node (`src/agentic_rag/agents/nodes/responder.py`)**: Synthesizes the final answer from retrieved technical context and/or conversation history through Portkey AI Gateway (`@groq_agenticrag/openai/gpt-oss-20b` with OpenRouter fallback).
5. **Persistent Thread Memory (`checkpoints.db`)**: LangGraph's `SqliteSaver` persists state per `thread_id`.

---

## Tech Stack

| Layer | Technology | Details |
|---|---|---|
| **API Framework** | FastAPI + Uvicorn | REST API (`/`, `/query`, `/graph`) with CORS support |
| **Agent Orchestration** | LangGraph (`StateGraph`) | Stateful conditional graph (`planner` → `retriever` / `responder`) |
| **Session Memory** | `SqliteSaver` (`langgraph-checkpoint-sqlite`) | Multi-turn conversation state stored in `Backend/checkpoints.db` |
| **Safety & Guardrails** | NeMo Guardrails + Colang | Greeting, farewell, capabilities, off-topic, and jailbreak rails |
| **Vector Database** | Qdrant | Cosine similarity vector search (`qdrant-client`) |
| **Embeddings** | `Qwen/Qwen3-Embedding-0.6B` | Local `sentence-transformers` model (1024-dim, normalized) |
| **Semantic Reranker** | FlashRank | Local ONNX cross-encoder (`ms-marco-MiniLM-L-6-v2`) |
| **LLM Gateway** | Portkey AI | Provider routing, retries, caching, and Groq → OpenRouter fallback |
| **LLM Providers** | Groq & OpenRouter | `@groq_agenticrag/openai/gpt-oss-20b`, `@groq_agenticrag/qwen/qwen3.8-27b`, `@openrouter_agenticrag/openai/gpt-oss-20b:free` |
| **Frontend UI** | Streamlit | Chat UI with session reset, reasoning steps, and source chunk viewer |
| **Observability** | Pydantic Logfire | End-to-end spans across UI, API, guardrails, ingestion, retrieval, and LLM calls |
| **Document Parsing & Chunking** | `pdfplumber`, `BeautifulSoup4`, `python-pptx`, `unstructured`, `langchain-text-splitters` | Multi-format extraction (`.pdf`, `.html`, `.pptx`, `.docx`, `.md`, `.txt`) + `RecursiveCharacterTextSplitter` |

---

## Project Structure

```text
RAG/
├── Backend/
│   ├── src/
│   │   └── agentic_rag/
│   │       ├── main.py                         # FastAPI server endpoints: /, /query, /graph
│   │       ├── config.py                       # Environment configuration (Settings)
│   │       ├── agents/
│   │       │   ├── graph.py                    # LangGraph StateGraph & SqliteSaver checkpointer
│   │       │   ├── state.py                    # AgentState TypedDict
│   │       │   └── nodes/
│   │       │       ├── planner.py              # Intent routing & standalone query rewriting
│   │       │       ├── retriever.py            # Qdrant search + FlashRank reranking
│   │       │       └── responder.py            # Grounded answer synthesis via Portkey LLM
│   │       ├── guardrails/
│   │       │   ├── rails.py                    # NeMo Guardrails initialization & guard() gate
│   │       │   └── colang_rules.py             # Orbit Tech Colang flows, YAML config & indicators
│   │       ├── gateways/
│   │       │   └── client.py                   # Portkey AI Gateway LLM factory & cache helper
│   │       ├── services/retrieval/
│   │       │   ├── embeddings.py               # Qwen/Qwen3-Embedding-0.6B singleton (1024-dim)
│   │       │   ├── qdrant_service.py           # Qdrant query_points search client
│   │       │   └── ranking_service.py          # FlashRank cross-encoder reranker
│   │       └── ingestion/
│   │           ├── processor.py                # CLI/upload ingestion: parse → chunk → embed → Qdrant
│   │           ├── chunking/splitter.py        # RecursiveCharacterTextSplitter wrapper
│   │           └── loaders/
│   │               ├── html_loader.py          # BeautifulSoup HTML → Markdown headings & tables
│   │               ├── office_loader.py        # python-pptx (.pptx) & unstructured (.docx)
│   │               ├── pdf_loader.py           # pdfplumber PDF → Markdown tables & text
│   │               └── text_loader.py          # UTF-8 .txt / .md reader
│   ├── knowledge_base/                         # Enterprise KB (01_company .. 09_case_studies)
│   ├── pyproject.toml                          # uv / Python >=3.12 project & dependency config
│   ├── uv.lock                                 # Locked dependency graph
│   ├── requirements.txt                        # Pip dependency list
│   └── docker-compose.yml                      # Container compose definition
├── Frontend/
│   └── app.py                                  # Streamlit chat interface
├── Research/                                   # Experimentation notebook & sample docs
└── README.md                                   # Project documentation
```

---

## Getting Started

### 1. Prerequisites
- **Python 3.12+** (`requires-python = ">=3.12"` in `Backend/pyproject.toml`)
- **[uv](https://github.com/astral-sh/uv)** (recommended) or `pip`
- A **Qdrant** cluster (Cloud or local)
- API keys for **Portkey AI**, **Groq**, **OpenRouter** (optional: **Logfire**, **Hugging Face** token)

---

### 2. Installation

```bash
cd Backend

# Sync dependencies using uv (recommended, uses pyproject.toml + uv.lock)
uv sync
```

Or with `uv venv` / `pip`:

```bash
cd Backend
uv venv
# Windows: .venv\Scripts\activate
# Linux / macOS: source .venv/bin/activate
uv pip install -r requirements.txt
```

> **Note:** `Qwen/Qwen3-Embedding-0.6B` (~1.2 GB) and FlashRank's `ms-marco-MiniLM-L-6-v2` download automatically on first use.

---

### 3. Environment Variables Configuration

Create `Backend/.env` for the backend (and optionally a root `.env` if running `Frontend/app.py` with custom `BACKEND_URL` or `LOGFIRE_TOKEN`, since `Frontend/app.py` reads `../.env`):

```env
# Qdrant Vector Database
QDRANT_API_KEY=your_qdrant_api_key
QDRANT_CLUSTER_ENDPOINT=https://your-cluster-id.qdrant.io
QDRANT_COLLECTION=rag-chatbot

# Portkey AI Gateway & LLM Providers
PORTKEY_API_KEY=your_portkey_api_key
PORTKEY_CONFIG_ID=pc-your-config-id
GROQ_API_KEY=your_groq_api_key
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_MODEL=openai/gpt-oss-20b:free
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1

# Optional: Gemini / Chunking / Hugging Face / Observability / CORS
GEMINI_API_KEY=your_gemini_api_key
CHUNK_SIZE=800
CHUNK_OVERLAP=350
HF_TOKEN=your_hf_token
# HF_HUB_OFFLINE=1   # Enable only after Qwen3-Embedding-0.6B is cached locally
LOGFIRE_TOKEN=your_logfire_token
FRONTEND_URL=http://localhost:8501,http://127.0.0.1:8501

# Frontend (root .env if overriding default http://localhost:8000)
BACKEND_URL=http://localhost:8000
```

---

### 4. Document Ingestion Pipeline

The ingestion pipeline supports `.pdf`, `.html`/`.htm`, `.pptx`, `.docx`, `.md`, and `.txt`, saves chunk JSON snapshots to `Backend/processed_data/`, embeds chunks using `Qwen/Qwen3-Embedding-0.6B` (1024-dim), and upserts deterministic UUIDv5 points into Qdrant.

Run from the `Backend/` directory:

```bash
cd Backend
uv run python -m src.agentic_rag.ingestion.processor knowledge_base
```

To wipe and recreate the Qdrant collection before indexing (required on first run or after changing embedding dimensions):

```bash
cd Backend
uv run python -m src.agentic_rag.ingestion.processor knowledge_base --wipe
```

---

### 5. Running the Application

#### Start the FastAPI Backend
```bash
cd Backend
uv run uvicorn src.agentic_rag.main:app --reload --port 8000
```
- API base URL: `http://127.0.0.1:8000`
- Swagger docs: `http://127.0.0.1:8000/docs`

#### Start the Streamlit Frontend
In a separate terminal (from `Backend/`'s venv or an environment with `streamlit`, `requests`, `logfire`, `python-dotenv` installed):
```bash
cd Frontend
..\Backend\.venv\Scripts\streamlit run app.py
# Linux / macOS: ../Backend/.venv/bin/streamlit run app.py
```
- Web UI: `http://localhost:8501`

---


## API Reference

### Health Check
- **`GET /`**
  - **Response**: `{"message": "Agentic RAG Backend is live."}`

### Query Execution
- **`POST /query`**
  - **Request Body**:
    ```json
    {
      "q": "What Partner Plans does Orbit Tech offer?",
      "thread_id": "session-xyz-123"
    }
    ```
  - **Response Body**:
    ```json
    {
      "question": "What Partner Plans does Orbit Tech offer?",
      "answer": "Orbit Tech offers four Partner Plans: Essentials, Growth, Professional, and Enterprise...",
      "thought_process": [
        "Intent: Technical",
        "Search Term: Orbit Tech Partner Plans",
        "Context Retrieved"
      ],
      "status": "Response generated.",
      "sources": ["CONTENT: ..."]
    }
    ```

### Workflow Graph Diagram
- **`GET /graph`**
  - Returns a Mermaid PNG diagram of the compiled LangGraph `rag_agent` workflow.

# Agentic RAG Chatbot

A production-ready Retrieval-Augmented Generation (RAG) system built with **FastAPI**, **LangGraph**, **Qdrant**, **NeMo Guardrails**, **FlashRank**, and **Portkey AI Gateway**. The architecture features a dual-layer architecture: incoming requests pass through a security and intent guardrail before entering a stateful LangGraph agent graph with intent routing, vector retrieval, cross-encoder reranking, and persistent multi-turn SQLite memory.

---

## Architecture Overview

```
User / Streamlit UI
        │
        ▼ (POST /query)
FastAPI Backend (src.agentic_rag.main)
        │
        ▼
[Gate 1] NeMo Guardrails (rails.py + Colang rules)
        ├── If Rail Fired (Off-topic / Jailbreak / Greeting) ──► Immediate Response (Graph Skipped)
        │
        ▼ (Allowed Query)
[Gate 2] LangGraph Multi-Agent Workflow (StateGraph + SqliteSaver Checkpointer)
        │
        ▼
   Planner Node (Intent routing: CONVERSATIONAL vs. TECHNICAL query reformulation)
        │
   ┌────┴──────────────────────────────────────┐
   ▼                                           ▼
[CONVERSATIONAL]                         [TECHNICAL]
   │                                           ▼
   │                                    Retriever Node
   │                                    ├── Embed query (Gemini / SentenceTransformers)
   │                                    ├── Vector Search in Qdrant (Top-K)
   │                                    └── Semantic Rerank via FlashRank (Cross-Encoder)
   │                                           │
   └───────────────────┬───────────────────────┘
                       ▼
                 Responder Node
                 (Synthesizes answer via Portkey Gateway LLM with conversation history)
                       │
                       ▼
                 Final Answer (Saved to checkpoints.db)
```

### Key Request Flow Steps (`/query`):
1. **NeMo Guardrails Gate (`src/agentic_rag/guardrails`)**: Screen every incoming query with Colang-defined rules and a fast LLM. If an off-topic request, prompt injection, or canned interaction triggers a rail, an instant response is returned and the LangGraph graph is bypassed.
2. **Planner Node (`src/agentic_rag/agents/nodes/planner.py`)**: Evaluates the sanitized prompt against prior context. Pure conversational turns (e.g. greetings, follow-ups on previous replies) are routed directly to the responder without wasteful retrieval. Technical queries are refined and reformulated into clean search queries.
3. **Retriever Node (`src/agentic_rag/agents/nodes/retriever.py`)**: Embeds technical queries, queries the Qdrant vector database for candidate passages, and applies FlashRank local cross-encoder (`ms-marco-MiniLM-L-6-v2`) reranking to isolate the top most relevant documents.
4. **Responder Node (`src/agentic_rag/agents/nodes/responder.py`)**: Synthesizes a factual, context-grounded response using conversation history and retrieved context via Portkey's fallback-enabled gateway.
5. **Stateful SQLite Memory (`checkpoints.db`)**: Every thread execution state is saved via LangGraph's `SqliteSaver`, providing persistent multi-turn memory keyed by `thread_id`.

---

## Tech Stack

| Layer | Technology | Details |
|---|---|---|
| **API Framework** | FastAPI + Uvicorn | High-performance asynchronous REST API |
| **Agent Orchestration** | LangGraph (`StateGraph`) | Stateful agent workflows with conditional branching |
| **Session Memory** | `SqliteSaver` (`langgraph-checkpoint-sqlite`) | Persistent multi-turn conversation memory in `checkpoints.db` |
| **Safety & Guardrails** | NeMo Guardrails + Colang | Topical rails, prompt injection prevention, canned dialog |
| **Vector Database** | Qdrant Cloud / Local | High-speed dense vector similarity search |
| **Embeddings** | Google Gemini (`gemini-embedding-001`) | 3072-dim embeddings with automatic fallback to `all-mpnet-base-v2` |
| **Semantic Reranker** | FlashRank | Fast local ONNX cross-encoder (`ms-marco-MiniLM-L-6-v2`) |
| **LLM Gateway** | Portkey AI | Centralized routing, retries, caching, and fallback across providers |
| **LLM Providers** | Groq & OpenRouter | Fast inference with automatic failover strategy |
| **Frontend UI** | Streamlit | Responsive chat interface with session management and trace display |
| **Observability** | Pydantic Logfire | End-to-end tracing across API, guardrails, retrieval, and LLM calls |
| **Document Parsers** | pypdf, pdfplumber, BeautifulSoup4, python-docx, python-pptx, unstructured | Comprehensive multi-format ingestion pipeline |

---

## Project Structure

```
Agentic-RAG/
├── Backend/
│   ├── src/
│   │   └── agentic_rag/
│   │       ├── main.py                     # FastAPI server endpoints: /query, /graph, /
│   │       ├── config.py                   # Pydantic settings & environment configuration
│   │       ├── agents/
│   │       │   ├── graph.py                # LangGraph StateGraph & SqliteSaver setup
│   │       │   ├── state.py                # AgentState TypedDict definition
│   │       │   └── nodes/
│   │       │       ├── planner.py          # Intent routing (conversational vs. technical)
│   │       │       ├── retriever.py        # Qdrant search + FlashRank reranking
│   │       │       └── responder.py        # Multi-turn answer synthesis with context
│   │       ├── guardrails/
│   │       │   ├── rails.py                # NeMo Guardrails initialization & guard() hook
│   │       │   └── colang_rules.py         # Colang flows, YAML config & rail indicators
│   │       ├── gateways/
│   │       │   └── client.py               # Portkey AI Gateway LLM client & cache/retry logic
│   │       ├── services/retrieval/
│   │       │   ├── embeddings.py           # Gemini embeddings w/ sentence-transformers fallback
│   │       │   ├── qdrant_service.py       # Qdrant vector database query client
│   │       │   └── ranking_service.py      # FlashRank cross-encoder reranker
│   │       └── ingestion/
│   │           ├── processor.py            # CLI: parse → chunk → embed → upsert into Qdrant
│   │           ├── chunking/splitter.py    # Paragraph & recursive text splitter
│   │           └── loaders/                # PDF, HTML, Office (DOCX, PPTX), and text loaders
│   ├── knowledge_base/                     # Directory for source documents to ingest
│   ├── checkpoints.db                      # SQLite checkpointer for conversation memory
│   ├── pyproject.toml                      # Project metadata and dependencies
│   ├── requirements.txt                    # Python dependencies
│   └── .env                                # Backend environment secrets & config
├── Frontend/
│   └── app.py                              # Streamlit chat interface
└── README.md                               # Project documentation
```

---

## Getting Started

### 1. Prerequisites
- Python **3.11** or **3.12**
- [uv](https://github.com/astral-sh/uv) (recommended) or standard `pip`
- A Qdrant cluster (cloud or local docker)
- API Keys for Google Gemini, Groq, OpenRouter, and Portkey (optional: Logfire)

---

### 2. Installation

Clone the repository and set up a virtual environment:

```bash
# Clone the repository
git clone https://github.com/<your-username>/Agentic-RAG.git
cd Agentic-RAG/Backend

# Create and activate virtual environment using uv (recommended)
uv venv
# Windows:
.venv\Scripts\activate
# Linux / macOS:
source .venv/bin/activate

# Install dependencies
uv pip install -r requirements.txt
```

> **Windows Note**: To avoid known C++ native DLL issues on Windows with Python 3.12, `onnxruntime==1.20.1` and `langgraph-checkpoint-sqlite` are pinned in `requirements.txt`.

---

### 3. Environment Variables Configuration

Create a `.env` file inside `Backend/` (and optionally in root):

```env
# Google Gemini (Embeddings & fallback LLM)
GEMINI_API_KEY=your_gemini_api_key

# OpenRouter (LLM synthesis fallback)
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_MODEL=openai/gpt-oss-20b:free
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1

# Groq (NeMo Guardrails & fast inference)
GROQ_API_KEY=your_groq_api_key

# Qdrant Vector Database
QDRANT_API_KEY=your_qdrant_api_key
QDRANT_CLUSTER_ENDPOINT=https://your-cluster-id.qdrant.io
QDRANT_COLLECTION=rag-chatbot

# Portkey AI Gateway
PORTKEY_API_KEY=your_portkey_api_key
PORTKEY_CONFIG_ID=pc-your-config-id

# Logfire Observability (Optional)
LOGFIRE_TOKEN=your_logfire_token

# Frontend / CORS
FRONTEND_URL=http://localhost:8501,http://127.0.0.1:8501
```

---

### 4. Document Ingestion Pipeline

To populate your Qdrant vector database with your documents (PDF, DOCX, PPTX, HTML, TXT, MD):

1. Place your source files into `Backend/knowledge_base/` (or any custom directory).
2. Run the ingestion processor from the `Backend` directory:

```bash
cd Backend
python -m src.agentic_rag.ingestion.processor knowledge_base
```

To wipe the existing collection and re-index from scratch:
```bash
python -m src.agentic_rag.ingestion.processor knowledge_base --wipe
```

---

### 5. Running the Application

#### Start the FastAPI Backend:
From the `Backend/` directory with the virtual environment activated:

```bash
cd Backend
uvicorn src.agentic_rag.main:app --reload --port 8000
```
- API will be accessible at: `http://127.0.0.1:8000`
- Interactive Swagger docs: `http://127.0.0.1:8000/docs`

#### Start the Streamlit Frontend:
In a separate terminal:

```bash
cd Frontend
streamlit run app.py
```
- Web UI will be accessible at: `http://localhost:8501`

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
      "q": "What is the transformer architecture and how does self-attention work?",
      "thread_id": "session-xyz-123"
    }
    ```
  - **Response Body**:
    ```json
    {
      "question": "What is the transformer architecture...",
      "answer": "Self-attention allows the model to weigh the importance of different tokens...",
      "thought_process": [
        "Planner: Classified as technical query.",
        "Retriever: Found 7 candidates, reranked top 5 with FlashRank.",
        "Responder: Synthesized grounded response."
      ],
      "status": "Response generated.",
      "sources": [...]
    }
    ```

### Workflow Graph Diagram
- **`GET /graph`**
  - Returns a real-time Mermaid PNG image illustrating the current LangGraph execution workflow.

---

## Key Design Principles

1. **Security-First Guardrailing**:
   - Rather than sending every prompt directly to heavy retrieval and generation pipelines, NeMo Guardrails intercepts inputs at Gate 1 to stop prompt injections, jailbreaks, and out-of-scope queries cheaply and deterministically.
2. **Dynamic Intent Routing**:
   - The Planner node determines if a message requires knowledge base retrieval or is conversational. This reduces unnecessary vector database queries and latency for conversational turns.
3. **Two-Stage Precision Retrieval**:
   - Broad vector similarity search gathers relevant candidate passages, which are subsequently reranked using a local cross-encoder model (`FlashRank`). This delivers higher answer precision without extra external API latency.
4. **Resilient AI Gateway Integration**:
   - Outgoing LLM calls route through **Portkey**, providing centralized retry policies, automatic fallback across multiple providers (Groq -> OpenRouter), and request caching.
5. **Thread-Safe Conversation Checkpointing**:
   - Session continuity is managed by LangGraph's `SqliteSaver`, allowing multiple independent users to converse with persistent state across turns.

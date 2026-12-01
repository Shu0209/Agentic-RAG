# import time
# import random
# import logfire
# from typing import Optional

# from langchain_google_genai import GoogleGenerativeAIEmbeddings
# from agentic_rag.config import settings

# BATCH_SIZE = 500
# _GEMINI_DIM = 3072
# _FALLBACK_DIM = 768

# _active_model = None
# _model_type: Optional[str] = None

# def _probe_gemini():
#     try:
#         model = GoogleGenerativeAIEmbeddings(
#             model="gemini-embedding-001",
#             google_api_key=settings.gemini_api_key,
#         )
#         model.embed_query("probe")
#         logfire.info("Gemini embedding is ready (gemini-embedding-001, 3072-dim).")
#         return model
#     except Exception as e:
#         logfire.warning(f"Gemini probe failed: {e}. Will use sentence-transformer fallback")
#         return None

# def _load_fallback():
#     from sentence_transformers import SentenceTransformer
#     logfire.info("Loading sentence-transformers fallback (all-mpnet-base-v2, 768-dim).")
#     return SentenceTransformer('sentence-transformers/all-mpnet-base-v2')

# def _init():
#     global _active_model, _model_type
#     if _active_model is not None:
#         return

#     gemini = _probe_gemini()
#     if gemini:
#         _active_model = gemini
#         _model_type = "gemini"
#     else:
#         _active_model = _load_fallback()
#         _model_type = "fallback"

# def get_embedding_dim() -> int:
#     _init()
#     return _GEMINI_DIM if _model_type == "gemini" else _FALLBACK_DIM

# def _embed_batch(batch: list[str]) -> list[list[float]]:
#     if _model_type == "gemini":
#         max_attempts = 8
#         for attempt in range(max_attempts):
#             try:
#                 return _active_model.embed_documents(batch)
#             except Exception as e:
#                 err = str(e).lower()
#                 is_rate_limit = any(x in err for x in ("429", "rate", "quota", "resource_exhausted"))
                
#                 if is_rate_limit and attempt < max_attempts - 1:
#                     # Longer exponential backoff: ~5s, 10s, 20s, 40s + random jitter
#                     wait = (2 ** attempt) * 5 + random.uniform(0, 2)
#                     logfire.warning(
#                         f"Gemini rate limit hit - retrying in {wait:.1f}s "
#                         f"(attempt {attempt + 1}/{max_attempts})."
#                     )
#                     time.sleep(wait)
#                 else:
#                     logfire.error(f"Gemini embedding failed: {e}")
#                     raise
#         raise RuntimeError("Gemini rate limit persisted after max attempts.")
#     else:
#         return _active_model.encode(batch, show_progress_bar=False).tolist()

# def embed_query(query: str) -> list[float]:
#     _init()
#     if _model_type == "gemini":
#         return _active_model.embed_query(query)
#     return _active_model.encode([query])[0].tolist()

# def embed_texts(texts: list[str]) -> list[list[float]]:
#     _init()
#     all_embeddings: list[list[float]] = []
    
#     total_batches = (len(texts) + BATCH_SIZE - 1) // BATCH_SIZE
    
#     for idx, i in enumerate(range(0, len(texts), BATCH_SIZE)):
#         batch = texts[i:i + BATCH_SIZE]
#         with logfire.span("Embed batch", model=_model_type, start=i, size=len(batch)):
#             all_embeddings.extend(_embed_batch(batch))
            
#         if _model_type == "gemini" and idx < total_batches - 1:
#             time.sleep(0.8) 

#     return all_embeddings





import logfire
from threading import Lock
from sentence_transformers import SentenceTransformer

MODEL_NAME = "Qwen/Qwen3-Embedding-0.6B"

EMBEDDING_DIM = 1024
BATCH_SIZE = 8

_model = None
_model_lock = Lock()


def _init_model():
    """Load the embedding model once."""
    global _model

    if _model is None:
        with _model_lock:
            if _model is None:
                with logfire.span("Loading Qwen3 embedding model"):
                    _model = SentenceTransformer(MODEL_NAME)

                    logfire.info(
                        "Qwen3 embedding model loaded",
                        model=MODEL_NAME,
                        dimensions=EMBEDDING_DIM,
                    )

    return _model


def get_embedding_dim() -> int:
    """Return the embedding vector dimension."""
    return EMBEDDING_DIM


def embed_query(query: str) -> list[float]:
    """Generate an instruction-aware embedding for a user query."""
    if not query or not query.strip():
        raise ValueError("Query cannot be empty")

    model = _init_model()

    with logfire.span("Embedding query"):
        embedding = model.encode(
            [query],
            prompt_name="query",
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0]

        if len(embedding) != EMBEDDING_DIM:
            raise ValueError(
                f"Expected {EMBEDDING_DIM} dimensions, "
                f"got {len(embedding)}"
            )

        return embedding.tolist()


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for document chunks."""
    if not texts:
        return []

    if any(not text.strip() for text in texts):
        raise ValueError("Document texts cannot contain empty strings")

    model = _init_model()
    all_embeddings = []

    with logfire.span(
        "Embedding documents",
        model=MODEL_NAME,
        total_texts=len(texts),
    ):
        for start in range(0, len(texts), BATCH_SIZE):
            batch = texts[start:start + BATCH_SIZE]

            with logfire.span(
                "Embedding batch",
                start=start,
                batch_size=len(batch),
            ):
                embeddings = model.encode(
                    batch,
                    batch_size=BATCH_SIZE,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )

                if embeddings.shape[1] != EMBEDDING_DIM:
                    raise ValueError(
                        f"Expected {EMBEDDING_DIM} dimensions, "
                        f"got {embeddings.shape[1]}"
                    )

                all_embeddings.extend(embeddings.tolist())

    logfire.info(
        "Document embedding completed",
        total_embeddings=len(all_embeddings),
        dimensions=EMBEDDING_DIM,
    )

    return all_embeddings

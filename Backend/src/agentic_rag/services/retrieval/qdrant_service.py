import logfire
from qdrant_client import QdrantClient
from qdrant_client.http import models
from src.agentic_rag.config import settings
from src.agentic_rag.services.retrieval.embeddings import embed_query


# Initialize Qdrant Client
client = QdrantClient(
    url=settings.qdrant_url,
    api_key=settings.qdrant_api_key
)

def search_enterprise_knowledge(query: str, limit: int = 8):
    """
    Performs a high-precision search in the enterprise knowledge base.
    Uses the modern query_points interface.
    """
    try:
        query_vector = embed_query(query)

        # Using query_points - the modern standard for Qdrant
        response = client.query_points(
            collection_name=settings.qdrant_collection,
            query=query_vector,
            limit=limit,
            with_payload=True # JSON
        )

        results = []
        for res in response.points:
            results.append({
                "content": res.payload.get("text", ""),
                "source": res.payload.get("source", "Unknown"),
                "score": res.score
            })
        
        return results
    except Exception as e:
        logfire.error(f"❌ Qdrant Search Failed: {e}")
        return []
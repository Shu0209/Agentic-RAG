import logfire
from agentic_rag.agents.state import AgentState
from agentic_rag.services.retrieval.qdrant_service import search_enterprise_knowledge
from agentic_rag.services.retrieval.ranking_service import rerank_documents


def retriever_node(state: AgentState):
    """
    Perform vector search and semantic reranking for technical queries.
    """

    query=state["current_query"]

    with logfire.span("🔍 Knowledge Retrieeval"):
        logfire.info(f"Searching Qdrant for: {query}")
        try:
            
            raw_results = search_enterprise_knowledge(query, limit=7)
            logfire.info(f"Retrieved {len(raw_results)} candidates from Vector DB")
            
        except Exception as e:
          
            logfire.error(f"Qdrant database connection failed: {str(e)}")
            return {
                "documents": [],
                "status": "Knowledge base is currently offline.",
                "plan": state.get("plan", []) + ["Context Retrieval: Failed (DB Offline)"]
            }

        
        
        
        if not raw_results:
            logfire.error(f"No documents found for query: '{query}'")
            return {
                "documents": ["__QDRANT_OFFLINE__"],  # The secret flag
                "status": "Qdrant database is offline.",
                "plan": state.get("plan", []) + ["Context Retrieval: Failed (DB Offline)"]
            }
        
        
        
        doc_contents=[doc["content"] for doc in raw_results if "content" in doc]

        with logfire.span("⚖️ Semantic Reranking"):
            reranked_contents=rerank_documents(query, doc_contents, top_n=5)
            logfire.info("Reranking complete.Kept top 5 most relevent chunks.")

        formatted_docs=[f"CONTENT: {doc}" for doc in reranked_contents]


    return{
        "documents":formatted_docs,
        "status":f"Found techinical context.",
        "plan": state.get("plan", []) + ["Context Retrieved"],
    }


if __name__ == "__main__":
    sample_state: AgentState = {
        "messages": [],
        "current_query": "What cloud services does Aldervane offer?",
        "documents": [],
        "plan": [],
        "status": "",
        "final_answer": "",
    }
    result = retriever_node(sample_state)
    print("Status:", result["status"])
    for i, doc in enumerate(result["documents"], start=1):
        print(f"\n--- Document {i} ---\n{doc}")
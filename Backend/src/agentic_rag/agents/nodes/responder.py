from src.agentic_rag.agents.state import AgentState
from src.agentic_rag.config import settings
from langchain_openai import ChatOpenAI
from src.agentic_rag.gateways.client import PORTKEY_GATEWAY_URL, extract_cache_status, get_langchain_llm
import logfire

# llm = ChatOpenAI(
#     model=settings.llm_model, 
#     openai_api_base=settings.llm_model_api_base,
#     openai_api_key=settings.llm_api_key,
#     temperature=0.3,
#     max_tokens=512,
# )




_llm = None

def _get_llm():
    global _llm
    if _llm is None:
        _llm = get_langchain_llm(feature="responder", temperature=0.3, max_tokens=1024)
    return _llm

def responder_node(state: AgentState):
    """
    Synthesizes respond using both Documentation Context And Conversation History
    """
    query=state["current_query"]

    messages = state.get("messages", [])

    documents = state.get("documents", [])

    

    if documents == ["__QDRANT_OFFLINE__"]:
        logfire.warning("Qdrant is offline. Returning hardcoded system error.")
        error_msg = "Something went wrong, please try again later."
        
        return {
            "final_answer": error_msg,
            "status": "Response generated (System Error).",
            "plan": state.get("plan", []),
            "messages": [{"role": "assistant", "content": error_msg}]
        }



    llm = _get_llm()


    history_str=""
    for msg in messages[:-1]:
        role="User" if msg["role"]=="user" else "Assistant"
        history_str += f"{role}: {msg.get('content', '')}\n"

    user_msg = messages[-1].get("content", "") if messages else ""

    if query=="CONVERSATIONAL":
        logfire.info("Generating conversational reponse using memory.")

        

        prompt = f"""
        You are a friendly and helpful Enterprise AI Assistant.
        Answer the user's latest message using the CONVERSATION HISTORY below.

        CONVERSATION HISTORY:
        {history_str}

        LATEST MESSAGE:
        "{user_msg}"
        """
    
    else:
        logfire.info("Genrating technical RAG response.")
        max_context_chars=25000
        full_context=""
        for doc in documents:
            if len(full_context) +len(doc)<max_context_chars:
                full_context += doc +"\n\n"
            else:
                logfire.warning("Context truncated to fit TPM limits. ")
                break

        prompt = f"""
        You are a Senior Technical Architect.
        Answer the question using the TECHNICAL CONTEXT provided.

        TECHNICAL CONTEXT:
        {full_context}

        CONVERSATION HISTORY:
        {history_str}

        USER QUESTION:
        "{user_msg}"
        """

    with logfire.span("✍️ LLM Synthesis"):
        try:
            content=llm.invoke(prompt).content
            logfire.info("Response synthesised via LLM")

            return {
                "final_answer":content,
                "status":"Response generated.",
                "plan": state.get("plan", []),
                "messages":[{"role":"assistant", "content":content}]
            }

        except Exception as e:
            logfire.error(f"LLM Generation failed: {e}")
            raise e

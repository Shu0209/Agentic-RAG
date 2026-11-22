from src.agentic_rag.agents.state import AgentState
from src.agentic_rag.config import settings
from src.agentic_rag.gateways.client import get_langchain_llm
from langchain_openai import ChatOpenAI
import logfire

_llm = None


def _get_llm():
    global _llm
    if _llm is None:
        _llm = get_langchain_llm(feature="planner")
    return _llm


def planner_node(state: AgentState):
    """The Planner determines if a search is neede based on the Entire conversation"""

    # Get the converstation history (excluding the last message)

    _llm=_get_llm()
    messages = state.get("messages", [])

    history=""
    for msg in messages[:-1]:
        role= "User" if msg["role"]=="user" else "Assistant"
        history +=f"{role}: {msg['content']}\n"

    user_message = messages[-1].get("content", "") if messages else ""

    prompt = f"""
    You are an intelligent Assistant Planner. 
    Analyze the conversation history and the latest user message.
    
    CONVERSATION HISTORY:
    {history}
    
    LATEST MESSAGE:
    "{user_message}"
    
    Task:
    1. If the latest message is a greeting (hi, hello) or a question that can be answered using ONLY the conversation history above (e.g., "what is my name"), respond with 'CONVERSATIONAL'.
    2. If the user asks a technical question about machine learning, deep learning, TensorFlow, Keras, PyTorch, Python, or another ML-related technology that requires fresh or version-specific documentation, output a refined search query.
    
    Output ONLY 'CONVERSATIONAL' or the search query.
    """
    with logfire.span("🧠 Planning Decision"):
        decision=_llm.invoke(prompt).content.strip()
        logfire.info(f"Intent identified: {decision}")

    decision=decision.strip().strip("'\"").strip(".").upper()

    if decision=="CONVERSATIONAL":
        return{
            "current_query":"CONVERSATIONAL",
            "status":"Handling conversationally (using memory)...",
            "plan":["Intent: Conversational/Memory", "Retrieval: Skipped"]
        }

    return{
        "current_query":decision,
        "status":f"Techinal research needed. Searching for: {decision}",
        "plan":["Intent: Technical", f"Search Term:{decision}"]
    }






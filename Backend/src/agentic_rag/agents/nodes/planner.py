from agentic_rag.agents.state import AgentState
from agentic_rag.config import settings
from agentic_rag.gateways.client import get_langchain_llm
from langchain_openai import ChatOpenAI
import logfire

_llm = None


def _get_llm():
    global _llm
    if _llm is None:
        _llm = get_langchain_llm(feature="planner")
    return _llm


def planner_node(state: AgentState):
    """The Planner determines if a search is needed based on the Entire conversation"""

    # Get the converstation history (excluding the last message)

    _llm=_get_llm()
    messages = state.get("messages", [])

    history=""
    for msg in messages[:-1]:
        role= "User" if msg["role"]=="user" else "Assistant"
        history +=f"{role}: {msg['content']}\n"

    user_message = messages[-1].get("content", "") if messages else ""

    prompt = f"""
        You are the planner for an assistant that answers questions about Orbit Tech, using its internal knowledge base. The knowledge base covers:
    company overview, leadership and departments; services (AI, RAG, SaaS, cloud, data, security, automation); pricing and packages; technical architecture and technology stack; operations (SLA, onboarding, delivery, change management); policies (privacy, security, refunds, billing acceptable use); customer support and FAQs; and case studies.
    
        Analyze the conversation history and the latest user message.
        
        CONVERSATION HISTORY:
        {history}
        
        LATEST MESSAGE:
        "{user_message}"
        
        Task:
        1. If the latest message is a greeting (hi, hello), a thank you, or a question about the conversation itself (e.g., "what is my name", "what did I just ask"), respond with 'CONVERSATIONAL'.
        2. For any other question, including questions about Orbit Tech, its services, pricing, policies, processes, people, architecture or case studies, output a refined search query.
           - The query must be standalone: use the conversation history to resolve follow-ups and pronouns (e.g., "what about Enterprise?" becomes "Enterprise plan pricing and what it includes").
           - Keep exact names, plan names and acronyms (SLA, SOW, RAG) as written.
        3. Never answer company facts from the conversation history alone. If you are unsure, output a search query.
        
        Output ONLY 'CONVERSATIONAL' or the search query.
        """
    with logfire.span("🧠 Planning Decision"):
        decision=_llm.invoke(prompt).content.strip()
        logfire.info(f"Intent identified: {decision}")

    decision=decision.strip().strip("'\"").strip(".").upper()

    if decision.upper()=="CONVERSATIONAL":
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






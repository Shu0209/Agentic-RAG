import logfire
from langchain_groq import ChatGroq
from nemoguardrails import RailsConfig, LLMRails

from langchain_openai import ChatOpenAI

from portkey_ai import PORTKEY_GATEWAY_URL, createHeaders

from src.agentic_rag.config import settings
from src.agentic_rag.guardrails.colang_rules import COLANG_CONTENT, YAML_CONTENT, RAIL_INDICATORS


from src.agentic_rag.gateways.client import get_langchain_llm

_rails:LLMRails | None = None

def initialize_rails()-> None:
    """
    Build the NeMo LLMRails singleton at app startup.
    Uses llama-3.1-8b-instant for fast intent classification at the gate-the heavier laama_3.3-70b-versatile is reserved for the RAG pipeline
    """
    global _rails

    # guard_llm=ChatGroq(
    # api_key=settings.groq_api_key,
    # model="qwen/qwen3.8-27b",
    # temperature=0,
    # )



    guard_llm =get_langchain_llm(
        feature="guardrails",
        model=f"@{settings.groq_slug_1}/qwen/qwen3.8-27b",
        temperature=0,
        max_tokens=256,
    )




    config=RailsConfig.from_content(
        colang_content=COLANG_CONTENT,
        yaml_content=YAML_CONTENT
    )

    _rails=LLMRails(config, llm=guard_llm)
    logfire.info("NeMo Guardrails initialised")


def guard(message: str)-> tuple[bool, str | None]:
    """
    Run a user message through the Nemo rails gate.
    Returns:
    (True, rails_response) - a rail fired; return this response immediately, skip the RAG pipeline entirely.

    (False, None) - message is clean; proceed to LangGraph.
    """

    if _rails is None:
        logfire.warning("⚠️ Guardrails not initialised - skippping gate")
        return False, None

    with logfire.span("🛡️ Guardrails Check"):
        try:
            result = _rails.generate(messages=[{"role": "user", "content": message}])
        
        except Exception as e:
            logfire.error(f"❌ Guardrails generation failed with error: {e}. Passing through to RAG.")
            return False, None
        
        content = result.get("content", "") if isinstance(result, dict) else str(result)
        content_lower = content.lower()
        
        fired = any(indicator.lower() in content_lower for indicator in RAIL_INDICATORS)

        if fired:
            logfire.info(f"🛡️ Guardrails fired | query='{message[:80]}'")
            return True, content

        logfire.info(f"✅ Guardrails Passed.")

        return False, None



        

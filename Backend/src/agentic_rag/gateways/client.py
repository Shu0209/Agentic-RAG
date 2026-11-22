import logfire
from langchain_openai import ChatOpenAI
from portkey_ai import (
    PORTKEY_GATEWAY_URL,
    createHeaders,Portkey
)

from src.agentic_rag.config import settings


# -------------------------------------------------------------------
# Portkey Gateway Configuration
# -------------------------------------------------------------------

# This is Our Gateway Config and we paste it in portkey
                 

# {
#   "strategy": {
#     "mode": "fallback"
#   },
#   "cache": {
#     "mode": "simple"
#   },
#   "retry": {
#     "attempts": 3,
#     "on_status_codes": [
#       429,
#       500,
#       502,
#       503,
#       504
#     ]
#   },
#   "targets": [
#     {
#       "override_params": {
#         "model": "@groq_agenticrag/openai/gpt-oss-20b"
#       }
#     },
#     {
#       "override_params": {
#         "model": "@openrouter_agenticrag/openai/gpt-oss-20b:free"
#       }
#     }
#   ]
# }


# -------------------------------------------------------------------
# Shared LLM Factory
# -------------------------------------------------------------------

portkey_client=Portkey(
    api_key=settings.portkey_api_key,
    config=settings.portkey_config_id
)

def get_langchain_llm(feature: str = "rag",temperature: float = 0,max_tokens: int = 1024,model:str|None=None) -> ChatOpenAI:
    """
    Returns a production-ready LangChain LLM using the Portkey Gateway.

    Gateway handles:
    - Provider routing
    - Retry
    - Cache
    - Fallback
    """
    selected_model = model or f"@{settings.groq_slug_1}/openai/gpt-oss-20b"


    config_id = None if model else settings.portkey_config_id
    
    
    headers_dict = {
        "api_key": settings.portkey_api_key,
        "metadata": {
            "service": "agentic-rag-chatbot",
            "environment": "production",
            "feature": feature,
            "_user": "rag-system",
        },
    }
    if config_id:
        headers_dict["config"] = config_id


    return ChatOpenAI(
        api_key=settings.portkey_api_key,

        base_url=PORTKEY_GATEWAY_URL,

        # Initial target.
        # If this provider fails Portkey automatically
        # follows the fallback chain defined above.
        model=selected_model,

        temperature=temperature,

        max_tokens=max_tokens,

        timeout=60,

        max_retries=0,

        default_headers=createHeaders(**headers_dict),
    )


# -------------------------------------------------------------------
# Utility
# -------------------------------------------------------------------

def extract_cache_status(response) -> str:
    """
    Returns Portkey cache status.

    HIT
    MISS
    BYPASS
    """

    for attr in ("_raw_response","_response","_http_response"):
        raw = getattr(response, attr, None)

        if raw is None:
            continue

        headers = getattr(raw, "headers", None)

        if headers:
            status = headers.get("x-portkey-cache-status")
            if status:
                return status.upper()

    return "MISS"
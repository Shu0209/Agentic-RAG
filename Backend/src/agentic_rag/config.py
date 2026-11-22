import os
from dotenv import load_dotenv

load_dotenv()


class Settings:

    def __init__(self):

        # Gemini
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")

        # OpenRouter
        self.llm_api_key = os.getenv("OPENROUTER_API_KEY")
        self.llm_model = os.getenv(
            "OPENROUTER_MODEL",
            "openai/gpt-oss-20b:free"
        )
        self.llm_model_api_base = os.getenv(
            "OPENROUTER_BASE_URL",
            "https://openrouter.ai/api/v1"
        )

        # Groq
        self.groq_api_key = os.getenv("GROQ_API_KEY")

        # Qdrant
        self.qdrant_api_key = os.getenv("QDRANT_API_KEY")
        self.qdrant_url = os.getenv("QDRANT_CLUSTER_ENDPOINT")
        self.qdrant_collection = os.getenv(
            "QDRANT_COLLECTION",
            "rag-chatbot"
        )

        # Chunking
        self.chunk_size = int(os.getenv("CHUNK_SIZE", 800))
        self.chunk_overlap = int(os.getenv("CHUNK_OVERLAP", 350))

        # Portkey
        self.portkey_api_key = os.getenv("PORTKEY_API_KEY")
        self.portkey_config_id = os.getenv("PORTKEY_CONFIG_ID")

        # Provider slugs
        self.groq_slug_1 = "groq_agenticrag"
        self.openrouter_slug_2 = "openrouter_agenticrag"

        # CORS
        raw_origins = os.getenv("FRONTEND_URL", "")

        self.allowed_origins = [
            url.strip()
            for url in raw_origins.split(",")
            if url.strip()
        ]


settings = Settings()

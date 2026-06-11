from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    redis_host: str = "localhost"
    redis_port: int = 6379
    session_ttl: int = 3600

    sqlite_path: str = "chatbot.db"
    chroma_path: str = "./chroma_store"

    main_model: str = "llama-3.3-70b-versatile"
    router_model: str = "llama-3.1-8b-instant"
    extractor_model: str = "llama-3.1-8b-instant"

    groq_api_key: str = ""

    consolidation_turn_threshold: int = 8
    max_facts_to_inject: int = 10
    max_episodes_to_inject: int = 2
    semantic_similarity_threshold: float = 0.7
    semantic_top_k: int = 3
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    class Config:
        env_file = ".env"


settings = Settings()

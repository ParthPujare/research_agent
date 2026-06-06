from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    openai_api_base: str = "http://localhost:11434/v1"
    openai_api_key: str = "ollama"
    openai_model: str = "qwen2.5:7b"
    max_concurrent_requests: int = 5
    search_max_results_per_subtopic: int = 10
    duckduckgo_delay: float = 1.0
    reasoning_effort: str = "none"
    database_path: str = "research_cache.db"
    output_dir: str = "output"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()

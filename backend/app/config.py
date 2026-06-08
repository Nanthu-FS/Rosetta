"""Runtime configuration loaded from environment / .env."""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    rosetta_model: str = "qwen2.5-coder:14b"
    rosetta_fast_model: str = "llama3.2:3b"

    # Agent loop
    max_repair_iterations: int = 6
    llm_temperature: float = 0.1
    llm_num_ctx: int = 16384

    # Sandbox
    sandbox_backend: str = "docker"  # "docker" | "subprocess"
    sandbox_image: str = "python:3.12-slim"
    sandbox_timeout_seconds: int = 60
    sandbox_mem_limit: str = "512m"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()

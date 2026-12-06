
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+psycopg://user:password@localhost:5432/rag_db"

    GEMINI_API_KEY: str = Field(
        default="",
        validation_alias=AliasChoices("Gemini_studio_Key", "GEMINI_API_KEY"),
    )

    # Tavily Web Search API key
    TAVILY_API_KEY: str = Field(default="")

    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    EMBEDDING_MODEL: str = "intfloat/multilingual-e5-small"

    MIN_RELEVANCE_SCORE: float = Field(
        default=0.75,
        ge=-1.0,
        le=1.0,
    )

    MAX_UPLOAD_MB: int = Field(default=10, ge=1, le=100)

    CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173"
    )

    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""

    LANGFUSE_BASE_URL: str = Field(
        default="https://cloud.langfuse.com",
        validation_alias=AliasChoices("LANGFUSE_BASE_URL", "LANGFUSE_HOST"),
    )

    LANGFUSE_CAPTURE_CONTENT: bool = False

    ENABLE_GEMINI_VISION: bool = False
    TESSERACT_CMD: str = ""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]


settings = Settings()


from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class AnswerRequest(BaseModel):
    # The question the user wants answered.
    question: str = Field(
        min_length=3,
        max_length=1000,
        description="Question to answer using uploaded documents.",
    )

    # Number of relevant chunks to retrieve.
    top_k: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Number of document chunks to retrieve.",
    )

    # Optional: search only the selected document.
    # None means search across all documents.
    document_id: UUID | None = Field(
        default=None,
        description="Optional ID of the document to search.",
    )


    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 3:
            raise ValueError("Question must contain at least 3 non-whitespace characters.")
        return cleaned

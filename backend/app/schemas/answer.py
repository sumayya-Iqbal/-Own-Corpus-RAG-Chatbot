
from uuid import UUID

from pydantic import BaseModel, Field


class AnswerRequest(BaseModel):
    # The question to answer using uploaded documents.
    question: str = Field(
        min_length=3,
        max_length=1000,
        description="Question to answer using the uploaded documents.",
    )

    # Optional document filter. None means search all documents.
    document_id: UUID | None = Field(
        default=None,
        description="Optional ID of the document to search.",
    )

    # Number of relevant chunks to retrieve.
    top_k: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Number of document chunks to retrieve.",
    )

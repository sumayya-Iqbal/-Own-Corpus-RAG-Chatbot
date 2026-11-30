
from uuid import UUID

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    question: str = Field(
        min_length=3,
        max_length=1000,
    )

    # Optional document filter. None means search all documents.
    document_id: UUID | None = Field(
        default=None,
        description="Optional ID of the document to search.",
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
    )

import uuid

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    document_id: uuid.UUID | None = None
    limit: int = Field(default=5, ge=1, le=20)


class ChatSource(BaseModel):
    document_id: uuid.UUID
    chunk_index: int
    content: str
    distance: float


class ChatResponse(BaseModel):
    answer: str
    sources: list[ChatSource]

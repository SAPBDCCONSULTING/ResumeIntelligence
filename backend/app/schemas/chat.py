from pydantic import BaseModel, Field

from app.schemas.search import SearchResultItem


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    reply: str
    candidates: list[SearchResultItem] = Field(default_factory=list)
    action: str | None = None
    detail: str | None = None

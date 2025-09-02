from typing import Optional, Dict, Any, Literal
from pydantic import BaseModel, Field

class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)
    context: Optional[Dict[str, Any]] = None

class ChatResponse(BaseModel):
    natural_language_answer: str
    sql_query: str
    token_usage: Dict[str, int] = Field(default_factory=lambda: {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})
    latency_ms: int = 0
    provider: Literal["openai", "azure"] | str = "openai"
    model: str = "unknown"
    status: Literal["ok", "error"] = "ok"
    error_message: Optional[str] = None

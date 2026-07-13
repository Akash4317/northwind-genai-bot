from pydantic import BaseModel
from typing import Optional, List, Literal


class ChatRequest(BaseModel):
    message: str
    history: Optional[List[dict]] = None  


class Citation(BaseModel):
    source: str
    snippet: str


class ToolTrace(BaseModel):
    tool: Literal["rag_search", "structured_query"]
    input: str
    pipeline: Optional[str] = None
    citations: Optional[List[Citation]] = None
    row_count: Optional[int] = None

from pydantic import BaseModel

from app.schemas.memory import MessageSchema, RoutingPlan  # noqa: F401


class ChatRequest(BaseModel):
    user_id: str
    session_id: str
    message: str


class DebugInfo(BaseModel):
    routing_plan: RoutingPlan
    facts_injected: int
    episodes_injected: int
    chunks_injected: int


class ChatResponse(BaseModel):
    reply: str
    session_id: str
    debug: DebugInfo

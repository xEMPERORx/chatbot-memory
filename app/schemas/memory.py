from datetime import datetime

from pydantic import BaseModel


class MessageSchema(BaseModel):
    role: str
    content: str


class RoutingPlan(BaseModel):
    needs_facts: bool = False
    needs_semantic: bool = False
    needs_episodes: bool = False
    is_new_info: bool = False


class FactSchema(BaseModel):
    id: int
    user_id: str
    key: str
    value: str
    confidence: float
    access_count: int
    last_accessed: datetime
    last_updated: datetime


class EpisodeSchema(BaseModel):
    id: int
    user_id: str
    session_id: str
    summary: str
    turn_count: int
    created_at: datetime


class MemoryContext(BaseModel):
    buffer: list[MessageSchema] = []
    facts: list[FactSchema] = []
    episodes: list[EpisodeSchema] = []
    semantic_chunks: list[str] = []
    routing_plan: RoutingPlan = RoutingPlan()


class ExtractedFact(BaseModel):
    key: str
    value: str
    confidence: float = 1.0

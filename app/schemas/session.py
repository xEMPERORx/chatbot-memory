from datetime import datetime

from pydantic import BaseModel


class SessionSchema(BaseModel):
    session_id: str
    user_id: str
    created_at: datetime


class NewSessionResponse(BaseModel):
    session_id: str

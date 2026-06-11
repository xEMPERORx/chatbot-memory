import json

import redis

from app.config import settings
from app.schemas.memory import MessageSchema


class ShortTermMemory:
    def __init__(self):
        self.client = redis.Redis(
            host=settings.redis_host, port=settings.redis_port, decode_responses=True
        )

    def _key(self, session_id: str) -> str:
        return f"session:{session_id}"

    def get_buffer(self, session_id: str) -> list[MessageSchema]:
        try:
            data = self.client.get(self._key(session_id))
            if not data:
                return []
            return [MessageSchema.model_validate(m) for m in json.loads(data)]
        except Exception as e:
            print(f"[ShortTermMemory] get_buffer error: {e}")
            return []

    def append_turn(
        self, session_id: str, human_msg: MessageSchema, ai_msg: MessageSchema
    ) -> None:
        try:
            buffer = self.get_buffer(session_id)
            buffer.extend([human_msg, ai_msg])
            self.client.set(
                self._key(session_id),
                json.dumps([m.model_dump() for m in buffer]),
                ex=settings.session_ttl,
            )
        except Exception as e:
            print(f"[ShortTermMemory] append_turn error: {e}")

    def clear_buffer(self, session_id: str) -> None:
        try:
            self.client.delete(self._key(session_id))
        except Exception as e:
            print(f"[ShortTermMemory] clear_buffer error: {e}")

    def get_turn_count(self, session_id: str) -> int:
        buffer = self.get_buffer(session_id)
        return len(buffer) // 2

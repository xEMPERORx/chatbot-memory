from app.config import settings
from app.database.db import get_connection
from app.schemas.memory import EpisodeSchema


class EpisodicMemory:
    def get_recent_episodes(self, user_id: str, n: int | None = None) -> list[EpisodeSchema]:
        n = n or settings.max_episodes_to_inject
        conn = get_connection()
        try:
            rows = conn.execute(
                "SELECT * FROM episodes WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                (user_id, n),
            ).fetchall()
            return [EpisodeSchema(**dict(r)) for r in rows]
        finally:
            conn.close()

    def save_episode(self, user_id: str, session_id: str, summary: str, turn_count: int) -> None:
        conn = get_connection()
        try:
            conn.execute(
                "INSERT INTO episodes (user_id, session_id, summary, turn_count) VALUES (?, ?, ?, ?)",
                (user_id, session_id, summary, turn_count),
            )
            conn.commit()
        finally:
            conn.close()

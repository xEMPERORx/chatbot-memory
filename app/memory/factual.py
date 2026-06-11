from datetime import datetime

from app.config import settings
from app.database.db import get_connection
from app.schemas.memory import ExtractedFact, FactSchema


class FactualMemory:
    def get_facts(self, user_id: str) -> list[FactSchema]:
        conn = get_connection()
        try:
            rows = conn.execute(
                "SELECT * FROM facts WHERE user_id = ? ORDER BY access_count DESC, last_accessed DESC LIMIT ?",
                (user_id, settings.max_facts_to_inject),
            ).fetchall()
            return [FactSchema(**dict(r)) for r in rows]
        finally:
            conn.close()

    def get_fact_by_key(self, user_id: str, key: str) -> FactSchema | None:
        conn = get_connection()
        try:
            row = conn.execute(
                "SELECT * FROM facts WHERE user_id = ? AND key = ?", (user_id, key)
            ).fetchone()
            return FactSchema(**dict(row)) if row else None
        finally:
            conn.close()

    def upsert_fact(self, user_id: str, fact: ExtractedFact) -> None:
        conn = get_connection()
        try:
            existing = conn.execute(
                "SELECT id FROM facts WHERE user_id = ? AND key = ?",
                (user_id, fact.key),
            ).fetchone()
            now = datetime.utcnow().isoformat()
            if existing:
                conn.execute(
                    "UPDATE facts SET value = ?, confidence = ?, last_updated = ? WHERE id = ?",
                    (fact.value, fact.confidence, now, existing["id"]),
                )
            else:
                conn.execute(
                    "INSERT INTO facts (user_id, key, value, confidence, last_accessed, last_updated) VALUES (?, ?, ?, ?, ?, ?)",
                    (user_id, fact.key, fact.value, fact.confidence, now, now),
                )
            conn.commit()
        finally:
            conn.close()

    def update_access(self, fact_id: int) -> None:
        conn = get_connection()
        try:
            conn.execute(
                "UPDATE facts SET access_count = access_count + 1, last_accessed = ? WHERE id = ?",
                (datetime.utcnow().isoformat(), fact_id),
            )
            conn.commit()
        finally:
            conn.close()

import uuid

from fastapi import APIRouter, Depends

from app.database.db import get_connection
from app.dependencies import get_memory_manager
from app.memory.manager import MemoryManager
from app.schemas.session import NewSessionResponse

router = APIRouter(prefix="/session")


@router.post("/new", response_model=NewSessionResponse)
def new_session(user_id: str, manager: MemoryManager = Depends(get_memory_manager)):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,)
        )
        conn.commit()
    finally:
        conn.close()

    session_id = str(uuid.uuid4())
    return NewSessionResponse(session_id=session_id)


@router.delete("/{session_id}")
def delete_session(
    session_id: str, user_id: str, manager: MemoryManager = Depends(get_memory_manager)
):
    turn_count = manager.short_term.get_turn_count(session_id)
    if turn_count > 0:
        from app.background.consolidator import EpisodeConsolidator

        consolidator = EpisodeConsolidator(
            manager.short_term, manager.episodic, manager.semantic
        )
        consolidator.consolidate(user_id, session_id)

    manager.short_term.clear_buffer(session_id)
    return {"status": "deleted"}

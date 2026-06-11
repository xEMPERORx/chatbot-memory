from fastapi import APIRouter, Depends

from app.dependencies import get_memory_manager
from app.memory.manager import MemoryManager
from app.schemas.memory import EpisodeSchema, FactSchema

router = APIRouter(prefix="/memory")


@router.get("/facts", response_model=list[FactSchema])
def get_facts(user_id: str, manager: MemoryManager = Depends(get_memory_manager)):
    return manager.factual.get_facts(user_id)


@router.get("/episodes", response_model=list[EpisodeSchema])
def get_episodes(user_id: str, manager: MemoryManager = Depends(get_memory_manager)):
    return manager.episodic.get_recent_episodes(user_id, n=10)

from functools import lru_cache

from app.memory.manager import MemoryManager


@lru_cache()
def get_memory_manager() -> MemoryManager:
    return MemoryManager()

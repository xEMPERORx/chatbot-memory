from langchain_core.tools import tool

from app.memory.episodic import EpisodicMemory
from app.memory.factual import FactualMemory
from app.memory.semantic import SemanticMemory

_factual = FactualMemory()
_episodic = EpisodicMemory()
_semantic = SemanticMemory()


@tool
def get_user_facts(user_id: str) -> str:
    """Use when you need to recall specific information about the user such as name, preferences, or background."""
    facts = _factual.get_facts(user_id)
    if not facts:
        return "No facts stored for this user."
    return "\n".join(f"{f.key}: {f.value}" for f in facts)


@tool
def search_past_knowledge(query: str, user_id: str) -> str:
    """Use when the user references a topic you may have discussed before or asks something requiring stored knowledge."""
    chunks = _semantic.search(query, user_id)
    if not chunks:
        return "No relevant knowledge found."
    return "\n".join(chunks)


@tool
def get_conversation_history(user_id: str) -> str:
    """Use when the user says 'last time', 'as I mentioned', or 'earlier we talked about'."""
    episodes = _episodic.get_recent_episodes(user_id)
    if not episodes:
        return "No past conversation summaries found."
    return "\n".join(e.summary for e in episodes)


memory_tools = [get_user_facts, search_past_knowledge, get_conversation_history]

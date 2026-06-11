from app.schemas.memory import MemoryContext

BASE_PROMPT = """You are a helpful AI assistant with memory capabilities. You remember facts about the user and past conversations.

Be conversational, helpful, and concise. Use the context below to personalize your responses."""


def build_system_prompt(context: MemoryContext) -> str:
    parts = [BASE_PROMPT]

    if context.facts:
        facts_str = "\n".join(f"- {f.key}: {f.value}" for f in context.facts)
        parts.append(f"\n## Known Facts About the User\n{facts_str}")

    if context.episodes:
        episodes_str = "\n".join(f"- {e.summary}" for e in context.episodes)
        parts.append(f"\n## Past Conversation Summaries\n{episodes_str}")

    if context.semantic_chunks:
        chunks_str = "\n".join(f"- {c}" for c in context.semantic_chunks)
        parts.append(f"\n## Relevant Knowledge\n{chunks_str}")

    return "\n".join(parts)

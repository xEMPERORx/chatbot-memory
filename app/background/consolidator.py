from langchain_groq import ChatGroq

from app.config import settings
from app.memory.episodic import EpisodicMemory
from app.memory.semantic import SemanticMemory
from app.memory.short_term import ShortTermMemory
from app.prompts.consolidator_prompt import CONSOLIDATOR_PROMPT


class EpisodeConsolidator:
    def __init__(self, short_term: ShortTermMemory, episodic: EpisodicMemory, semantic: SemanticMemory):
        self.short_term = short_term
        self.episodic = episodic
        self.semantic = semantic
        self.llm = ChatGroq(
            model=settings.extractor_model,
            api_key=settings.groq_api_key,
            max_tokens=500,
        )

    def consolidate(self, user_id: str, session_id: str) -> None:
        try:
            turn_count = self.short_term.get_turn_count(session_id)
            if turn_count < settings.consolidation_turn_threshold:
                return

            buffer = self.short_term.get_buffer(session_id)
            conversation = "\n".join(f"{m.role}: {m.content}" for m in buffer)

            response = self.llm.invoke(CONSOLIDATOR_PROMPT.format(conversation=conversation))
            summary = response.content.strip()

            self.episodic.save_episode(user_id, session_id, summary, turn_count)
            self.semantic.add_text(summary, user_id, source="conversation")
            self.short_term.clear_buffer(session_id)
        except Exception as e:
            print(f"[EpisodeConsolidator] error: {e}")

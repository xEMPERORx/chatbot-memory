import threading

from app.memory.episodic import EpisodicMemory
from app.memory.factual import FactualMemory
from app.memory.reconciler import FactReconciler
from app.memory.router import MemoryRouter
from app.memory.semantic import SemanticMemory
from app.memory.short_term import ShortTermMemory
from app.schemas.memory import MemoryContext, MessageSchema


class MemoryManager:
    def __init__(self):
        self.short_term = ShortTermMemory()
        self.factual = FactualMemory()
        self.episodic = EpisodicMemory()
        self.semantic = SemanticMemory()
        self.reconciler = FactReconciler(self.factual)
        self.router = MemoryRouter()

    def get_context(self, user_id: str, session_id: str, message: str) -> MemoryContext:
        plan = self.router.route(message)
        buffer = self.short_term.get_buffer(session_id)

        facts = []
        if plan.needs_facts:
            facts = self.factual.get_facts(user_id)
            for f in facts:
                self.factual.update_access(f.id)

        episodes = []
        if plan.needs_episodes:
            episodes = self.episodic.get_recent_episodes(user_id)

        chunks = []
        if plan.needs_semantic:
            chunks = self.semantic.search(message, user_id)

        return MemoryContext(
            buffer=buffer,
            facts=facts,
            episodes=episodes,
            semantic_chunks=chunks,
            routing_plan=plan,
        )

    def save_turn(self, session_id: str, human_msg: MessageSchema, ai_msg: MessageSchema) -> None:
        self.short_term.append_turn(session_id, human_msg, ai_msg)

    def trigger_background_jobs(self, user_id: str, session_id: str, last_turn: str, routing_plan=None) -> None:
        from app.background.consolidator import EpisodeConsolidator
        from app.background.extractor import FactExtractor

        if routing_plan and routing_plan.is_new_info:
            t = threading.Thread(
                target=FactExtractor(self.factual, self.reconciler).extract,
                args=(user_id, last_turn),
            )
            t.start()

        t2 = threading.Thread(
            target=EpisodeConsolidator(self.short_term, self.episodic, self.semantic).consolidate,
            args=(user_id, session_id),
        )
        t2.start()

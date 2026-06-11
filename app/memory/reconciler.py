from app.memory.factual import FactualMemory
from app.schemas.memory import ExtractedFact


class FactReconciler:
    def __init__(self, factual: FactualMemory):
        self.factual = factual

    def reconcile(self, user_id: str, fact: ExtractedFact) -> bool:
        existing = self.factual.get_fact_by_key(user_id, fact.key)
        if not existing:
            return True
        if existing.value == fact.value:
            return False
        return fact.confidence > existing.confidence

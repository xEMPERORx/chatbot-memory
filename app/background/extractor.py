import json

from langchain_groq import ChatGroq

from app.config import settings
from app.memory.factual import FactualMemory
from app.memory.reconciler import FactReconciler
from app.prompts.extractor_prompt import EXTRACTOR_PROMPT
from app.schemas.memory import ExtractedFact


class FactExtractor:
    def __init__(self, factual: FactualMemory, reconciler: FactReconciler):
        self.factual = factual
        self.reconciler = reconciler
        self.llm = ChatGroq(
            model=settings.extractor_model,
            api_key=settings.groq_api_key,
            max_tokens=500,
        )

    def extract(self, user_id: str, turn: str) -> None:
        try:
            response = self.llm.invoke(EXTRACTOR_PROMPT.format(turn=turn))
            facts_data = json.loads(response.content)
            for item in facts_data:
                fact = ExtractedFact.model_validate(item)
                if self.reconciler.reconcile(user_id, fact):
                    self.factual.upsert_fact(user_id, fact)
        except Exception as e:
            print(f"[FactExtractor] error: {e}")

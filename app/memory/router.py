import json

from langchain_groq import ChatGroq

from app.config import settings
from app.prompts.router_prompt import ROUTER_PROMPT
from app.schemas.memory import RoutingPlan

FALLBACK = RoutingPlan(needs_facts=True, needs_semantic=False, needs_episodes=False, is_new_info=False)


class MemoryRouter:
    def __init__(self):
        self.llm = ChatGroq(
            model=settings.router_model,
            api_key=settings.groq_api_key,
            max_tokens=150,
        )

    def route(self, message: str) -> RoutingPlan:
        try:
            response = self.llm.invoke(ROUTER_PROMPT.format(message=message))
            data = json.loads(response.content)
            return RoutingPlan.model_validate(data)
        except Exception as e:
            print(f"[MemoryRouter] error: {e}")
            return FALLBACK

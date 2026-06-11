from fastapi import APIRouter, Depends
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from app.config import settings
from app.dependencies import get_memory_manager
from app.memory.manager import MemoryManager
from app.prompts.system_prompt import build_system_prompt
from app.schemas.chat import ChatRequest, ChatResponse, DebugInfo
from app.schemas.memory import MessageSchema

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, manager: MemoryManager = Depends(get_memory_manager)):
    context = manager.get_context(req.user_id, req.session_id, req.message)
    system_prompt = build_system_prompt(context)

    messages = [SystemMessage(content=system_prompt)]
    for msg in context.buffer:
        if msg.role == "human":
            messages.append(HumanMessage(content=msg.content))
        else:
            from langchain_core.messages import AIMessage
            messages.append(AIMessage(content=msg.content))
    messages.append(HumanMessage(content=req.message))

    llm = ChatGroq(
        model=settings.main_model,
        api_key=settings.groq_api_key,
        max_tokens=1024,
    )
    response = llm.invoke(messages)
    reply = response.content

    human_msg = MessageSchema(role="human", content=req.message)
    ai_msg = MessageSchema(role="ai", content=reply)
    manager.save_turn(req.session_id, human_msg, ai_msg)
    manager.trigger_background_jobs(
        req.user_id, req.session_id, req.message, routing_plan=context.routing_plan
    )

    debug = DebugInfo(
        routing_plan=context.routing_plan,
        facts_injected=len(context.facts),
        episodes_injected=len(context.episodes),
        chunks_injected=len(context.semantic_chunks),
    )
    return ChatResponse(reply=reply, session_id=req.session_id, debug=debug)

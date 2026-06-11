from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import chat, memory, session
from app.database.db import init_db
from app.dependencies import get_memory_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_db()
    # Test Redis connection
    manager = get_memory_manager()
    try:
        manager.short_term.client.ping()
        print("[startup] Redis connected")
    except Exception as e:
        print(f"[startup] Redis unavailable: {e}")
    print("[startup] SQLite initialized")
    print("[startup] Chroma ready")
    yield


app = FastAPI(title="Memory Chatbot", version="0.1.0", lifespan=lifespan)

app.include_router(chat.router)
app.include_router(memory.router)
app.include_router(session.router)


@app.get("/health")
def health():
    return {"status": "ok"}

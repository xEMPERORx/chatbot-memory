# Memory-Augmented Chatbot — Build Plan

## Project Overview

Build a conversational chatbot in Python using LangChain (no LangGraph) that demonstrates all memory types — short-term, episodic, factual, and semantic — using Redis, SQLite, and Chroma. The backend is a FastAPI app, the UI is Streamlit, and the project is managed with `uv` on Python 3.11. Pydantic models are used throughout for all data structures passed between layers.

---

## Tooling & Setup

- **Python version:** 3.11 (already initialized with `uv`)
- **Package manager:** `uv` — all installs via `uv add`, never `pip install` directly
- **Backend:** FastAPI with Uvicorn
- **Frontend:** Streamlit (separate process, talks to FastAPI over HTTP)
- **No Docker** — run everything locally

Start the backend: `uv run uvicorn app.main:app --reload --port 8000`
Start the frontend: `uv run streamlit run frontend/app.py`

---

## Project Structure

```
memory-chatbot/
├── pyproject.toml                  # uv project file — all dependencies here
├── .env                            # API keys, Redis/SQLite config
├── .python-version                 # pins 3.11
│
├── app/                            # FastAPI backend
│   ├── main.py                     # FastAPI app, registers routers, startup events
│   ├── config.py                   # Settings via pydantic-settings BaseSettings
│   ├── dependencies.py             # FastAPI Depends() — shared MemoryManager instance
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── chat.py             # POST /chat — main chat endpoint
│   │       ├── memory.py           # GET /memory/facts, GET /memory/episodes
│   │       └── session.py          # POST /session/new, DELETE /session/{id}
│   │
│   ├── schemas/                    # All Pydantic models (request + response shapes)
│   │   ├── __init__.py
│   │   ├── chat.py                 # ChatRequest, ChatResponse, MessageSchema
│   │   ├── memory.py               # FactSchema, EpisodeSchema, RoutingPlan, MemoryContext
│   │   └── session.py              # SessionSchema, NewSessionResponse
│   │
│   ├── memory/
│   │   ├── __init__.py
│   │   ├── manager.py              # MemoryManager — central class
│   │   ├── router.py               # MemoryRouter — returns RoutingPlan model
│   │   ├── short_term.py           # Redis buffer handler
│   │   ├── factual.py              # SQLite facts handler
│   │   ├── episodic.py             # SQLite episodes handler
│   │   ├── semantic.py             # Chroma vector store handler
│   │   └── reconciler.py           # Contradiction checker before fact writes
│   │
│   ├── tools/
│   │   ├── __init__.py
│   │   └── memory_tools.py         # LangChain tool definitions for LLM
│   │
│   ├── background/
│   │   ├── __init__.py
│   │   ├── extractor.py            # Fact extraction after each turn
│   │   └── consolidator.py         # Episode summarization after N turns
│   │
│   ├── database/
│   │   ├── schema.sql              # SQLite table definitions
│   │   └── db.py                   # SQLite connection helper
│   │
│   └── prompts/
│       ├── system_prompt.py        # Builds final system prompt each turn
│       ├── router_prompt.py        # Prompt for memory router LLM call
│       ├── extractor_prompt.py     # Prompt for fact extraction LLM call
│       └── consolidator_prompt.py  # Prompt for episode summarization LLM call
│
└── frontend/
    └── app.py                      # Streamlit UI — talks to FastAPI over HTTP
```

---

## Pydantic Models (app/schemas/)

All data passed between layers must use these models — no raw dicts in function signatures.

### schemas/chat.py

```python
class MessageSchema(BaseModel):
    role: str           # "human" or "ai"
    content: str

class ChatRequest(BaseModel):
    user_id: str
    session_id: str
    message: str

class ChatResponse(BaseModel):
    reply: str
    session_id: str
    debug: DebugInfo    # see below

class DebugInfo(BaseModel):
    routing_plan: RoutingPlan
    facts_injected: int
    episodes_injected: int
    chunks_injected: int
```

### schemas/memory.py

```python
class RoutingPlan(BaseModel):
    needs_facts: bool
    needs_semantic: bool
    needs_episodes: bool
    is_new_info: bool

class FactSchema(BaseModel):
    id: int
    user_id: str
    key: str
    value: str
    confidence: float
    access_count: int
    last_accessed: datetime
    last_updated: datetime

class EpisodeSchema(BaseModel):
    id: int
    user_id: str
    session_id: str
    summary: str
    turn_count: int
    created_at: datetime

class MemoryContext(BaseModel):
    buffer: list[MessageSchema]
    facts: list[FactSchema]
    episodes: list[EpisodeSchema]
    semantic_chunks: list[str]
    routing_plan: RoutingPlan

class ExtractedFact(BaseModel):
    key: str
    value: str
    confidence: float
```

### schemas/session.py

```python
class SessionSchema(BaseModel):
    session_id: str
    user_id: str
    created_at: datetime

class NewSessionResponse(BaseModel):
    session_id: str
```

---

## Config (app/config.py)

Use `pydantic-settings` `BaseSettings` so all values load from `.env` automatically.

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    redis_host: str = "localhost"
    redis_port: int = 6379
    session_ttl: int = 3600

    sqlite_path: str = "chatbot.db"
    chroma_path: str = "./chroma_store"

    main_model: str = "claude-sonnet-4-20250514"
    router_model: str = "claude-haiku-4-5-20251001"
    extractor_model: str = "claude-haiku-4-5-20251001"

    anthropic_api_key: str

    consolidation_turn_threshold: int = 8
    max_facts_to_inject: int = 10
    max_episodes_to_inject: int = 2
    semantic_similarity_threshold: float = 0.7
    semantic_top_k: int = 3
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    class Config:
        env_file = ".env"

settings = Settings()
```

---

## API Routes (app/api/routes/)

### routes/chat.py

**`POST /chat`**
- Request body: `ChatRequest`
- Response body: `ChatResponse`
- Calls `MemoryManager.get_context()` → builds system prompt → calls main LLM with tools → fires background jobs → returns reply with debug info

### routes/memory.py

**`GET /memory/facts?user_id={user_id}`**
- Returns `list[FactSchema]` — all stored facts for the user, used by Streamlit sidebar

**`GET /memory/episodes?user_id={user_id}`**
- Returns `list[EpisodeSchema]` — past episode summaries, used by Streamlit sidebar

### routes/session.py

**`POST /session/new`**
- Request body: `{ user_id: str }`
- Creates user in SQLite if not exists, generates session_id with `uuid4()`
- Returns `NewSessionResponse`

**`DELETE /session/{session_id}`**
- Triggers episode consolidation if buffer has turns, then clears Redis buffer

---

## Database Schema (SQLite)

Three tables. Schema defined in `database/schema.sql`, executed on app startup via `db.py`.

**`users`** — `user_id TEXT PRIMARY KEY`, `created_at TIMESTAMP`

**`facts`** — `id INTEGER PRIMARY KEY`, `user_id TEXT`, `key TEXT`, `value TEXT`, `confidence REAL`, `access_count INTEGER DEFAULT 0`, `last_accessed TIMESTAMP`, `last_updated TIMESTAMP`

**`episodes`** — `id INTEGER PRIMARY KEY`, `user_id TEXT`, `session_id TEXT`, `summary TEXT`, `turn_count INTEGER`, `created_at TIMESTAMP`

SQLite connections open and close per operation inside each method — no persistent global connection.

---

## Redis Structure

```
Key:   session:{session_id}
Value: JSON string of list[MessageSchema] serialized with .model_dump()
TTL:   3600 seconds
```

Deserialize with `MessageSchema.model_validate(item)` when reading back.

---

## Chroma Structure

Single collection `semantic_memory`. Metadata per document: `user_id`, `source` ("conversation" or "document"), `timestamp`. Embeddings use `sentence-transformers/all-MiniLM-L6-v2`.

---

## Component Responsibilities

### memory/router.py — MemoryRouter

One fast LLM call per turn using the router model. Input: raw user message string. Output: `RoutingPlan` Pydantic model.

Prompt instructs the LLM to return only valid JSON with the four boolean fields. Parse with `json.loads()` then `RoutingPlan.model_validate()`. On any parse failure, return `RoutingPlan(needs_facts=True, needs_semantic=False, needs_episodes=False, is_new_info=False)` as safe fallback.

Routing examples:
- "what is recursion" → needs_semantic only
- "help me with my project" → needs_facts + needs_semantic
- "my name is Arjun" → is_new_info only
- "what did we talk about last time" → needs_episodes only
- "what is 5 times 9" → all False

---

### memory/short_term.py — ShortTermMemory

Wraps Redis. All methods accept/return `MessageSchema` or lists of it.

- `get_buffer(session_id) -> list[MessageSchema]`
- `append_turn(session_id, human_msg: MessageSchema, ai_msg: MessageSchema)`
- `clear_buffer(session_id)`
- `get_turn_count(session_id) -> int`

Serialize with `.model_dump()`, deserialize with `MessageSchema.model_validate()`.

---

### memory/factual.py — FactualMemory

Wraps SQLite facts table. Returns `FactSchema` models.

- `get_facts(user_id) -> list[FactSchema]` — top N by last_accessed + access_count
- `upsert_fact(user_id, fact: ExtractedFact)` — called only after reconciler approves
- `get_fact_by_key(user_id, key) -> FactSchema | None`
- `update_access(fact_id)`

---

### memory/episodic.py — EpisodicMemory

Wraps SQLite episodes table. Returns `EpisodeSchema` models.

- `get_recent_episodes(user_id, n) -> list[EpisodeSchema]`
- `save_episode(user_id, session_id, summary, turn_count)`

---

### memory/semantic.py — SemanticMemory

Wraps Chroma.

- `search(query, user_id, top_k) -> list[str]` — returns text chunks above similarity threshold
- `add_text(text, user_id, source)` — embeds and stores

Episode summaries are also added here after consolidation so future semantic searches find past conversations by topic.

---

### memory/reconciler.py — FactReconciler

Single method: `reconcile(user_id, fact: ExtractedFact) -> bool`

1. Fetch existing fact by key from FactualMemory
2. No existing fact → return True
3. Same value → return False
4. Different value → return True only if new confidence > existing confidence

---

### memory/manager.py — MemoryManager

Owns instances of all sub-components. Central class used in FastAPI `Depends()`.

**`get_context(user_id, session_id, message) -> MemoryContext`**
1. Call MemoryRouter → get `RoutingPlan`
2. Fetch selectively based on plan
3. Update access counts for fetched facts
4. Return `MemoryContext` model

**`save_turn(session_id, human_msg: MessageSchema, ai_msg: MessageSchema)`**

**`trigger_background_jobs(user_id, session_id, last_turn: str)`** — spawns threads

---

### tools/memory_tools.py — LangChain Tools

Three tools with clear descriptions the LLM can call if pre-fetch missed something:

- **`get_user_facts(user_id)`** — "Use when you need to recall specific information about the user such as name, preferences, or background."
- **`search_past_knowledge(query, user_id)`** — "Use when the user references a topic you may have discussed before or asks something requiring stored knowledge."
- **`get_conversation_history(user_id)`** — "Use when the user says 'last time', 'as I mentioned', or 'earlier we talked about'."

---

### background/extractor.py — FactExtractor

Runs in `threading.Thread`. Takes last turn as a string. Makes LLM call, parses response as `list[ExtractedFact]` using `model_validate`. For each fact, runs reconciler. If approved, writes via FactualMemory. Only runs when `routing_plan.is_new_info` is True.

---

### background/consolidator.py — EpisodeConsolidator

Runs in `threading.Thread`. If turn count >= threshold:
1. Fetch buffer as `list[MessageSchema]`
2. LLM call to summarize into 3–5 sentences
3. Write to SQLite episodes via EpisodicMemory
4. Add summary to Chroma via SemanticMemory
5. Clear Redis buffer

---

### prompts/ — Prompt Constants

Plain Python string constants per file. Easy to edit without touching logic.

- `system_prompt.py` — `build_system_prompt(context: MemoryContext) -> str`. Build conditionally — skip any section whose list is empty.
- `router_prompt.py` — Instructs LLM to return only valid JSON, no markdown, no explanation.
- `extractor_prompt.py` — Instructs LLM to return only a JSON array of `{key, value, confidence}` objects.
- `consolidator_prompt.py` — Instructs LLM to return a 3–5 sentence plain text summary.

---

### app/main.py — FastAPI App

- Create FastAPI app instance
- Register routers from `api/routes/`
- On startup event: initialize SQLite tables from `schema.sql`, test Redis connection, initialize Chroma collection
- Mount a single shared `MemoryManager` instance via `dependencies.py`

---

### app/dependencies.py

```python
from functools import lru_cache
from app.memory.manager import MemoryManager

@lru_cache()
def get_memory_manager() -> MemoryManager:
    return MemoryManager()
```

Used in routes as `manager: MemoryManager = Depends(get_memory_manager)`.

---

## Frontend (frontend/app.py) — Streamlit

Single-page Streamlit app. On load, asks for a username (stored in `st.session_state`). Calls `POST /session/new` to get a `session_id`. Then:

- **Main area:** chat interface using `st.chat_input` and `st.chat_message`. Calls `POST /chat` on each message. Displays the reply streamed or as a full response.
- **Sidebar:** shows live memory state — calls `GET /memory/facts` and `GET /memory/episodes` and renders them as expandable sections. Refresh button to reload memory view.
- **Debug expander:** below each AI message, show a collapsed expander with the `DebugInfo` from the response — routing decisions, how many facts/chunks were injected. This makes the memory system visible while learning.

Streamlit talks to FastAPI via `httpx` or `requests`. Base URL configured as a constant at the top of `frontend/app.py`: `API_BASE = "http://localhost:8000"`.

---

## How Every Turn Flows

```
User sends message via Streamlit
        ↓
POST /chat  (ChatRequest)
        ↓
MemoryRouter LLM call → RoutingPlan model
        ↓
Selective fetch based on RoutingPlan:
  needs_facts?    → SQLite  → list[FactSchema]   → top 10
  needs_semantic? → Chroma  → list[str]          → top 3 chunks
  needs_episodes? → SQLite  → list[EpisodeSchema] → last 2
        ↓
build_system_prompt(MemoryContext) → enriched prompt string
        ↓
Main LLM call via LangChain (tools enabled for dynamic fallback)
        ↓
Return ChatResponse (reply + DebugInfo)
        ↓
Background Thread 1: FactExtractor  (if is_new_info)
Background Thread 2: EpisodeConsolidator (checks threshold)
        ↓
Streamlit renders reply + debug expander + refreshes sidebar memory
```

---

## pyproject.toml Dependencies

```toml
[project]
name = "memory-chatbot"
version = "0.1.0"
requires-python = "==3.11.*"

[project.dependencies]
fastapi = "*"
uvicorn = {extras = ["standard"]}
streamlit = "*"
langchain = "*"
langchain-anthropic = "*"
pydantic = "*"
pydantic-settings = "*"
redis = "*"
chromadb = "*"
sentence-transformers = "*"
python-dotenv = "*"
httpx = "*"
```

Add with: `uv add fastapi uvicorn[standard] streamlit langchain langchain-anthropic pydantic pydantic-settings redis chromadb sentence-transformers python-dotenv httpx`

---

## Important Instructions for Claude Code

- Python 3.11, managed with `uv` — never use `pip` directly
- Use Pydantic models for every function signature that passes structured data — no raw dicts between layers
- Use `pydantic-settings` `BaseSettings` for all config — no hardcoded values outside `config.py`
- FastAPI folder structure: routes in `api/routes/`, schemas in `schemas/`, shared dependencies in `dependencies.py`
- All LLM calls go through LangChain — never raw HTTP to LLM providers
- Router and extractor use the cheaper/faster model; main chat uses the full model
- SQLite connections open and close per operation — no global connection object
- Background jobs use `threading.Thread` only — no `asyncio`, no `concurrent.futures`
- Error handling: `try/except` with printed warning and safe fallback everywhere — never crash the chat because a memory write failed
- Streamlit sidebar shows live facts and episodes; debug expander under each message shows routing decisions
- Keep each file under 150 lines — split if it grows beyond that
- No Docker, no auth, no database migrations library — keep it simple and learnable

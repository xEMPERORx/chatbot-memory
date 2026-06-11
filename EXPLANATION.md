# Memory-Augmented Chatbot — How It Works

## Overview

This chatbot remembers things about you across conversations using 4 types of memory:

- **Short-term** (Redis) — current conversation buffer
- **Factual** (SQLite) — personal facts like your name, preferences
- **Episodic** (SQLite) — summaries of past conversations
- **Semantic** (Chroma vector DB) — searchable knowledge by meaning/topic

Every time you send a message, the system decides which memories to fetch, builds a context-rich prompt, calls the LLM, and then extracts new facts in the background.

---

## Architecture Flow

```
User Message (Streamlit)
       │
       ▼
POST /chat (FastAPI)
       │
       ▼
MemoryRouter ──► decides what memory to fetch
       │
       ▼
MemoryManager.get_context() ──► fetches from Redis/SQLite/Chroma
       │
       ▼
build_system_prompt() ──► injects memory into prompt
       │
       ▼
ChatGroq LLM call ──► generates reply
       │
       ▼
save_turn() ──► stores in Redis buffer
       │
       ▼
Background Threads:
  ├── FactExtractor (if new info detected)
  └── EpisodeConsolidator (if buffer is long enough)
```

---

## File-by-File Explanation

### `run.py`
Entry point. Starts the FastAPI server with uvicorn on port 8000 with hot-reload.

### `app/config.py` — Settings

```python
class Settings(BaseSettings):
```

Loads all configuration from `.env` using pydantic-settings. Contains:
- Redis connection details (`redis_host`, `redis_port`, `session_ttl`)
- SQLite/Chroma paths
- LLM model names (Groq's llama models)
- `groq_api_key` — your Groq API key
- Thresholds for how many facts/episodes/chunks to inject

The singleton `settings = Settings()` is imported everywhere.

---

### `app/database/db.py` — Database Helper

**`get_connection()`** — Opens a new SQLite connection with WAL mode and row_factory set to `sqlite3.Row` (so results behave like dicts). Connections are opened/closed per operation.

**`init_db()`** — Reads `schema.sql` and executes it to create tables on startup.

---

### `app/database/schema.sql`

Defines 3 tables:
- `users` — just `user_id` and `created_at`
- `facts` — stores key/value pairs with confidence scores and access tracking
- `episodes` — conversation summaries with turn counts

---

### `app/schemas/memory.py` — Core Data Models

**`MessageSchema`** — A single chat message with `role` ("human"/"ai") and `content`.

**`RoutingPlan`** — Output of the MemoryRouter. Four booleans:
- `needs_facts` — should we look up user facts?
- `needs_semantic` — should we search vector store?
- `needs_episodes` — should we fetch past conversation summaries?
- `is_new_info` — is the user sharing new personal info?

**`FactSchema`** — A stored fact with access tracking (how often retrieved, when last used).

**`EpisodeSchema`** — A past conversation summary.

**`MemoryContext`** — The complete context assembled for a turn: buffer + facts + episodes + semantic chunks + routing plan.

**`ExtractedFact`** — A newly extracted fact (key, value, confidence) before storage.

---

### `app/schemas/chat.py` — API Models

**`ChatRequest`** — What the frontend sends: `user_id`, `session_id`, `message`.

**`ChatResponse`** — What comes back: `reply`, `session_id`, `debug` info.

**`DebugInfo`** — Shows routing decisions and how many facts/episodes/chunks were injected. Displayed in the UI for transparency.

---

### `app/schemas/session.py`

**`NewSessionResponse`** — Returns the new `session_id` (UUID) when starting a session.

---

## Memory Components

### `app/memory/short_term.py` — ShortTermMemory (Redis)

Wraps Redis to maintain the current conversation buffer.

**`get_buffer(session_id)`** — Reads the JSON-serialized message list from Redis key `session:{session_id}`. Returns `list[MessageSchema]`.

**`append_turn(session_id, human_msg, ai_msg)`** — Reads existing buffer, appends both messages, writes back with TTL (default 1 hour).

**`clear_buffer(session_id)`** — Deletes the Redis key (used after episode consolidation).

**`get_turn_count(session_id)`** — Returns number of human/ai pairs (buffer length / 2).

---

### `app/memory/factual.py` — FactualMemory (SQLite)

Manages persistent facts about the user.

**`get_facts(user_id)`** — Returns top N facts ordered by access frequency and recency. These get injected into the system prompt.

**`get_fact_by_key(user_id, key)`** — Looks up a specific fact by key (used by reconciler to check conflicts).

**`upsert_fact(user_id, fact)`** — Inserts a new fact or updates an existing one (same key).

**`update_access(fact_id)`** — Increments `access_count` and updates `last_accessed` timestamp. Called every time a fact is fetched for a prompt, so frequently-used facts rank higher.

---

### `app/memory/episodic.py` — EpisodicMemory (SQLite)

Stores conversation summaries.

**`get_recent_episodes(user_id, n)`** — Returns the N most recent episode summaries. Used when the user asks about past conversations.

**`save_episode(user_id, session_id, summary, turn_count)`** — Stores a new summary after consolidation.

---

### `app/memory/semantic.py` — SemanticMemory (Chroma)

Vector search over stored text using sentence-transformers embeddings.

**`search(query, user_id, top_k)`** — Embeds the query, searches Chroma for similar documents belonging to this user. Only returns chunks above the similarity threshold (default 0.7).

**`add_text(text, user_id, source)`** — Embeds and stores text. Called when episode summaries are created, so past conversations become searchable by topic.

---

### `app/memory/reconciler.py` — FactReconciler

Prevents contradictory facts from being stored.

**`reconcile(user_id, fact)`** — Decision logic:
1. No existing fact with this key → **allow** (return True)
2. Same value exists → **skip** (return False, no change needed)
3. Different value exists → **allow only if** new confidence > existing confidence

Example: If "name: Arjun" is stored with confidence 0.9, and a new extraction says "name: Ansh" with confidence 0.95, the update is allowed.

---

### `app/memory/router.py` — MemoryRouter

A fast LLM call (uses the smaller/cheaper model) that classifies each user message.

**`route(message)`** — Sends the message to the LLM with examples, asks it to return a JSON object with 4 boolean fields. Parses into a `RoutingPlan`. On failure, falls back to `needs_facts=True` (safe default).

This prevents unnecessary database/vector queries. A simple math question won't trigger any memory lookup.

---

### `app/memory/manager.py` — MemoryManager

The central orchestrator that owns all sub-components.

**`get_context(user_id, session_id, message)`**:
1. Calls `MemoryRouter.route()` → gets `RoutingPlan`
2. Always fetches the short-term buffer (current conversation)
3. Conditionally fetches facts, episodes, semantic chunks based on the plan
4. Updates access counts for fetched facts
5. Returns a complete `MemoryContext`

**`save_turn(session_id, human_msg, ai_msg)`** — Appends to the Redis buffer.

**`trigger_background_jobs(user_id, session_id, last_turn, routing_plan)`** — Spawns threads:
- If `is_new_info=True`: runs FactExtractor in a thread
- Always checks if EpisodeConsolidator should run (based on turn threshold)

---

## Prompts

### `app/prompts/router_prompt.py`

Instructs the LLM to classify a message into the 4 routing booleans. Includes examples like:
- "what is recursion" → needs_semantic only
- "my name is Arjun" → is_new_info only
- "what did we talk about last time" → needs_episodes only

### `app/prompts/extractor_prompt.py`

Instructs the LLM to extract personal facts from a conversation turn as a JSON array of `{key, value, confidence}`.

### `app/prompts/consolidator_prompt.py`

Instructs the LLM to summarize a full conversation buffer into 3-5 sentences.

### `app/prompts/system_prompt.py`

**`build_system_prompt(context)`** — Dynamically constructs the system prompt by appending sections only if they contain data:
- Base personality prompt
- Known facts section (if any)
- Past episode summaries (if any)
- Relevant semantic chunks (if any)

---

## Background Jobs

### `app/background/extractor.py` — FactExtractor

**`extract(user_id, turn)`** — Runs in a background thread after each turn (only if `is_new_info=True`):
1. Sends the turn to the LLM with the extractor prompt
2. Parses the response as a list of `ExtractedFact`
3. For each fact, runs the reconciler
4. If reconciler approves, upserts into SQLite

### `app/background/consolidator.py` — EpisodeConsolidator

**`consolidate(user_id, session_id)`** — Runs in a background thread:
1. Checks if turn count >= threshold (default 8)
2. If yes: fetches entire buffer, sends to LLM for summarization
3. Saves the summary as an episode in SQLite
4. Also adds the summary to Chroma (so it's semantically searchable)
5. Clears the Redis buffer

---

## Tools

### `app/tools/memory_tools.py`

Three LangChain tools the LLM can call as a fallback if the pre-fetch missed something:

- **`get_user_facts(user_id)`** — retrieves all stored facts
- **`search_past_knowledge(query, user_id)`** — searches Chroma
- **`get_conversation_history(user_id)`** — retrieves episode summaries

---

## API Routes

### `POST /chat` — `app/api/routes/chat.py`

The main endpoint. Flow:
1. Gets memory context via `MemoryManager.get_context()`
2. Builds system prompt
3. Constructs message list (system + buffer + new message)
4. Calls ChatGroq
5. Saves the turn to Redis
6. Triggers background jobs
7. Returns reply + debug info

### `GET /memory/facts?user_id=X` — `app/api/routes/memory.py`

Returns all stored facts for a user. Used by the Streamlit sidebar.

### `GET /memory/episodes?user_id=X` — `app/api/routes/memory.py`

Returns episode summaries. Used by the Streamlit sidebar.

### `POST /session/new?user_id=X` — `app/api/routes/session.py`

Creates the user in SQLite if not exists, generates a UUID session_id.

### `DELETE /session/{session_id}?user_id=X` — `app/api/routes/session.py`

Triggers consolidation if buffer has turns, then clears the Redis buffer.

---

## Frontend

### `frontend/app.py` — Streamlit UI

- **Login**: Asks for username, creates a session via the API
- **Chat area**: Uses `st.chat_input` and `st.chat_message` for the conversation
- **Sidebar**: Shows live facts and episodes (refreshable)
- **Debug expander**: Under each AI message, shows the routing plan and injection counts
- **New Session button**: Starts fresh while preserving memory

---

## How Memory Grows Over Time

1. **Turn 1**: "Hi, I'm Ansh" → Router detects `is_new_info=True` → FactExtractor stores `{name: Ansh}`
2. **Turn 5**: "Help me with Python" → Router detects `needs_facts + needs_semantic` → injects name + searches for Python-related past knowledge
3. **Turn 8**: Buffer hits threshold → EpisodeConsolidator summarizes the conversation and stores it as an episode + adds to Chroma
4. **Next session**: "What did we discuss last time?" → Router detects `needs_episodes` → fetches the episode summary
5. **Later**: "Remember that Python project?" → Router detects `needs_semantic` → Chroma finds the episode summary about Python

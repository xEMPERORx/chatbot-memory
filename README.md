# 🧠 Memory-Augmented Chatbot

A conversational AI chatbot with persistent memory — it remembers facts about you, recalls past conversations, and searches knowledge by meaning.

Built with FastAPI, Streamlit, LangChain, Redis, SQLite, and Chroma. Powered by Groq (free LLM inference).

## Memory Types

| Type | Storage | Purpose |
|------|---------|---------|
| **Short-term** | Redis | Current conversation buffer (auto-expires) |
| **Factual** | SQLite | Personal facts — name, preferences, background |
| **Episodic** | SQLite | Summaries of past conversations |
| **Semantic** | Chroma | Vector search over stored knowledge by meaning |

## How It Works

```
User sends message
  → MemoryRouter (fast LLM call) decides what memory to fetch
  → Selective retrieval from Redis/SQLite/Chroma
  → System prompt enriched with relevant context
  → Main LLM generates response
  → Background: extract new facts + consolidate episodes
```

## Prerequisites

- Python 3.11
- [uv](https://docs.astral.sh/uv/) (package manager)
- Redis server running locally
- Groq API key ([free at console.groq.com](https://console.groq.com))

## Setup

```bash
# Clone and enter project
cd ChatBot

# Install dependencies
uv sync

# Configure API key
cp .env.example .env  # or edit .env directly
# Set GROQ_API_KEY=gsk_your-key-here in .env
```

## Running

**Terminal 1 — Start Redis:**
```bash
redis-server
```

**Terminal 2 — Start backend:**
```bash
uv run python run.py
```

**Terminal 3 — Start frontend:**
```bash
uv run streamlit run frontend/app.py
```

Open http://localhost:8501 in your browser.

## Seed Sample Data

To populate test memory without chatting first:

```bash
uv run python seed_memory.py
```

This creates sample facts, episodes, and semantic chunks for user `ansh`.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/chat` | Send a message, get a reply with debug info |
| GET | `/memory/facts?user_id=X` | View stored facts |
| GET | `/memory/episodes?user_id=X` | View past conversation summaries |
| POST | `/session/new?user_id=X` | Create a new session |
| DELETE | `/session/{id}?user_id=X` | End session (triggers consolidation) |
| GET | `/health` | Health check |

## Project Structure

```
├── run.py                    # Entry point — starts FastAPI server
├── seed_memory.py            # Seeds sample data for testing
├── app/
│   ├── main.py               # FastAPI app + startup events
│   ├── config.py             # Settings from .env
│   ├── dependencies.py       # Shared MemoryManager instance
│   ├── api/routes/
│   │   ├── chat.py           # POST /chat
│   │   ├── memory.py         # GET facts/episodes
│   │   └── session.py        # Session management
│   ├── schemas/              # Pydantic models
│   ├── memory/
│   │   ├── manager.py        # Central orchestrator
│   │   ├── router.py         # LLM-based message classifier
│   │   ├── short_term.py     # Redis buffer
│   │   ├── factual.py        # SQLite facts
│   │   ├── episodic.py       # SQLite episodes
│   │   ├── semantic.py       # Chroma vector search
│   │   └── reconciler.py     # Contradiction checker
│   ├── background/
│   │   ├── extractor.py      # Fact extraction (background thread)
│   │   └── consolidator.py   # Episode summarization (background thread)
│   ├── prompts/              # LLM prompt templates
│   ├── tools/                # LangChain tools for LLM fallback
│   └── database/             # SQLite schema + helper
└── frontend/
    └── app.py                # Streamlit chat UI
```

## Tech Stack

- **LLM**: Groq (`llama-3.3-70b-versatile` main, `llama-3.1-8b-instant` router/extractor)
- **Backend**: FastAPI + Uvicorn
- **Frontend**: Streamlit
- **Orchestration**: LangChain
- **Short-term memory**: Redis
- **Long-term memory**: SQLite
- **Vector search**: Chroma + sentence-transformers (local embeddings, no API cost)

## License

MIT

"""
Seed script — populates sample memory data so you can test the chatbot
without needing to have full conversations first.

Usage: uv run python seed_memory.py
"""

import json
import uuid

import redis

from app.config import settings
from app.database.db import get_connection, init_db
from app.memory.semantic import SemanticMemory

USER_ID = "ansh"
SESSION_ID = str(uuid.uuid4())

# --- 1. Initialize DB ---
init_db()
print("✅ Database initialized")

# --- 2. Create user ---
conn = get_connection()
conn.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (USER_ID,))
conn.commit()
conn.close()
print(f"✅ User '{USER_ID}' created")

# --- 3. Seed Facts ---
facts = [
    ("name", "Ansh", 0.95),
    ("occupation", "Software Developer", 0.9),
    ("favorite_language", "Python", 0.85),
    ("location", "India", 0.9),
    ("project", "Building a memory-augmented chatbot", 0.8),
    ("editor", "VS Code", 0.85),
    ("interest", "Machine Learning and LLMs", 0.8),
]

conn = get_connection()
for key, value, confidence in facts:
    conn.execute(
        "INSERT OR REPLACE INTO facts (user_id, key, value, confidence, last_accessed, last_updated) VALUES (?, ?, ?, ?, datetime('now'), datetime('now'))",
        (USER_ID, key, value, confidence),
    )
conn.commit()
conn.close()
print(f"✅ {len(facts)} facts seeded")

# --- 4. Seed Episodes ---
episodes = [
    ("We discussed how vector databases work, including embeddings, similarity search, and when to use Chroma vs Pinecone. Ansh wanted to understand cosine similarity.", 6),
    ("Ansh asked for help setting up a FastAPI project with proper folder structure. We covered routers, schemas, dependencies, and middleware patterns.", 8),
    ("Conversation about Redis data structures — strings, lists, hashes. Ansh was deciding between Redis and Memcached for session storage.", 5),
]

conn = get_connection()
for summary, turn_count in episodes:
    conn.execute(
        "INSERT INTO episodes (user_id, session_id, summary, turn_count) VALUES (?, ?, ?, ?)",
        (USER_ID, str(uuid.uuid4()), summary, turn_count),
    )
conn.commit()
conn.close()
print(f"✅ {len(episodes)} episodes seeded")

# --- 5. Seed Short-term memory (Redis buffer) ---
buffer = [
    {"role": "human", "content": "Hey, can you help me understand how the memory router works?"},
    {"role": "ai", "content": "Sure! The memory router is a fast LLM call that classifies your message into 4 categories: needs_facts, needs_semantic, needs_episodes, and is_new_info. Based on this, the system decides which memory stores to query before generating a response."},
    {"role": "human", "content": "What model does it use?"},
    {"role": "ai", "content": "It uses llama-3.1-8b-instant via Groq — a smaller, faster model since the routing decision is simple and needs to be low-latency."},
]

try:
    r = redis.Redis(host=settings.redis_host, port=settings.redis_port, decode_responses=True)
    r.set(f"session:{SESSION_ID}", json.dumps(buffer), ex=settings.session_ttl)
    r.ping()
    print(f"✅ Short-term buffer seeded ({len(buffer)//2} turns) — session: {SESSION_ID}")
except Exception as e:
    print(f"⚠️  Redis unavailable ({e}) — short-term memory not seeded")

# --- 6. Seed Semantic Memory (Chroma) ---
semantic = SemanticMemory()
texts = [
    "Ansh is building a memory-augmented chatbot using FastAPI, Streamlit, Redis, SQLite, and Chroma with LangChain.",
    "Vector databases store embeddings and allow similarity search. Chroma is a lightweight local option, while Pinecone is cloud-hosted.",
    "Redis is an in-memory data store often used for caching and session management. It supports TTL for automatic expiry.",
]

for text in texts:
    semantic.add_text(text, USER_ID, source="conversation")
print(f"✅ {len(texts)} semantic chunks seeded in Chroma")

print(f"\n🎉 Done! You can now test with user_id='{USER_ID}'")
print(f"   Session ID: {SESSION_ID}")
print("\nExample API calls:")
print(f'   curl http://localhost:8000/memory/facts?user_id={USER_ID}')
print(f'   curl http://localhost:8000/memory/episodes?user_id={USER_ID}')
print(f'   curl -X POST http://localhost:8000/chat -H "Content-Type: application/json" \\')
print(f'        -d \'{{"user_id": "{USER_ID}", "session_id": "{SESSION_ID}", "message": "What do you know about me?"}}\'')

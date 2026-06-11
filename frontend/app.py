import httpx
import streamlit as st

API_BASE = "http://localhost:8000"

st.set_page_config(page_title="Memory Chatbot", layout="wide")
st.title("🧠 Memory-Augmented Chatbot")

# --- Session State Init ---
if "user_id" not in st.session_state:
    st.session_state.user_id = ""
if "session_id" not in st.session_state:
    st.session_state.session_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []

# --- Login ---
if not st.session_state.session_id:
    user_id = st.text_input("Enter your username to start:")
    if st.button("Start Chat") and user_id:
        st.session_state.user_id = user_id
        resp = httpx.post(f"{API_BASE}/session/new", params={"user_id": user_id})
        if resp.status_code == 200:
            st.session_state.session_id = resp.json()["session_id"]
            st.rerun()
        else:
            st.error("Failed to create session. Is the backend running?")
    st.stop()

# --- Sidebar: Memory View ---
with st.sidebar:
    st.header("📚 Memory")
    if st.button("🔄 Refresh Memory"):
        st.rerun()

    st.subheader("Facts")
    facts_resp = httpx.get(f"{API_BASE}/memory/facts", params={"user_id": st.session_state.user_id})
    if facts_resp.status_code == 200:
        facts = facts_resp.json()
        if facts:
            for f in facts:
                st.markdown(f"**{f['key']}**: {f['value']}")
        else:
            st.caption("No facts stored yet.")

    st.subheader("Episodes")
    eps_resp = httpx.get(f"{API_BASE}/memory/episodes", params={"user_id": st.session_state.user_id})
    if eps_resp.status_code == 200:
        episodes = eps_resp.json()
        if episodes:
            for e in episodes:
                with st.expander(f"Session ({e['turn_count']} turns)"):
                    st.write(e["summary"])
        else:
            st.caption("No episodes yet.")

    if st.button("🆕 New Session"):
        resp = httpx.post(f"{API_BASE}/session/new", params={"user_id": st.session_state.user_id})
        if resp.status_code == 200:
            st.session_state.session_id = resp.json()["session_id"]
            st.session_state.messages = []
            st.rerun()

# --- Chat Display ---
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])
        if msg["role"] == "ai" and "debug" in msg:
            with st.expander("🔍 Debug Info"):
                d = msg["debug"]
                st.json(d)

# --- Chat Input ---
if prompt := st.chat_input("Type your message..."):
    st.session_state.messages.append({"role": "human", "content": prompt})
    with st.chat_message("human"):
        st.write(prompt)

    with st.chat_message("ai"):
        with st.spinner("Thinking..."):
            resp = httpx.post(
                f"{API_BASE}/chat",
                json={
                    "user_id": st.session_state.user_id,
                    "session_id": st.session_state.session_id,
                    "message": prompt,
                },
                timeout=60.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                reply = data["reply"]
                st.write(reply)
                with st.expander("🔍 Debug Info"):
                    st.json(data["debug"])
                st.session_state.messages.append(
                    {"role": "ai", "content": reply, "debug": data["debug"]}
                )
            else:
                st.error(f"Error: {resp.status_code} - {resp.text}")

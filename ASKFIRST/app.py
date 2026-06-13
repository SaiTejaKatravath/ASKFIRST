import streamlit as st
import requests
import os
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# Set Page Config
st.set_page_config(
    page_title="Universal Memory Chat",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Premium Custom CSS Styling
st.markdown("""
<style>
/* Import modern Outfit font */
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');

/* Apply Outfit font globally */
html, body, [class*="css"] {
    font-family: 'Outfit', sans-serif;
}

/* Sidebar Styling */
[data-testid="stSidebar"] {
    background-color: #0d0f14;
    border-right: 1px solid rgba(255, 255, 255, 0.05);
}

/* Custom Header with Gradient text */
.main-header {
    font-weight: 700;
    background: linear-gradient(90deg, #4F46E5 0%, #EC4899 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-size: 2.8rem;
    margin-bottom: 0.2rem;
    padding-top: 0px;
}

.main-subheader {
    color: #9CA3AF;
    font-size: 1.1rem;
    margin-bottom: 2rem;
}

/* Styled Alert/Feature Cards */
.feature-card {
    background: linear-gradient(135deg, rgba(79, 70, 229, 0.08) 0%, rgba(236, 72, 153, 0.08) 100%);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 1.5rem;
    margin: 1.5rem 0;
}

.feature-title {
    font-weight: 600;
    color: #FFFFFF;
    margin-bottom: 0.5rem;
    font-size: 1.2rem;
    display: flex;
    align-items: center;
    gap: 8px;
}

.feature-body {
    color: #9CA3AF;
    font-size: 0.95rem;
    line-height: 1.5;
}

/* Thread list button active states */
div.stButton > button {
    border-radius: 8px;
    transition: all 0.2s ease;
}

div.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(79, 70, 229, 0.25);
}
</style>
""", unsafe_allow_html=True)

# Helper Functions for API calls
def get_all_threads():
    try:
        response = requests.get(f"{BACKEND_URL}/threads")
        if response.status_code == 200:
            return response.json()
        return []
    except requests.exceptions.ConnectionError:
        return None

def create_new_thread(title=None):
    try:
        response = requests.post(f"{BACKEND_URL}/threads", json={"title": title})
        if response.status_code == 201:
            return response.json()
        return None
    except Exception as e:
        st.error(f"Error creating thread: {e}")
        return None

def get_thread_messages(thread_id):
    try:
        response = requests.get(f"{BACKEND_URL}/threads/{thread_id}/messages")
        if response.status_code == 200:
            return response.json()
        return []
    except Exception as e:
        st.error(f"Error fetching messages: {e}")
        return []

def send_chat_message(thread_id, content):
    try:
        response = requests.post(
            f"{BACKEND_URL}/threads/{thread_id}/messages", 
            json={"content": content}
        )
        if response.status_code == 200:
            return response.json()
        return None
    except Exception as e:
        st.error(f"Error sending message: {e}")
        return None

def delete_chat_thread(thread_id):
    try:
        response = requests.delete(f"{BACKEND_URL}/threads/{thread_id}")
        return response.status_code == 204
    except Exception as e:
        st.error(f"Error deleting thread: {e}")
        return False

# Initialize Session State
if "active_thread_id" not in st.session_state:
    st.session_state.active_thread_id = None

# 1. Fetch threads from backend
threads = get_all_threads()

# Backend offline guard
if threads is None:
    st.error("### ⚠️ Connection Refused")
    st.markdown(f"""
    Streamlit was unable to connect to the FastAPI backend running at `{BACKEND_URL}`.
    
    Please ensure the backend server is running:
    1. Open a new terminal.
    2. Make sure you are in the correct directory.
    3. Start the FastAPI server using uvicorn:
    ```bash
    uvicorn main:app --reload
    ```
    """)
    st.stop()

# Clean up active thread if it no longer exists
if st.session_state.active_thread_id and not any(t["id"] == st.session_state.active_thread_id for t in threads):
    st.session_state.active_thread_id = None

# If no active thread is selected but threads exist, default to the most recent one
if st.session_state.active_thread_id is None and threads:
    st.session_state.active_thread_id = threads[0]["id"]

# --- SIDEBAR CONTENT ---
st.sidebar.markdown("<h2 style='text-align: center; margin-top: 0;'>🧠 Universal Memory</h2>", unsafe_allow_html=True)
st.sidebar.markdown("<p style='text-align: center; color: #9CA3AF; font-size: 0.9rem;'>FastAPI + Streamlit + SQLite App</p>", unsafe_allow_html=True)
st.sidebar.markdown("---")

# New Chat Button
if st.sidebar.button("➕ New Chat", use_container_width=True):
    new_thread = create_new_thread()
    if new_thread:
        st.session_state.active_thread_id = new_thread["id"]
        st.rerun()

st.sidebar.markdown("<br>", unsafe_allow_html=True)
st.sidebar.subheader("Conversations")

# Display List of Threads
if not threads:
    st.sidebar.info("No chats created yet.")
else:
    for t in threads:
        is_active = (st.session_state.active_thread_id == t["id"])
        
        # Use columns to fit the select button and delete button side-by-side
        col1, col2 = st.sidebar.columns([0.82, 0.18])
        with col1:
            button_label = f"💬 {t['title']}"
            if st.button(
                button_label, 
                key=f"select_{t['id']}", 
                use_container_width=True,
                type="primary" if is_active else "secondary"
            ):
                st.session_state.active_thread_id = t["id"]
                st.rerun()
        with col2:
            if st.button("🗑️", key=f"del_{t['id']}", help="Delete Conversation"):
                if delete_chat_thread(t["id"]):
                    if st.session_state.active_thread_id == t["id"]:
                        st.session_state.active_thread_id = None
                    st.rerun()

# --- MAIN CHAT AREA ---
if st.session_state.active_thread_id is None:
    # Welcome / First Launch Screen
    st.markdown("<h1 class='main-header'>🧠 Universal Chat</h1>", unsafe_allow_html=True)
    st.markdown("<p class='main-subheader'>A mini AI chat app built with FastAPI, Streamlit, and SQLAlchemy.</p>", unsafe_allow_html=True)
    
    st.markdown("""
    <div class='feature-card'>
        <div class='feature-title'>💫 Universal Memory Context</div>
        <div class='feature-body'>
            Even if you start a new conversation thread, the AI backend remembers context and key facts from all 
            past conversations! Start typing below to see it in action.
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Let user input their first message to trigger the creation of a thread
    first_input = st.chat_input("Type your first message to start a conversation...")
    if first_input:
        new_thread = create_new_thread()
        if new_thread:
            st.session_state.active_thread_id = new_thread["id"]
            send_chat_message(new_thread["id"], first_input)
            st.rerun()
else:
    # Active Chat Thread UI
    active_thread = next((t for t in threads if t["id"] == st.session_state.active_thread_id), None)
    
    if active_thread:
        # Parse thread creation date
        try:
            # Replace Z with UTC timezone format if present
            raw_dt = active_thread['created_at'].replace('Z', '+00:00')
            created_dt = datetime.fromisoformat(raw_dt)
            formatted_date = created_dt.strftime('%b %d, %Y, %H:%M')
        except ValueError:
            formatted_date = active_thread['created_at']

        # Header Section
        st.markdown(f"<h1 class='main-header'>{active_thread['title']}</h1>", unsafe_allow_html=True)
        st.caption(f"Thread ID: {active_thread['id']} | Created on: {formatted_date}")
        st.markdown("---")

        # Load and render message history
        messages = get_thread_messages(st.session_state.active_thread_id)
        
        # Display chat messages
        for msg in messages:
            with st.chat_message(msg["role"]):
                st.write(msg["content"])

        # Chat input at bottom
        user_input = st.chat_input("Type a message...")
        if user_input:
            # Render user message immediately for native/snappy UX
            with st.chat_message("user"):
                st.write(user_input)
            
            # Send message to FastAPI backend (this updates the database and calls LLM)
            with st.spinner("AI is thinking..."):
                updated_messages = send_chat_message(st.session_state.active_thread_id, user_input)
            
            if updated_messages:
                st.rerun()

import os
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
from openai import OpenAI
from dotenv import load_dotenv

from database import init_db, get_db, Thread, Message

# Load environment variables
load_dotenv()

# Initialize Database tables
init_db()

app = FastAPI(
    title="Mini AI Chat App Backend",
    description="FastAPI backend with SQLite database and universal memory context for chat threads."
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic Schemas
class ThreadCreate(BaseModel):
    title: str | None = None

class ThreadResponse(BaseModel):
    id: int
    title: str
    created_at: datetime

    class Config:
        from_attributes = True

class MessageCreate(BaseModel):
    content: str

class MessageResponse(BaseModel):
    id: int
    thread_id: int
    role: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True

# Helper Functions
def get_global_context(db: Session, current_thread_id: int) -> str:
    """
    Constructs a global context string from all threads other than the current one.
    
    This is the core of the 'Universal Memory' feature: it queries all previous 
    messages across all other threads and compiles them into a structured log, 
    allowing the LLM to recall details from external threads.
    """
    # Fetch all other threads
    other_threads = db.query(Thread).filter(Thread.id != current_thread_id).all()
    if not other_threads:
        return "No previous conversations exist in other threads."
    
    formatted_threads = []
    for thread in other_threads:
        # Fetch messages for this thread, ordered chronologically
        messages = db.query(Message).filter(Message.thread_id == thread.id).order_by(Message.created_at.asc()).all()
        if not messages:
            continue
        
        thread_log = f"--- Thread: '{thread.title}' ---\n"
        for msg in messages:
            role_label = "User" if msg.role == "user" else "Assistant"
            thread_log += f"{role_label}: {msg.content}\n"
        formatted_threads.append(thread_log)
        
    if not formatted_threads:
        return "No previous conversations exist in other threads."
        
    return "\n\n".join(formatted_threads)

def call_llm(global_context: str, thread_history: list[Message], user_message: str) -> str:
    """
    Calls the OpenAI API to generate a chat completion response.
    Includes both the recent thread history and global cross-thread memory.
    
    HOW TO SWAP LLM PROVIDERS:
    - To use Google Gemini:
        import google.generativeai as genai
        # Initialize and call gemai client using the constructed system prompt + message list.
    - To use Groq:
        from groq import Groq
        client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    """
    api_key = os.getenv("OPENAI_API_KEY")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    
    # System prompt injecting Universal Memory context
    system_prompt = (
        "You are an intelligent chat assistant with 'Universal Memory'.\n"
        "You have access to the user's past conversations in OTHER threads, which is provided below.\n"
        "Use this global context to recall details the user has shared in different threads "
        "and maintain a continuous, personalized experience. Do not explicitly state you are "
        "using 'Universal Memory' or reading files unless relevant to the user's question, "
        "just naturally utilize the context.\n\n"
        f"=== UNIVERSAL MEMORY (PAST CONVERSATIONS IN OTHER THREADS) ===\n"
        f"{global_context}\n"
        f"===============================================================\n"
    )
    
    # Fallback to mock mode if API Key is not set or is a placeholder
    if not api_key or api_key == "your_openai_api_key_here":
        return (
            f"[MOCK MODE - API Key Missing]\n\n"
            f"Hi! I received your message: '{user_message}'\n\n"
            f"Here is the Universal Memory context I compiled from other threads:\n"
            f"\"\"\"\n{global_context}\n\"\"\"\n\n"
            f"To enable live OpenAI responses, please configure `OPENAI_API_KEY` in your `.env` file."
        )

    try:
        client = OpenAI(api_key=api_key)
        
        # Build messages payload
        messages = [{"role": "system", "content": system_prompt}]
        
        # Add messages from the current thread (history)
        for msg in thread_history:
            messages.append({"role": msg.role, "content": msg.content})
            
        # Add the active user message
        messages.append({"role": "user", "content": user_message})
        
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.7
        )
        return response.choices[0].message.content or "No response generated by assistant."
        
    except Exception as e:
        return f"Error calling OpenAI API: {str(e)}"

# Endpoints
@app.post("/threads", response_model=ThreadResponse, status_code=status.HTTP_201_CREATED)
def create_thread(thread_in: ThreadCreate, db: Session = Depends(get_db)):
    """Create a new chat thread."""
    title = thread_in.title.strip() if thread_in.title else "New Chat"
    if not title:
        title = "New Chat"
    db_thread = Thread(title=title)
    db.add(db_thread)
    db.commit()
    db.refresh(db_thread)
    return db_thread

@app.get("/threads", response_model=list[ThreadResponse])
def list_threads(db: Session = Depends(get_db)):
    """List all chat threads, ordered by creation date (newest first)."""
    return db.query(Thread).order_by(Thread.created_at.desc()).all()

@app.get("/threads/{thread_id}/messages", response_model=list[MessageResponse])
def get_messages(thread_id: int, db: Session = Depends(get_db)):
    """Get all messages for a specific thread, ordered chronologically."""
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    return db.query(Message).filter(Message.thread_id == thread_id).order_by(Message.created_at.asc()).all()

@app.post("/threads/{thread_id}/messages", response_model=list[MessageResponse])
def post_message(thread_id: int, message_in: MessageCreate, db: Session = Depends(get_db)):
    """
    Send a message to a thread.
    - Renames the thread title based on the first user message if it is default.
    - Compiles global cross-thread context.
    - Saves the user message.
    - Calls the LLM.
    - Saves the assistant response.
    - Returns the updated thread history.
    """
    # 1. Fetch thread
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
        
    user_content = message_in.content.strip()
    if not user_content:
        raise HTTPException(status_code=400, detail="Message content cannot be empty")
        
    # 2. Rename thread if it has default title
    if thread.title == "New Chat":
        # Rename thread using the first few words of the user message
        thread.title = user_content[:45] + ("..." if len(user_content) > 45 else "")
        db.add(thread)
        
    # 3. Get existing thread history before adding the new message
    thread_history = db.query(Message).filter(Message.thread_id == thread_id).order_by(Message.created_at.asc()).all()
    
    # 4. Get global memory context from other threads
    global_context = get_global_context(db, thread_id)
    
    # 5. Save the user message to the database
    db_user_msg = Message(thread_id=thread_id, role="user", content=user_content)
    db.add(db_user_msg)
    db.commit()
    
    # 6. Call the LLM helper
    assistant_reply = call_llm(global_context, thread_history, user_content)
    
    # 7. Save the assistant reply to the database
    db_assistant_msg = Message(thread_id=thread_id, role="assistant", content=assistant_reply)
    db.add(db_assistant_msg)
    db.commit()
    
    # 8. Return updated messages list
    return db.query(Message).filter(Message.thread_id == thread_id).order_by(Message.created_at.asc()).all()

@app.delete("/threads/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_thread(thread_id: int, db: Session = Depends(get_db)):
    """Delete a thread and all its messages."""
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    db.delete(thread)
    db.commit()
    return

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

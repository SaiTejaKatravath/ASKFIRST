import os
from datetime import datetime
from sqlalchemy import create_engine, ForeignKey, String, DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# On Vercel (Serverless), only the /tmp directory is writable.
if os.getenv("VERCEL"):
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:////tmp/chat.db")
else:
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./chat.db")

# For SQLite, we need connect_args={"check_same_thread": False} because FastAPI
# can handle requests in multiple threads.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# SQLAlchemy 2.0 style Base class
class Base(DeclarativeBase):
    pass

class Thread(Base):
    __tablename__ = "threads"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String, nullable=False, default="New Chat")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationship: A thread has many messages.
    # Ordered by created_at to guarantee correct conversational sequencing.
    messages: Mapped[list["Message"]] = relationship(
        "Message", back_populates="thread", cascade="all, delete-orphan"
    )

class Message(Base):
    __tablename__ = "messages"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    thread_id: Mapped[int] = mapped_column(ForeignKey("threads.id"), nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)  # "user" or "assistant"
    content: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    thread: Mapped["Thread"] = relationship("Thread", back_populates="messages")

def init_db():
    """Create all database tables if they do not exist."""
    Base.metadata.create_all(bind=engine)

def get_db():
    """FastAPI database session dependency."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

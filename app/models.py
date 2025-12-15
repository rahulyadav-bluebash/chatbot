from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Boolean, Float, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import uuid
from .database import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    is_premium = Column(Boolean, default=False)
    avatar_url = Column(String(500), nullable=True)
    settings = Column(JSON, default=lambda: {
        "theme": "light",
        "language": "en",
        "notifications": True,
        "model_preference": "gpt-3.5-turbo"
    })
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")
    messages = relationship("ChatMessage", back_populates="user", cascade="all, delete-orphan")

class Session(Base):
    __tablename__ = "sessions"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"))
    topic = Column(String(50), nullable=False)
    title = Column(String(200), default="New Chat")
    model_used = Column(String(50), default="gpt-3.5-turbo")
    token_count = Column(Integer, default=0)
    settings = Column(JSON, default=lambda: {
        "temperature": 0.7,
        "max_tokens": 1000,
        "use_rag": True,
        "streaming": False
    })
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    user = relationship("User", back_populates="sessions")
    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan")
    
class ChatMessage(Base):
    __tablename__ = "chat_messages"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String(36), ForeignKey("sessions.id", ondelete="CASCADE"))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"))
    message = Column(Text, nullable=False)
    response = Column(Text, nullable=True)
    is_bot = Column(Boolean, default=False)
    tokens_used = Column(Integer, default=0)
    sentiment = Column(Float, nullable=True)

    # ❗ Renamed because "metadata" is reserved by SQLAlchemy
    message_metadata = Column(JSON, default=lambda: {
        "model": "gpt-3.5-turbo",
        "temperature": 0.7,
        "has_rag_context": False,
        "has_weather": False
    })

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    session = relationship("Session", back_populates="messages")
    user = relationship("User", back_populates="messages")


class TopicKnowledge(Base):
    __tablename__ = "topic_knowledge"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    topic = Column(String(50), nullable=False, index=True)
    content = Column(Text, nullable=False)
    embedding = Column(Text)  # Stored as JSON string
    meta_info = Column(JSON, default=lambda: {
        "source": "manual",
        "author": "system",
        "version": 1.0,
        "relevance_score": 1.0
    })
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class UserActivity(Base):
    __tablename__ = "user_activities"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(36), ForeignKey("users.id"))
    activity_type = Column(String(50), nullable=False)  # login, chat, weather_query, etc.
    details = Column(JSON, default=lambda: {})
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    user = relationship("User")
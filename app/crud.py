from sqlalchemy.orm import Session
from sqlalchemy import desc, func, and_, or_, text
from typing import List, Optional, Dict, Any
import json
from datetime import datetime, timedelta
from . import models, schemas
from .auth import get_password_hash

# User CRUD Operations
def get_user_by_username(db: Session, username: str):
    return db.query(models.User).filter(models.User.username == username).first()

def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()

def create_user(db: Session, user: schemas.UserCreate):
    hashed_password = get_password_hash(user.password)
    db_user = models.User(
        username=user.username,
        email=user.email,
        hashed_password=hashed_password
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def update_user(db: Session, user_id: str, update_data: Dict[str, Any]):
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if db_user:
        for key, value in update_data.items():
            if hasattr(db_user, key) and value is not None:
                setattr(db_user, key, value)
        db_user.updated_at = func.now()
        db.commit()
        db.refresh(db_user)
    return db_user

# Session CRUD Operations
def create_session(db: Session, session: schemas.SessionCreate, user_id: str):
    db_session = models.Session(
        **session.dict(exclude_none=True),
        user_id=user_id
    )
    db.add(db_session)
    db.commit()
    db.refresh(db_session)
    return db_session

def get_user_sessions(db: Session, user_id: str, skip: int = 0, limit: int = 100, 
                     topic: Optional[str] = None):
    query = db.query(models.Session).filter(
        models.Session.user_id == user_id
    )
    
    if topic:
        query = query.filter(models.Session.topic == topic)
    
    return query.order_by(desc(models.Session.updated_at)).offset(skip).limit(limit).all()

def get_session_by_id(db: Session, session_id: str, user_id: Optional[str] = None):
    query = db.query(models.Session).filter(models.Session.id == session_id)
    if user_id:
        query = query.filter(models.Session.user_id == user_id)
    return query.first()

def update_session(db: Session, session_id: str, user_id: str, update_data: Dict[str, Any]):
    db_session = get_session_by_id(db, session_id, user_id)
    if db_session:
        for key, value in update_data.items():
            if hasattr(db_session, key) and value is not None:
                setattr(db_session, key, value)
        db_session.updated_at = func.now()
        db.commit()
        db.refresh(db_session)
    return db_session

def update_session_title(db: Session, session_id: str, title: str):
    db_session = db.query(models.Session).filter(models.Session.id == session_id).first()
    if db_session:
        db_session.title = title
        db_session.updated_at = func.now()
        db.commit()
        db.refresh(db_session)
    return db_session

def update_session_activity(db: Session, session_id: str):
    db_session = db.query(models.Session).filter(models.Session.id == session_id).first()
    if db_session:
        db_session.updated_at = func.now()
        db_session.token_count = db_session.token_count or 0
        db.commit()
    return db_session

def delete_session(db: Session, session_id: str, user_id: str):
    db_session = get_session_by_id(db, session_id, user_id)
    if db_session:
        db.delete(db_session)
        db.commit()
        return True
    return False

# Message CRUD Operations
def create_message(db: Session, message: schemas.MessageCreate, user_id: str, 
                  response: Optional[str] = None, metadata: Optional[Dict] = None):
    db_message = models.ChatMessage(
        **message.dict(),
        user_id=user_id,
        response=response,
        is_bot=bool(response),
        metadata=metadata or {}
    )
    db.add(db_message)
    db.commit()
    db.refresh(db_message)
    
    # Update session timestamp
    session = db.query(models.Session).filter(models.Session.id == message.session_id).first()
    if session:
        session.updated_at = func.now()
        if metadata and metadata.get("tokens_used"):
            session.token_count = (session.token_count or 0) + metadata["tokens_used"]
        db.commit()
    
    return db_message

def update_message_response(db: Session, message_id: str, response: str):
    db_message = db.query(models.ChatMessage).filter(models.ChatMessage.id == message_id).first()
    if db_message:
        db_message.response = response
        db_message.is_bot = True
        db.commit()
        db.refresh(db_message)
    return db_message

def get_session_messages(db: Session, session_id: str, user_id: str, 
                        skip: int = 0, limit: int = 100):
    return db.query(models.ChatMessage).filter(
        models.ChatMessage.session_id == session_id,
        models.ChatMessage.user_id == user_id
    ).order_by(models.ChatMessage.created_at).offset(skip).limit(limit).all()

def get_last_session_message(db: Session, session_id: str):
    return db.query(models.ChatMessage).filter(
        models.ChatMessage.session_id == session_id
    ).order_by(desc(models.ChatMessage.created_at)).first()

def get_message_count(db: Session, session_id: str):
    return db.query(models.ChatMessage).filter(
        models.ChatMessage.session_id == session_id
    ).count()

def search_messages(db: Session, user_id: str, query: str, limit: int = 50):
    return db.query(models.ChatMessage).filter(
        models.ChatMessage.user_id == user_id,
        or_(
            models.ChatMessage.message.ilike(f"%{query}%"),
            models.ChatMessage.response.ilike(f"%{query}%")
        )
    ).order_by(desc(models.ChatMessage.created_at)).limit(limit).all()

# Knowledge CRUD Operations
def add_topic_knowledge(db: Session, knowledge: schemas.KnowledgeCreate, embedding: List[float]):
    db_knowledge = models.TopicKnowledge(
        topic=knowledge.topic,
        content=knowledge.content,
        embedding=json.dumps(embedding),
        meta_info=knowledge.metadata or {}
    )
    db.add(db_knowledge)
    db.commit()
    db.refresh(db_knowledge)
    return db_knowledge

def get_topic_knowledge(db: Session, topic: str, limit: int = 100):
    return db.query(models.TopicKnowledge).filter(
        models.TopicKnowledge.topic == topic
    ).order_by(desc(models.TopicKnowledge.created_at)).limit(limit).all()

def search_knowledge(db: Session, topic: str, query: str, limit: int = 20):
    return db.query(models.TopicKnowledge).filter(
        models.TopicKnowledge.topic == topic,
        models.TopicKnowledge.content.ilike(f"%{query}%")
    ).limit(limit).all()

# Analytics Functions
def get_user_statistics(db: Session, user_id: str) -> Dict[str, Any]:
    """Get comprehensive user statistics"""
    
    # Total sessions and messages
    total_sessions = db.query(models.Session).filter(
        models.Session.user_id == user_id
    ).count()
    
    total_messages = db.query(models.ChatMessage).filter(
        models.ChatMessage.user_id == user_id
    ).count()
    
    # Total tokens used
    total_tokens = db.query(func.sum(models.Session.token_count)).filter(
        models.Session.user_id == user_id
    ).scalar() or 0
    
    # Favorite topics
    topic_counts = db.query(
        models.Session.topic,
        func.count(models.Session.id).label('count')
    ).filter(
        models.Session.user_id == user_id
    ).group_by(models.Session.topic).all()
    
    favorite_topics = {topic: count for topic, count in topic_counts}
    
    # Daily activity (last 7 days)
    seven_days_ago = datetime.now() - timedelta(days=7)
    
    daily_activity = db.query(
        func.date(models.ChatMessage.created_at).label('date'),
        func.count(models.ChatMessage.id).label('count')
    ).filter(
        models.ChatMessage.user_id == user_id,
        models.ChatMessage.created_at >= seven_days_ago
    ).group_by(func.date(models.ChatMessage.created_at)).all()
    
    activity_dict = {str(date): count for date, count in daily_activity}
    
    # Average response time (placeholder - would need actual timing data)
    avg_response_time = 2.5  # In seconds
    
    return {
        "total_sessions": total_sessions,
        "total_messages": total_messages,
        "total_tokens": total_tokens,
        "favorite_topics": favorite_topics,
        "daily_activity": activity_dict,
        "average_response_time": avg_response_time
    }

def get_system_statistics(db: Session) -> Dict[str, Any]:
    """Get system-wide statistics"""
    
    # User statistics
    total_users = db.query(models.User).count()
    active_users_24h = db.query(models.User).filter(
        models.User.updated_at >= datetime.now() - timedelta(hours=24)
    ).count()
    
    # Session statistics
    total_sessions = db.query(models.Session).count()
    
    # Message statistics
    total_messages = db.query(models.ChatMessage).count()
    
    # Token usage
    total_tokens = db.query(func.sum(models.Session.token_count)).scalar() or 0
    avg_tokens_per_message = total_tokens / total_messages if total_messages > 0 else 0
    
    # API calls in last hour
    messages_last_hour = db.query(models.ChatMessage).filter(
        models.ChatMessage.created_at >= datetime.now() - timedelta(hours=1)
    ).count()
    
    return {
        "total_users": total_users,
        "total_sessions": total_sessions,
        "total_messages": total_messages,
        "active_users_24h": active_users_24h,
        "average_tokens_per_message": round(avg_tokens_per_message, 2),
        "api_calls_last_hour": messages_last_hour
    }

# Activity Logging
def log_user_activity(db: Session, user_id: str, activity_type: str, details: Dict = None):
    """Log user activity"""
    activity = models.UserActivity(
        user_id=user_id,
        activity_type=activity_type,
        details=details or {}
    )
    db.add(activity)
    db.commit()
    return activity
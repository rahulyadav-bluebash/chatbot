from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import List, Optional
import asyncio
import json
import time
from datetime import datetime

from .. import schemas, crud
from ..database import get_db
from ..auth import get_current_active_user
from ..chat_chain import ChatChain
from ..embeddings import EmbeddingManager

router = APIRouter(prefix="/chat", tags=["Chat"])

# WebSocket connections manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
    
    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)
    
    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)

manager = ConnectionManager()

@router.post("/sessions", response_model=schemas.SessionResponse)
async def create_session(
    session: schemas.SessionCreate,
    current_user: schemas.UserResponse = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Create a new chat session"""
    if not session.title:
        # Generate title based on topic
        titles = {
            "sport": "Sports Discussion",
            "science": "Science Exploration",
            "history": "History Chat",
            "general": "General Conversation",
            "business": "Business Discussion",
            "technology": "Tech Talk",
            "health": "Health & Wellness",
            "education": "Learning Session"
        }
        session.title = titles.get(session.topic.value, "New Chat")
    
    db_session = crud.create_session(db=db, session=session, user_id=current_user.id)
    
    # Create response
    response_data = schemas.SessionResponse.from_orm(db_session)
    response_data.message_count = 0
    
    return response_data

@router.get("/sessions", response_model=List[schemas.SessionResponse])
async def get_sessions(
    skip: int = 0,
    limit: int = 50,
    topic: Optional[str] = None,
    current_user: schemas.UserResponse = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get user's chat sessions with optional filtering"""
    sessions = crud.get_user_sessions(
        db=db, 
        user_id=current_user.id, 
        skip=skip, 
        limit=limit,
        topic=topic
    )
    
    response_sessions = []
    for session in sessions:
        session_data = schemas.SessionResponse.from_orm(session)
        session_data.message_count = crud.get_message_count(db=db, session_id=session.id)
        
        # Get last message for preview
        last_message = crud.get_last_session_message(db=db, session_id=session.id)
        if last_message:
            session_data.last_message = last_message.message[:100] + "..." if len(last_message.message) > 100 else last_message.message
            session_data.last_message_time = last_message.created_at
        
        response_sessions.append(session_data)
    
    return response_sessions

@router.get("/sessions/{session_id}", response_model=schemas.SessionResponse)
async def get_session(
    session_id: str,
    current_user: schemas.UserResponse = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get specific session details"""
    session = crud.get_session_by_id(db=db, session_id=session_id, user_id=current_user.id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = schemas.SessionResponse.from_orm(session)
    session_data.message_count = crud.get_message_count(db=db, session_id=session_id)
    
    return session_data

@router.put("/sessions/{session_id}", response_model=schemas.SessionResponse)
async def update_session(
    session_id: str,
    session_update: schemas.SessionUpdate,
    current_user: schemas.UserResponse = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update session (title, settings)"""
    session = crud.update_session(db=db, session_id=session_id, user_id=current_user.id, update_data=session_update.dict(exclude_unset=True))
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return schemas.SessionResponse.from_orm(session)

@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    current_user: schemas.UserResponse = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Delete a session"""
    success = crud.delete_session(db=db, session_id=session_id, user_id=current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return {"message": "Session deleted successfully"}

@router.get("/sessions/{session_id}/messages", response_model=List[schemas.MessageResponse])
async def get_session_messages(
    session_id: str,
    skip: int = 0,
    limit: int = 100,
    current_user: schemas.UserResponse = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get messages from a session"""
    session = crud.get_session_by_id(db=db, session_id=session_id, user_id=current_user.id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    messages = crud.get_session_messages(db=db, session_id=session_id, user_id=current_user.id, skip=skip, limit=limit)
    return messages

@router.post("/message", response_model=schemas.ChatResponse)
async def send_message(
    chat_request: schemas.ChatRequest,
    background_tasks: BackgroundTasks,
    current_user: schemas.UserResponse = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Send a message and get AI response"""
    start_time = time.time()
    
    # Verify session
    session = crud.get_session_by_id(db=db, session_id=chat_request.session_id, user_id=current_user.id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Initialize chat chain
    embedding_manager = EmbeddingManager(db)
    chat_chain = ChatChain(embedding_manager)
    
    # Get session settings
    use_rag = session.settings.get("use_rag", True)
    temperature = chat_request.temperature or session.settings.get("temperature", 0.7)
    max_tokens = chat_request.max_tokens or session.settings.get("max_tokens", 1000)
    
    # Get AI response
    if chat_request.stream:
        # For streaming, return SSE
        async def event_generator():
            response_text = ""
            message_id = None
            
            try:
                # Save user message first
                message_data = schemas.MessageCreate(
                    message=chat_request.message,
                    session_id=chat_request.session_id
                )
                
                db_message = crud.create_message(
                    db=db,
                    message=message_data,
                    user_id=current_user.id
                )
                message_id = db_message.id
                
                # Get streaming response
                response_generator = await chat_chain.get_response(
                    message=chat_request.message,
                    topic=session.topic,
                    use_rag=use_rag,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=True
                )
                
                async for chunk in response_generator:
                    response_text += chunk
                    yield f"data: {json.dumps({'chunk': chunk, 'is_complete': False, 'message_id': message_id})}\n\n"
                
                # Final chunk
                processing_time = time.time() - start_time
                yield f"data: {json.dumps({'chunk': '', 'is_complete': True, 'message_id': message_id, 'processing_time': processing_time})}\n\n"
                
                # Update message with response
                crud.update_message_response(db=db, message_id=message_id, response=response_text)
                
                # Update session
                crud.update_session_activity(db=db, session_id=session.id)
                
            except Exception as e:
                error_msg = f"Error: {str(e)}"
                yield f"data: {json.dumps({'chunk': error_msg, 'is_complete': True, 'error': True})}\n\n"
        
        return StreamingResponse(event_generator(), media_type="text/event-stream")
    
    else:
        # Non-streaming response
        response_data = await chat_chain.get_response(
            message=chat_request.message,
            topic=session.topic,
            use_rag=use_rag,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False
        )
        
        processing_time = time.time() - start_time
        
        # Save messages
        message_data = schemas.MessageCreate(
            message=chat_request.message,
            session_id=chat_request.session_id
        )
        
        db_message = crud.create_message(
            db=db,
            message=message_data,
            user_id=current_user.id,
            response=response_data["response"],
            metadata=response_data["metadata"]
        )
        
        # Update session title if needed
        if session.title.startswith("New Chat") and len(chat_request.message) < 100:
            background_tasks.add_task(
                crud.update_session_title,
                db=db,
                session_id=session.id,
                title=chat_request.message[:50] + "..."
            )
        
        return schemas.ChatResponse(
            response=response_data["response"],
            message_id=db_message.id,
            session_id=chat_request.session_id,
            tokens_used=response_data["metadata"].get("tokens_used", 0),
            processing_time=round(processing_time, 2),
            has_context=response_data["metadata"].get("has_rag_context", False),
            has_weather=response_data["metadata"].get("has_weather", False)
        )

@router.post("/weather")
async def get_weather_endpoint(
    weather_request: schemas.WeatherRequest,
    current_user: schemas.UserResponse = Depends(get_current_active_user)
):
    """Get weather for a city"""
    from ..chat_chain import ChatChain
    
    chat_chain = ChatChain()
    weather_data = await chat_chain._get_weather_data(weather_request.city)
    
    if not weather_data:
        raise HTTPException(status_code=404, detail=f"Weather data not found for {weather_request.city}")
    
    return schemas.WeatherResponse(**weather_data)

@router.websocket("/ws/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: str,
    token: str
):
    """WebSocket endpoint for real-time chat"""
    from ..auth import get_current_user_from_token
    
    try:
        # Authenticate user from token
        user = await get_current_user_from_token(token)
        if not user:
            await websocket.close(code=1008)
            return
        
        await manager.connect(websocket)
        
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            # Process message
            response = {"type": "message", "content": f"Echo: {message_data}"}
            await manager.send_personal_message(json.dumps(response), websocket)
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        await websocket.close(code=1011)

@router.get("/analytics/user-stats", response_model=schemas.UserStats)
async def get_user_stats(
    current_user: schemas.UserResponse = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get user chat analytics"""
    stats = crud.get_user_statistics(db=db, user_id=current_user.id)
    return stats
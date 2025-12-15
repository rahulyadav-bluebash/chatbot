from pydantic import BaseModel, EmailStr, Field, validator, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

class TopicEnum(str, Enum):
    SPORT = "sport"
    SCIENCE = "science"
    HISTORY = "history"
    GENERAL = "general"
    BUSINESS = "business"
    TECHNOLOGY = "technology"
    HEALTH = "health"
    EDUCATION = "education"

class ModelEnum(str, Enum):
    GPT_35_TURBO = "gpt-3.5-turbo"
    GPT_4 = "gpt-4"
    GPT_4_TURBO = "gpt-4-turbo-preview"

# User Schemas
class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern="^[a-zA-Z0-9_]+$")
    email: EmailStr

class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=100)
    confirm_password: str
    
    @validator('confirm_password')
    def passwords_match(cls, v, values, **kwargs):
        if 'password' in values and v != values['password']:
            raise ValueError('Passwords do not match')
        return v

class UserUpdate(BaseModel):
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    email: Optional[EmailStr] = None
    avatar_url: Optional[str] = None
    settings: Optional[Dict[str, Any]] = None

class UserResponse(UserBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    is_active: bool
    is_premium: bool
    avatar_url: Optional[str]
    settings: Dict[str, Any]
    created_at: datetime
    updated_at: Optional[datetime]
    session_count: Optional[int] = 0
    message_count: Optional[int] = 0

# Auth Schemas
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 1440
    refresh_token: Optional[str] = None

class LoginRequest(BaseModel):
    username: str
    password: str

# Chat Schemas
class SessionCreate(BaseModel):
    topic: TopicEnum = Field(default=TopicEnum.GENERAL)
    title: Optional[str] = Field(None, max_length=200)
    model_used: ModelEnum = Field(default=ModelEnum.GPT_35_TURBO)
    settings: Optional[Dict[str, Any]] = Field(default_factory=lambda: {
        "temperature": 0.7,
        "max_tokens": 1000,
        "use_rag": True,
        "streaming": False
    })

class SessionUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    settings: Optional[Dict[str, Any]] = None

class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    user_id: str
    topic: str
    title: str
    model_used: str
    token_count: int
    settings: Dict[str, Any]
    created_at: datetime
    updated_at: Optional[datetime]
    message_count: int = 0
    last_message: Optional[str] = None
    last_message_time: Optional[datetime] = None

class MessageCreate(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000)
    session_id: str
    stream: bool = False

class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    session_id: str
    user_id: str
    message: str
    response: Optional[str]
    is_bot: bool
    tokens_used: int
    metadata: Dict[str, Any]
    created_at: datetime

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000)
    session_id: str
    stream: bool = False
    temperature: Optional[float] = Field(0.7, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(1000, ge=1, le=4000)

class ChatResponse(BaseModel):
    response: str
    message_id: str
    session_id: str
    tokens_used: int
    processing_time: float
    has_context: bool = False
    has_weather: bool = False

class StreamChunk(BaseModel):
    chunk: str
    is_complete: bool = False
    message_id: Optional[str] = None

# Knowledge Schemas
class KnowledgeCreate(BaseModel):
    topic: TopicEnum
    content: str = Field(..., min_length=10, max_length=10000)
    metadata: Optional[Dict[str, Any]] = Field(default_factory=lambda: {
        "source": "manual",
        "author": "system",
        "relevance_score": 1.0
    })

class KnowledgeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    topic: str
    content: str
    meta_info: Dict[str, Any]
    created_at: datetime

# Weather Schemas
class WeatherRequest(BaseModel):
    city: str = Field(..., min_length=2, max_length=100)
    units: str = Field("metric", pattern="^(metric|imperial)$")

class WeatherResponse(BaseModel):
    city: str
    country: str
    temperature: float
    feels_like: float
    humidity: int
    pressure: int
    description: str
    wind_speed: float
    wind_direction: int
    visibility: int
    sunrise: str
    sunset: str
    timestamp: int
    icon: str
    alerts: Optional[List[Dict[str, Any]]] = None

# Analytics Schemas
class UserStats(BaseModel):
    total_sessions: int
    total_messages: int
    total_tokens: int
    favorite_topics: Dict[str, int]
    daily_activity: Dict[str, int]
    average_response_time: float

class SystemStats(BaseModel):
    total_users: int
    total_sessions: int
    total_messages: int
    active_users_24h: int
    average_tokens_per_message: float
    api_calls_last_hour: int
    memory_usage: Dict[str, float]
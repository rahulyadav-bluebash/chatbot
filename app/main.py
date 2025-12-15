from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
import uvicorn
import os
import time
from dotenv import load_dotenv
from contextlib import asynccontextmanager

from .database import engine, get_db
from . import models
from .routes import auth, chat, knowledge

load_dotenv()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("🚀 Starting ChatGPT Clone API...")
    
    # Create database tables
    models.Base.metadata.create_all(bind=engine)
    print("✅ Database tables created")
    
    # Initialize sample knowledge (skip for now to avoid startup errors)
    try:
        from .embeddings import EmbeddingManager
        from .database import SessionLocal
        db = SessionLocal()
        try:
            embedding_manager = EmbeddingManager(db)
            added = embedding_manager.add_sample_knowledge()
            print(f"✅ {added} sample knowledge documents initialized")
        except Exception as e:
            print(f"⚠️ Warning: Could not initialize sample knowledge: {e}")
        finally:
            db.close()
    except Exception as e:
        print(f"⚠️ Warning: Embedding manager initialization skipped: {e}")
    
    yield
    
    # Shutdown
    print("🛑 Shutting down ChatGPT Clone API...")

app = FastAPI(
    title="🤖 ChatGPT Clone API",
    description="A professional ChatGPT clone with RAG, weather integration, and advanced features",
    version="2.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan
)

# Custom exception handler
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "message": exc.detail,
                "type": "api_error",
                "code": exc.status_code
            }
        }
    )

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
)

# Include routers with prefixes
app.include_router(auth.router, prefix="/api", tags=["Authentication"])
app.include_router(chat.router, prefix="/api", tags=["Chat"])
app.include_router(knowledge.router, prefix="/api", tags=["Knowledge"])

# Health check endpoint
@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "service": "chatgpt-clone-api",
        "version": "2.0.0"
    }

# System status endpoint
@app.get("/api/system/status")
async def system_status(db: Session = Depends(get_db)):
    """Comprehensive system status check"""
    import requests
    
    status_info = {
        "database": {"status": "disconnected", "message": ""},
        "openai": {"status": "unknown", "message": ""},
        "weather_api": {"status": "unknown", "message": ""},
        "environment": os.getenv("ENVIRONMENT", "development")
    }
    
    # Check database
    try:
        db.execute("SELECT 1")
        status_info["database"] = {
            "status": "connected",
            "message": "Database connection established"
        }
    except Exception as e:
        status_info["database"] = {
            "status": "disconnected",
            "message": str(e)
        }
    
    # Check OpenAI
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key and openai_key.startswith("sk-"):
        try:
            from openai import OpenAI
            client = OpenAI(api_key=openai_key)
            # Simple test without listing all models
            test_response = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": "test"}],
                max_tokens=5
            )
            status_info["openai"] = {
                "status": "connected",
                "message": "OpenAI API is working",
                "model": "gpt-3.5-turbo"
            }
        except Exception as e:
            status_info["openai"] = {
                "status": "error",
                "message": str(e)[:100]  # Truncate long error messages
            }
    else:
        status_info["openai"] = {
            "status": "not_configured",
            "message": "OpenAI API key not found"
        }
    
    # Check Weather API
    weather_key = os.getenv("OPENWEATHER_API_KEY")
    if weather_key and weather_key != "your-openweather-api-key":
        try:
            test_url = f"http://api.openweathermap.org/data/2.5/weather?q=London&appid={weather_key}"
            response = requests.get(test_url, timeout=5)
            if response.status_code == 200:
                status_info["weather_api"] = {
                    "status": "connected",
                    "message": "OpenWeatherMap API is working"
                }
            else:
                status_info["weather_api"] = {
                    "status": "error",
                    "message": f"API returned status {response.status_code}"
                }
        except Exception as e:
            status_info["weather_api"] = {
                "status": "error",
                "message": str(e)
            }
    else:
        status_info["weather_api"] = {
            "status": "not_configured",
            "message": "OpenWeatherMap API key not found"
        }
    
    return status_info

# Root endpoint
@app.get("/")
async def root():
    return {
        "message": "🤖 Welcome to ChatGPT Clone API",
        "version": "2.0.0",
        "documentation": {
            "swagger": "/api/docs",
            "redoc": "/api/redoc",
            "openapi": "/api/openapi.json"
        },
        "endpoints": {
            "health": "/api/health",
            "status": "/api/system/status",
            "auth": "/api/auth/",
            "chat": "/api/chat/"
        },
        "features": [
            "AI-powered conversations",
            "RAG with topic-based knowledge",
            "Real-time weather integration",
            "User authentication & sessions",
            "Vector similarity search",
            "Persistent chat history"
        ]
    }

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=os.getenv("DEBUG", "False").lower() == "true",
        log_level="info",
        access_log=True
    )
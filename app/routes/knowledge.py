from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from langchain.schema import Document

from .. import schemas
from ..database import get_db
from ..auth import get_current_active_user
from ..embeddings import EmbeddingManager

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

@router.post("/add")
async def add_knowledge(
    knowledge: schemas.KnowledgeCreate,  # <-- updated here
    current_user: schemas.UserResponse = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    embedding_manager = EmbeddingManager(db)
    
    document = Document(
        page_content=knowledge.content,
        metadata=getattr(knowledge, "metadata", {})  # safely handle missing metadata
    )
    
    success = embedding_manager.add_knowledge(knowledge.topic, [document])
    
    if success:
        return {"message": f"Knowledge added to {knowledge.topic} topic"}
    else:
        raise HTTPException(status_code=500, detail="Failed to add knowledge")

@router.post("/initialize-sample")
async def initialize_sample_knowledge(
    current_user: schemas.UserResponse = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    embedding_manager = EmbeddingManager(db)
    embedding_manager.add_sample_knowledge()
    
    return {"message": "Sample knowledge initialized for all topics"}

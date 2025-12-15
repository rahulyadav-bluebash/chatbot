import os
import json
import numpy as np
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv
from openai import OpenAI
import logging
from sqlalchemy.orm import Session
import chromadb
import chromadb.utils.embedding_functions as embedding_functions

from . import models, schemas

load_dotenv()

logger = logging.getLogger(__name__)

class EmbeddingManager:
    def __init__(self, db_session: Optional[Session] = None):
        self.db = db_session
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
        # Initialize ChromaDB with the new API
        try:
            # Create persistent client
            self.chroma_client = chromadb.PersistentClient(path="./chroma_db")
            logger.info("✅ ChromaDB initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB: {e}")
            # Fallback to in-memory client
            self.chroma_client = chromadb.EphemeralClient()
            logger.info("Using in-memory ChromaDB")
        
        # Create or get collections for each topic
        self.collections = {}
        self._initialize_collections()
        
        # Sample knowledge base (simplified for now)
        self.sample_knowledge = {
            "sport": [
                "Cricket is the most popular sport in India, with the Indian Premier League (IPL) being the most-watched cricket league globally.",
                "Lionel Messi won the 2022 FIFA World Cup with Argentina and has 8 Ballon d'Or awards, the most by any player.",
                "The NBA (National Basketball Association) has 30 teams, with the Boston Celtics and Los Angeles Lakers tied for most championships (17 each)."
            ],
            "science": [
                "Quantum computing uses qubits that can exist in multiple states simultaneously, enabling exponential processing power for certain problems.",
                "CRISPR-Cas9 is a revolutionary gene-editing technology that allows precise modification of DNA sequences in living organisms.",
                "The James Webb Space Telescope, launched in 2021, can observe the universe in infrared, revealing the first galaxies formed after the Big Bang."
            ],
            "history": [
                "The Indus Valley Civilization (3300–1300 BCE) was one of the world's earliest urban civilizations, with advanced city planning and sanitation systems.",
                "The Mughal Empire (1526–1857) left a lasting architectural legacy in India, including the Taj Mahal, Red Fort, and Fatehpur Sikri.",
                "India's independence movement led by Mahatma Gandhi used non-violent civil disobedience, achieving independence from British rule in 1947."
            ],
            "general": [
                "Machine learning is a subset of artificial intelligence that enables systems to learn and improve from experience without being explicitly programmed.",
                "Python is a popular programming language for data science and machine learning due to its simplicity and extensive libraries.",
                "Cloud computing allows access to computing resources over the internet, enabling scalable and flexible solutions."
            ]
        }
    
    def _initialize_collections(self):
        """Initialize ChromaDB collections for each topic"""
        topics = ["sport", "science", "history", "general"]
        
        for topic in topics:
            try:
                # Get or create collection with the new API
                collection = self.chroma_client.get_or_create_collection(
                    name=f"knowledge_{topic}",
                    metadata={"topic": topic, "version": "1.0"}
                )
                self.collections[topic] = collection
                logger.info(f"Initialized collection for topic: {topic}")
            except Exception as e:
                logger.error(f"Failed to initialize collection for {topic}: {e}")
                # Create fallback
                self.collections[topic] = None
    
    def create_embedding(self, text: str) -> List[float]:
        """Create embedding for text using OpenAI"""
        try:
            response = self.client.embeddings.create(
                model="text-embedding-ada-002",
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Embedding creation failed: {e}")
            # Return a dummy embedding as fallback
            return [0.0] * 1536  # OpenAI embedding dimension
    
    def add_knowledge(self, topic: str, content: str, metadata: Optional[Dict] = None) -> bool:
        """Add knowledge to a topic"""
        try:
            embedding = self.create_embedding(content)
            
            # Store in ChromaDB
            if topic in self.collections and self.collections[topic]:
                collection = self.collections[topic]
                
                # Generate unique ID
                doc_id = f"doc_{topic}_{len(collection.get()['ids'])}"
                
                # Add to collection
                collection.add(
                    documents=[content],
                    embeddings=[embedding],
                    metadatas=[metadata or {}],
                    ids=[doc_id]
                )
                logger.info(f"Added knowledge to ChromaDB collection: {topic}")
            
            # Also store in database if available
            if self.db:
                try:
                    db_knowledge = models.TopicKnowledge(
                        topic=topic,
                        content=content,
                        embedding=json.dumps(embedding),
                        meta_info=metadata or {}
                    )
                    self.db.add(db_knowledge)
                    self.db.commit()
                    logger.info(f"Added knowledge to database: {topic}")
                except Exception as db_error:
                    logger.error(f"Database error: {db_error}")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to add knowledge: {e}")
            return False
    
    def get_relevant_context(self, topic: str, query: str, n_results: int = 3) -> str:
        """Get relevant context for RAG"""
        try:
            if topic not in self.collections or not self.collections[topic]:
                return ""
            
            collection = self.collections[topic]
            
            # Get query embedding
            query_embedding = self.create_embedding(query)
            
            # Query ChromaDB
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=n_results
            )
            
            if results and results['documents'] and len(results['documents']) > 0:
                contexts = []
                for doc in results['documents'][0]:
                    if doc:
                        contexts.append(f"• {doc}")
                
                if contexts:
                    return "\n".join(contexts)
            
        except Exception as e:
            logger.error(f"Failed to get context: {e}")
        
        return ""
    
    def add_sample_knowledge(self):
        """Add comprehensive sample knowledge to all topics"""
        total_added = 0
        
        for topic, knowledge_list in self.sample_knowledge.items():
            for content in knowledge_list:
                metadata = {
                    "source": "sample",
                    "category": "general",
                    "topic": topic
                }
                if self.add_knowledge(topic, content, metadata):
                    total_added += 1
        
        logger.info(f"✅ Added {total_added} sample knowledge documents")
        return total_added
    
    def cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Calculate cosine similarity between two vectors"""
        if not vec1 or not vec2 or len(vec1) != len(vec2):
            return 0.0
        
        vec1 = np.array(vec1)
        vec2 = np.array(vec2)
        
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return float(dot_product / (norm1 * norm2))
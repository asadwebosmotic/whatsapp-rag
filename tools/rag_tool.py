"""
RAG Search Tool with Qdrant Integration
Searches hospital documents using Qdrant vector database.
"""
import os
import logging
from typing import Dict, Any, List
from qdrant_client import QdrantClient
from qdrant_client.http.models import Filter, FieldCondition, MatchValue
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv
import sys

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()
logger = logging.getLogger(__name__)

# Qdrant Configuration
QDRANT_HOST = os.getenv('QDRANT_HOST', 'localhost')
QDRANT_PORT = int(os.getenv('QDRANT_PORT', 6333))
COLLECTION_NAME = "whatsapp_bot"

# Initialize clients
try:
    qdrant_client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
    embed_model = SentenceTransformer("intfloat/e5-base-v2")
    logger.info("RAG tool initialized successfully")
except Exception as e:
    logger.error(f"Error initializing RAG tool: {e}")
    qdrant_client = None
    embed_model = None

def search_hospital_documents(
    query: str,
    top_k: int = 5,
    score_threshold: float = 0.7
) -> Dict[str, Any]:
    """
    Search hospital documents using RAG (Retrieval-Augmented Generation).
    
    Args:
        query: User's question or search query
        top_k: Number of top results to return (default: 3)
        score_threshold: Minimum relevance score (0-1, default: 0.7)
    
    Returns:
        Dict with search results and formatted context
    """
    try:
        if not qdrant_client or not embed_model:
            return {
                "success": False,
                "message": "RAG system is not properly configured",
                "results": [],
                "context": ""
            }
        
        # Check if collection exists
        try:
            collections = qdrant_client.get_collections()
            collection_exists = any(col.name == COLLECTION_NAME for col in collections.collections)
            
            if not collection_exists:
                return {
                    "success": False,
                    "message": "No hospital documents have been uploaded yet. Please upload documents first.",
                    "results": [],
                    "context": ""
                }
        except Exception as e:
            logger.error(f"Error checking collection: {e}")
            return {
                "success": False,
                "message": "Error accessing document database",
                "results": [],
                "context": ""
            }
        
        # Generate embedding for the query
        query_vector = embed_model.encode(query).tolist()
        
        # Search in Qdrant
        search_results = qdrant_client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            limit=top_k,
            score_threshold=score_threshold
        )
        
        if not search_results.points:
            return {
                "success": True,
                "message": "No relevant information found in hospital documents for this query.",
                "results": [],
                "context": ""
            }
        
        # Format results
        formatted_results = []
        context_parts = []
        
        for idx, point in enumerate(search_results.points, 1):
            payload = point.payload
            score = point.score
            
            result = {
                "rank": idx,
                "text": payload.get("text", ""),
                "source": payload.get("source", "unknown"),
                "page": payload.get("page", "N/A"),
                "score": round(score, 3)
            }
            formatted_results.append(result)
            
            # Build context string
            context_parts.append(
                f"[Source: {result['source']} (Page {result['page']}, Relevance: {result['score']})]:\n{result['text']}"
            )
        
        context = "\n\n".join(context_parts)
        
        logger.info(f"RAG search completed: {len(formatted_results)} results for query: {query}")
        
        return {
            "success": True,
            "message": f"Found {len(formatted_results)} relevant document(s)",
            "results": formatted_results,
            "context": context,
            "query": query
        }
    
    except Exception as e:
        logger.error(f"Error in RAG search: {e}")
        return {
            "success": False,
            "message": f"Error searching documents: {str(e)}",
            "results": [],
            "context": ""
        }

# Gemini Function Declaration
RAG_FUNCTION_DECLARATION = {
    "name": "search_hospital_documents",
    "description": "Search hospital documents and policies to answer questions about hospital information, visiting hours, facilities, procedures, or any other hospital-related information. Use this when the user asks about hospital policies, guidelines, or general information that might be in uploaded documents.",
    "parameters": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The user's question or search query about hospital information"
            },
            "top_k": {
                "type": "integer",
                "description": "Number of top results to return (default: 3)",
                "default": 3
            },
            "score_threshold": {
                "type": "number",
                "description": "Minimum relevance score from 0 to 1 (default: 0.7)",
                "default": 0.7
            }
        },
        "required": ["query"]
    }
}

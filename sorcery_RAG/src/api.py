"""FastAPI application for Sorcery RAG system"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from src.rag_chain import RAGChain
from src import config
import logging

# Configure logging
logging.basicConfig(level=config.LOG_LEVEL)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Sorcery RAG Assistant",
    description="RAG-powered assistant for Sorcery: The Contested Realm card game",
    version="0.1.0",
)

# Global RAG chain instance
rag_chain = None


class QueryRequest(BaseModel):
    """Request model for game queries"""

    question: str


class QueryResponse(BaseModel):
    """Response model for game queries"""

    question: str
    answer: str
    sources: list


@app.on_event("startup")
async def startup_event():
    """Initialize RAG chain on startup"""
    global rag_chain
    try:
        logger.info("Initializing RAG chain...")
        rag_chain = RAGChain()
        logger.info("RAG chain initialized successfully")
    except Exception as e:
        logger.error(f"Error initializing RAG chain: {e}")
        raise


@app.get("/")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Sorcery RAG Assistant",
        "version": "0.1.0",
    }


@app.post("/query", response_model=QueryResponse)
async def query_game(request: QueryRequest):
    """
    Query the RAG system about Sorcery game rules and cards

    Args:
        request: QueryRequest with question field

    Returns:
        QueryResponse with answer and source documents
    """
    if not rag_chain:
        raise HTTPException(
            status_code=503,
            detail="RAG system not initialized",
        )

    try:
        logger.info(f"Processing query: {request.question}")
        result = rag_chain.query(request.question)
        return QueryResponse(**result)
    except Exception as e:
        logger.error(f"Error processing query: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error processing query: {str(e)}",
        )


@app.get("/docs")
async def get_docs():
    """API documentation endpoint"""
    return {
        "title": "Sorcery RAG Assistant API",
        "endpoints": [
            {
                "path": "/",
                "method": "GET",
                "description": "Health check",
            },
            {
                "path": "/query",
                "method": "POST",
                "description": "Query about game rules and cards",
            },
        ],
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=config.API_HOST,
        port=config.API_PORT,
    )

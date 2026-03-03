"""Embedding service for text vectorization"""

from langchain_community.embeddings import HuggingFaceEmbeddings
from src import config


class EmbeddingService:
    """Service for generating text embeddings"""

    def __init__(self):
        """Initialize embedding model"""
        self.embeddings = HuggingFaceEmbeddings(
            model_name=config.EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
        )

    def embed_text(self, text: str) -> list[float]:
        """
        Generate embedding for a single text

        Args:
            text: Text to embed

        Returns:
            Vector embedding as list of floats
        """
        return self.embeddings.embed_query(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """
        Generate embeddings for multiple texts

        Args:
            texts: List of texts to embed

        Returns:
            List of vector embeddings
        """
        return self.embeddings.embed_documents(texts)

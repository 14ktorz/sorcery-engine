"""Vector store management using ChromaDB"""

from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain.schema import Document
from src import config
from pathlib import Path


class VectorStore:
    """Manages ChromaDB vector store for RAG"""

    def __init__(self):
        """Initialize vector store"""
        self.embeddings = HuggingFaceEmbeddings(
            model_name=config.EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
        )
        self.store = Chroma(
            persist_directory=config.CHROMA_PERSIST_DIR,
            embedding_function=self.embeddings,
        )

    def add_documents(self, documents: list[Document]) -> None:
        """
        Add documents to vector store

        Args:
            documents: List of Document objects to add
        """
        if documents:
            self.store.add_documents(documents)
            self.store.persist()

    def similarity_search(
        self, query: str, k: int = 4
    ) -> list[tuple[Document, float]]:
        """
        Search for similar documents

        Args:
            query: Search query
            k: Number of results to return

        Returns:
            List of (Document, similarity_score) tuples
        """
        return self.store.similarity_search_with_score(query, k=k)

    def get_retriever(self, k: int = 4):
        """
        Get a retriever for use in RAG chain

        Args:
            k: Number of documents to retrieve

        Returns:
            Retriever object
        """
        return self.store.as_retriever(
            search_kwargs={"k": k},
        )

    def clear(self) -> None:
        """Clear all documents from vector store"""
        # This is a workaround as ChromaDB doesn't have direct clear method
        import shutil

        if Path(config.CHROMA_PERSIST_DIR).exists():
            shutil.rmtree(config.CHROMA_PERSIST_DIR)
            Path(config.CHROMA_PERSIST_DIR).mkdir(parents=True, exist_ok=True)

        # Reinitialize store
        self.store = Chroma(
            persist_directory=config.CHROMA_PERSIST_DIR,
            embedding_function=self.embeddings,
        )

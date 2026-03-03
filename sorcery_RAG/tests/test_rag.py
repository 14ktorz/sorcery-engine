"""Test suite for RAG system"""

import pytest
from src.embeddings import EmbeddingService
from src.vector_store import VectorStore
from langchain.schema import Document


def test_embedding_service():
    """Test embedding service initialization"""
    service = EmbeddingService()
    assert service.embeddings is not None


def test_embed_text():
    """Test single text embedding"""
    service = EmbeddingService()
    text = "What are the five colors of mana?"
    embedding = service.embed_text(text)
    assert isinstance(embedding, list)
    assert len(embedding) > 0
    assert all(isinstance(x, float) for x in embedding)


def test_embed_documents():
    """Test multiple documents embedding"""
    service = EmbeddingService()
    texts = [
        "Red mana represents chaos and fire",
        "Blue mana represents control and water",
        "Green mana represents growth and nature",
    ]
    embeddings = service.embed_documents(texts)
    assert len(embeddings) == len(texts)
    assert all(isinstance(e, list) for e in embeddings)


def test_vector_store_initialization():
    """Test vector store initialization"""
    vector_store = VectorStore()
    assert vector_store.store is not None
    assert vector_store.embeddings is not None


def test_add_documents():
    """Test adding documents to vector store"""
    vector_store = VectorStore()
    
    # Clear any existing data
    vector_store.clear()
    
    documents = [
        Document(
            page_content="Sorcery is a card game",
            metadata={"source": "test", "type": "overview"},
        ),
        Document(
            page_content="Players start with 20 life",
            metadata={"source": "test", "type": "rules"},
        ),
    ]
    
    vector_store.add_documents(documents)
    assert vector_store is not None


@pytest.fixture
def populated_vector_store():
    """Fixture for vector store with test documents"""
    store = VectorStore()
    store.clear()
    
    documents = [
        Document(
            page_content="Red mana is used for aggressive spells and fire magic",
            metadata={"color": "red", "type": "mana"},
        ),
        Document(
            page_content="Blue mana is used for control and water magic",
            metadata={"color": "blue", "type": "mana"},
        ),
    ]
    
    store.add_documents(documents)
    return store


def test_similarity_search(populated_vector_store):
    """Test similarity search functionality"""
    results = populated_vector_store.similarity_search("red fire aggressive", k=1)
    assert len(results) > 0
    assert results[0][0].page_content is not None


def test_retriever(populated_vector_store):
    """Test retriever creation"""
    retriever = populated_vector_store.get_retriever(k=2)
    assert retriever is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

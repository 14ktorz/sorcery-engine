# Sorcery RAG Project - Copilot Instructions

## Project Overview
This is a Retrieval Augmented Generation (RAG) system for Sorcery: The Contested Realm card game. It uses LangChain, OpenAI, and ChromaDB to create an intelligent assistant that understands and teaches the game's rules, cards, and strategies.

## Tech Stack
- **LLM**: OpenAI GPT models
- **RAG Framework**: LangChain
- **Vector Database**: ChromaDB
- **Embeddings**: Sentence Transformers
- **API**: FastAPI
- **Testing**: Pytest

## Project Structure
```
sorcery_RAG/
├── src/
│   ├── __init__.py
│   ├── config.py           # Configuration management
│   ├── embeddings.py       # Embedding service
│   ├── vector_store.py     # Vector database operations
│   ├── rag_chain.py        # RAG chain implementation
│   ├── game_data.py        # Game data management
│   └── api.py              # FastAPI endpoints
├── data/
│   ├── cards/              # Card definitions
│   ├── rules/              # Game rules documentation
│   └── knowledge_base.py   # Processed knowledge base
├── notebooks/
│   └── exploration.ipynb   # Data exploration and testing
├── tests/
│   └── test_rag.py         # Unit and integration tests
├── requirements.txt
├── README.md
└── .env.example
```

## Setup Instructions
1. Create and activate Python virtual environment
2. Install dependencies: `pip install -r requirements.txt`
3. Configure OpenAI API key in .env file
4. Initialize vector database with game knowledge base
5. Run tests to verify setup
6. Start API server for deployment

## Key Features to Implement
- Card lookup and descriptions
- Rules explanation and clarification
- Deck building suggestions
- Strategy coaching
- Game mechanics Q&A

## Development Guidelines
- Use environment variables for API keys
- Follow PEP 8 style guidelines
- Write unit tests for each module
- Document all public functions
- Use type hints in Python code

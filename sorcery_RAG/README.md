# Sorcery: The Contested Realm - RAG Assistant

An intelligent Retrieval Augmented Generation (RAG) system for Sorcery: The Contested Realm card game. This system helps players understand game rules, cards, strategies, and mechanics through conversational AI.

## Features

- **Card Lookup**: Find detailed information about cards, mechanics, and effects
- **Rules Engine**: Get explanations about game rules and mechanics
- **Strategy Tips**: Receive deck-building and strategic advice
- **Interactive Q&A**: Ask questions about the game in natural language
- **Knowledge Base**: Comprehensive database of game information indexed in vector store

## Quick Start

### Prerequisites
- Python 3.9+
- OpenAI API key

### Installation

1. Clone the repository
```bash
cd sorcery_RAG
```

2. Create virtual environment
```bash
python -m venv venv
source venv/Scripts/activate  # On Windows
```

3. Install dependencies
```bash
pip install -r requirements.txt
```

4. Configure environment
```bash
cp .env.example .env
# Edit .env and add your OpenAI API key
```

5. Initialize the system
```bash
python src/game_data.py
```

### Running the API Server

```bash
python -m uvicorn src.api:app --reload
```

The API will be available at `http://localhost:8000`

### Running Tests

```bash
pytest tests/
```

## Project Structure

```
sorcery_RAG/
├── src/                    # Source code
│   ├── config.py          # Configuration
│   ├── embeddings.py      # Embedding models
│   ├── vector_store.py    # Vector database
│   ├── rag_chain.py       # RAG implementation
│   ├── game_data.py       # Game knowledge
│   └── api.py             # FastAPI application
├── data/                   # Knowledge base data
│   ├── cards/             # Card definitions
│   └── rules/             # Game rules
├── notebooks/              # Jupyter notebooks for exploration
├── tests/                  # Test suite
├── requirements.txt       # Python dependencies
└── README.md             # This file
```

## API Endpoints

- `GET /` - Health check
- `POST /query` - Send a question about the game
- `GET /card/{card_name}` - Look up a specific card
- `POST /docs` - API documentation

## Environment Variables

Create a `.env` file in the root directory:

```
OPENAI_API_KEY=your-key-here
CHROMA_PERSIST_DIR=./chroma_data
LOG_LEVEL=INFO
```

## Development

### Adding New Cards

Add card data to `data/cards/` and run:
```bash
python src/game_data.py --update-cards
```

### Testing

Run the test suite:
```bash
pytest tests/ -v
```

### Logging

Configure logging in `src/config.py`

## Architecture

### RAG System Flow

1. **Ingestion**: Game knowledge base documents are processed
2. **Embedding**: Text is converted to vector embeddings
3. **Storage**: Embeddings stored in ChromaDB vector database
4. **Retrieval**: User queries retrieve relevant documents
5. **Generation**: LLM generates answers using retrieved context
6. **Response**: Answer returned to user

### Components

- **Vector Store**: ChromaDB for efficient similarity search
- **Embeddings**: Sentence Transformers for semantic understanding
- **LLM Chain**: LangChain orchestrates RAG workflow
- **API**: FastAPI serves the system as REST endpoints

## Troubleshooting

### ImportError with langchain
Ensure you've installed all dependencies:
```bash
pip install -r requirements.txt
```

### ChromaDB issues
Clear the vector store if experiencing issues:
```bash
rm -rf chroma_data/
python src/game_data.py  # Reinitialize
```

### OpenAI API errors
Verify your API key is set correctly in `.env`

## Contributing

1. Create a feature branch
2. Make your changes
3. Write tests for new functionality
4. Submit a pull request

## License

This project is created for educational purposes.

## References

- [Sorcery: The Contested Realm](https://www.sorceryccg.com/)
- [LangChain Documentation](https://python.langchain.com/)
- [ChromaDB Documentation](https://docs.trychroma.com/)

## Support

For issues or questions, please create an issue in the repository.

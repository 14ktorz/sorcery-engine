"""RAG chain implementation using LangChain"""

from langchain_openai import ChatOpenAI
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
from src.vector_store import VectorStore
from src import config


class RAGChain:
    """Retrieval Augmented Generation chain for Sorcery game queries"""

    def __init__(self):
        """Initialize RAG chain components"""
        self.vector_store = VectorStore()
        self.llm = ChatOpenAI(
            api_key=config.OPENAI_API_KEY,
            model_name=config.OPENAI_MODEL,
            temperature=0.7,
        )

        # Custom prompt template for game context
        self.prompt_template = PromptTemplate(
            input_variables=["context", "question"],
            template="""You are an expert assistant for Sorcery: The Contested Realm card game.
Use the following context about the game to answer the player's question accurately and helpfully.
If the information is not in the context, say you don't have that information and suggest alternative ways to help.

Context:
{context}

Question: {question}

Answer:""",
        )

        # Create RAG chain
        self.qa_chain = RetrievalQA.from_chain_type(
            llm=self.llm,
            chain_type="stuff",
            retriever=self.vector_store.get_retriever(k=4),
            return_source_documents=True,
        )

    def query(self, question: str) -> dict:
        """
        Query the RAG system with a question

        Args:
            question: Player's question about the game

        Returns:
            Dictionary with answer and source documents
        """
        result = self.qa_chain({"query": question})
        return {
            "question": question,
            "answer": result["result"],
            "sources": [
                {
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                }
                for doc in result["source_documents"]
            ],
        }

    def get_retriever(self):
        """Get the retriever for advanced use cases"""
        return self.vector_store.get_retriever()

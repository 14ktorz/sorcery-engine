"""Game data management and knowledge base initialization"""

from langchain.schema import Document
from src.vector_store import VectorStore


def create_sample_knowledge_base() -> list[Document]:
    """
    Create sample knowledge base documents for Sorcery: The Contested Realm

    Returns:
        List of Document objects with game information
    """
    documents = [
        Document(
            page_content="Sorcery: The Contested Realm is a fast-paced card game where players cast spells, "
            "summon creatures, and compete for dominance. The game features a unique mana system where "
            "different colors of mana provide different effects and abilities.",
            metadata={
                "source": "game_rules",
                "category": "overview",
                "title": "Game Overview",
            },
        ),
        Document(
            page_content="The five colors of mana in Sorcery are: Red (fire and chaos), Blue (water and control), "
            "Green (nature and growth), White (light and protection), and Black (shadow and corruption). "
            "Each color has distinct mechanics and playstyles.",
            metadata={
                "source": "game_rules",
                "category": "mana_system",
                "title": "Mana Colors",
            },
        ),
        Document(
            page_content="A player's turn consists of several phases: Beginning Phase, Main Phase 1, Combat Phase, "
            "Main Phase 2, and Ending Phase. During your main phases, you can play a land, cast spells, and activate abilities. "
            "During combat phase, you declare attackers and your opponent declares blockers.",
            metadata={
                "source": "game_rules",
                "category": "turn_structure",
                "title": "Turn Structure",
            },
        ),
        Document(
            page_content="Each player starts with 20 life total. You win when an opponent's life total reaches 0. "
            "Additionally, you can win by having your opponent draw from an empty deck or through special card effects. "
            "Combat damage and spell effects reduce a player's life total.",
            metadata={
                "source": "game_rules",
                "category": "winning_conditions",
                "title": "Winning the Game",
            },
        ),
        Document(
            page_content="Spells are the primary way to affect the game. Spells include sorceries (one-time effects played from hand), "
            "instants (can be played at any time, even during opponent's turn), enchantments (permanent effects), "
            "and artifacts (colorless cards with various effects). Each type has different strategic uses.",
            metadata={
                "source": "game_rules",
                "category": "spell_types",
                "title": "Types of Spells",
            },
        ),
    ]
    return documents


def initialize_knowledge_base():
    """Initialize vector store with game knowledge base"""
    print("Initializing knowledge base...")

    # Create vector store
    vector_store = VectorStore()

    # Create sample documents
    documents = create_sample_knowledge_base()

    # Add to vector store
    vector_store.add_documents(documents)

    print(f"Knowledge base initialized with {len(documents)} documents")


if __name__ == "__main__":
    initialize_knowledge_base()

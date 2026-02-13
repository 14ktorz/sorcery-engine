"""
Card Loader - Loads and manages real Sorcery cards from database
Handles deck building with proper rarity limits and element filtering
"""

import json
import re
import random
from typing import List, Dict, Optional, Literal, Set
from collections import defaultdict
from pathlib import Path

from models import Card, CardType, Thresholds, Rarity, Keyword

# ============================================================================
# KEYWORD PARSING (OFFLINE ONLY - Used during card load, NOT at runtime)
# ============================================================================

# Pre-compiled patterns for ONE-TIME parsing during load
_MOVEMENT_PATTERN = re.compile(r'movement \+(\d+)', re.IGNORECASE)
_RANGED_PATTERN = re.compile(r'ranged (\d+)', re.IGNORECASE)
_DEFENDER_GUARD_PATTERN = re.compile(r'\b(defender|guard)\b', re.IGNORECASE)

def _parse_keywords_at_load_time(card_text: Optional[str]) -> tuple[Set[Keyword], int, int]:
    """
    Parse keywords from card text during card loading.
    
    CRITICAL: This function is ONLY called during card load, never at runtime.
    It converts text → structured data once, avoiding runtime parsing.
    
    Args:
        card_text: The card's text field
    
    Returns:
        (keywords_set, ranged_value, movement_plus_value)
    """
    if not card_text:
        return (set(), 0, 0)
    
    keywords = set()
    text_lower = card_text.lower()
    
    # Movement keywords
    if 'airborne' in text_lower or re.search(r'\bflying\b', text_lower):
        keywords.add(Keyword.AIRBORNE)
    
    if 'burrowing' in text_lower:
        keywords.add(Keyword.BURROWING)
    
    if 'submerge' in text_lower:
        keywords.add(Keyword.SUBMERGE)
    
    if 'voidwalk' in text_lower:
        keywords.add(Keyword.VOIDWALK)
    
    # Movement +X
    movement_plus = 0
    movement_match = _MOVEMENT_PATTERN.search(text_lower)
    if movement_match:
        movement_plus = int(movement_match.group(1))
        keywords.add(Keyword.MOVEMENT_PLUS)
    
    # Combat keywords
    if 'strike first' in text_lower or 'strikes first' in text_lower:
        keywords.add(Keyword.STRIKE_FIRST)
    
    if 'lethal' in text_lower:
        keywords.add(Keyword.LETHAL)
    
    # Ranged X
    ranged = 0
    ranged_match = _RANGED_PATTERN.search(text_lower)
    if ranged_match:
        ranged = int(ranged_match.group(1))
        keywords.add(Keyword.RANGED)
    elif 'ranged' in text_lower:
        ranged = 1  # Default Ranged is Ranged 1
        keywords.add(Keyword.RANGED)
    
    # Status keywords
    if 'charge' in text_lower:
        keywords.add(Keyword.CHARGE)

    if _DEFENDER_GUARD_PATTERN.search(text_lower):
        keywords.add(Keyword.DEFENDER)
    
    if 'stealth' in text_lower:
        keywords.add(Keyword.STEALTH)
    
    if 'immobile' in text_lower or "can't move" in text_lower:
        keywords.add(Keyword.IMMOBILE)
    
    return (keywords, ranged, movement_plus)

# ============================================================================
# CARD DATABASE
# ============================================================================

# Database path (relative to src/)
DEFAULT_DB_PATH = Path(__file__).parent.parent / "data" / "cards_database.json"

class CardDatabase:
    """Manages the Sorcery cards database"""
    
    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            db_path = str(DEFAULT_DB_PATH)
        
        with open(db_path, 'r') as f:
            data = json.load(f)
            self.cards = data['cards']
        
        # Build indices for fast lookup
        self._by_type = defaultdict(list)
        self._by_element = defaultdict(list)
        self._by_name = {}
        
        for card_data in self.cards:
            card_type = card_data.get('type', 'Unknown')
            elements = card_data.get('elements', [])
            name = card_data['name']
            
            # Index by type
            self._by_type[card_type].append(card_data)
            
            # Index by element
            for elem in elements:
                self._by_element[elem].append(card_data)
            
            # Index by name (store all variants)
            if name not in self._by_name:
                self._by_name[name] = []
            self._by_name[name].append(card_data)
    
    def get_cards_by_type(self, card_type: str) -> List[Dict]:
        """Get all cards of a given type"""
        return self._by_type.get(card_type, [])
    
    def get_cards_by_element(self, element: str, card_type: Optional[str] = None) -> List[Dict]:
        """Get all cards with given element, optionally filtered by type"""
        cards = self._by_element.get(element, [])
        if card_type:
            cards = [c for c in cards if c.get('type') == card_type]
        return cards
    
    def get_avatars(self) -> List[Dict]:
        """Get all avatars"""
        return self.get_cards_by_type('Avatar')
    
    def get_sites_by_element(self, element: str) -> List[Dict]:
        """Get all sites with given element"""
        return self.get_cards_by_element(element, 'Site')
    
    def get_minions_by_element(self, element: str) -> List[Dict]:
        """Get all minions with given element"""
        return self.get_cards_by_element(element, 'Minion')

# ============================================================================
# CARD CONVERSION
# ============================================================================

def _parse_rarity(rarity_str: Optional[str]) -> Rarity:
    """Convert database rarity to enum"""
    if not rarity_str:
        return Rarity.UNIQUE  # Avatars don't have rarity
    
    rarity_map = {
        'Ordinary': Rarity.ORDINARY,
        'Exceptional': Rarity.EXCEPTIONAL,
        'Elite': Rarity.ELITE,
        'Unique': Rarity.UNIQUE
    }
    return rarity_map.get(rarity_str, Rarity.ORDINARY)

def _parse_card_type(type_str: str) -> CardType:
    """Convert database type to enum"""
    type_map = {
        'Avatar': CardType.AVATAR,
        'Site': CardType.SITE,
        'Minion': CardType.MINION,
        'Artifact': CardType.ARTIFACT,
        'Aura': CardType.AURA,
        'Magic': CardType.MAGIC
    }
    return type_map.get(type_str, CardType.MINION)

def _create_slug(name: str, expansion: str) -> str:
    """Create slug from name and expansion"""
    name_slug = name.lower().replace(' ', '_').replace("'", '').replace(',', '').replace('.', '')
    exp_slug = expansion.lower()[:3]
    return f"{exp_slug}-{name_slug}"

def db_card_to_engine_card(
    db_card: Dict,
    owner: Literal["p1", "p2"],
    instance_counter: int
) -> Card:
    """
    Convert database card format to engine Card format
    
    IMPORTANT: Keywords are parsed HERE during load, not at runtime.
    This ensures zero runtime text parsing overhead.
    
    Args:
        db_card: Card data from database
        owner: Which player owns this card
        instance_counter: Unique counter for instance_id
    
    Returns:
        Card object ready for the engine
    """
    # Extract basic info
    name = db_card['name']
    card_type = _parse_card_type(db_card['type'])
    rarity = _parse_rarity(db_card.get('rarity'))
    
    # Create thresholds
    thresholds = Thresholds(
        air=db_card.get('airThreshold', 0),
        earth=db_card.get('earthThreshold', 0),
        fire=db_card.get('fireThreshold', 0),
        water=db_card.get('waterThreshold', 0)
    )
    
    # Create slug
    expansion = db_card.get('expansion', {}).get('slug', 'unknown')
    slug = _create_slug(name, expansion)
    
    # Subtypes
    sub_types = ', '.join(db_card.get('subType', [])) if db_card.get('subType') else None
    
    # Create instance ID
    type_str = card_type.value.lower()
    instance_id = f"{owner}_{type_str}_{instance_counter}"
    
    # Parse keywords ONCE at load time
    card_text = db_card.get('rulesText')
    keywords, ranged_value, movement_plus_value = _parse_keywords_at_load_time(card_text)
    
    # Create card with structured keywords
    return Card(
        instance_id=instance_id,
        card_id=instance_counter,  # Using counter as card_id
        name=name,
        type=card_type,
        owner=owner,
        rarity=rarity,
        slug=slug,
        variant_id=instance_counter,
        cost=db_card.get('cost'),
        thresholds=thresholds,
        attack=db_card.get('attack'),
        defence=db_card.get('defense'),  # Note: DB uses 'defense', engine uses 'defence'
        sub_types=sub_types,
        text=card_text,  # Keep for human reference, never parsed at runtime
        keywords=keywords,  # STRUCTURED DATA - no runtime parsing needed
        ranged_value=ranged_value,
        movement_plus_value=movement_plus_value
    )

# ============================================================================
# DECK BUILDING
# ============================================================================

def build_mono_element_deck(
    element: Literal["fire", "water", "air", "earth"],
    owner: Literal["p1", "p2"],
    db: CardDatabase,
    num_sites: int = 30,
    num_spells: int = 60,
    seed: Optional[int] = None
) -> tuple[List[Card], List[Card]]:
    """
    Build a deck focused on one element with proper rarity limits
    
    Rarity limits (pg 26):
    - Ordinary: up to 4 copies
    - Exceptional: up to 3 copies
    - Elite: up to 2 copies
    - Unique: only 1 copy
    
    Args:
        element: 'fire', 'water', 'air', or 'earth'
        owner: 'p1' or 'p2'
        db: CardDatabase instance
        num_sites: Number of sites in atlas (default 30)
        num_spells: Number of spells in spellbook (default 60)
        seed: Random seed for reproducibility
    
    Returns:
        (atlas_cards, spellbook_cards)
    """
    if seed is not None:
        random.seed(seed)
    
    instance_counter = 0
    
    # Get available cards
    available_sites = db.get_sites_by_element(element)
    available_minions = db.get_minions_by_element(element)
    
    if not available_sites:
        raise ValueError(f"No sites found for element: {element}")
    if not available_minions:
        raise ValueError(f"No minions found for element: {element}")
    
    # Rarity limits (pg 26)
    rarity_limits = {
        'Ordinary': 4,
        'Exceptional': 3,
        'Elite': 2,
        'Unique': 1
    }
    
    # Build atlas with rarity enforcement
    atlas = []
    site_counts = defaultdict(int)  # Track copies of each card
    
    attempts = 0
    max_attempts = num_sites * 10
    
    while len(atlas) < num_sites and attempts < max_attempts:
        attempts += 1
        db_card = random.choice(available_sites)
        card_name = db_card['name']
        card_rarity = db_card.get('rarity', 'Ordinary')
        
        # Check rarity limit
        limit = rarity_limits.get(card_rarity, 4)
        if site_counts[card_name] < limit:
            card = db_card_to_engine_card(db_card, owner, instance_counter)
            instance_counter += 1
            atlas.append(card)
            site_counts[card_name] += 1
    
    if len(atlas) < num_sites:
        # Fallback: just fill with any available sites
        while len(atlas) < num_sites:
            db_card = random.choice(available_sites)
            card = db_card_to_engine_card(db_card, owner, instance_counter)
            instance_counter += 1
            atlas.append(card)
    
    # Build spellbook (minions only for now)
    spellbook = []
    minion_counts = defaultdict(int)
    
    attempts = 0
    while len(spellbook) < num_spells and attempts < max_attempts:
        attempts += 1
        db_card = random.choice(available_minions)
        card_name = db_card['name']
        card_rarity = db_card.get('rarity', 'Ordinary')
        
        limit = rarity_limits.get(card_rarity, 4)
        if minion_counts[card_name] < limit:
            card = db_card_to_engine_card(db_card, owner, instance_counter)
            instance_counter += 1
            spellbook.append(card)
            minion_counts[card_name] += 1
    
    if len(spellbook) < num_spells:
        # Fallback: fill with any available minions
        while len(spellbook) < num_spells:
            db_card = random.choice(available_minions)
            card = db_card_to_engine_card(db_card, owner, instance_counter)
            instance_counter += 1
            spellbook.append(card)
    
    return atlas, spellbook

def get_avatar_for_element(
    element: Literal["fire", "water", "air", "earth"],
    owner: Literal["p1", "p2"],
    db: CardDatabase,
    seed: Optional[int] = None
) -> tuple[Card, int]:
    """
    Get an avatar suitable for the element
    
    Returns:
        (avatar_card, starting_life)
    """
    if seed is not None:
        random.seed(seed)
    
    avatars = db.get_avatars()
    if not avatars:
        raise ValueError("No avatars found in database")
    
    # For now, just pick a random avatar
    # TODO: Could filter by element compatibility
    db_card = random.choice(avatars)
    card = db_card_to_engine_card(db_card, owner, 0)
    
    # Get starting life from database (default 30 if not present)
    life = db_card.get('life', 30)
    
    return card, life

# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================

# Global database instance (lazy loaded)
_db_instance = None

def get_card_db() -> CardDatabase:
    """Get global card database instance"""
    global _db_instance
    if _db_instance is None:
        _db_instance = CardDatabase()
    return _db_instance

def create_deck_for_element(
    element: Literal["fire", "water", "air", "earth"],
    owner: Literal["p1", "p2"],
    num_sites: int = 30,
    num_spells: int = 60,
    seed: Optional[int] = None
) -> tuple[Card, int, List[Card], List[Card]]:
    """
    Convenience function to create avatar + deck for an element
    
    Args:
        element: Element to build deck around
        owner: 'p1' or 'p2'
        num_sites: Number of sites (default 30)
        num_spells: Number of spells (default 60)
        seed: Random seed
    
    Returns:
        (avatar_card, avatar_life, atlas, spellbook)
    """
    db = get_card_db()
    
    avatar_card, avatar_life = get_avatar_for_element(element, owner, db, seed)
    atlas, spellbook = build_mono_element_deck(element, owner, db, num_sites, num_spells, seed)
    
    return avatar_card, avatar_life, atlas, spellbook

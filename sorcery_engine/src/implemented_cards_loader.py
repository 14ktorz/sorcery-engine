"""
Implemented Cards Loader - Uses ONLY implemented_cards.json

This loader ensures game_runner uses ONLY cards that are fully implemented.
NO fallback to cards_database.json allowed.
"""

import json
import random
from typing import List, Tuple, Literal
from pathlib import Path
from collections import defaultdict

import sys
sys.path.insert(0, str(Path(__file__).parent))

from models import Card, CardType, Rarity, Thresholds, Keyword

# Path to implemented cards
IMPLEMENTED_CARDS_PATH = Path(__file__).parent.parent / "data" / "implemented_cards.json"

def load_implemented_cards() -> dict:
    """Load implemented cards database"""
    with open(IMPLEMENTED_CARDS_PATH, 'r') as f:
        return json.load(f)

def _convert_card_data_to_instance(card_data: dict, owner: str, instance_id: str) -> Card:
    """
    Convert JSON card data to Card instance.
    NO TEXT PARSING - all data is already structured.
    """
    # Convert type
    type_map = {
        'Site': CardType.SITE,
        'Minion': CardType.MINION,
        'Magic': CardType.MAGIC,
        'Avatar': CardType.AVATAR,
        'Artifact': CardType.ARTIFACT,
        'Aura': CardType.AURA
    }
    card_type = type_map.get(card_data['type'], CardType.MINION)
    
    # Convert rarity
    rarity_map = {
        'Ordinary': Rarity.ORDINARY,
        'Exceptional': Rarity.EXCEPTIONAL,
        'Elite': Rarity.ELITE,
        'Unique': Rarity.UNIQUE
    }
    rarity = rarity_map.get(card_data.get('rarity', 'Ordinary'), Rarity.ORDINARY)
    
    # Convert thresholds
    thresholds = Thresholds(
        air=card_data.get('air_threshold', 0),
        earth=card_data.get('earth_threshold', 0),
        fire=card_data.get('fire_threshold', 0),
        water=card_data.get('water_threshold', 0)
    )
    
    # Convert static_effects → Keyword enum set.
    # static_effects holds passive, always-on abilities (airborne, lethal, ranged, …).
    # Triggered abilities (genesis, deathrite, charge) are expressed in triggered_effects
    # and derived below so the rest of the engine can still use Keyword checks.
    _STATIC_KW_MAP = {
        'airborne':    Keyword.AIRBORNE,
        'burrowing':   Keyword.BURROWING,
        'submerge':    Keyword.SUBMERGE,
        'voidwalk':    Keyword.VOIDWALK,
        'strike_first': Keyword.STRIKE_FIRST,
        'lethal':      Keyword.LETHAL,
        'ranged':      Keyword.RANGED,
        'lance':       Keyword.LANCE,
        'spellcaster':         Keyword.SPELLCASTER,
        'air_spellcaster':     Keyword.AIR_SPELLCASTER,
        'earth_spellcaster':   Keyword.EARTH_SPELLCASTER,
        'fire_spellcaster':    Keyword.FIRE_SPELLCASTER,
        'water_spellcaster':   Keyword.WATER_SPELLCASTER,
        'ward':        Keyword.WARD,
        'stealth':     Keyword.STEALTH,
        'immobile':    Keyword.IMMOBILE,
        'moves_freely': Keyword.MOVES_FREELY,
        'landbound':   Keyword.LANDBOUND,
        'waterbound':  Keyword.WATERBOUND,
        'cannot_move_to_defend': Keyword.CANNOT_MOVE_TO_DEFEND,
    }
    keywords = set()
    static_abilities = []
    for s in card_data.get('static_effects', []):
        if isinstance(s, dict):
            static_abilities.append(s)
            continue
        kw = _STATIC_KW_MAP.get(s)
        if kw is not None:
            keywords.add(kw)
        else:
            print(f"Warning: Unknown static_effect '{s}' in {card_data['name']}")

    card = Card(
        instance_id=instance_id,
        card_id=card_data.get('card_id', 0),
        name=card_data['name'],
        type=card_type,
        owner=owner,
        rarity=rarity,
        slug=card_data.get('slug', card_data['name'].lower().replace(' ', '-')),
        variant_id=1,
        cost=card_data.get('cost'),
        thresholds=thresholds,
        attack=card_data.get('attack'),
        defence=card_data.get('defence'),
        sub_types=", ".join(card_data.get('sub_types', [])),
        keywords=keywords,
        static_abilities=static_abilities,
        ranged_value=card_data.get('ranged_value', 0),
        movement_plus_value=card_data.get('movement_plus_value', 0),
        bearer_effects=card_data.get('bearer_effects', []),
        text=card_data.get('text', ''),
        triggered_effects=card_data.get('triggered_effects', []),
        targeting_info=card_data.get('targeting_info', {}),
        activated_abilities=card_data.get('activated_abilities', []),
        is_token=card_data.get('is_token', False),
        footprint=[(x, y) for x, y in card_data.get('footprint', [])],
    )

    return card


# ---------------------------------------------------------------------------
# Token creation
# ---------------------------------------------------------------------------

# Cache: token_name -> card_data dict from implemented_cards.json
_TOKEN_TEMPLATES: dict[str, dict] = {}

def _load_token_templates() -> None:
    """Load token templates from implemented_cards.json (cached)."""
    if _TOKEN_TEMPLATES:
        return
    data = load_implemented_cards()
    for card_data in data['cards']:
        if card_data.get('is_token', False):
            _TOKEN_TEMPLATES[card_data['name']] = card_data


def create_token_card(token_name: str, owner: str, instance_id: str) -> Card:
    """Create a token Card instance from its template in implemented_cards.json.

    The returned card has ``is_token=True`` and is ready for board placement.
    Raises ``ValueError`` if no token template with *token_name* exists.
    """
    _load_token_templates()
    template = _TOKEN_TEMPLATES.get(token_name)
    if template is None:
        raise ValueError(f"No token template found for '{token_name}' in implemented_cards.json")
    return _convert_card_data_to_instance(template, owner, instance_id)

def create_implemented_deck(
    element: Literal['air', 'earth', 'fire', 'water'],
    owner: Literal['p1', 'p2'],
    seed: int = None,
    avatar_name: str | None = None,
) -> Tuple[Card, int, List[Card], List[Card]]:
    """
    Create deck using ONLY implemented cards.

    Args:
        avatar_name: Optional avatar name (e.g. "Necromancer"). Defaults to first found.

    Returns:
        (avatar, starting_life, atlas, spellbook)
    """
    if seed is not None:
        random.seed(seed)

    data = load_implemented_cards()
    all_cards = data['cards']

    # === AVATAR ===
    if avatar_name:
        avatar_data = next(
            (c for c in all_cards if c['type'] == 'Avatar' and c['name'] == avatar_name),
            None,
        )
        if avatar_data is None:
            raise ValueError(f"Avatar '{avatar_name}' not found in implemented_cards.json")
    else:
        avatar_data = next((c for c in all_cards if c['type'] == 'Avatar'), None)
        if avatar_data is None:
            raise ValueError("No Avatar found in implemented_cards.json")
    avatar = _convert_card_data_to_instance(avatar_data, owner, f"{owner}_avatar_0")
    starting_life = avatar_data.get('life', 20)

    
    # Filter out token cards — they are created dynamically, never put in decks
    all_cards = [c for c in all_cards if not c.get('is_token', False)]

    # === ATLAS (Sites) ===
    # Get sites for this element
    element_sites = [
        c for c in all_cards
        if c['type'] == 'Site' and element in c.get('elements', [])
    ]
    
    if not element_sites:
        raise ValueError(f"No sites found for element: {element}")
    
    # Build atlas with 30 sites
    atlas = []
    instance_counter = 1
    
    # Prefer mono-element sites first
    mono_sites = [s for s in element_sites if len(s.get('elements', [])) == 1]
    dual_sites = [s for s in element_sites if len(s.get('elements', [])) == 2]
    
    # Add variety: mix of mono and dual
    site_pool = []
    if mono_sites:
        site_pool.extend(mono_sites * 3)  # More mono sites
    if dual_sites:
        site_pool.extend(dual_sites * 2)  # Some dual sites
    
    if not site_pool:
        site_pool = element_sites
    
    site_counts = defaultdict(int)
    site_rarity_limits = {
        'Ordinary': 4,
        'Exceptional': 3,
        'Elite': 2,
        'Unique': 1
    }
    attempts = 0
    while len(atlas) < 30 and attempts < 2000:
        attempts += 1
        site_data = random.choice(site_pool)
        site_name = site_data['name']
        site_rarity = site_data.get('rarity', 'Ordinary')
        limit = site_rarity_limits.get(site_rarity, 4)
        if site_counts[site_name] >= limit:
            continue
        site = _convert_card_data_to_instance(
            site_data, 
            owner, 
            f"{owner}_site_{instance_counter}"
        )
        instance_counter += 1
        atlas.append(site)
        site_counts[site_name] += 1
    # Fallback: fill remaining if not enough variety (still respect Unique limit)
    fallback_attempts = 0
    while len(atlas) < 30 and fallback_attempts < 2000:
        fallback_attempts += 1
        site_data = random.choice(site_pool)
        site_name = site_data['name']
        site_rarity = site_data.get('rarity', 'Ordinary')
        if site_rarity == 'Unique' and site_counts[site_name] >= 1:
            continue
        site = _convert_card_data_to_instance(
            site_data, owner, f"{owner}_site_{instance_counter}"
        )
        instance_counter += 1
        atlas.append(site)
        site_counts[site_name] += 1
    
    # === SPELLBOOK (Minions + Magic Spells + Artifacts) ===
    # Get minions for this element
    element_minions = [
        c for c in all_cards
        if c['type'] == 'Minion' and element in c.get('elements', [])
    ]
    
    if not element_minions:
        raise ValueError(f"No minions found for element: {element}")
    
    # Get magic spells for this element
    element_magics = [
        c for c in all_cards
        if c['type'] == 'Magic' and element in c.get('elements', [])
    ]

    # Get neutral artifacts (no element restriction) — go into every deck
    neutral_artifacts = [
        c for c in all_cards
        if c['type'] == 'Artifact' and not c.get('elements')
    ]

    # Build spellbook with 60 cards (minimum deck size)
    # Rulebook pg 7-8: spellbook contains minions, magics, artifacts, auras
    # Strategy: mostly minions, with magic spells and artifacts mixed in
    spellbook = []
    card_counts = defaultdict(int)
    rarity_limits = {
        'Ordinary': 4,
        'Exceptional': 3,
        'Elite': 2,
        'Unique': 1
    }

    # Add neutral artifacts (up to their rarity limits, max 1 copy each to keep variety)
    for artifact_data in neutral_artifacts:
        artifact_name = artifact_data['name']
        artifact_rarity = artifact_data.get('rarity', 'Ordinary')
        limit = min(rarity_limits.get(artifact_rarity, 4), 2)  # cap at 2 copies per artifact
        for _ in range(limit):
            artifact = _convert_card_data_to_instance(
                artifact_data,
                owner,
                f"{owner}_artifact_{instance_counter}"
            )
            instance_counter += 1
            spellbook.append(artifact)
            card_counts[artifact_name] += 1

    # First, add magic spells (up to their rarity limits)
    for magic_data in element_magics:
        magic_name = magic_data['name']
        magic_rarity = magic_data.get('rarity', 'Ordinary')
        limit = rarity_limits.get(magic_rarity, 4)
        
        copies_to_add = limit
        for _ in range(copies_to_add):
            magic = _convert_card_data_to_instance(
                magic_data,
                owner,
                f"{owner}_magic_{instance_counter}"
            )
            instance_counter += 1
            spellbook.append(magic)
            card_counts[magic_name] += 1
    
    # Fill remaining slots with minions
    attempts = 0
    max_attempts = 2000
    
    while len(spellbook) < 60 and attempts < max_attempts:
        attempts += 1
        minion_data = random.choice(element_minions)
        minion_name = minion_data['name']
        minion_rarity = minion_data.get('rarity', 'Ordinary')
        
        # Check rarity limit
        limit = rarity_limits.get(minion_rarity, 4)
        if card_counts[minion_name] >= limit:
            continue
        
        minion = _convert_card_data_to_instance(
            minion_data,
            owner,
            f"{owner}_minion_{instance_counter}"
        )
        instance_counter += 1
        
        spellbook.append(minion)
        card_counts[minion_name] += 1
    
    # Fallback: fill remaining slots
    while len(spellbook) < 60:
        minion_data = random.choice(element_minions)
        minion = _convert_card_data_to_instance(
            minion_data,
            owner,
            f"{owner}_minion_{instance_counter}"
        )
        instance_counter += 1
        spellbook.append(minion)
    
    return avatar, starting_life, atlas, spellbook


if __name__ == "__main__":
    # Test
    print("Testing implemented cards loader...")
    
    for element in ['fire', 'water', 'air', 'earth']:
        try:
            avatar, life, atlas, spellbook = create_implemented_deck(element, 'p1', seed=42)
            print(f"\n{element.upper()}:")
            print(f"  Avatar: {avatar.name} ({life} life)")
            print(f"  Atlas: {len(atlas)} sites")
            print(f"  Spellbook: {len(spellbook)} minions")
            
            # Count unique cards
            unique_sites = len(set(c.name for c in atlas))
            unique_minions = len(set(c.name for c in spellbook))
            print(f"  Unique sites: {unique_sites}")
            print(f"  Unique minions: {unique_minions}")
            
        except Exception as e:
            print(f"\n{element.upper()}: ERROR - {e}")
    
    print("\n✅ Test complete")

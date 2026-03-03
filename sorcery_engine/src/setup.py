"""
Sorcery: Contested Realm - Game Setup
Functions for initializing a new game
"""

import random
from typing import List, Tuple, Literal, Optional
from copy import deepcopy

from models import (
    GameState, Card, Avatar, PlayerZones, Board, Position,
    CardType, Phase
)

# ============================================================================
# DECK VALIDATION (pg 26)
# ============================================================================

def validate_deck(
    atlas: List[Card],
    spellbook: List[Card],
    avatar: Card
) -> Tuple[bool, str]:
    """
    Validate a deck according to construction rules (pg 26):
    - Exactly one Avatar
    - Atlas has at least 30 site cards
    - Spellbook has at least 60 spell cards
    - Rarity limits respected (TODO: implement rarity counting)
    """
    # Check avatar
    if avatar.type != CardType.AVATAR:
        return False, "Avatar must be an Avatar card"

    # Check atlas size and types
    if len(atlas) < 30:
        return False, f"Atlas must have at least 30 cards, has {len(atlas)}"
    
    for card in atlas:
        if card.type != CardType.SITE:
            return False, f"Atlas contains non-site card: {card.name}"

    # Check spellbook size and types
    if len(spellbook) < 60:
        return False, f"Spellbook must have at least 60 cards, has {len(spellbook)}"
    
    for card in spellbook:
        if card.type == CardType.SITE or card.type == CardType.AVATAR:
            return False, f"Spellbook contains invalid card type: {card.name}"

    # TODO: Check rarity limits

    return True, ""

# ============================================================================
# DECK SHUFFLING
# ============================================================================

def shuffle_deck(cards: List[Card], seed: Optional[int] = None) -> List[Card]:
    """
    Shuffle a deck of cards
    If seed is provided, uses it for reproducible shuffling
    """
    shuffled = cards.copy()
    if seed is not None:
        random.seed(seed)
    random.shuffle(shuffled)
    return shuffled

# ============================================================================
# MULLIGAN (pg 11)
# ============================================================================

def execute_mulligan(
    hand: List[Card],
    atlas: List[Card],
    spellbook: List[Card],
    cards_to_return: List[Card]
) -> Tuple[List[Card], List[Card], List[Card]]:
    """
    Execute a mulligan (pg 11):
    - Return up to 3 cards to bottom of their respective decks
    - Redraw the same number from each deck
    
    Returns (new_hand, new_atlas, new_spellbook)
    """
    if len(cards_to_return) > 3:
        raise ValueError("Can only mulligan up to 3 cards")

    new_hand = hand.copy()
    new_atlas = atlas.copy()
    new_spellbook = spellbook.copy()

    atlas_returns = []
    spellbook_returns = []

    # Separate cards by deck
    for card in cards_to_return:
        if card not in new_hand:
            raise ValueError(f"Card {card.name} not in hand")
        
        new_hand.remove(card)
        
        if card.type == CardType.SITE:
            atlas_returns.append(card)
        else:
            spellbook_returns.append(card)

    # Return to bottoms
    new_atlas.extend(atlas_returns)
    new_spellbook.extend(spellbook_returns)

    # Draw same number
    for _ in range(len(atlas_returns)):
        if len(new_atlas) > 0:
            new_hand.append(new_atlas.pop(0))

    for _ in range(len(spellbook_returns)):
        if len(new_spellbook) > 0:
            new_hand.append(new_spellbook.pop(0))

    return new_hand, new_atlas, new_spellbook

# ============================================================================
# GAME INITIALIZATION (pg 11)
# ============================================================================

def create_initial_game_state(
    p1_id: str,
    p2_id: str,
    p1_avatar_card: Card,
    p2_avatar_card: Card,
    p1_atlas: List[Card],
    p1_spellbook: List[Card],
    p2_atlas: List[Card],
    p2_spellbook: List[Card],
    first_player: Literal["p1", "p2"] = "p1",
    shuffle_seed: Optional[int] = None
) -> GameState:
    """
    Create initial game state (pg 11):
    1. Validate decks
    2. Shuffle decks
    3. Set up avatars in middle of bottom row
    4. Draw starting hands (3 atlas + 3 spellbook)
    5. Determine first player
    """
    # Validate decks
    valid, error = validate_deck(p1_atlas, p1_spellbook, p1_avatar_card)
    if not valid:
        raise ValueError(f"P1 deck invalid: {error}")
    
    valid, error = validate_deck(p2_atlas, p2_spellbook, p2_avatar_card)
    if not valid:
        raise ValueError(f"P2 deck invalid: {error}")

    # Shuffle decks
    shuffled_p1_atlas = shuffle_deck(p1_atlas, shuffle_seed)
    shuffled_p1_spellbook = shuffle_deck(p1_spellbook, shuffle_seed)
    shuffled_p2_atlas = shuffle_deck(p2_atlas, shuffle_seed)
    shuffled_p2_spellbook = shuffle_deck(p2_spellbook, shuffle_seed)

    # Draw starting hands
    p1_hand = []
    for _ in range(3):
        if len(shuffled_p1_atlas) > 0:
            p1_hand.append(shuffled_p1_atlas.pop(0))
    for _ in range(3):
        if len(shuffled_p1_spellbook) > 0:
            p1_hand.append(shuffled_p1_spellbook.pop(0))

    p2_hand = []
    for _ in range(3):
        if len(shuffled_p2_atlas) > 0:
            p2_hand.append(shuffled_p2_atlas.pop(0))
    for _ in range(3):
        if len(shuffled_p2_spellbook) > 0:
            p2_hand.append(shuffled_p2_spellbook.pop(0))

    # Create zones
    p1_zones = PlayerZones(
        hand=p1_hand,
        atlas=shuffled_p1_atlas,
        spellbook=shuffled_p1_spellbook
    )
    p2_zones = PlayerZones(
        hand=p2_hand,
        atlas=shuffled_p2_atlas,
        spellbook=shuffled_p2_spellbook
    )

    # Create avatars
    # TODO: Get starting life from avatar card
    # For now, using placeholder value of 20
    p1_avatar = Avatar(
        card=p1_avatar_card,
        life=20,
        max_life=20,
        position=get_avatar_starting_position("p1"),
    )
    p2_avatar = Avatar(
        card=p2_avatar_card,
        life=20,
        max_life=20,
        position=get_avatar_starting_position("p2"),
    )

    # Create empty board
    board = Board()

    # TODO: Place avatars on board (pg 11)
    # "Players place their Avatars on the square in the middle of their bottom row"
    # This is position (2, 0) for p1 and (2, 3) for p2
    # But avatars are not sites, so we need to handle this differently
    # For now, leaving as TODO

    # Create game state
    state = GameState(
        player_ids=[p1_id, p2_id],
        p1_avatar=p1_avatar,
        p2_avatar=p2_avatar,
        board=board,
        p1_zones=p1_zones,
        p2_zones=p2_zones,
        turn=1,
        active_player=first_player,
        phase=Phase.START,
        first_turn_no_draw=True
    )

    # Register all cards
    for card in [p1_avatar_card, p2_avatar_card]:
        state.register_card(card)
    for card in p1_hand + shuffled_p1_atlas + shuffled_p1_spellbook:
        state.register_card(card)
    for card in p2_hand + shuffled_p2_atlas + shuffled_p2_spellbook:
        state.register_card(card)

    return state

# ============================================================================
# FIRST DOMAIN ESTABLISHMENT (pg 16)
# ============================================================================

def is_first_main_phase(state: GameState, player: Literal["p1", "p2"]) -> bool:
    """
    Check if this is a player's first main phase (pg 16)
    "During your first Main Phase, your Avatar needs to establish their domain"
    """
    # Check if player has any sites
    has_site = any(
        square.owner == player
        for square in state.board.squares.values()
        if square is not None
    )
    return not has_site and state.phase == Phase.MAIN

def get_avatar_starting_position(player: Literal["p1", "p2"]) -> Position:
    """
    Get the starting position for an avatar (pg 11)
    "Players place their Avatars on the square in the middle of their bottom row"
    - P1: position (2, 0)
    - P2: position (2, 3)
    """
    if player == "p1":
        return Position(2, 0)
    else:
        return Position(2, 3)

def must_establish_domain(state: GameState) -> bool:
    """
    Check if active player must establish domain before other actions
    """
    player = state.active_player
    return is_first_main_phase(state, player)

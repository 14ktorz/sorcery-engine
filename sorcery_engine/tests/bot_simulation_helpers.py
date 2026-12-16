"""
Helper utilities for bot simulation tests, particularly deck-forcing to set up
specific full-game scenarios.
"""

from typing import List, Literal
from models import Card, GameState

def force_draw(
    state: GameState,
    player: Literal["p1", "p2"],
    card: Card,
    source: Literal["atlas", "spellbook", "hand"] = "hand"
) -> None:
    """
    Force a specific card into a player's hand, or to the top of their deck
    to be drawn next.
    
    Args:
        state: The GameState to modify.
        player: "p1" or "p2"
        card: The Card instance to force.
        source: Where to put the card ("hand", "atlas", "spellbook"). 
                If "atlas" or "spellbook", the card is prepended to the list 
                so it's the next one drawn.
    """
    card.owner = player
    state.register_card(card)
    
    zones = state.p1_zones if player == "p1" else state.p2_zones
    
    if source == "hand":
        zones.hand.append(card)
    elif source == "atlas":
        zones.atlas.insert(0, card)
    elif source == "spellbook":
        zones.spellbook.insert(0, card)

def setup_bot_scenario(
    state: GameState,
    p1_hand: List[Card] = None,
    p2_hand: List[Card] = None,
    p1_atlas_top: List[Card] = None,
    p2_atlas_top: List[Card] = None,
    p1_spellbook_top: List[Card] = None,
    p2_spellbook_top: List[Card] = None,
) -> None:
    """
    Setup a bot simulation scenario by explicitly setting hands and top-decked cards.
    Lists of top cards are processed in order, so the first element is the first drawn.
    """
    if p1_hand:
        for c in p1_hand:
            force_draw(state, "p1", c, "hand")
    if p2_hand:
        for c in p2_hand:
            force_draw(state, "p2", c, "hand")
            
    if p1_atlas_top:
        for c in reversed(p1_atlas_top):
            force_draw(state, "p1", c, "atlas")
    if p2_atlas_top:
        for c in reversed(p2_atlas_top):
            force_draw(state, "p2", c, "atlas")
            
    if p1_spellbook_top:
        for c in reversed(p1_spellbook_top):
            force_draw(state, "p1", c, "spellbook")
    if p2_spellbook_top:
        for c in reversed(p2_spellbook_top):
            force_draw(state, "p2", c, "spellbook")

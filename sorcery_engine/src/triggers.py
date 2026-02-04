"""
Trigger System - Genesis and Deathrite
Implements triggered abilities that fire at specific game events.

Genesis: When a card enters the realm
Deathrite: When a card dies

These triggers are called explicitly at the right moments in the game flow.
NO automatic chaining, NO implicit triggers.

Version: 0.4
"""

from typing import Tuple, Optional, Callable
from copy import deepcopy

from models import GameState, Card, CardType
from actions import ValidationResult
from abilities import parse_keywords_from_text


# ============================================================================
# TRIGGER DETECTION
# ============================================================================

def has_genesis(card: Card) -> bool:
    """
    Check if a card has Genesis trigger.
    
    Genesis keyword appears as "Genesis" or "Genesis -" in card text.
    """
    if not card.text:
        return False
    
    text_lower = card.text.lower()
    return 'genesis' in text_lower


def has_deathrite(card: Card) -> bool:
    """
    Check if a card has Deathrite trigger.
    
    Deathrite keyword appears as "Deathrite" or "Deathrite -" in card text.
    """
    if not card.text:
        return False
    
    text_lower = card.text.lower()
    return 'deathrite' in text_lower


def get_genesis_text(card: Card) -> Optional[str]:
    """Extract Genesis text from card"""
    if not has_genesis(card):
        return None
    
    # For now, return full text
    # TODO: Parse out just the Genesis portion
    return card.text


def get_deathrite_text(card: Card) -> Optional[str]:
    """Extract Deathrite text from card"""
    if not has_deathrite(card):
        return None
    
    # For now, return full text
    # TODO: Parse out just the Deathrite portion
    return card.text


# ============================================================================
# GENESIS TRIGGERS
# ============================================================================

def trigger_genesis(
    state: GameState,
    card: Card,
    controller: str
) -> Tuple[GameState, list[str]]:
    """
    Trigger Genesis ability when card enters the realm.
    
    This should be called IMMEDIATELY after a card enters play.
    
    Args:
        state: Current game state
        card: The card that just entered
        controller: Player who controls the card
    
    Returns:
        (new_state, event_log)
        - new_state: Updated game state after trigger
        - event_log: List of strings describing what happened
    """
    if not has_genesis(card):
        return state, []
    
    log = [f"{card.name} Genesis trigger"]
    
    # Get Genesis text
    genesis_text = get_genesis_text(card)
    
    # TODO: Parse and execute Genesis effects
    # For now, just log that it would trigger
    log.append(f"  Genesis effect: {genesis_text}")
    log.append(f"  TODO: Genesis effects not yet implemented")
    
    # Return unchanged state for now
    return state, log


# ============================================================================
# DEATHRITE TRIGGERS
# ============================================================================

def trigger_deathrite(
    state: GameState,
    card: Card,
    controller: str
) -> Tuple[GameState, list[str]]:
    """
    Trigger Deathrite ability when card dies.
    
    This should be called BEFORE moving card to graveyard.
    
    Args:
        state: Current game state
        card: The card that is dying
        controller: Player who controlled the card
    
    Returns:
        (new_state, event_log)
        - new_state: Updated game state after trigger
        - event_log: List of strings describing what happened
    """
    if not has_deathrite(card):
        return state, []
    
    log = [f"{card.name} Deathrite trigger"]
    
    # Get Deathrite text
    deathrite_text = get_deathrite_text(card)
    
    # TODO: Parse and execute Deathrite effects
    # For now, just log that it would trigger
    log.append(f"  Deathrite effect: {deathrite_text}")
    log.append(f"  TODO: Deathrite effects not yet implemented")
    
    # Return unchanged state for now
    return state, log


# ============================================================================
# INTEGRATION HELPERS
# ============================================================================

def check_and_trigger_genesis(
    state: GameState,
    card_id: str,
    controller: str
) -> Tuple[GameState, list[str]]:
    """
    Check if card has Genesis and trigger it if so.
    
    Helper function for easy integration into cast_minion, etc.
    
    Args:
        state: Current game state
        card_id: ID of card that just entered
        controller: Player who controls it
    
    Returns:
        (new_state, event_log)
    """
    card = state.get_card(card_id)
    if not card:
        return state, []
    
    return trigger_genesis(state, card, controller)


def check_and_trigger_deathrite(
    state: GameState,
    card_id: str,
    controller: str
) -> Tuple[GameState, list[str]]:
    """
    Check if card has Deathrite and trigger it if so.
    
    Helper function for easy integration into death checking.
    
    Args:
        state: Current game state
        card_id: ID of card that is dying
        controller: Player who controlled it
    
    Returns:
        (new_state, event_log)
    """
    card = state.get_card(card_id)
    if not card:
        return state, []
    
    return trigger_deathrite(state, card, controller)


# ============================================================================
# TRIGGER CALL POINTS
# ============================================================================

"""
WHERE TO CALL TRIGGERS:

GENESIS - Call when card enters realm:
1. cast_minion() - After placing minion on board
2. play_site() - After placing site (if sites can have Genesis)
3. conjure_artifact() - After placing artifact (future)
4. Any other effect that puts cards in play

Example in cast_minion():
```python
# Place minion on board
square.units_on_surface.append(minion_card.instance_id)
minion_card.summoning_sick = True

# Trigger Genesis
new_state, genesis_log = check_and_trigger_genesis(
    new_state, minion_card.instance_id, player
)
```

DEATHRITE - Call when minion dies:
1. check_minion_deaths() - Before moving to graveyard
2. Any effect that kills/destroys minions

Example in check_minion_deaths():
```python
for unit_id in dead_units:
    # Trigger Deathrite BEFORE moving to graveyard
    new_state, deathrite_log = check_and_trigger_deathrite(
        new_state, unit_id, unit.owner
    )
    
    # Then move to graveyard
    square.units_on_surface.remove(unit_id)
    zones.graveyard.append(unit)
```

IMPORTANT:
- Call triggers explicitly, never implicitly
- Call them at the right moment in the flow
- Genesis: AFTER entering
- Deathrite: BEFORE leaving
- Don't chain triggers automatically
- Log everything for debugging
"""


# ============================================================================
# NOTES & LIMITATIONS
# ============================================================================

"""
CURRENT STATE:
- ✅ Genesis detection
- ✅ Deathrite detection
- ✅ Trigger checking functions
- ✅ Integration helpers
- ❌ Effect parsing (TODO)
- ❌ Effect execution (TODO)

WHY NO EFFECT EXECUTION?
Genesis and Deathrite effects vary wildly:
- Some deal damage
- Some draw cards
- Some summon tokens
- Some modify board state
- Some have complex conditions

To implement effects properly, we need:
1. A full effect parsing system
2. All required game mechanics implemented
3. Proper testing for each effect

CURRENT APPROACH:
- Detect triggers correctly
- Log when they would fire
- Mark TODO for actual effects
- Infrastructure is ready for future implementation

EXAMPLE CARDS WITH GENESIS:
- Many minions have "Genesis - Do X when this enters"
- Effects range from simple to very complex
- Must verify each card exists in database before implementing

EXAMPLE CARDS WITH DEATHRITE:
- Many minions have "Deathrite - Do X when this dies"
- Common effects: damage, tokens, card effects
- Must verify each card exists in database before implementing

FUTURE WORK:
1. Implement simple Genesis effects first
   - Deal damage
   - Gain life
   - Simple token creation
2. Then simple Deathrite effects
   - Deal damage on death
   - Simple board effects
3. Then more complex effects as mechanics are added

NEVER:
- ❌ Invent trigger effects
- ❌ Guess at card abilities
- ❌ Implement without verifying card exists
- ❌ Add complex effects before mechanics ready
"""

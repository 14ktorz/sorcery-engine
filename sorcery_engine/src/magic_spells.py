"""
Magic Spells System - Real Spells Only
Implements ONLY magic spells that exist in cards_database.json

🚫 NEVER INVENT SPELLS OR CARDS
All spells here MUST exist in the official card database.

Version: 0.4
"""

from typing import Tuple, Optional, Literal
from copy import deepcopy

from models import GameState, Card, CardType, Position
from actions import ValidationResult
from combat import deal_damage_to_card


# ============================================================================
# SPELL REGISTRY - ONLY REAL CARDS
# ============================================================================

# These cards are verified to exist in cards_database.json
# Each entry maps: card_name -> (effect_function, description)

IMPLEMENTED_SPELLS = {}

def register_spell(name: str, description: str):
    """Decorator to register a spell implementation"""
    def decorator(func):
        IMPLEMENTED_SPELLS[name] = (func, description)
        return func
    return decorator


# ============================================================================
# SIMPLE DAMAGE SPELLS - VERIFIED REAL CARDS
# ============================================================================

@register_spell("Zap!", "Deal 1 damage to target unit")
def spell_zap(
    state: GameState,
    caster_id: str,
    target_unit_id: str
) -> Tuple[GameState, ValidationResult]:
    """
    Zap! (Ordinary, cost 1)
    rulesText: "Deal 1 damage to target unit."
    
    This is a REAL card from cards_database.json
    """
    # Validate target exists
    target = state.get_card(target_unit_id)
    if not target:
        # Check if it's an avatar
        if target_unit_id not in [state.p1_avatar.card.instance_id, 
                                   state.p2_avatar.card.instance_id]:
            return state, ValidationResult.fail("Target not found")
    
    # Apply damage
    new_state = deal_damage_to_card(state, target_unit_id, 1, caster_id)
    
    return new_state, ValidationResult.ok()


@register_spell("Trial by Fire", "Deal 3 damage to target minion nearby")
def spell_trial_by_fire(
    state: GameState,
    caster_id: str,
    target_minion_id: str
) -> Tuple[GameState, ValidationResult]:
    """
    Trial by Fire (Ordinary, cost 3)
    rulesText: "May be cast by any ally. Deal 3 damage to target minion nearby."
    
    This is a REAL card from cards_database.json
    
    Note: "nearby" checking not yet implemented - accepts any minion for now
    TODO: Implement nearby location checking
    """
    # Validate target is a minion
    target = state.get_card(target_minion_id)
    if not target:
        return state, ValidationResult.fail("Target minion not found")
    
    if target.type != CardType.MINION:
        return state, ValidationResult.fail("Target must be a minion")
    
    # TODO: Check if target is nearby caster
    # For now, accept any minion
    
    # Apply damage
    new_state = deal_damage_to_card(state, target_minion_id, 3, caster_id)
    
    return new_state, ValidationResult.ok()


@register_spell("Immolation", "Deal 7 damage to target minion nearby")
def spell_immolation(
    state: GameState,
    caster_id: str,
    target_minion_id: str
) -> Tuple[GameState, ValidationResult]:
    """
    Immolation (Unique, cost 1)
    rulesText: "Deal 7 damage to target minion nearby."
    
    This is a REAL card from cards_database.json
    
    Note: "nearby" checking not yet implemented - accepts any minion for now
    TODO: Implement nearby location checking
    """
    # Validate target is a minion
    target = state.get_card(target_minion_id)
    if not target:
        return state, ValidationResult.fail("Target minion not found")
    
    if target.type != CardType.MINION:
        return state, ValidationResult.fail("Target must be a minion")
    
    # TODO: Check if target is nearby caster
    # For now, accept any minion
    
    # Apply damage
    new_state = deal_damage_to_card(state, target_minion_id, 7, caster_id)
    
    return new_state, ValidationResult.ok()


# ============================================================================
# SPELL EXECUTION
# ============================================================================

def can_cast_magic(magic_name: str) -> bool:
    """Check if a magic spell is implemented"""
    return magic_name in IMPLEMENTED_SPELLS


def get_implemented_spells() -> dict:
    """Get dictionary of all implemented spells"""
    return {
        name: desc for name, (func, desc) in IMPLEMENTED_SPELLS.items()
    }


def execute_magic_effect(
    state: GameState,
    magic_card: Card,
    caster_id: str,
    **targets
) -> Tuple[GameState, ValidationResult]:
    """
    Execute the effect of a magic spell.
    
    Args:
        state: Current game state
        magic_card: The magic card being cast
        caster_id: ID of the unit casting the spell
        **targets: Target parameters (e.g., target_unit_id="minion123")
    
    Returns:
        (new_state, validation_result)
    """
    magic_name = magic_card.name
    
    if magic_name not in IMPLEMENTED_SPELLS:
        return state, ValidationResult.fail(
            f"Magic spell '{magic_name}' not implemented"
        )
    
    effect_func, _ = IMPLEMENTED_SPELLS[magic_name]
    
    try:
        return effect_func(state, caster_id, **targets)
    except TypeError as e:
        return state, ValidationResult.fail(
            f"Invalid targets for {magic_name}: {str(e)}"
        )


# ============================================================================
# NOTES & TODO
# ============================================================================

"""
IMPLEMENTED SPELLS (3):
- Zap! - Deal 1 damage to target unit
- Trial by Fire - Deal 3 damage to target minion nearby
- Immolation - Deal 7 damage to target minion nearby

LIMITATIONS:
- "nearby" not implemented - accepts any target for now
- No location/distance checking
- No "may be cast by any ally" checking (Trial by Fire)

SPELLS NOT IMPLEMENTED (examples from database):
- Chain Lightning - requires repeated targeting/spending mana
- Fire Harpoons! - requires pull mechanic + draw card
- Abyssal Assault - requires Monster checking + multiple targets
- Divine Lance - requires site targeting + Ward breaking
- All complex spells with multiple effects

WHY NOT MORE SPELLS?
- Most Magic spells have complex effects
- Many require mechanics not yet implemented:
  * Location/distance checking
  * Card draw
  * Forced movement (push/pull)
  * Ward system
  * Site targeting
  * Multiple targets
  * Conditional effects
  * Spending additional mana

FUTURE ADDITIONS:
Only add spells that:
1. Exist in cards_database.json (MANDATORY)
2. Have simple, direct effects
3. Use only implemented mechanics
4. Can be tested deterministically

NEVER EVER:
- Invent spell names
- Guess at card text
- Implement complex effects without full mechanics
- Add placeholders without marking as TODO
"""

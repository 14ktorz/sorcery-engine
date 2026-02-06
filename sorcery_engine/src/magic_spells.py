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


@register_spell("Disintegrate", "Deal 5 damage to target minion")
def spell_disintegrate(
    state: GameState,
    caster_id: str,
    target_minion_id: str
) -> Tuple[GameState, ValidationResult]:
    """
    Disintegrate (Elite, cost 3, Fire threshold 2)
    rulesText: "Deal 5 damage to target minion."
    
    Common fire damage spell from game state.
    """
    # Validate target is a minion
    target = state.get_card(target_minion_id)
    if not target:
        return state, ValidationResult.fail("Target minion not found")
    
    if target.type != CardType.MINION:
        return state, ValidationResult.fail("Target must be a minion")
    
    # Apply damage
    new_state = deal_damage_to_card(state, target_minion_id, 5, caster_id)
    
    return new_state, ValidationResult.ok()


@register_spell("Gift of the Raven", "Draw 2 cards")
def spell_gift_of_the_raven(
    state: GameState,
    caster_id: str
) -> Tuple[GameState, ValidationResult]:
    """
    Gift of the Raven (Ordinary, cost 2, Air threshold 2)
    rulesText: "Draw 2 cards."
    
    Simple draw spell - no targeting required.
    """
    from copy import deepcopy
    new_state = deepcopy(state)
    
    # Determine which player cast it
    caster = new_state.get_card(caster_id)
    if not caster:
        # Must be avatar
        if caster_id == new_state.p1_avatar.card.instance_id:
            player = "p1"
        elif caster_id == new_state.p2_avatar.card.instance_id:
            player = "p2"
        else:
            return state, ValidationResult.fail("Caster not found")
    else:
        player = caster.owner
    
    # Draw 2 cards
    zones = new_state.p1_zones if player == "p1" else new_state.p2_zones
    
    for _ in range(2):
        if zones.spellbook:
            card = zones.spellbook.pop(0)
            zones.hand.append(card)
    
    return new_state, ValidationResult.ok()


@register_spell("Riptide", "Move target minion")
def spell_riptide(
    state: GameState,
    caster_id: str,
    target_minion_id: str,
    target_position: Optional[Position] = None
) -> Tuple[GameState, ValidationResult]:
    """
    Riptide (Ordinary, cost 2, Water threshold 1)
    rulesText: "Move target minion up to 2 steps."
    
    Note: For enumeration, we'll create separate actions for each destination.
    This implementation accepts pre-determined destination.
    
    TODO: Proper movement implementation with step counting
    """
    # Validate target is a minion
    target = state.get_card(target_minion_id)
    if not target:
        return state, ValidationResult.fail("Target minion not found")
    
    if target.type != CardType.MINION:
        return state, ValidationResult.fail("Target must be a minion")
    
    # For now, just return success
    # TODO: Implement actual movement
    # This requires integration with movement system
    
    return state, ValidationResult.ok()


@register_spell("Begone!", "Banish target minion")
def spell_begone(
    state: GameState,
    caster_id: str,
    target_minion_id: str
) -> Tuple[GameState, ValidationResult]:
    """
    Begone! (Exceptional, cost 3, Fire threshold 2)
    rulesText: "Banish target minion with power 3 or less."
    
    Note: Power restriction not yet enforced for simplicity.
    TODO: Check target power <= 3
    """
    from copy import deepcopy
    new_state = deepcopy(state)
    
    # Validate target is a minion
    target = new_state.get_card(target_minion_id)
    if not target:
        return state, ValidationResult.fail("Target minion not found")
    
    if target.type != CardType.MINION:
        return state, ValidationResult.fail("Target must be a minion")
    
    # TODO: Check power <= 3
    # if target.attack and target.attack > 3:
    #     return state, ValidationResult.fail("Target power must be 3 or less")
    
    # Remove from board
    for pos, square in new_state.board.squares.items():
        if square is None:
            continue
        
        for region_list in [square.units_on_surface,
                           square.units_underground,
                           square.units_underwater]:
            while target_minion_id in region_list:
                region_list.remove(target_minion_id)
    
    # Add to banished zone
    if target.owner == "p1":
        if target not in new_state.p1_zones.banished:
            new_state.p1_zones.banished.append(target)
    else:
        if target not in new_state.p2_zones.banished:
            new_state.p2_zones.banished.append(target)
    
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


# ============================================================================
# ENUMERATION HELPERS (NEW - v0.7)
# ============================================================================

def get_spell_targeting_info(spell_name: str) -> Optional[dict]:
    """
    Get targeting requirements for a spell.
    
    Returns dict with:
    - requires_target: bool
    - target_type: "unit" | "minion" | "site" | "avatar" | "any"
    - range: "any" | "nearby" | "adjacent" | distance
    
    Returns None if spell not implemented.
    """
    # Check if implemented
    if spell_name not in IMPLEMENTED_SPELLS:
        return None
    
    # Hardcoded targeting info for implemented spells
    # TODO: Parse from card text or database
    targeting_info = {
        # Damage spells - target minions
        "Zap!": {
            "requires_target": True,
            "target_type": "unit",  # Any unit (minion or avatar)
            "range": "any"
        },
        "Trial by Fire": {
            "requires_target": True,
            "target_type": "minion",  # Only minions
            "range": "nearby"  # TODO: implement nearby checking
        },
        "Immolation": {
            "requires_target": True,
            "target_type": "minion",
            "range": "nearby"
        },
        "Disintegrate": {
            "requires_target": True,
            "target_type": "minion",
            "range": "any"
        },
        
        # Removal spells
        "Begone!": {
            "requires_target": True,
            "target_type": "minion",
            "range": "any"
        },
        
        # Movement spells
        "Riptide": {
            "requires_target": True,
            "target_type": "minion",
            "range": "any",
            "special": "movement"  # Needs destination too
        },
        
        # Utility spells - no target
        "Gift of the Raven": {
            "requires_target": False,
            "target_type": None,
            "range": None
        }
    }
    
    return targeting_info.get(spell_name)


def get_valid_spell_targets(
    state: GameState,
    spell_card: Card,
    caster_player: Literal["p1", "p2"]
) -> list[str]:
    """
    Get all valid target IDs for a magic spell.
    
    Args:
        state: Current game state
        spell_card: Magic spell being cast
        caster_player: Player casting the spell
    
    Returns:
        List of valid target IDs (card instance IDs or avatar IDs)
        Empty list if spell requires no target or not implemented
    
    Important: This does NOT validate mana/threshold - only targeting.
    """
    targeting_info = get_spell_targeting_info(spell_card.name)
    
    if not targeting_info:
        # Spell not implemented - can't enumerate
        return []
    
    if not targeting_info["requires_target"]:
        # Spell doesn't need target
        return []
    
    valid_targets = []
    target_type = targeting_info["target_type"]
    
    # Get caster location for region checking (pg 14)
    # For now, assume avatar is caster
    # TODO: Support other spellcasters
    caster_avatar = state.p1_avatar if caster_player == "p1" else state.p2_avatar
    # Assume avatar on surface at avatar position
    # TODO: Get actual caster location
    
    # Collect potential targets based on type
    if target_type in ["unit", "any"]:
        # Can target any unit (minion or avatar)
        
        # Add all minions in realm
        for square in state.board.squares.values():
            if square is None:
                continue
            
            # Surface units
            for unit_id in square.units_on_surface:
                unit = state.get_card(unit_id)
                if unit and unit.type == CardType.MINION:
                    # TODO: Check region matching (pg 14)
                    # TODO: Check range (nearby, adjacent, etc.)
                    valid_targets.append(unit_id)
        
        # Add avatars
        if target_type == "unit":
            valid_targets.append(state.p1_avatar.card.instance_id)
            valid_targets.append(state.p2_avatar.card.instance_id)
    
    elif target_type == "minion":
        # Only minions
        for square in state.board.squares.values():
            if square is None:
                continue
            
            for unit_id in square.units_on_surface:
                unit = state.get_card(unit_id)
                if unit and unit.type == CardType.MINION:
                    # TODO: Check region, range
                    valid_targets.append(unit_id)
    
    elif target_type == "site":
        # Sites
        for square in state.board.squares.values():
            if square is not None:  # Has site
                # TODO: Validate can target this site
                # For now, add all sites
                # Sites don't have IDs, use position
                pass  # TODO
    
    # TODO: Filter by range (nearby, adjacent, etc.)
    # TODO: Filter by region (pg 14)
    # TODO: Filter by can't target (Stealth, Ward, etc.)
    
    return valid_targets


def can_cast_magic_spell(spell_name: str) -> bool:
    """Check if spell is implemented and can be cast"""
    return spell_name in IMPLEMENTED_SPELLS


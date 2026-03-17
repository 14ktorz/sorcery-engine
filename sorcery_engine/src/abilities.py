"""
Abilities System - Keywords and Special Abilities
Implements keyword abilities from the rulebook and codex.

This module provides:
1. Keyword checking (from structured data, NOT text parsing)
2. Movement modifiers (Airborne, Burrowing, Submerge, Voidwalk)
3. Combat modifiers (Strike First, Lethal, etc.)

CRITICAL ARCHITECTURE:
- Keywords are STRUCTURED DATA populated at card load time
- NO runtime text parsing allowed
- card.text is for human reference only, never accessed by engine
"""

from typing import Set
from models import Card, Region, Position, Keyword

# ============================================================================
# KEYWORD CHECKING FUNCTIONS (No parsing, just data access)
# ============================================================================

def has_airborne(card: Card) -> bool:
    """Check if card has Airborne/Flying"""
    return Keyword.AIRBORNE in card.keywords

def has_burrowing(card: Card) -> bool:
    """Check if card has Burrowing"""
    return Keyword.BURROWING in card.keywords

def has_submerge(card: Card) -> bool:
    """Check if card has Submerge"""
    return Keyword.SUBMERGE in card.keywords

def has_voidwalk(card: Card) -> bool:
    """Check if card has Voidwalk"""
    return Keyword.VOIDWALK in card.keywords

def has_strike_first(card: Card) -> bool:
    """Check if card has Strike First"""
    return Keyword.STRIKE_FIRST in card.keywords

def has_lethal(card: Card) -> bool:
    """Check if card has Lethal"""
    return Keyword.LETHAL in card.keywords

def has_charge(card: Card) -> bool:
    """
    Check if card has the Charge mechanic (enters the realm without summoning sickness).

    Charge is expressed as an on_enter triggered effect with type "remove_summoning_sickness"
    in the card's triggered_effects data — there is no Keyword.CHARGE.
    """
    return any(
        e.get("type") == "remove_summoning_sickness"
        for e in card.effects_for_trigger("on_enter")
    )

def has_immobile(card: Card) -> bool:
    """Check if card has Immobile"""
    return Keyword.IMMOBILE in card.keywords

def has_cannot_move_to_defend(card: Card) -> bool:
    """Check if card has Can't move to defend"""
    return Keyword.CANNOT_MOVE_TO_DEFEND in card.keywords

def has_landbound(card: Card) -> bool:
    """Check if card has Landbound (can only occupy land/non-water sites)"""
    return Keyword.LANDBOUND in card.keywords

def has_waterbound(card: Card) -> bool:
    """Check if card has Waterbound (can only occupy water sites)"""
    return Keyword.WATERBOUND in card.keywords

def get_ranged_value(card: Card) -> int:
    """Get ranged distance (0 means no ranged)"""
    return card.ranged_value

def get_movement_plus(card: Card) -> int:
    """Get movement bonus (0 means no bonus)"""
    return card.movement_plus_value

def can_exist_in_region(card: Card, region: Region) -> bool:
    """Check if unit can safely exist in a region"""
    if region == Region.SURFACE:
        return True  # Everything can be on surface
    elif region == Region.UNDERGROUND:
        return has_burrowing(card)
    elif region == Region.UNDERWATER:
        return has_submerge(card)
    elif region == Region.VOID:
        return has_voidwalk(card)
    return False

def can_move_between_regions(card: Card, from_region: Region, to_region: Region) -> bool:
    """Check if unit can move between two regions"""
    if from_region == to_region:
        return can_exist_in_region(card, from_region)

    if {from_region, to_region} == {Region.SURFACE, Region.UNDERGROUND}:
        return has_burrowing(card)

    if {from_region, to_region} == {Region.SURFACE, Region.UNDERWATER}:
        return has_submerge(card)

    if {from_region, to_region} == {Region.VOID, Region.SURFACE}:
        return has_voidwalk(card)

    if {from_region, to_region} == {Region.VOID, Region.UNDERGROUND}:
        return has_voidwalk(card) and has_burrowing(card)

    if {from_region, to_region} == {Region.VOID, Region.UNDERWATER}:
        return has_voidwalk(card) and has_submerge(card)

    return False


# ============================================================================
# MOVEMENT VALIDATION WITH KEYWORDS
# ============================================================================

def can_take_diagonal_step(card: Card, from_pos: Position, to_pos: Position) -> bool:
    """
    Check if a card can take a diagonal step.
    Diagonal movement requires Airborne.
    """
    dx = abs(to_pos.x - from_pos.x)
    dy = abs(to_pos.y - from_pos.y)
    if dx == 1 and dy == 1:
        return has_airborne(card)
    return True

def get_max_steps(card: Card) -> int:
    """Return the maximum number of steps a card can take (base 1, +Movement bonus)."""
    if has_immobile(card):
        return 0
    return 1 + get_movement_plus(card)

# ============================================================================
# COMBAT MODIFIERS
# ============================================================================

def should_strike_first(attacker: Card, defender: Card) -> tuple[bool, bool]:
    """
    Determine strike order in combat.
    Returns (attacker_strikes_first, defender_strikes_first).
    If both True, they strike simultaneously.
    """
    return (has_strike_first(attacker), has_strike_first(defender))

def is_lethal_damage(attacker: Card, damage: int) -> bool:
    """True if damage from attacker kills regardless of amount (Lethal keyword)."""
    return has_lethal(attacker) and damage > 0

# ============================================================================
# TARGETING AND PROTECTION
# ============================================================================

def can_be_targeted_by_attack(target: Card, attacker: Card) -> bool:
    """
    Check if target can be attacked.
    Airborne units can only be targeted by Airborne or Ranged attackers.
    """
    if (
        has_airborne(target)
        and not has_airborne(attacker)
        and get_ranged_value(attacker) <= 0
    ):
        return False
    return True

def can_intercept(interceptor: Card, moving_unit: Card) -> bool:
    """
    Check if interceptor can intercept a moving unit.
    Airborne units can only be intercepted by Airborne or Ranged units.
    """
    if has_airborne(moving_unit):
        return has_airborne(interceptor) or get_ranged_value(interceptor) > 0
    return True

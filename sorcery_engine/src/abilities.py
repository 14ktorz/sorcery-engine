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

import re
from typing import Set, Optional, Literal
from dataclasses import dataclass
from models import Card, CardType, Region, Position, Location, Keyword

# ============================================================================
# KEYWORD CHECKING FUNCTIONS (No parsing, just data access)
# ============================================================================

def has_keyword(card: Card, keyword: Keyword) -> bool:
    """Check if card has a specific keyword. Direct data access, no parsing."""
    return keyword in card.keywords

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
    """Check if card has Charge"""
    return Keyword.CHARGE in card.keywords

def has_defender_or_guard(card: Card) -> bool:
    """
    Check if card has Defender or Guard keyword.
    
    CRITICAL: Uses structured data only. NO text parsing.
    This function is called during action enumeration - must be O(1).
    """
    return Keyword.DEFENDER in card.keywords

def has_stealth(card: Card) -> bool:
    """Check if card has Stealth"""
    return Keyword.STEALTH in card.keywords

def has_immobile(card: Card) -> bool:
    """Check if card has Immobile"""
    return Keyword.IMMOBILE in card.keywords

def get_ranged_value(card: Card) -> int:
    """Get ranged distance (0 means no ranged)"""
    return card.ranged_value

def get_movement_plus(card: Card) -> int:
    """Get movement bonus (0 means no bonus)"""
    return card.movement_plus_value

def has_movement_ability(card: Card) -> bool:
    """Check if card has any special movement ability"""
    return (has_airborne(card) or has_burrowing(card) or 
            has_submerge(card) or has_voidwalk(card) or 
            get_movement_plus(card) > 0)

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
    # Can always stay in same region (if can exist there)
    if from_region == to_region:
        return can_exist_in_region(card, from_region)
    
    # Surface <-> Underground (requires Burrowing)
    if {from_region, to_region} == {Region.SURFACE, Region.UNDERGROUND}:
        return has_burrowing(card)
    
    # Surface <-> Underwater (requires Submerge)
    if {from_region, to_region} == {Region.SURFACE, Region.UNDERWATER}:
        return has_submerge(card)
    
    # Void <-> Surface (requires Voidwalk)
    if {from_region, to_region} == {Region.VOID, Region.SURFACE}:
        return has_voidwalk(card)
    
    # Void <-> Underground (requires both Voidwalk and Burrowing)
    if {from_region, to_region} == {Region.VOID, Region.UNDERGROUND}:
        return has_voidwalk(card) and has_burrowing(card)
    
    # Void <-> Underwater (requires both Voidwalk and Submerge)
    if {from_region, to_region} == {Region.VOID, Region.UNDERWATER}:
        return has_voidwalk(card) and has_submerge(card)
    
    # Underground <-> Underwater (not possible directly)
    if {from_region, to_region} == {Region.UNDERGROUND, Region.UNDERWATER}:
        return False
    
    return False


# ============================================================================
# MOVEMENT VALIDATION WITH KEYWORDS
# ============================================================================

def can_take_diagonal_step(card: Card, from_pos: Position, to_pos: Position) -> bool:
    """
    Check if a card can take a diagonal step.
    
    Diagonal movement is allowed if:
    - Card has Airborne AND is on the surface
    
    Args:
        card: The card attempting to move
        from_pos: Starting position
        to_pos: Target position
    
    Returns:
        True if diagonal step is allowed
    """
    # Check if step is diagonal
    dx = abs(to_pos.x - from_pos.x)
    dy = abs(to_pos.y - from_pos.y)
    is_diagonal = dx == 1 and dy == 1
    
    if not is_diagonal:
        return True  # Not diagonal, so always OK
    
    # Diagonal step requires Airborne on surface
    
    # TODO: Need to check if card is on surface
    # For now, assume it is (will need GameState context)
    return has_airborne(card)

def get_available_regions_for_step(
    card: Card,
    from_region: Region,
    same_position: bool
) -> Set[Region]:
    """
    Get which regions a card can move to from current region.
    
    Args:
        card: The card attempting to move
        from_region: Current region
        same_position: True if staying at same position (vertical movement)
    
    Returns:
        Set of regions card can move to
    """
    available = set()
    
    if same_position:
        # Vertical movement (surface <-> subsurface)
        if from_region == Region.SURFACE:
            # Can go down if have ability
            if has_burrowing(card):
                available.add(Region.UNDERGROUND)
            if has_submerge(card):
                available.add(Region.UNDERWATER)
        elif from_region == Region.UNDERGROUND:
            # Can go up if have burrowing
            if has_burrowing(card):
                available.add(Region.SURFACE)
        elif from_region == Region.UNDERWATER:
            # Can go up if have submerge
            if has_submerge(card):
                available.add(Region.SURFACE)
        elif from_region == Region.VOID:
            # Can go to surface if have voidwalk
            if has_voidwalk(card):
                available.add(Region.SURFACE)
                # Can also go directly to subsurface if have both abilities
                if has_burrowing(card):
                    available.add(Region.UNDERGROUND)
                if has_submerge(card):
                    available.add(Region.UNDERWATER)
    else:
        # Horizontal movement (to adjacent position)
        # Can move within same region if can exist there
        if keywords.can_exist_in_region(from_region):
            available.add(from_region)
        
        # Can also change regions if moving from void or to surface
        if from_region == Region.VOID and has_voidwalk(card):
            available.add(Region.SURFACE)
        elif from_region != Region.VOID:
            # From any non-void region, can potentially go to void
            if has_voidwalk(card):
                available.add(Region.VOID)
    
    return available

def get_max_steps(card: Card) -> int:
    """
    Get the maximum number of steps a card can take.
    
    Base is 1 step. Movement +X adds to this.
    
    Args:
        card: The card to check
    
    Returns:
        Maximum number of steps
    """
    
    if has_immobile(card):
        return 0
    
    return 1 + get_movement_plus(card)

# ============================================================================
# COMBAT MODIFIERS
# ============================================================================

def should_strike_first(attacker: Card, defender: Card) -> tuple[bool, bool]:
    """
    Determine strike order in combat.
    
    Args:
        attacker: The attacking card
        defender: The defending card
    
    Returns:
        (attacker_first, defender_first)
        - If both True, they strike simultaneously (both have strike first)
        - If attacker True, defender False: attacker strikes first alone
        - etc.
    """
    return (has_strike_first(attacker), has_strike_first(defender))

def is_lethal_damage(attacker: Card, damage: int) -> bool:
    """
    Check if damage from attacker is lethal (kills regardless of amount).
    
    Args:
        attacker: The attacking card
        damage: Amount of damage dealt
    
    Returns:
        True if damage is lethal (any positive amount kills)
    """
    return has_lethal(attacker) and damage > 0

# ============================================================================
# TARGETING AND PROTECTION
# ============================================================================

def can_be_targeted_by_attack(
    target: Card,
    attacker: Card
) -> bool:
    """
    Check if target can be targeted by attack.
    
    Airborne units can't be targeted by ground attacks.
    Stealth units can't be targeted by opponent.
    
    Args:
        target: The potential target
        attacker: The attacking card
    
    Returns:
        True if target can be attacked
    """
    # Stealth units can't be targeted by opponent
    # (checking this requires knowing if attacker is opponent, skip for now)
    # if has_stealth(target):
    #     return False
    
    # Airborne units can only be targeted by Airborne or Ranged attackers.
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
    
    Args:
        interceptor: The unit attempting to intercept
        moving_unit: The unit being intercepted
    
    Returns:
        True if intercept is allowed
    """
    # Airborne units can only be intercepted by Airborne or Ranged
    if has_airborne(moving_unit):
        return has_airborne(interceptor) or get_ranged_value(interceptor) > 0
    
    return True


def has_defender_or_guard(card: Card) -> bool:
    """
    Check if card has Defender or Guard keyword.
    
    CRITICAL: Uses structured data only. NO text parsing.
    This function is called during action enumeration - must be O(1).
    """
    return Keyword.DEFENDER in card.keywords

# ============================================================================
# SUMMONING SICKNESS OVERRIDE
# ============================================================================

def ignores_summoning_sickness(card: Card) -> bool:
    """
    Check if card can tap despite summoning sickness.
    
    Charge keyword allows this.
    
    Args:
        card: The card to check
    
    Returns:
        True if can tap when summoned
    """
    return has_charge(card)

# ============================================================================
# NOTES FOR FUTURE EXPANSION
# ============================================================================

"""
TODO - Additional Keywords to Implement:

1. Ward - If would be damaged/destroyed/targeted, break ward instead
2. Deathrite - Ability triggers when dies
3. Genesis - Ability triggers when enters realm
4. Lance - Enters with lance token artifact
5. Flooded - Site gains water affinity
6. Spellcaster - Can cast spells (with element restriction)
7. Evil - Demon/Undead/Monster (can't be warded)
8. Moves Freely - Spends no steps in defined area

These should follow the same pattern:
- Add boolean/value to Keywords dataclass
- Add parsing in parse_keywords_from_text
- Add helper functions for checking/applying effect
- Update relevant validation/execution functions
"""

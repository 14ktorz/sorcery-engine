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

from typing import Set, Optional, TYPE_CHECKING
from models import Card, Region, Position, Keyword

if TYPE_CHECKING:
    from models import GameState

# ============================================================================
# KEYWORD CHECKING FUNCTIONS (No parsing, just data access)
# ============================================================================

def _has_keyword_from_site(card: Card, state: Optional['GameState'], keyword: Keyword) -> bool:
    if state is None:
        return False
    from location_helpers import get_card_location
    loc = get_card_location(state, card.instance_id)
    if loc is None:
        return False
    square = state.board.get_square(loc.position)
    if square is None or square.site is None:
        return False
    site_card = state.get_card(square.site.instance_id)
    if site_card is None:
        return False
        
    for effect in site_card.static_abilities:
        if effect.get("type") == "grant_keyword_here" and effect.get("keyword") == keyword.value:
            target_filter = effect.get("target_filter")
            if target_filter == "minion" and card.type.value.lower() != "minion":
                continue
            return True
    return False

def has_airborne(card: Card, state: Optional['GameState'] = None) -> bool:
    """Check if card has Airborne/Flying"""
    if Keyword.AIRBORNE in card.keywords: return True
    return _has_keyword_from_site(card, state, Keyword.AIRBORNE)

def has_burrowing(card: Card, state: Optional['GameState'] = None) -> bool:
    """Check if card has Burrowing"""
    if Keyword.BURROWING in card.keywords: return True
    return _has_keyword_from_site(card, state, Keyword.BURROWING)

def has_submerge(card: Card, state: Optional['GameState'] = None) -> bool:
    """Check if card has Submerge"""
    if Keyword.SUBMERGE in card.keywords: return True
    return _has_keyword_from_site(card, state, Keyword.SUBMERGE)

def has_voidwalk(card: Card, state: Optional['GameState'] = None) -> bool:
    """Check if card has Voidwalk"""
    if Keyword.VOIDWALK in card.keywords: return True
    return _has_keyword_from_site(card, state, Keyword.VOIDWALK)

def has_strike_first(card: Card, state: Optional['GameState'] = None) -> bool:
    """Check if card has Strike First"""
    if Keyword.STRIKE_FIRST in card.keywords: return True
    return _has_keyword_from_site(card, state, Keyword.STRIKE_FIRST)

def has_lethal(card: Card, state: Optional['GameState'] = None) -> bool:
    """Check if card has Lethal"""
    if Keyword.LETHAL in card.keywords: return True
    return _has_keyword_from_site(card, state, Keyword.LETHAL)

def has_stealth(card: Card, state: Optional['GameState'] = None) -> bool:
    """Check if card has Stealth"""
    if Keyword.STEALTH in card.keywords: return True
    return _has_keyword_from_site(card, state, Keyword.STEALTH)

def has_ward(card: Card, state: Optional['GameState'] = None) -> bool:
    """Check if card has Ward"""
    if Keyword.WARD in card.keywords: return True
    return _has_keyword_from_site(card, state, Keyword.WARD)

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

def has_immobile(card: Card, state: Optional['GameState'] = None) -> bool:
    """Check if card has Immobile"""
    if Keyword.IMMOBILE in card.keywords: return True
    return _has_keyword_from_site(card, state, Keyword.IMMOBILE)

def has_cannot_move_to_defend(card: Card, state: Optional['GameState'] = None) -> bool:
    """Check if card has Can't move to defend"""
    if Keyword.CANNOT_MOVE_TO_DEFEND in card.keywords: return True
    return _has_keyword_from_site(card, state, Keyword.CANNOT_MOVE_TO_DEFEND)

def has_landbound(card: Card, state: Optional['GameState'] = None) -> bool:
    """Check if card has Landbound (can only occupy land/non-water sites)"""
    if Keyword.LANDBOUND in card.keywords: return True
    return _has_keyword_from_site(card, state, Keyword.LANDBOUND)

def has_waterbound(card: Card, state: Optional['GameState'] = None) -> bool:
    """Check if card has Waterbound (can only occupy water sites)"""
    if Keyword.WATERBOUND in card.keywords: return True
    return _has_keyword_from_site(card, state, Keyword.WATERBOUND)

def get_ranged_value(card: Card) -> int:
    """Get ranged distance (0 means no ranged)"""
    return card.ranged_value

def get_movement_plus(card: Card) -> int:
    """Get movement bonus (0 means no bonus)"""
    return card.movement_plus_value

def can_exist_in_region(card: Card, region: Region, state: Optional['GameState'] = None) -> bool:
    """Check if unit can safely exist in a region"""
    if region == Region.SURFACE:
        return True  # Everything can be on surface
    elif region == Region.UNDERGROUND:
        return has_burrowing(card, state)
    elif region == Region.UNDERWATER:
        return has_submerge(card, state)
    elif region == Region.VOID:
        return has_voidwalk(card, state)
    return False

def can_move_between_regions(card: Card, from_region: Region, to_region: Region, state: Optional['GameState'] = None) -> bool:
    """Check if unit can move between two regions"""
    if from_region == to_region:
        return can_exist_in_region(card, from_region, state)

    if {from_region, to_region} == {Region.SURFACE, Region.UNDERGROUND}:
        return has_burrowing(card, state)

    if {from_region, to_region} == {Region.SURFACE, Region.UNDERWATER}:
        return has_submerge(card, state)

    if {from_region, to_region} == {Region.VOID, Region.SURFACE}:
        return has_voidwalk(card, state)

    if {from_region, to_region} == {Region.VOID, Region.UNDERGROUND}:
        return has_voidwalk(card, state) and has_burrowing(card, state)

    if {from_region, to_region} == {Region.VOID, Region.UNDERWATER}:
        return has_voidwalk(card, state) and has_submerge(card, state)

    return False


# ============================================================================
# MOVEMENT VALIDATION WITH KEYWORDS
# ============================================================================

def can_take_diagonal_step(card: Card, from_pos: Position, to_pos: Position, state: Optional['GameState'] = None) -> bool:
    """
    Check if a card can take a diagonal step.
    Diagonal movement requires Airborne.
    """
    dx = abs(to_pos.x - from_pos.x)
    dy = abs(to_pos.y - from_pos.y)
    if dx == 1 and dy == 1:
        return has_airborne(card, state)
    return True

def get_max_steps(card: Card, state: Optional['GameState'] = None) -> int:
    """Return the maximum number of steps a card can take (base 1, +Movement bonus)."""
    if has_immobile(card, state):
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

def apply_damage_reduction(target: Card, amount: int, source: Optional[Card] = None) -> tuple[int, bool]:
    """
    Applies damage reduction and immunity rules to the incoming damage.
    Returns (final_amount, is_immune).
    """
    reduction = 0
    is_immune = False
    
    def _source_has_sub_type(src: Optional[Card], sub: str) -> bool:
        if src is None or not src.sub_types:
            return False
        wanted = sub.lower()
        return any(part.strip().lower() == wanted for part in src.sub_types.split(","))

    for ability in target.static_abilities:
        if ability.get("type") == "damage_reduction":
            reduction += ability.get("amount", 0)
        elif ability.get("type") == "immunity":
            source_type = ability.get("source_type")
            if source_type and _source_has_sub_type(source, source_type):
                is_immune = True
                
    for ae in target.active_effects:
        if ae.effect_type == "damage_reduction":
            reduction += ae.metadata.get("amount", 0)
        elif ae.effect_type == "immunity":
            source_type = ae.metadata.get("source_type")
            if source_type and _source_has_sub_type(source, source_type):
                is_immune = True

    if is_immune:
        return 0, True
        
    final_amount = max(0, amount - reduction)
    return final_amount, False

# ============================================================================
# TARGETING AND PROTECTION
# ============================================================================

def can_be_targeted_by_attack(target: Card, attacker: Card) -> bool:
    """
    Check if target can be attacked.
    Airborne units can only be targeted by Airborne or Ranged attackers.
    Stealth units cannot be targeted by enemy attackers.
    """
    if has_stealth(target) and target.owner != attacker.owner:
        return False
        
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

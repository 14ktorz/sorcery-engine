"""
Abilities System - Keywords and Special Abilities
Implements keyword abilities from the rulebook and codex.

This module provides:
1. Keyword definitions and checking
2. Movement modifiers (Airborne, Burrowing, Submerge, Voidwalk)
3. Combat modifiers (Strike First, Lethal, etc.)
4. Ability parsing from card text

"""

import re
from typing import Set, Optional, Literal
from dataclasses import dataclass
from models import Card, CardType, Region, Position, Location

# ============================================================================
# KEYWORD DEFINITIONS
# ============================================================================

@dataclass
class Keywords:
    """
    Container for a card's keyword abilities.
    Keywords are parsed from card text or granted by effects.
    """
    # Movement Keywords
    airborne: bool = False           # Can fly, move diagonally, harder to hit
    burrowing: bool = False          # Can move underground, surface <-> underground
    submerge: bool = False           # Can move underwater, surface <-> underwater
    voidwalk: bool = False           # Can exist in void, move void <-> surface
    movement_plus: int = 0           # Extra steps when moving (Movement +X)
    
    # Combat Keywords
    strike_first: bool = False       # Strikes before enemy in combat
    lethal: bool = False             # Any damage kills
    ranged: int = 0                  # Ranged X (shoot projectiles X steps)
    
    # Status Keywords
    charge: bool = False             # Can tap on turn summoned (ignores summoning sickness)
    defender: bool = False           # Defensive posture / guard behavior
    stealth: bool = False            # Can't be targeted by opponent
    immobile: bool = False           # Can't take steps
    
    # State Keywords (these are states, not persistent abilities)
    disabled: bool = False           # Loses all abilities, can't act
    silenced: bool = False           # Loses all printed abilities
    
    def has_movement_ability(self) -> bool:
        """Check if card has any special movement ability"""
        return (self.airborne or self.burrowing or 
                self.submerge or self.voidwalk or 
                self.movement_plus > 0)
    
    def can_exist_in_region(self, region: Region) -> bool:
        """Check if unit can safely exist in a region"""
        if region == Region.SURFACE:
            return True  # Everything can be on surface
        elif region == Region.UNDERGROUND:
            return self.burrowing
        elif region == Region.UNDERWATER:
            return self.submerge
        elif region == Region.VOID:
            return self.voidwalk
        return False
    
    def can_move_to_region(self, from_region: Region, to_region: Region) -> bool:
        """Check if unit can move between two regions"""
        # Can always stay in same region (if can exist there)
        if from_region == to_region:
            return self.can_exist_in_region(from_region)
        
        # Surface <-> Underground (requires Burrowing)
        if {from_region, to_region} == {Region.SURFACE, Region.UNDERGROUND}:
            return self.burrowing
        
        # Surface <-> Underwater (requires Submerge)
        if {from_region, to_region} == {Region.SURFACE, Region.UNDERWATER}:
            return self.submerge
        
        # Void <-> Surface (requires Voidwalk)
        if {from_region, to_region} == {Region.VOID, Region.SURFACE}:
            return self.voidwalk
        
        # Void <-> Underground (requires both Voidwalk and Burrowing)
        if {from_region, to_region} == {Region.VOID, Region.UNDERGROUND}:
            return self.voidwalk and self.burrowing
        
        # Void <-> Underwater (requires both Voidwalk and Submerge)
        if {from_region, to_region} == {Region.VOID, Region.UNDERWATER}:
            return self.voidwalk and self.submerge
        
        # Underground <-> Underwater (not possible directly)
        if {from_region, to_region} == {Region.UNDERGROUND, Region.UNDERWATER}:
            return False
        
        return False

# ============================================================================
# KEYWORD PARSING
# ============================================================================

def parse_keywords_from_text(card_text: Optional[str]) -> Keywords:
    """
    Parse keywords from card text.
    
    This is a simple regex-based parser that looks for keyword abilities.
    In the future, this should be replaced with proper card text parsing.
    
    Args:
        card_text: The card's text field
    
    Returns:
        Keywords object with parsed abilities
    """
    if not card_text:
        return Keywords()
    
    keywords = Keywords()
    text_lower = card_text.lower()
    
    # Movement keywords
    if 'airborne' in text_lower or re.search(r'\bflying\b', text_lower):
        keywords.airborne = True
    
    if 'burrowing' in text_lower:
        keywords.burrowing = True
    
    if 'submerge' in text_lower:
        keywords.submerge = True
    
    if 'voidwalk' in text_lower:
        keywords.voidwalk = True
    
    # Movement +X (look for "Movement +1", "Movement +2", etc.)
    movement_match = re.search(r'movement \+(\d+)', text_lower)
    if movement_match:
        keywords.movement_plus = int(movement_match.group(1))
    
    # Combat keywords
    if 'strike first' in text_lower or 'strikes first' in text_lower:
        keywords.strike_first = True
    
    if 'lethal' in text_lower:
        keywords.lethal = True
    
    # Ranged X
    ranged_match = re.search(r'ranged (\d+)', text_lower)
    if ranged_match:
        keywords.ranged = int(ranged_match.group(1))
    elif 'ranged' in text_lower:
        keywords.ranged = 1  # Default Ranged is Ranged 1
    
    # Status keywords
    if 'charge' in text_lower:
        keywords.charge = True

    if re.search(r'\b(defender|guard)\b', text_lower):
        keywords.defender = True
    
    if 'stealth' in text_lower:
        keywords.stealth = True
    
    if 'immobile' in text_lower or "can't move" in text_lower:
        keywords.immobile = True
    
    return keywords

def get_card_keywords(card: Card) -> Keywords:
    """
    Get all keywords for a card.
    
    This checks:
    1. Parsed keywords from card text
    2. Temporary keywords from effects (TODO)
    
    Args:
        card: The card to check
    
    Returns:
        Keywords object
    """
    # Parse from card text
    keywords = parse_keywords_from_text(card.text)
    
    # TODO: Add keywords from temporary effects (auras, equipment, etc.)
    # For now, just return parsed keywords
    
    # Check disabled/silenced state
    # (these would be set by effects)
    keywords.disabled = getattr(card, 'disabled', False)
    keywords.silenced = getattr(card, 'silenced', False)
    
    return keywords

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
    keywords = get_card_keywords(card)
    
    # TODO: Need to check if card is on surface
    # For now, assume it is (will need GameState context)
    return keywords.airborne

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
    keywords = get_card_keywords(card)
    available = set()
    
    if same_position:
        # Vertical movement (surface <-> subsurface)
        if from_region == Region.SURFACE:
            # Can go down if have ability
            if keywords.burrowing:
                available.add(Region.UNDERGROUND)
            if keywords.submerge:
                available.add(Region.UNDERWATER)
        elif from_region == Region.UNDERGROUND:
            # Can go up if have burrowing
            if keywords.burrowing:
                available.add(Region.SURFACE)
        elif from_region == Region.UNDERWATER:
            # Can go up if have submerge
            if keywords.submerge:
                available.add(Region.SURFACE)
        elif from_region == Region.VOID:
            # Can go to surface if have voidwalk
            if keywords.voidwalk:
                available.add(Region.SURFACE)
                # Can also go directly to subsurface if have both abilities
                if keywords.burrowing:
                    available.add(Region.UNDERGROUND)
                if keywords.submerge:
                    available.add(Region.UNDERWATER)
    else:
        # Horizontal movement (to adjacent position)
        # Can move within same region if can exist there
        if keywords.can_exist_in_region(from_region):
            available.add(from_region)
        
        # Can also change regions if moving from void or to surface
        if from_region == Region.VOID and keywords.voidwalk:
            available.add(Region.SURFACE)
        elif from_region != Region.VOID:
            # From any non-void region, can potentially go to void
            if keywords.voidwalk:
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
    keywords = get_card_keywords(card)
    
    if keywords.immobile:
        return 0
    
    return 1 + keywords.movement_plus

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
    attacker_keywords = get_card_keywords(attacker)
    defender_keywords = get_card_keywords(defender)
    
    return (attacker_keywords.strike_first, defender_keywords.strike_first)

def is_lethal_damage(attacker: Card, damage: int) -> bool:
    """
    Check if damage from attacker is lethal (kills regardless of amount).
    
    Args:
        attacker: The attacking card
        damage: Amount of damage dealt
    
    Returns:
        True if damage is lethal (any positive amount kills)
    """
    keywords = get_card_keywords(attacker)
    return keywords.lethal and damage > 0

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
    target_keywords = get_card_keywords(target)
    attacker_keywords = get_card_keywords(attacker)
    
    # Stealth units can't be targeted by opponent
    # (checking this requires knowing if attacker is opponent, skip for now)
    # if target_keywords.stealth:
    #     return False
    
    # Airborne units can only be targeted by Airborne or Ranged attackers.
    if (
        target_keywords.airborne
        and not attacker_keywords.airborne
        and attacker_keywords.ranged <= 0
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
    moving_keywords = get_card_keywords(moving_unit)
    interceptor_keywords = get_card_keywords(interceptor)
    
    # Airborne units can only be intercepted by Airborne or Ranged
    if moving_keywords.airborne:
        return interceptor_keywords.airborne or interceptor_keywords.ranged > 0
    
    return True


def has_defender_or_guard(card: Card) -> bool:
    """
    Check if card has Defender/Guard keyword text.
    """
    keywords = get_card_keywords(card)
    return keywords.defender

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
    keywords = get_card_keywords(card)
    return keywords.charge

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

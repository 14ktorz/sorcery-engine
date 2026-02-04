"""
Advanced Combat System
Supports keyword abilities in combat.

Extends basic combat from actions.py with:
- Strike First mechanics
- Lethal damage
- Airborne targeting restrictions
- Multiple combatants (future)

Version: 0.3
"""

from typing import List, Tuple, Optional
from copy import deepcopy

from models import GameState, Card, CardType, Avatar
from actions import ValidationResult
from abilities import (
    get_card_keywords,
    should_strike_first,
    is_lethal_damage,
    can_be_targeted_by_attack,
    can_intercept
)


# ============================================================================
# COMBAT VALIDATION WITH KEYWORDS
# ============================================================================

def validate_attack_with_keywords(
    state: GameState,
    attacker_id: str,
    defender_id: Optional[str],
    player: str
) -> ValidationResult:
    """
    Validate an attack with keyword support.
    
    Adds to basic validation:
    - Airborne targeting restrictions
    - Stealth protection (future)
    
    Args:
        state: Current game state
        attacker_id: Attacking unit
        defender_id: Defending unit (or None for site attack)
        player: Player making the attack
    
    Returns:
        ValidationResult
    """
    # Get attacker
    attacker = state.get_card(attacker_id)
    if not attacker:
        return ValidationResult.fail("Attacker not found")
    
    if attacker.owner != player:
        return ValidationResult.fail("Not your unit")
    
    # Basic checks
    if attacker.tapped:
        return ValidationResult.fail("Attacker is tapped")
    
    keywords = get_card_keywords(attacker)
    if attacker.summoning_sick and not keywords.charge:
        return ValidationResult.fail("Attacker has summoning sickness")
    
    # If attacking a unit, check targeting restrictions
    if defender_id:
        defender = state.get_card(defender_id)
        if not defender:
            # Maybe it's an avatar
            if defender_id == state.p1_avatar.card.instance_id:
                defender = state.p1_avatar.card
            elif defender_id == state.p2_avatar.card.instance_id:
                defender = state.p2_avatar.card
            else:
                return ValidationResult.fail("Defender not found")
        
        # Check if can target this unit
        if not can_be_targeted_by_attack(defender, attacker):
            defender_keywords = get_card_keywords(defender)
            if defender_keywords.airborne:
                return ValidationResult.fail(
                    "Cannot attack Airborne unit (need Airborne)"
                )
            if defender_keywords.stealth:
                return ValidationResult.fail(
                    "Cannot target Stealth unit"
                )
    
    return ValidationResult.ok()


# ============================================================================
# STRIKE ORDER RESOLUTION
# ============================================================================

def resolve_combat(
    state: GameState,
    attacker_id: str,
    defender_id: str
) -> Tuple[GameState, List[str]]:
    """
    Resolve combat between two units.
    
    Handles:
    - Strike First mechanics
    - Lethal damage
    - Death checking
    
    Args:
        state: Current game state
        attacker_id: Attacking unit
        defender_id: Defending unit
    
    Returns:
        (new_state, combat_log)
        - new_state: Updated game state
        - combat_log: List of combat events for logging
    """
    new_state = deepcopy(state)
    log = []
    
    # Get combatants
    attacker = new_state.get_card(attacker_id)
    defender = new_state.get_card(defender_id)
    
    if not attacker or not defender:
        return state, ["Combat failed: combatant not found"]
    
    # Check strike order
    attacker_first, defender_first = should_strike_first(attacker, defender)
    
    if attacker_first and not defender_first:
        # Attacker strikes first alone
        log.append(f"{attacker.name} strikes first")
        _apply_strike(new_state, attacker, defender, log)
        
        # Check if defender died
        if not _is_alive(new_state, defender):
            log.append(f"{defender.name} dies before striking")
            return new_state, log
        
        # Defender strikes
        _apply_strike(new_state, defender, attacker, log)
    
    elif defender_first and not attacker_first:
        # Defender strikes first alone
        log.append(f"{defender.name} strikes first")
        _apply_strike(new_state, defender, attacker, log)
        
        # Check if attacker died
        if not _is_alive(new_state, attacker):
            log.append(f"{attacker.name} dies before striking")
            return new_state, log
        
        # Attacker strikes
        _apply_strike(new_state, attacker, defender, log)
    
    else:
        # Simultaneous strikes (both or neither have strike first)
        if attacker_first:
            log.append("Both units strike first (simultaneous)")
        else:
            log.append("Units strike simultaneously")
        
        _apply_strike(new_state, attacker, defender, log)
        _apply_strike(new_state, defender, attacker, log)
    
    return new_state, log


def _apply_strike(
    state: GameState,
    striker: Card,
    target: Card,
    log: List[str]
):
    """
    Apply a strike from striker to target.
    
    Modifies state in place.
    Adds to log.
    """
    if not striker.attack:
        log.append(f"{striker.name} has 0 power, no damage dealt")
        return
    
    damage = striker.attack
    
    # Check if disabled (disabled units don't strike)
    striker_keywords = get_card_keywords(striker)
    if striker_keywords.disabled:
        log.append(f"{striker.name} is disabled, cannot strike")
        return
    
    # Check for lethal
    if is_lethal_damage(striker, damage):
        log.append(f"{striker.name} deals {damage} LETHAL damage to {target.name}")
        # Lethal kills instantly regardless of power
        target.damage = target.defence if target.defence else 999
    else:
        log.append(f"{striker.name} deals {damage} damage to {target.name}")
        target.damage += damage
    
    # Check if target died
    if target.type == CardType.MINION:
        if target.defence and target.damage >= target.defence:
            log.append(f"{target.name} has {target.damage}/{target.defence} damage and dies")


def _is_alive(state: GameState, card: Card) -> bool:
    """Check if a card is still alive"""
    if card.type != CardType.MINION:
        return True  # Avatars handled separately
    
    if not card.defence:
        return True  # 0 power units need at least 1 damage to die
    
    return card.damage < card.defence


# ============================================================================
# ATTACK EXECUTION WITH KEYWORDS
# ============================================================================

def execute_attack_with_keywords(
    state: GameState,
    attacker_id: str,
    defender_id: str,
    player: str
) -> Tuple[GameState, ValidationResult, List[str]]:
    """
    Execute an attack between two units with keyword support.
    
    Args:
        state: Current game state
        attacker_id: Attacking unit
        defender_id: Defending unit
        player: Player making the attack
    
    Returns:
        (new_state, validation, combat_log)
    """
    # Validate
    validation = validate_attack_with_keywords(state, attacker_id, defender_id, player)
    if not validation.valid:
        return state, validation, []
    
    # Tap attacker
    new_state = deepcopy(state)
    attacker = new_state.get_card(attacker_id)
    attacker.tapped = True
    
    # Resolve combat
    new_state, combat_log = resolve_combat(new_state, attacker_id, defender_id)
    
    # Check for deaths
    from actions import check_minion_deaths
    new_state = check_minion_deaths(new_state)
    
    # Check win conditions
    new_state.check_win_conditions()
    
    return new_state, ValidationResult.ok(), combat_log


# ============================================================================
# DEFEND MECHANICS (FUTURE)
# ============================================================================

def can_defend_attack(
    state: GameState,
    defender_id: str,
    attack_location,  # Location of the attack
    attacker_id: str
) -> ValidationResult:
    """
    Check if a unit can defend an attack.
    
    Requirements:
    - Unit not tapped
    - Can reach attack location
    - If attacker is Airborne, defender needs Airborne or Ranged
    
    TODO: This requires full movement system integration
    
    Args:
        state: Current game state
        defender_id: Unit attempting to defend
        attack_location: Where the attack is happening
        attacker_id: The attacking unit
    
    Returns:
        ValidationResult
    """
    defender = state.get_card(defender_id)
    if not defender:
        return ValidationResult.fail("Defender not found")
    
    if defender.tapped:
        return ValidationResult.fail("Defender is tapped")
    
    attacker = state.get_card(attacker_id)
    if not attacker:
        return ValidationResult.fail("Attacker not found")
    
    # Check if can intercept (same as defend restrictions)
    if not can_intercept(defender, attacker):
        return ValidationResult.fail(
            "Cannot defend Airborne attacker (need Airborne or Ranged)"
        )
    
    # TODO: Check if defender can reach attack location
    # This requires movement system integration
    
    return ValidationResult.ok()


# ============================================================================
# INTERCEPT MECHANICS (FUTURE)
# ============================================================================

def can_intercept_movement(
    state: GameState,
    interceptor_id: str,
    moving_unit_id: str
) -> ValidationResult:
    """
    Check if a unit can intercept a moving unit.
    
    Requirements:
    - Interceptor at same location as moving unit
    - Interceptor not tapped
    - If moving unit is Airborne, interceptor needs Airborne or Ranged
    - Moving unit chose not to attack
    
    Args:
        state: Current game state
        interceptor_id: Unit attempting to intercept
        moving_unit_id: Unit that moved
    
    Returns:
        ValidationResult
    """
    interceptor = state.get_card(interceptor_id)
    if not interceptor:
        return ValidationResult.fail("Interceptor not found")
    
    if interceptor.tapped:
        return ValidationResult.fail("Interceptor is tapped")
    
    moving_unit = state.get_card(moving_unit_id)
    if not moving_unit:
        return ValidationResult.fail("Moving unit not found")
    
    # Check if can intercept
    if not can_intercept(interceptor, moving_unit):
        return ValidationResult.fail(
            "Cannot intercept Airborne unit (need Airborne or Ranged)"
        )
    
    # TODO: Check they're at same location
    
    return ValidationResult.ok()


# ============================================================================
# DAMAGE HELPERS
# ============================================================================

def deal_damage_to_card(
    state: GameState,
    card_id: str,
    damage: int,
    source_card_id: Optional[str] = None
) -> GameState:
    """
    Deal damage to a card.
    
    Handles:
    - Avatar life loss
    - Minion damage accumulation
    - Lethal damage
    - Death checking
    
    Args:
        state: Current game state
        card_id: Card receiving damage
        damage: Amount of damage
        source_card_id: Card dealing damage (for lethal check)
    
    Returns:
        Updated game state
    """
    new_state = deepcopy(state)
    
    # Check if target is avatar
    if card_id == new_state.p1_avatar.card.instance_id:
        new_state.p1_avatar.life -= damage
        new_state.check_win_conditions()
        return new_state
    elif card_id == new_state.p2_avatar.card.instance_id:
        new_state.p2_avatar.life -= damage
        new_state.check_win_conditions()
        return new_state
    
    # Otherwise it's a minion
    card = new_state.get_card(card_id)
    if not card:
        return state  # Card not found
    
    # Check for lethal
    is_lethal = False
    if source_card_id:
        source = new_state.get_card(source_card_id)
        if source:
            is_lethal = is_lethal_damage(source, damage)
    
    if is_lethal:
        # Lethal damage kills instantly
        card.damage = card.defence if card.defence else 999
    else:
        # Normal damage accumulates
        card.damage += damage
    
    # Check for deaths
    from actions import check_minion_deaths
    new_state = check_minion_deaths(new_state)
    
    return new_state


# ============================================================================
# NOTES
# ============================================================================

"""
TODO - Future Combat Features:

1. Multiple Combatants
   - Damage allocation
   - Strike order with multiple units
   - All combatants strike (not just first to die)

2. Ward
   - Prevent damage/destruction
   - Break ward instead
   - Can't have multiple wards

3. Ranged Combat
   - Projectile shooting
   - Hit first enemy in path
   - Damage friend and foe

4. Defend/Intercept Integration
   - Movement during defend
   - Target removal options
   - Multiple defenders

5. Combat Triggers
   - Genesis (when enters realm)
   - Deathrite (when dies)
   - Strike triggers
   - Damage triggers
"""

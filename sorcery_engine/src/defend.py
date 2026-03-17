"""
Defend System
Implements the Defend triggered ability (pg 24).

Defend is a triggered ability that allows units to move to an attack's 
location and join the fight. This can happen on opponent's turn.

Key Rules:
- Triggered when enemy attacks unit or site in defender's range of motion
- Defender taps and moves to attack location
- Can use movement abilities (Airborne, Burrowing, Movement +X, etc.)
- Multiple defenders allowed
- Defender's controller decides if original target stays in fight
- Only works on "attacks" (Move & Attack or explicit attack text)

"""

from typing import List, Tuple, Optional

from models import GameState, Position, Location, Region, CardType
from actions import ValidationResult
from effects import Effect, EffectType, resolve_effect
from execution_mode import ExecutionMode
import movement
from abilities import has_charge, has_cannot_move_to_defend, can_be_targeted_by_attack

# ============================================================================
# DEFEND VALIDATION
# ============================================================================

def can_defend(
    state: GameState,
    defender_id: str,
    attack_location: Location,
    player: str,
    attacker_id: Optional[str] = None,
) -> ValidationResult:
    """
    Check if a unit can defend against an attack.
    
    Requirements:
    - Unit must be controlled by defending player
    - Unit must not be tapped
    - Unit must not have summoning sickness
    - Attack location must be in unit's range of motion
    - Unit must be able to reach attack location (path validation)
    
    Args:
        state: Current game state
        defender_id: Unit attempting to defend
        attack_location: Location of the attack
        player: Player controlling defender
        attacker_id: Optional attacker for context-sensitive checks
    
    Returns:
        ValidationResult
    """
    # Get defender
    defender = state.get_card(defender_id)
    if not defender:
        return ValidationResult.fail("Defender not found")
    
    if defender.owner != player:
        return ValidationResult.fail("Not your unit")
    
    if defender.type not in [CardType.MINION, CardType.AVATAR]:
        return ValidationResult.fail("Only units can defend")
    
    # Check tapped/summoning sickness
    if defender.tapped:
        return ValidationResult.fail("Defender is tapped")
    
    if defender.summoning_sick and not has_charge(defender):
        return ValidationResult.fail("Defender has summoning sickness")

    # If attacker is known, defender must be targetable by that attacker.
    # (e.g. Airborne defenders cannot be targeted by non-Airborne attackers.)
    if attacker_id is not None:
        attacker = state.get_card(attacker_id)
        if attacker is None:
            for av in (state.p1_avatar, state.p2_avatar):
                if av is not None and av.card.instance_id == attacker_id:
                    attacker = av.card
                    break
        if attacker is not None and not can_be_targeted_by_attack(defender, attacker):
            return ValidationResult.fail("Defending unit cannot be targeted by this attacker")

    # Check if can reach attack location
    current_loc = movement.get_card_location(state, defender_id)
    if not current_loc:
        return ValidationResult.fail("Defender not on board")

    if current_loc == attack_location:
        return ValidationResult.ok()

    # Unit is at a different location — movement required.
    # "Can't move to defend" blocks this.
    if has_cannot_move_to_defend(defender):
        return ValidationResult.fail("Unit can't move to defend")

    path_validation = movement.validate_movement_path(
        state,
        defender_id,
        [current_loc, attack_location],
        player,
    )
    if not path_validation.valid:
        return ValidationResult.fail("Attack location not in range of motion")

    return ValidationResult.ok()

def validate_defend_movement(
    state: GameState,
    defender_id: str,
    attack_location: Location,
    player: str
) -> ValidationResult:
    """
    Validate that defender can move to attack location.
    
    Uses movement.py to validate the path.
    Defender can use all its movement abilities (Airborne, Movement +X, etc.)
    
    Args:
        state: Current game state
        defender_id: Defending unit
        attack_location: Where the attack is happening
        player: Player making defense
    
    Returns:
        ValidationResult
    """
    current_loc = movement.get_card_location(state, defender_id)
    if not current_loc:
        return ValidationResult.fail("Defender not on board")
    
    # Build path from current location to attack location
    # For now, simple direct path (movement.py handles complex paths)
    path = [current_loc, attack_location]
    
    # Validate using movement.py
    return movement.validate_movement_path(state, defender_id, path, player)

# ============================================================================
# DEFEND EXECUTION
# ============================================================================

def execute_defend(
    state: GameState,
    defender_id: str,
    attack_location: Location,
    player: str,
    remove_original_target: bool = False,
    mode: ExecutionMode = ExecutionMode.REAL,
) -> Tuple[GameState, ValidationResult, List[str]]:
    """
    Execute a defend action.
    
    Steps:
    1. Validate defender can defend
    2. Move defender to attack location
    3. Tap defender
    4. Optionally remove original target from fight
    5. Return new state with defender at attack location
    
    IMPORTANT: This function assumes it receives an already-isolated state copy.
    It mutates the state directly without deepcopy.
    
    Args:
        state: Current game state (already copied if needed)
        defender_id: Unit defending
        attack_location: Location of attack
        player: Player making defense
        remove_original_target: Whether to remove original target from fight
    
    Returns:
        (updated_state, validation_result, log_messages)
    """
    # Simulation mode must stay finite and avoid opening any reactive decision flow.
    # Defensive actions are treated as a no-op in simulation-only execution.
    if mode == ExecutionMode.SIMULATION:
        return state, ValidationResult.ok(), ["SIMULATION: defend skipped (no-op)."]

    # Validate
    validation = can_defend(state, defender_id, attack_location, player)
    if not validation.valid:
        return state, validation, []
    
    # Validate movement
    move_validation = validate_defend_movement(
        state, defender_id, attack_location, player
    )
    if not move_validation.valid:
        return state, move_validation, []
    
    log = []
    
    defender = state.get_card(defender_id)
    log.append(f"{defender.name} defends, moving to {attack_location.position}")
    
    # Move defender to attack location
    state = movement.move_card_to_location(
        state, defender_id, attack_location
    )
    
    # Tap defender
    state, _ = resolve_effect(
        state,
        Effect(effect_type=EffectType.TAP_CARD, target_card_id=defender_id),
        player,
    )
    defender = state.get_card(defender_id)  # Get updated reference
    log.append(f"{defender.name} taps to defend")
    
    # Original target removal handled by combat system
    if remove_original_target:
        log.append("Original target removed from fight")
    
    return state, ValidationResult.ok(), log

# ============================================================================
# DEFEND ENUMERATION
# ============================================================================

def enumerate_defend_actions(
    state: GameState,
    attack_location: Location,
    defending_player: str,
    attacker_id: Optional[str] = None,
) -> List[Tuple[str, Location, bool]]:
    """
    Enumerate all possible defend actions for a given attack.
    
    Returns list of (defender_id, attack_location, remove_original_target).
    
    Args:
        state: Current game state
        attack_location: Location being attacked
        defending_player: Player who can defend
    
    Returns:
        List of defend action tuples
    """
    actions = []
    
    # Check all minions on board
    for pos, square in state.board.squares.items():
        if square is None:
            continue
        
        # Check all units in all regions
        all_units = (
            square.units_on_surface +
            square.units_underground +
            square.units_underwater
        )
        
        for unit_id in all_units:
            unit = state.get_card(unit_id)
            if not unit or unit.owner != defending_player:
                continue
            
            # Check if can defend
            validation = can_defend(
                state, unit_id, attack_location, defending_player, attacker_id=attacker_id
            )
            if validation.valid:
                # Add both options: with and without removing target
                actions.append((unit_id, attack_location, False))
                actions.append((unit_id, attack_location, True))

    return actions

# ============================================================================
# INTEGRATION HELPERS
# ============================================================================

def get_defenders_in_range(
    state: GameState,
    attack_location: Location,
    defending_player: str,
    attacker_id: Optional[str] = None,
) -> List[str]:
    """
    Get all units that could defend at an attack location.
    
    Args:
        state: Current game state
        attack_location: Where attack is happening
        defending_player: Player who can defend
    
    Returns:
        List of defender IDs
    """
    defenders = []
    
    for pos, square in state.board.squares.items():
        if square is None:
            continue
        
        all_units = (
            square.units_on_surface +
            square.units_underground +
            square.units_underwater
        )
        
        for unit_id in all_units:
            unit = state.get_card(unit_id)
            if not unit or unit.owner != defending_player:
                continue
            
            validation = can_defend(
                state, unit_id, attack_location, defending_player, attacker_id=attacker_id
            )
            if validation.valid:
                defenders.append(unit_id)

    return defenders

def create_defend_opportunity(
    state: GameState,
    attack_location: Location,
    original_target_id: Optional[str],
    defending_player: str,
    attacker_id: Optional[str] = None,
) -> dict:
    """
    Create a defend opportunity data structure.
    
    This represents a moment when defense is possible.
    Used by combat system to allow defending player to choose defenders.
    
    Args:
        state: Current game state
        attack_location: Location of attack
        original_target_id: Unit or site being attacked (None for site)
        defending_player: Player who can defend
    
    Returns:
        Dict with defend opportunity data
    """
    defenders = get_defenders_in_range(
        state,
        attack_location,
        defending_player,
        attacker_id=attacker_id,
    )
    
    return {
        "attack_location": attack_location,
        "original_target_id": original_target_id,
        "defending_player": defending_player,
        "available_defenders": defenders,
        "can_remove_target": original_target_id is not None
    }

# ============================================================================
# COMBAT INTEGRATION
# ============================================================================

def apply_defenders_to_combat(
    state: GameState,
    attacker_id: str,
    defender_ids: List[str],
    attack_location: Location,
    remove_original_target: bool
) -> Tuple[GameState, List[str]]:
    """
    Apply multiple defenders to a combat.
    
    This is called by combat system when defenders are chosen.
    
    Args:
        state: Current game state
        attacker_id: Attacking unit
        defender_ids: List of units defending
        attack_location: Location of combat
        remove_original_target: Whether to remove original target
    
    Returns:
        (new_state, log_messages)
    """
    new_state = state
    all_logs = []
    
    # Execute each defend action
    for defender_id in defender_ids:
        defender = new_state.get_card(defender_id)
        
        new_state, result, logs = execute_defend(
            new_state,
            defender_id,
            attack_location,
            defender.owner,
            remove_original_target and defender_id == defender_ids[0]  # Only first defender removes target
        )
        
        if result.valid:
            all_logs.extend(logs)
        else:
            all_logs.append(f"Defend failed for {defender.name}: {result.error}")
    
    return new_state, all_logs

# ============================================================================
# RANGE OF MOTION
# ============================================================================

def is_in_range_of_motion(
    state: GameState,
    unit_id: str,
    target_location: Location
) -> bool:
    """
    Check if a location is in a unit's range of motion.
    
    Range of motion = all locations reachable using Move & Attack ability.
    
    Args:
        state: Current game state
        unit_id: Unit to check
        target_location: Location to reach
    
    Returns:
        True if location is reachable
    """
    reachable = movement.get_reachable_locations(state, unit_id)
    return target_location in reachable

"""
Forced Movement System
Implements Push, Pull, and Drag mechanics.

Forced movement moves units without tapping them and cannot be modified
by the unit's movement abilities (no Airborne, Burrowing, etc.).

Key Rules:
- Forced movement does NOT tap the unit
- Unit abilities do NOT modify forced movement steps
- Units that cannot move voluntarily CAN still be force-moved
- Must respect region boundaries (cannot push into void unless Voidwalk)
- Cannot push through/into occupied spaces (depends on card text)

Types:
- Push: Move unit away from source
- Pull: Move unit toward source  
- Drag: Move unit along with your movement

"""

from typing import List, Tuple, Optional

from models import GameState, Position, Location, Region, CardType
from actions import ValidationResult
from effects import Effect, EffectType, resolve_effect
import movement
from abilities import get_card_keywords

# ============================================================================
# DIRECTION CALCULATION
# ============================================================================

def get_push_direction(from_pos: Position, target_pos: Position) -> Tuple[int, int]:
    """
    Calculate push direction (away from source).
    
    Direction is calculated as unit vector from source to target.
    
    Args:
        from_pos: Source position (pusher)
        target_pos: Target position (unit being pushed)
    
    Returns:
        (dx, dy) direction tuple (each -1, 0, or 1)
    
    Examples:
        Pusher at (1,1), target at (2,1) -> push direction is (1, 0) [east]
        Pusher at (1,1), target at (1,2) -> push direction is (0, 1) [south]
        Pusher at (1,1), target at (2,2) -> push direction is (1, 1) [southeast]
    """
    dx = target_pos.x - from_pos.x
    dy = target_pos.y - from_pos.y
    
    # Normalize to unit vector
    if dx != 0:
        dx = 1 if dx > 0 else -1
    if dy != 0:
        dy = 1 if dy > 0 else -1
    
    return (dx, dy)

def get_pull_direction(from_pos: Position, target_pos: Position) -> Tuple[int, int]:
    """
    Calculate pull direction (toward source).
    
    Opposite of push direction.
    
    Args:
        from_pos: Source position (puller)
        target_pos: Target position (unit being pulled)
    
    Returns:
        (dx, dy) direction tuple (each -1, 0, or 1)
    """
    dx, dy = get_push_direction(from_pos, target_pos)
    return (-dx, -dy)

def apply_direction_to_position(
    pos: Position,
    direction: Tuple[int, int],
    steps: int = 1
) -> Position:
    """
    Apply a direction to a position for N steps.
    
    Args:
        pos: Starting position
        direction: (dx, dy) direction
        steps: Number of steps to move
    
    Returns:
        New position
    """
    dx, dy = direction
    return Position(
        pos.x + (dx * steps),
        pos.y + (dy * steps)
    )

# ============================================================================
# PUSH MECHANICS
# ============================================================================

def validate_push(
    state: GameState,
    target_id: str,
    source_pos: Position,
    steps: int = 1,
    respect_boundaries: bool = True
) -> ValidationResult:
    """
    Validate a push action.
    
    Args:
        state: Current game state
        target_id: Unit being pushed
        source_pos: Position of push source
        steps: Number of steps to push
        respect_boundaries: If True, cannot push into void (unless Voidwalk)
    
    Returns:
        ValidationResult
    """
    # Get target
    target = state.get_card(target_id)
    if not target:
        return ValidationResult.fail("Target not found")
    
    if target.type not in [CardType.MINION, CardType.AVATAR]:
        return ValidationResult.fail("Can only push units")
    
    # Get current location
    current_loc = movement.get_card_location(state, target_id)
    if not current_loc:
        return ValidationResult.fail("Target not on board")
    
    # Calculate push direction
    direction = get_push_direction(source_pos, current_loc.position)
    
    # Calculate destination
    dest_pos = apply_direction_to_position(current_loc.position, direction, steps)
    
    # Check if destination is valid
    if respect_boundaries:
        # Check if position is on the board (within 5x4 grid)
        if dest_pos.x < 0 or dest_pos.x >= 5 or dest_pos.y < 0 or dest_pos.y >= 4:
            return ValidationResult.fail("Cannot push off the board")
        
        # Check if destination has a site (or void if target has Voidwalk)
        dest_square = state.board.squares.get(dest_pos)
        if dest_square is None:  # Void
            keywords = get_card_keywords(target)
            if not keywords.voidwalk:
                return ValidationResult.fail("Cannot push into void (target lacks Voidwalk)")
    
    return ValidationResult.ok()

def execute_push(
    state: GameState,
    target_id: str,
    source_pos: Position,
    steps: int = 1,
    respect_boundaries: bool = True
) -> Tuple[GameState, ValidationResult, List[str]]:
    """
    Execute a push action.
    
    IMPORTANT: This function assumes it receives an already-isolated state copy.
    It mutates the state directly without deepcopy.
    
    Pushes unit away from source position.
    Does NOT tap the unit.
    Unit abilities do NOT affect the movement.
    
    Args:
        state: Current game state (already copied if needed)
        target_id: Unit to push
        source_pos: Position to push from
        steps: Number of steps
        respect_boundaries: Whether to respect boundaries
    
    Returns:
        (updated_state, validation_result, log_messages)
    """
    # Validate
    validation = validate_push(state, target_id, source_pos, steps, respect_boundaries)
    if not validation.valid:
        return state, validation, []
    
    log = []
    
    target = state.get_card(target_id)
    current_loc = movement.get_card_location(state, target_id)
    
    # Calculate push
    direction = get_push_direction(source_pos, current_loc.position)
    dest_pos = apply_direction_to_position(current_loc.position, direction, steps)
    dest_loc = Location(position=dest_pos, region=current_loc.region)
    
    log.append(f"{target.name} pushed {steps} step(s) from {current_loc.position} to {dest_pos}")
    
    # Execute movement (forced, so no tap)
    state = movement.move_card_to_location(state, target_id, dest_loc)
    
    # CRITICAL: Forced movement does NOT tap the unit
    # So we need to untap if movement.py tapped it
    target = state.get_card(target_id)
    if target.tapped:
        state, _ = resolve_effect(
            state,
            Effect(effect_type=EffectType.UNTAP_CARD, target_card_id=target_id),
            target.owner,
        )
        target = state.get_card(target_id)
        log.append(f"{target.name} does not tap from forced movement")
    
    return state, ValidationResult.ok(), log

# ============================================================================
# PULL MECHANICS
# ============================================================================

def validate_pull(
    state: GameState,
    target_id: str,
    source_pos: Position,
    steps: int = 1,
    respect_boundaries: bool = True
) -> ValidationResult:
    """
    Validate a pull action.
    
    Similar to push but direction is toward source.
    
    Args:
        state: Current game state
        target_id: Unit being pulled
        source_pos: Position pulling toward
        steps: Number of steps to pull
        respect_boundaries: If True, cannot pull into void
    
    Returns:
        ValidationResult
    """
    # Get target
    target = state.get_card(target_id)
    if not target:
        return ValidationResult.fail("Target not found")
    
    if target.type not in [CardType.MINION, CardType.AVATAR]:
        return ValidationResult.fail("Can only pull units")
    
    # Get current location
    current_loc = movement.get_card_location(state, target_id)
    if not current_loc:
        return ValidationResult.fail("Target not on board")
    
    # Calculate pull direction (toward source)
    direction = get_pull_direction(source_pos, current_loc.position)
    
    # Calculate destination
    dest_pos = apply_direction_to_position(current_loc.position, direction, steps)
    
    # Check boundaries
    if respect_boundaries:
        if dest_pos.x < 0 or dest_pos.x >= 5 or dest_pos.y < 0 or dest_pos.y >= 4:
            return ValidationResult.fail("Cannot pull off the board")
        
        dest_square = state.board.squares.get(dest_pos)
        if dest_square is None:
            keywords = get_card_keywords(target)
            if not keywords.voidwalk:
                return ValidationResult.fail("Cannot pull into void (target lacks Voidwalk)")
    
    return ValidationResult.ok()

def execute_pull(
    state: GameState,
    target_id: str,
    source_pos: Position,
    steps: int = 1,
    respect_boundaries: bool = True
) -> Tuple[GameState, ValidationResult, List[str]]:
    """
    Execute a pull action.
    
    IMPORTANT: This function assumes it receives an already-isolated state copy.
    It mutates the state directly without deepcopy.
    
    Pulls unit toward source position.
    Does NOT tap the unit.
    Unit abilities do NOT affect the movement.
    
    Args:
        state: Current game state (already copied if needed)
        target_id: Unit to pull
        source_pos: Position to pull toward
        steps: Number of steps
        respect_boundaries: Whether to respect boundaries
    
    Returns:
        (updated_state, validation_result, log_messages)
    """
    # Validate
    validation = validate_pull(state, target_id, source_pos, steps, respect_boundaries)
    if not validation.valid:
        return state, validation, []
    
    log = []
    
    target = state.get_card(target_id)
    current_loc = movement.get_card_location(state, target_id)
    
    # Calculate pull
    direction = get_pull_direction(source_pos, current_loc.position)
    dest_pos = apply_direction_to_position(current_loc.position, direction, steps)
    dest_loc = Location(position=dest_pos, region=current_loc.region)
    
    log.append(f"{target.name} pulled {steps} step(s) from {current_loc.position} to {dest_pos}")
    
    # Execute movement
    state = movement.move_card_to_location(state, target_id, dest_loc)
    
    # Untap if needed (forced movement doesn't tap)
    target = state.get_card(target_id)
    if target.tapped:
        state, _ = resolve_effect(
            state,
            Effect(effect_type=EffectType.UNTAP_CARD, target_card_id=target_id),
            target.owner,
        )
        target = state.get_card(target_id)
        log.append(f"{target.name} does not tap from forced movement")
    
    return state, ValidationResult.ok(), log

# ============================================================================
# DRAG MECHANICS
# ============================================================================

def validate_drag(
    state: GameState,
    dragger_id: str,
    dragged_id: str
) -> ValidationResult:
    """
    Validate that one unit can drag another.
    
    Requirements:
    - Both units must exist
    - Dragger and dragged must be at same location
    - Card text must allow dragging (checked externally)
    
    Args:
        state: Current game state
        dragger_id: Unit doing the dragging
        dragged_id: Unit being dragged
    
    Returns:
        ValidationResult
    """
    dragger = state.get_card(dragger_id)
    dragged = state.get_card(dragged_id)
    
    if not dragger:
        return ValidationResult.fail("Dragger not found")
    if not dragged:
        return ValidationResult.fail("Dragged unit not found")
    
    # Check both are at same location
    dragger_loc = movement.get_card_location(state, dragger_id)
    dragged_loc = movement.get_card_location(state, dragged_id)
    
    if not dragger_loc or not dragged_loc:
        return ValidationResult.fail("Units not on board")
    
    if dragger_loc != dragged_loc:
        return ValidationResult.fail("Units must be at same location to drag")
    
    return ValidationResult.ok()

def execute_drag(
    state: GameState,
    dragger_id: str,
    dragged_id: str,
    dest_location: Location
) -> Tuple[GameState, ValidationResult, List[str]]:
    """
    Execute a drag action.
    
    IMPORTANT: This function assumes it receives an already-isolated state copy.
    It mutates the state directly without deepcopy.
    
    When dragger moves, dragged unit moves with it.
    Dragged unit does NOT tap.
    
    Args:
        state: Current game state (already copied if needed)
        dragger_id: Unit dragging
        dragged_id: Unit being dragged
        dest_location: Where dragger is moving (dragged follows)
    
    Returns:
        (updated_state, validation_result, log_messages)
    """
    # Validate
    validation = validate_drag(state, dragger_id, dragged_id)
    if not validation.valid:
        return state, validation, []
    
    log = []
    
    dragger = state.get_card(dragger_id)
    dragged = state.get_card(dragged_id)
    
    log.append(f"{dragger.name} drags {dragged.name} to {dest_location.position}")
    
    # Move dragged unit to same destination
    state = movement.move_card_to_location(state, dragged_id, dest_location)
    
    # Untap dragged unit (forced movement doesn't tap)
    dragged = state.get_card(dragged_id)
    if dragged.tapped:
        state, _ = resolve_effect(
            state,
            Effect(effect_type=EffectType.UNTAP_CARD, target_card_id=dragged_id),
            dragged.owner,
        )
        dragged = state.get_card(dragged_id)
        log.append(f"{dragged.name} does not tap from being dragged")
    
    return state, ValidationResult.ok(), log

# ============================================================================
# COLLISION & BOUNDARY HANDLING
# ============================================================================

def find_push_destination_with_collision(
    state: GameState,
    target_id: str,
    source_pos: Position,
    steps: int,
    stop_on_collision: bool = True
) -> Optional[Position]:
    """
    Find push destination accounting for collisions.
    
    If stop_on_collision is True, push stops before hitting another unit.
    Otherwise, collision handling depends on card text.
    
    Args:
        state: Current game state
        target_id: Unit being pushed
        source_pos: Push source
        steps: Maximum steps
        stop_on_collision: Stop before hitting units
    
    Returns:
        Final destination or None if invalid
    """
    current_loc = movement.get_card_location(state, target_id)
    if not current_loc:
        return None
    
    direction = get_push_direction(source_pos, current_loc.position)
    
    # Step by step, checking for collisions
    for step in range(1, steps + 1):
        dest_pos = apply_direction_to_position(current_loc.position, direction, step)
        
        # Check board boundaries
        if dest_pos.x < 0 or dest_pos.x >= 5 or dest_pos.y < 0 or dest_pos.y >= 4:
            # Hit board edge, stop at previous position
            if step == 1:
                return None  # Can't move at all
            return apply_direction_to_position(current_loc.position, direction, step - 1)
        
        # Check for collision if enabled
        if stop_on_collision:
            dest_square = state.board.squares.get(dest_pos)
            if dest_square:
                # Check if any units at this location
                has_units = (
                    len(dest_square.units_on_surface) > 0 or
                    len(dest_square.units_underground) > 0 or
                    len(dest_square.units_underwater) > 0
                )
                if has_units:
                    # Stop before collision
                    if step == 1:
                        return None  # Can't move at all
                    return apply_direction_to_position(current_loc.position, direction, step - 1)
    
    # No collision, return final position
    return apply_direction_to_position(current_loc.position, direction, steps)

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def get_cardinal_direction_name(direction: Tuple[int, int]) -> str:
    """
    Get human-readable direction name.
    
    Args:
        direction: (dx, dy) tuple
    
    Returns:
        Direction name (e.g., "north", "southeast")
    """
    dx, dy = direction
    
    if dx == 0 and dy == -1:
        return "north"
    elif dx == 0 and dy == 1:
        return "south"
    elif dx == -1 and dy == 0:
        return "west"
    elif dx == 1 and dy == 0:
        return "east"
    elif dx == 1 and dy == -1:
        return "northeast"
    elif dx == 1 and dy == 1:
        return "southeast"
    elif dx == -1 and dy == -1:
        return "northwest"
    elif dx == -1 and dy == 1:
        return "southwest"
    else:
        return "unknown direction"

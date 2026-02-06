"""
Advanced Movement System
Supports multi-step movement, region changes, and keyword abilities.

This extends the basic movement in actions.py to support:
- Multiple steps (Movement +X)
- Region changes (Burrowing, Submerge, Voidwalk)
- Diagonal movement (Airborne)
- Movement validation with keywords

Version: 0.3
"""

from typing import List, Optional, Tuple
from copy import deepcopy

from models import GameState, Position, Region, Location, SiteSquare, Card, CardType
from actions import ValidationResult
from abilities import (
    get_card_keywords,
    can_take_diagonal_step,
    get_available_regions_for_step,
    get_max_steps
)


# ============================================================================
# REGION DETECTION
# ============================================================================

def get_card_region(state: GameState, card_id: str) -> Optional[Region]:
    """
    Determine which region a card is in.
    
    Args:
        state: Current game state
        card_id: Card instance ID
    
    Returns:
        Region the card is in, or None if not found
    """
    # Check surface of all sites
    for square in state.board.squares.values():
        if square is None:
            continue
        
        if card_id in square.units_on_surface:
            return Region.SURFACE
        
        if card_id in square.units_underground:
            return Region.UNDERGROUND
        
        if card_id in square.units_underwater:
            return Region.UNDERWATER
    
    # TODO: Check void (need to track void units)
    # For now, assume if not found on any site, it might be in void
    # This needs proper void tracking in GameState
    
    return None


def get_card_location(state: GameState, card_id: str) -> Optional[Location]:
    """
    Get the full location (position + region) of a card.
    
    Args:
        state: Current game state
        card_id: Card instance ID
    
    Returns:
        Location or None if not found
    """
    # Check all sites
    for pos, square in state.board.squares.items():
        if square is None:
            continue
        
        if card_id in square.units_on_surface:
            return Location(position=pos, region=Region.SURFACE)
        
        if card_id in square.units_underground:
            return Location(position=pos, region=Region.UNDERGROUND)
        
        if card_id in square.units_underwater:
            return Location(position=pos, region=Region.UNDERWATER)
    
    # TODO: Check void
    return None


def get_site_subsurface_region(site: SiteSquare) -> Region:
    """
    Get the subsurface region type for a site.
    
    Water sites have UNDERWATER subsurface.
    Land sites have UNDERGROUND subsurface.
    
    Args:
        site: The site to check
    
    Returns:
        UNDERGROUND or UNDERWATER
    """
    return Region.UNDERWATER if site.is_water_site() else Region.UNDERGROUND


# ============================================================================
# STEP VALIDATION
# ============================================================================

def validate_single_step(
    state: GameState,
    card: Card,
    from_location: Location,
    to_location: Location
) -> ValidationResult:
    """
    Validate a single step of movement.
    
    A step can be:
    1. Horizontal (adjacent position, same or different region)
    2. Vertical (same position, different region - going up/down)
    
    Args:
        state: Current game state
        card: The card attempting to move
        from_location: Starting location
        to_location: Target location
    
    Returns:
        ValidationResult
    """
    keywords = get_card_keywords(card)
    
    # Check if step is vertical (same position)
    same_position = from_location.position == to_location.position
    
    if same_position:
        # Vertical movement (surface <-> subsurface)
        return validate_vertical_step(state, card, from_location, to_location)
    else:
        # Horizontal movement (to adjacent position)
        return validate_horizontal_step(state, card, from_location, to_location)


def validate_vertical_step(
    state: GameState,
    card: Card,
    from_location: Location,
    to_location: Location
) -> ValidationResult:
    """
    Validate vertical movement (surface <-> subsurface).
    
    Requires:
    - Burrowing (for underground)
    - Submerge (for underwater)
    - Voidwalk (for void)
    
    Args:
        state: Current game state
        card: The card attempting to move
        from_location: Starting location
        to_location: Target location
    
    Returns:
        ValidationResult
    """
    keywords = get_card_keywords(card)
    
    # Check if can move between these regions
    if not keywords.can_move_to_region(from_location.region, to_location.region):
        return ValidationResult.fail(
            f"Cannot move from {from_location.region.value} to {to_location.region.value}"
        )
    
    # If moving to subsurface, check site type matches
    square = state.board.get_square(to_location.position)
    if square is None:
        if to_location.region != Region.VOID:
            return ValidationResult.fail("No site at target position")
    else:
        # Check subsurface type matches
        if to_location.region == Region.UNDERGROUND:
            if square.is_water_site():
                return ValidationResult.fail("Cannot go underground on water site")
        elif to_location.region == Region.UNDERWATER:
            if square.is_land_site():
                return ValidationResult.fail("Cannot go underwater on land site")
    
    return ValidationResult.ok()


def validate_horizontal_step(
    state: GameState,
    card: Card,
    from_location: Location,
    to_location: Location
) -> ValidationResult:
    """
    Validate horizontal movement (to adjacent position).
    
    Args:
        state: Current game state
        card: The card attempting to move
        from_location: Starting location
        to_location: Target location
    
    Returns:
        ValidationResult
    """
    keywords = get_card_keywords(card)
    
    # Check adjacency
    if not from_location.position.is_adjacent(to_location.position):
        return ValidationResult.fail("Positions not adjacent")
    
    # Check diagonal movement
    if not can_take_diagonal_step(card, from_location.position, to_location.position):
        return ValidationResult.fail("Cannot move diagonally (need Airborne)")
    
    # Check if can exist in target region
    if not keywords.can_exist_in_region(to_location.region):
        return ValidationResult.fail(
            f"Cannot exist in {to_location.region.value}"
        )
    
    # Check destination exists
    if to_location.region != Region.VOID:
        square = state.board.get_square(to_location.position)
        if square is None:
            if not keywords.voidwalk:
                return ValidationResult.fail("No site at target position")
    
    # If moving to subsurface, verify site type
    if to_location.region in (Region.UNDERGROUND, Region.UNDERWATER):
        square = state.board.get_square(to_location.position)
        if square is None:
            return ValidationResult.fail("No site for subsurface movement")
        
        expected_region = get_site_subsurface_region(square)
        if to_location.region != expected_region:
            return ValidationResult.fail(
                f"Site subsurface is {expected_region.value}, not {to_location.region.value}"
            )
    
    return ValidationResult.ok()


# ============================================================================
# MULTI-STEP MOVEMENT
# ============================================================================

def validate_movement_path(
    state: GameState,
    card_id: str,
    path: List[Location],
    player: str
) -> ValidationResult:
    """
    Validate a complete movement path.
    
    Args:
        state: Current game state
        card_id: Card attempting to move
        path: List of locations forming the path (including start)
        player: Player making the move
    
    Returns:
        ValidationResult
    """
    if not path:
        return ValidationResult.fail("Empty path")
    
    # Get card
    card = state.get_card(card_id)
    if not card:
        return ValidationResult.fail("Card not found")
    
    if card.owner != player:
        return ValidationResult.fail("Not your card")
    
    # Check basic movement requirements
    if card.tapped:
        return ValidationResult.fail("Card is tapped")
    
    keywords = get_card_keywords(card)
    if card.summoning_sick and not keywords.charge:
        return ValidationResult.fail("Card has summoning sickness")
    
    # Check step count
    max_steps = get_max_steps(card)
    num_steps = len(path) - 1  # Path includes starting position
    
    if num_steps > max_steps:
        return ValidationResult.fail(
            f"Too many steps: {num_steps} (max {max_steps})"
        )
    
    # Validate each step
    for i in range(len(path) - 1):
        from_loc = path[i]
        to_loc = path[i + 1]
        
        step_validation = validate_single_step(state, card, from_loc, to_loc)
        if not step_validation.valid:
            return ValidationResult.fail(
                f"Step {i+1} invalid: {step_validation.error}"
            )
    
    return ValidationResult.ok()


# ============================================================================
# MOVEMENT EXECUTION
# ============================================================================

def move_card_to_location(
    state: GameState,
    card_id: str,
    target_location: Location
) -> GameState:
    """
    Move a card to a new location.
    Updates the board state to reflect the movement.
    
    This is a low-level function that doesn't validate - 
    call validate_movement_path first!
    
    Args:
        state: Current game state
        card_id: Card to move
        target_location: Destination
    
    Returns:
        Updated game state
    """
    new_state = deepcopy(state)
    
    # Remove from current location
    current_location = get_card_location(new_state, card_id)
    if current_location:
        _remove_from_location(new_state, card_id, current_location)
    
    # Add to new location
    _add_to_location(new_state, card_id, target_location)
    
    return new_state


def _remove_from_location(
    state: GameState,
    card_id: str,
    location: Location
):
    """Remove card from a location (modifies state in place)"""
    square = state.board.get_square(location.position)
    
    if location.region == Region.SURFACE and square:
        if card_id in square.units_on_surface:
            square.units_on_surface.remove(card_id)
    elif location.region == Region.UNDERGROUND and square:
        if card_id in square.units_underground:
            square.units_underground.remove(card_id)
    elif location.region == Region.UNDERWATER and square:
        if card_id in square.units_underwater:
            square.units_underwater.remove(card_id)
    # TODO: Handle void


def _add_to_location(
    state: GameState,
    card_id: str,
    location: Location
):
    """Add card to a location (modifies state in place)"""
    square = state.board.get_square(location.position)
    
    if location.region == Region.SURFACE:
        if square:
            square.units_on_surface.append(card_id)
        # TODO: Handle void surface
    elif location.region == Region.UNDERGROUND:
        if square:
            square.units_underground.append(card_id)
    elif location.region == Region.UNDERWATER:
        if square:
            square.units_underwater.append(card_id)
    elif location.region == Region.VOID:
        # TODO: Track void units
        pass


# ============================================================================
# INTEGRATION WITH EXISTING SYSTEM
# ============================================================================

def validate_move_advanced(
    state: GameState,
    minion_id: str,
    target_location: Location,
    player: str
) -> ValidationResult:
    """
    Enhanced movement validation that supports keywords.
    
    This is a drop-in replacement for validate_move from actions.py
    that adds support for:
    - Region movement
    - Diagonal movement (Airborne)
    - Multiple steps (Movement +X)
    
    Args:
        state: Current game state
        minion_id: Minion to move
        target_location: Destination location
        player: Player making the move
    
    Returns:
        ValidationResult
    """
    # Get current location
    current_location = get_card_location(state, minion_id)
    if not current_location:
        return ValidationResult.fail("Minion not on board")
    
    # Build path (for now, assume direct path)
    # TODO: Path-finding for Movement +X
    path = [current_location, target_location]
    
    return validate_movement_path(state, minion_id, path, player)


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def get_reachable_locations(
    state: GameState,
    card_id: str
) -> List[Location]:
    """
    Get all locations a card can reach in one Move and Attack action.
    
    Useful for AI and UI.
    
    Args:
        state: Current game state
        card_id: Card to check
    
    Returns:
        List of reachable locations
    """
    current_location = get_card_location(state, card_id)
    if not current_location:
        return []
    
    card = state.get_card(card_id)
    if not card:
        return []
    
    max_steps = get_max_steps(card)
    
    # For now, just return adjacent locations
    # TODO: Implement proper BFS/pathfinding for Movement +X
    reachable = []
    
    current_pos = current_location.position
    keywords = get_card_keywords(card)
    
    # Check all adjacent positions
    for dx in [-1, 0, 1]:
        for dy in [-1, 0, 1]:
            if dx == 0 and dy == 0:
                continue
            
            try:
                target_pos = Position(current_pos.x + dx, current_pos.y + dy)
                
                # Check available regions at target
                for target_region in [Region.SURFACE, Region.UNDERGROUND, 
                                     Region.UNDERWATER, Region.VOID]:
                    target_location = Location(target_pos, target_region)
                    
                    # Try validation
                    path = [current_location, target_location]
                    if validate_movement_path(state, card_id, path, card.owner).valid:
                        reachable.append(target_location)
            
            except ValueError:
                continue
    
    return reachable


# ============================================================================
# NOTES
# ============================================================================

"""
TODO - Future Enhancements:

1. Pathfinding for Movement +X
   - BFS to find all reachable locations
   - Respect step limits and region changes
   
2. Void tracking in GameState
   - Add void_units to GameState or Board
   - Track units in void properly
   
3. Forced movement (push, pull, drag)
   - Different validation (ignores abilities)
   - Can move tapped/disabled units
   
4. Teleportation
   - No intermediate steps
   - Different validation rules
   
5. "Moves Freely" keyword
   - Infinite steps in defined area
   - No step cost for qualifying moves
"""

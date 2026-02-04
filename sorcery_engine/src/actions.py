"""
Sorcery: Contested Realm - Game Actions
Pure functions that validate and execute game actions
Version 0.2 - Added movement, combat, death/win conditions
"""

from typing import Optional, Tuple, List, Literal
from copy import deepcopy

from models import (
    GameState, Card, CardType, Phase, Position, SiteSquare,
    Region, Avatar, Thresholds
)


# ============================================================================
# VALIDATION RESULT
# ============================================================================

class ValidationResult:
    """Result of validating a game action"""
    def __init__(self, valid: bool, error: Optional[str] = None):
        self.valid = valid
        self.error = error

    @staticmethod
    def ok() -> 'ValidationResult':
        return ValidationResult(True)

    @staticmethod
    def fail(error: str) -> 'ValidationResult':
        return ValidationResult(False, error)

    def __bool__(self):
        return self.valid


# ============================================================================
# HELPER: CLOSEST POSITIONS
# ============================================================================

def find_closest_void_to_avatar(state: GameState, player: Literal["p1", "p2"]) -> List[Position]:
    """
    Find void positions closest to avatar (Manhattan distance)
    Returns list of all positions at minimum distance
    Used for "as close as possible to Avatar" rule (pg 20)
    """
    from setup import get_avatar_starting_position
    
    avatar_pos = get_avatar_starting_position(player)
    void_positions = [pos for pos, sq in state.board.squares.items() if sq is None]
    
    if not void_positions:
        return []
    
    # Calculate distances
    distances = [(pos, avatar_pos.manhattan_distance(pos)) for pos in void_positions]
    min_distance = min(d[1] for d in distances)
    
    # Return all positions at minimum distance
    return [pos for pos, dist in distances if dist == min_distance]


# ============================================================================
# SITE PLACEMENT VALIDATION (pg 20)
# ============================================================================

def validate_site_placement(
    state: GameState,
    position: Position,
    player: str
) -> ValidationResult:
    """
    Validate that a site can be placed at the given position
    Rules (pg 20):
    - Must be on void or rubble
    - Must be adjacent to another controlled site OR
      as close as possible to avatar if no sites controlled
    """
    # Check if position is void
    if not state.board.is_void(position):
        return ValidationResult.fail(f"Position {position} is not void")

    # Get all sites controlled by player
    controlled_sites = [
        square for square in state.board.squares.values()
        if square is not None and square.owner == player
    ]

    # If player has no sites, must be closest to avatar
    if not controlled_sites:
        closest_positions = find_closest_void_to_avatar(state, player)
        if position not in closest_positions:
            return ValidationResult.fail(
                f"First site must be as close as possible to avatar"
            )
        return ValidationResult.ok()

    # Check if adjacent to any controlled site
    for square in controlled_sites:
        if position.is_adjacent(square.position):
            return ValidationResult.ok()

    return ValidationResult.fail(
        f"Position must be adjacent to a controlled site"
    )


# ============================================================================
# SPELL CASTING VALIDATION (pg 17-19)
# ============================================================================

def validate_spell_cast(
    state: GameState,
    card: Card,
    player: str
) -> ValidationResult:
    """
    Validate that a spell can be cast
    Requirements (pg 17-19):
    - Must be in hand
    - Must have enough mana
    - Must meet elemental threshold
    - Must be active player's turn
    - Must be in main phase
    """
    # Check it's the player's turn
    if state.active_player != player:
        return ValidationResult.fail("Not your turn")

    # Check we're in main phase
    if state.phase != Phase.MAIN:
        return ValidationResult.fail(f"Cannot cast spells in {state.phase.value} phase")

    # Check card is in hand
    zones = state.get_active_zones() if player == state.active_player else state.get_inactive_zones()
    if card not in zones.hand:
        return ValidationResult.fail("Card not in hand")

    # Check mana cost
    if card.cost is not None:
        available_mana = state.get_active_mana()
        if available_mana < card.cost:
            return ValidationResult.fail(
                f"Insufficient mana: need {card.cost}, have {available_mana}"
            )

    # Check elemental threshold
    affinity = state.get_elemental_affinity(player)
    if not (card.thresholds <= affinity):
        return ValidationResult.fail(
            f"Insufficient elemental affinity"
        )

    return ValidationResult.ok()


# ============================================================================
# MINION SUMMONING VALIDATION (pg 19)
# ============================================================================

def validate_minion_summon(
    state: GameState,
    card: Card,
    target_position: Position,
    player: str
) -> ValidationResult:
    """
    Validate that a minion can be summoned
    Requirements (pg 19):
    - Must pass spell casting validation
    - Must target a site you control
    - Target must be on surface (default)
    """
    # First validate as spell
    spell_valid = validate_spell_cast(state, card, player)
    if not spell_valid:
        return spell_valid

    # Check card is a minion
    if card.type != CardType.MINION:
        return ValidationResult.fail("Card is not a minion")

    # Check target is a site
    square = state.board.get_square(target_position)
    if square is None:
        return ValidationResult.fail(f"No site at position {target_position}")

    # Check you control the site
    if square.owner != player:
        return ValidationResult.fail("You don't control that site")

    return ValidationResult.ok()


# ============================================================================
# AVATAR SITE PLACEMENT (pg 20)
# ============================================================================

def validate_avatar_play_site(
    state: GameState,
    site_card: Card,
    target_position: Position,
    player: str
) -> ValidationResult:
    """
    Validate Avatar's "Tap → Play or draw a site" ability
    Requirements (pg 20):
    - Must be active player
    - Must be in main phase
    - Avatar must not be tapped
    - Card must be a site
    - Card must be in hand
    - Position must be valid for site placement
    """
    # Check it's the player's turn
    if state.active_player != player:
        return ValidationResult.fail("Not your turn")

    # Check we're in main phase
    if state.phase != Phase.MAIN:
        return ValidationResult.fail(f"Cannot play sites in {state.phase.value} phase")

    # Check avatar is not tapped
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    if avatar.card.tapped:
        return ValidationResult.fail("Avatar is tapped")

    # Check card is a site
    if site_card.type != CardType.SITE:
        return ValidationResult.fail("Card is not a site")

    # Check card is in hand
    zones = state.get_active_zones()
    if site_card not in zones.hand:
        return ValidationResult.fail("Site not in hand")

    # Validate placement
    return validate_site_placement(state, target_position, player)


# ============================================================================
# MOVEMENT VALIDATION (pg 21)
# ============================================================================

def validate_move(
    state: GameState,
    minion_id: str,
    target_position: Position,
    player: str
) -> ValidationResult:
    """
    Validate a basic 1-step movement (surface only, v0.2)
    Requirements:
    - Must be your turn
    - Must be main phase  
    - Minion must exist and be controlled by player
    - Minion must not be tapped
    - Minion must not have summoning sickness
    - Target must be adjacent
    - Target must have a site (surface movement only)
    """
    if state.active_player != player:
        return ValidationResult.fail("Not your turn")
    
    if state.phase != Phase.MAIN:
        return ValidationResult.fail("Can only move in main phase")
    
    # Find minion
    minion = state.get_card(minion_id)
    if not minion:
        return ValidationResult.fail("Minion not found")
    
    if minion.owner != player:
        return ValidationResult.fail("Not your minion")
    
    if minion.tapped:
        return ValidationResult.fail("Minion is tapped")
    
    if minion.summoning_sick:
        return ValidationResult.fail("Minion has summoning sickness")
    
    # Find current position
    current_pos = state.board.find_minion_position(minion_id)
    if not current_pos:
        return ValidationResult.fail("Minion not on board")
    
    # Check adjacency
    if not current_pos.is_adjacent(target_position):
        return ValidationResult.fail("Target not adjacent")
    
    # Check target has a site (v0.2: surface only)
    if state.board.is_void(target_position):
        return ValidationResult.fail("Cannot move to void")
    
    return ValidationResult.ok()


# ============================================================================
# ATTACK VALIDATION (pg 22)
# ============================================================================

def validate_attack(
    state: GameState,
    attacker_id: str,
    target_id: Optional[str],  # minion/avatar id, or None for site
    target_position: Optional[Position],  # position if attacking site
    player: str
) -> ValidationResult:
    """
    Validate an attack
    Requirements:
    - Must be your turn
    - Must be main phase
    - Attacker must exist and be yours
    - Attacker must not be tapped
    - Attacker must not have summoning sickness
    - Target must be at same location as attacker
    - Target must be enemy (unit or site)
    """
    if state.active_player != player:
        return ValidationResult.fail("Not your turn")
    
    if state.phase != Phase.MAIN:
        return ValidationResult.fail("Can only attack in main phase")
    
    # Validate attacker
    attacker = state.get_card(attacker_id)
    if not attacker:
        return ValidationResult.fail("Attacker not found")
    
    if attacker.owner != player:
        return ValidationResult.fail("Not your minion")
    
    if attacker.tapped:
        return ValidationResult.fail("Attacker is tapped")
    
    if attacker.summoning_sick:
        return ValidationResult.fail("Attacker has summoning sickness")
    
    # Find attacker position
    attacker_pos = state.board.find_minion_position(attacker_id)
    if not attacker_pos:
        return ValidationResult.fail("Attacker not on board")
    
    # Validate target
    if target_id:
        # Attacking a unit or avatar
        target = state.get_card(target_id)
        if not target:
            # Maybe it's an avatar
            if target_id == state.p1_avatar.card.instance_id:
                target = state.p1_avatar.card
            elif target_id == state.p2_avatar.card.instance_id:
                target = state.p2_avatar.card
            else:
                return ValidationResult.fail("Target not found")
        
        # Check target is enemy
        if target.owner == player:
            return ValidationResult.fail("Cannot attack your own units")
        
        # Check target is at same location
        if target.type == CardType.MINION:
            target_pos = state.board.find_minion_position(target_id)
            if target_pos != attacker_pos:
                return ValidationResult.fail("Target not at same location")
        # Avatars don't have positions in v0.2, can attack from anywhere
    
    elif target_position:
        # Attacking a site
        site_square = state.board.get_square(target_position)
        if not site_square:
            return ValidationResult.fail("No site at target position")
        
        # Check site is enemy
        if site_square.owner == player:
            return ValidationResult.fail("Cannot attack your own site")
        
        # Check attacker is at that site
        if target_position != attacker_pos:
            return ValidationResult.fail("Must be at site to attack it")
    
    else:
        return ValidationResult.fail("Must specify target")
    
    return ValidationResult.ok()


# ============================================================================
# GAME ACTIONS (State Transformations)
# ============================================================================

def play_site(
    state: GameState,
    site_card: Card,
    target_position: Position,
    player: str
) -> Tuple[GameState, ValidationResult]:
    """
    Execute playing a site using Avatar's ability
    Returns (new_state, validation_result)
    If validation fails, returns original state unchanged
    """
    # Validate
    validation = validate_avatar_play_site(state, site_card, target_position, player)
    if not validation:
        return state, validation

    # Create new state (immutable update)
    new_state = deepcopy(state)

    # Remove from hand
    zones = new_state.get_active_zones()
    zones.hand.remove(site_card)

    # Create site square
    site_square = SiteSquare(
        position=target_position,
        site=site_card,
        owner=player
    )

    # Place on board
    new_state.board.place_site(target_position, site_square)

    # Tap avatar (pg 20)
    avatar = new_state.p1_avatar if player == "p1" else new_state.p2_avatar
    avatar.card.tapped = True

    # Site provides 1 mana immediately when it enters (pg 17)
    current_mana = new_state.get_active_mana()
    new_state.set_active_mana(current_mana + 1)

    return new_state, ValidationResult.ok()


def cast_minion(
    state: GameState,
    minion_card: Card,
    target_position: Position,
    player: str,
    caster_id: Optional[str] = None  # Which spellcaster casts it (default: avatar)
) -> Tuple[GameState, ValidationResult]:
    """
    Execute casting a minion spell
    Returns (new_state, validation_result)
    Minion enters untapped but with summoning sickness (pg 19)
    
    v0.4: Now triggers Genesis when minion enters
    """
    # Validate
    validation = validate_minion_summon(state, minion_card, target_position, player)
    if not validation:
        return state, validation

    # Create new state
    new_state = deepcopy(state)

    # Remove from hand
    zones = new_state.get_active_zones()
    zones.hand.remove(minion_card)

    # Pay mana cost
    if minion_card.cost is not None:
        current_mana = new_state.get_active_mana()
        new_state.set_active_mana(current_mana - minion_card.cost)

    # Set summoning sickness
    minion_card.summoning_sick = True
    minion_card.tapped = False  # Enters untapped (pg 19)

    # Place minion on surface of target site
    square = new_state.board.get_square(target_position)
    square.units_on_surface.append(minion_card.instance_id)

    # Register card
    new_state.register_card(minion_card)
    
    # v0.4: Trigger Genesis
    from triggers import check_and_trigger_genesis
    new_state, genesis_log = check_and_trigger_genesis(
        new_state, minion_card.instance_id, player
    )
    # TODO: Return genesis_log for game runner to display

    return new_state, ValidationResult.ok()


def cast_magic(
    state: GameState,
    magic_card: Card,
    player: str,
    **targets
) -> Tuple[GameState, ValidationResult]:
    """
    Execute casting a magic spell (pg 9)
    Magic resolves immediately and goes to graveyard
    
    v0.4: Now executes real spell effects for implemented spells
    
    Args:
        state: Current game state
        magic_card: The magic card being cast
        player: Player casting the spell
        **targets: Target parameters (e.g., target_unit_id="minion123")
    
    Returns:
        (new_state, validation_result)
    """
    # Validate as spell
    validation = validate_spell_cast(state, magic_card, player)
    if not validation:
        return state, validation

    # Check it's a magic
    if magic_card.type != CardType.MAGIC:
        return state, ValidationResult.fail("Card is not a magic")

    # Create new state
    new_state = deepcopy(state)

    # Remove from hand
    zones = new_state.get_active_zones()
    zones.hand.remove(magic_card)

    # Pay mana cost
    if magic_card.cost is not None:
        current_mana = new_state.get_active_mana()
        new_state.set_active_mana(current_mana - magic_card.cost)

    # v0.4: Execute spell effect (if implemented)
    from magic_spells import execute_magic_effect, can_cast_magic
    
    if can_cast_magic(magic_card.name):
        # Get caster ID (default to avatar)
        avatar = new_state.p1_avatar if player == "p1" else new_state.p2_avatar
        caster_id = avatar.card.instance_id
        
        # Execute effect
        new_state, effect_result = execute_magic_effect(
            new_state, magic_card, caster_id, **targets
        )
        
        if not effect_result.valid:
            # Effect failed - still goes to graveyard but note the error
            # TODO: Log error
            pass
    else:
        # Spell not implemented - just resolves with no effect
        # TODO: Log that spell has no effect yet
        pass

    # Go to graveyard
    zones.graveyard.append(magic_card)

    return new_state, ValidationResult.ok()


def move_minion(
    state: GameState,
    minion_id: str,
    target_position: Position,
    player: str
) -> Tuple[GameState, ValidationResult]:
    """
    Execute moving a minion (taps it)
    v0.2: 1 step, surface only
    """
    # Validate
    validation = validate_move(state, minion_id, target_position, player)
    if not validation:
        return state, validation

    # Create new state
    new_state = deepcopy(state)

    # Find current position
    current_pos = new_state.board.find_minion_position(minion_id)
    current_square = new_state.board.get_square(current_pos)
    target_square = new_state.board.get_square(target_position)

    # Remove from current position
    current_square.units_on_surface.remove(minion_id)

    # Add to target position
    target_square.units_on_surface.append(minion_id)

    # Tap the minion
    minion = new_state.get_card(minion_id)
    minion.tapped = True

    return new_state, ValidationResult.ok()


def attack_unit(
    state: GameState,
    attacker_id: str,
    defender_id: str,
    player: str
) -> Tuple[GameState, ValidationResult]:
    """
    Execute attack on enemy unit or avatar
    Both units strike simultaneously (pg 22)
    v0.2: No defend/intercept, just 1v1 fight
    """
    # Validate
    validation = validate_attack(state, attacker_id, defender_id, None, player)
    if not validation:
        return state, validation

    # Create new state
    new_state = deepcopy(state)

    # Tap attacker
    attacker = new_state.get_card(attacker_id)
    attacker.tapped = True

    # Get defender
    defender = new_state.get_card(defender_id)
    if not defender:
        # Check if it's an avatar
        if defender_id == new_state.p1_avatar.card.instance_id:
            defender_avatar = new_state.p1_avatar
            # Avatar takes damage -> life loss
            if attacker.attack:
                defender_avatar.life -= attacker.attack
                new_state.check_win_conditions()
            return new_state, ValidationResult.ok()
        elif defender_id == new_state.p2_avatar.card.instance_id:
            defender_avatar = new_state.p2_avatar
            if attacker.attack:
                defender_avatar.life -= attacker.attack
                new_state.check_win_conditions()
            return new_state, ValidationResult.ok()
        else:
            return state, ValidationResult.fail("Defender not found")

    # Fight: simultaneous strikes (pg 22)
    if attacker.attack:
        defender.damage += attacker.attack
    
    if defender.attack and defender.type == CardType.MINION:
        attacker.damage += defender.attack

    # Check for deaths
    new_state = check_minion_deaths(new_state)
    new_state.check_win_conditions()

    return new_state, ValidationResult.ok()


def attack_site(
    state: GameState,
    attacker_id: str,
    target_position: Position,
    player: str
) -> Tuple[GameState, ValidationResult]:
    """
    Execute attack on enemy site (pg 23)
    Attacking site causes life loss to controlling avatar
    """
    # Validate
    validation = validate_attack(state, attacker_id, None, target_position, player)
    if not validation:
        return state, validation

    # Create new state
    new_state = deepcopy(state)

    # Tap attacker
    attacker = new_state.get_card(attacker_id)
    attacker.tapped = True

    # Get site
    site_square = new_state.board.get_square(target_position)
    site_owner = site_square.owner

    # Avatar loses life equal to attacker's power
    if attacker.attack:
        if site_owner == "p1":
            new_state.p1_avatar.life -= attacker.attack
        else:
            new_state.p2_avatar.life -= attacker.attack

    new_state.check_win_conditions()

    return new_state, ValidationResult.ok()


def check_minion_deaths(state: GameState) -> GameState:
    """
    Check all minions for death (damage >= power) and move to graveyard
    Returns updated state
    
    v0.4: Now triggers Deathrite when minions die
    """
    for square in state.board.squares.values():
        if square is None:
            continue
        
        # Check units on surface
        dead_units = []
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if unit and unit.type == CardType.MINION:
                # Minion dies if damage >= power (using defence as power for now)
                if unit.defence and unit.damage >= unit.defence:
                    dead_units.append(unit_id)
        
        # Remove dead units and move to graveyard
        for unit_id in dead_units:
            unit = state.get_card(unit_id)
            
            # v0.4: Trigger Deathrite BEFORE moving to graveyard
            from triggers import check_and_trigger_deathrite
            state, deathrite_log = check_and_trigger_deathrite(
                state, unit_id, unit.owner
            )
            # TODO: Return deathrite_log for game runner to display
            
            # Then move to graveyard
            square.units_on_surface.remove(unit_id)
            if unit.owner == "p1":
                state.p1_zones.graveyard.append(unit)
            else:
                state.p2_zones.graveyard.append(unit)
    
    return state


# ============================================================================
# PHASE TRANSITIONS (pg 16)
# ============================================================================

def start_phase(state: GameState, draw_from: Literal["atlas", "spellbook", "none"] = "spellbook") -> GameState:
    """
    Execute start phase (pg 16):
    1. Untap all cards
    2. Sites provide mana
    3. TODO: Trigger start-of-turn abilities
    4. Draw a card (skip if first player's first turn)
    
    draw_from: which deck to draw from ("atlas", "spellbook", or "none" to skip)
    """
    new_state = deepcopy(state)
    player = new_state.active_player
    zones = new_state.get_active_zones()
    avatar = new_state.get_active_avatar()

    # Step 1: Untap all cards
    avatar.card.tapped = False
    
    # Untap cards in hand
    for card in zones.hand:
        card.tapped = False
    
    # Untap minions on board and remove summoning sickness
    for square in new_state.board.squares.values():
        if square is not None:
            for unit_id in square.units_on_surface:
                unit = new_state.get_card(unit_id)
                if unit:
                    unit.tapped = False
                    unit.summoning_sick = False

    # Step 2: Calculate mana from sites
    mana = 0
    for square in new_state.board.squares.values():
        if square is not None and square.owner == player:
            mana += 1
    new_state.set_active_mana(mana)

    # Step 3: TODO - Trigger abilities

    # Step 4: Draw a card
    if not (new_state.first_turn_no_draw and player == "p1"):
        if draw_from == "atlas":
            if len(zones.atlas) > 0:
                card = zones.atlas.pop(0)
                zones.hand.append(card)
            else:
                # Empty deck = loss
                new_state.winner = "p2" if player == "p1" else "p1"
                new_state.game_over = True
        elif draw_from == "spellbook":
            if len(zones.spellbook) > 0:
                card = zones.spellbook.pop(0)
                zones.hand.append(card)
            else:
                # Empty deck = loss
                new_state.winner = "p2" if player == "p1" else "p1"
                new_state.game_over = True
        # else draw_from == "none": skip draw

    # Clear first turn flag after first player's first turn
    if new_state.turn == 1 and player == "p1":
        new_state.first_turn_no_draw = False

    # Move to main phase
    new_state.phase = Phase.MAIN

    return new_state


def end_phase(state: GameState) -> GameState:
    """
    Execute end phase (pg 16):
    1. TODO: Trigger end-of-turn abilities
    2. Remove damage from minions
    3. End turn effects
    4. Pass turn to other player
    """
    new_state = deepcopy(state)

    # Step 1: TODO - Trigger abilities

    # Step 2: Remove damage from minions
    for square in new_state.board.squares.values():
        if square is not None:
            for unit_id in square.units_on_surface:
                card = new_state.get_card(unit_id)
                if card and card.type == CardType.MINION:
                    card.damage = 0

    # Step 3: TODO - End turn effects

    # Reset both players' mana before passing turn
    new_state.p1_mana = 0
    new_state.p2_mana = 0

    # Step 4: Pass turn
    new_state.active_player = "p2" if new_state.active_player == "p1" else "p1"
    
    # Increment turn when p1 starts their turn (full round completed)
    if new_state.active_player == "p1":
        new_state.turn += 1
    
    new_state.phase = Phase.START

    return new_state


def advance_phase(state: GameState, draw_from: Literal["atlas", "spellbook", "none"] = "spellbook") -> GameState:
    """
    Advance to next phase based on current phase
    draw_from only matters in START phase
    """
    if state.phase == Phase.START:
        return start_phase(state, draw_from)
    elif state.phase == Phase.MAIN:
        # Transition to end phase
        new_state = deepcopy(state)
        new_state.phase = Phase.END
        return new_state
    elif state.phase == Phase.END:
        return end_phase(state)
    return state

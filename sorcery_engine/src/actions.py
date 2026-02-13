"""
Sorcery: Contested Realm - Game Actions
Pure functions that validate and execute game actions

"""

from typing import Optional, Tuple, List, Literal
from copy import deepcopy

from models import (
    GameState, Card, CardType, Phase, Position, SiteSquare,
    Region, Avatar, Thresholds
)
from abilities import can_be_targeted_by_attack, get_card_keywords, has_defender_or_guard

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
# DEATH'S DOOR SYSTEM (pg 11, 23)
# ============================================================================

def apply_damage_to_avatar(
    state: GameState,
    avatar_owner: Literal["p1", "p2"],
    damage: int
) -> GameState:
    """
    Apply damage to an avatar with Death's Door mechanics.
    
    Rulebook (pg 11):
    "When an Avatar's life is reduced to 0, they are now at death's door 
    and can no longer gain life. At that moment, the wounded Avatar becomes 
    immune to damage for the rest of that turn. After that brief and 
    desperate window, any damage dealt to the Avatar is a death blow, 
    finally severing their connection to the realm and signaling their defeat."
    
    Rulebook (pg 23):
    "Damage dealt to an Avatar with one or more life reduces their life by 
    that amount. Damage dealt to an Avatar on death's door causes a death 
    blow and ends the game."
    
    Args:
        state: Current game state
        avatar_owner: "p1" or "p2"
        damage: Amount of damage to deal
    
    Returns:
        Updated game state (may have game_over=True)
    """
    if damage <= 0:
        return state  # No damage, no effect
    
    avatar = state.p1_avatar if avatar_owner == "p1" else state.p2_avatar
    
    # Check if at death's door
    if avatar.at_deaths_door:
        # Check immunity
        if avatar.deaths_door_immunity_turn == state.turn:
            # Still immune this turn - no effect
            return state
        else:
            # Immunity ended - DEATH BLOW!
            state.game_over = True
            state.winner = "p2" if avatar_owner == "p1" else "p1"
            return state
    
    # Not at death's door - apply damage as life loss
    avatar.life -= damage
    
    # Check if entering death's door
    if avatar.life <= 0:
        avatar.life = 0
        avatar.at_deaths_door = True
        avatar.deaths_door_immunity_turn = state.turn
        # Don't end game yet - immune for rest of THIS turn
    
    return state

def apply_life_loss_to_avatar(
    state: GameState,
    avatar_owner: Literal["p1", "p2"],
    life_loss: int
) -> GameState:
    """
    Apply life loss to an avatar (NOT damage).
    
    Rulebook (pg 23):
    "Attacking site cannot deliver a death blow because it causes the 
    controlling Avatar to lose life, not take damage directly."
    
    Life loss can put Avatar at death's door, but cannot deliver death blow.
    
    Args:
        state: Current game state
        avatar_owner: "p1" or "p2"
        life_loss: Amount of life to lose
    
    Returns:
        Updated game state
    """
    if life_loss <= 0:
        return state
    
    avatar = state.p1_avatar if avatar_owner == "p1" else state.p2_avatar
    
    # Life loss does NOT cause death blow, even if at death's door
    if not avatar.at_deaths_door:
        avatar.life -= life_loss
        
        # Can enter death's door from life loss
        if avatar.life <= 0:
            avatar.life = 0
            avatar.at_deaths_door = True
            avatar.deaths_door_immunity_turn = state.turn
    
    # If already at death's door, life loss has no effect
    return state

def can_avatar_gain_life(avatar: Avatar) -> bool:
    """
    Check if avatar can gain life.
    
    Rulebook (pg 11):
    "When an Avatar's life is reduced to 0, they are now at death's door 
    and can no longer gain life."
    
    Args:
        avatar: The avatar to check
    
    Returns:
        True if can gain life, False if at death's door
    """
    return not avatar.at_deaths_door


def _get_unit_position(state: GameState, unit_id: str) -> Optional[Position]:
    """
    Resolve surface position for a unit (minion or avatar).
    """
    if unit_id == state.p1_avatar.card.instance_id:
        from setup import get_avatar_starting_position
        return get_avatar_starting_position("p1")
    if unit_id == state.p2_avatar.card.instance_id:
        from setup import get_avatar_starting_position
        return get_avatar_starting_position("p2")
    return state.board.find_minion_position(unit_id)


def _card_has_sub_type(card: Card, subtype: str) -> bool:
    if not card.sub_types:
        return False
    wanted = subtype.lower()
    return any(part.strip().lower() == wanted for part in card.sub_types.split(","))


def is_automaton_artifact(card: Card) -> bool:
    return card.type == CardType.ARTIFACT and _card_has_sub_type(card, "Automaton")


def is_monument_artifact(card: Card) -> bool:
    return card.type == CardType.ARTIFACT and _card_has_sub_type(card, "Monument")


def _get_card_surface_position(state: GameState, card_id: str) -> Optional[Position]:
    """
    Resolve surface position for any board card we currently support.
    """
    pos = _get_unit_position(state, card_id)
    if pos is not None:
        return pos
    return state.board.find_artifact_position(card_id)


def _can_act_while_summoning_sick(card: Card) -> bool:
    """
    Charge allows paying tap-cost abilities on summon turn.
    """
    return get_card_keywords(card).charge


def _unit_can_initiate_attack(card: Card) -> bool:
    """
    Defender/Guard units are dedicated to defense.
    """
    return not has_defender_or_guard(card)


def _enemy_guard_units_at_position(
    state: GameState,
    position: Position,
    attacking_player: str,
) -> list[str]:
    """
    Return enemy Defender/Guard units currently at this surface position.
    """
    square = state.board.get_square(position)
    if square is None:
        return []

    guards: list[str] = []
    for unit_id in square.units_on_surface:
        unit = state.get_card(unit_id)
        if unit is None or unit.owner == attacking_player:
            continue
        if has_defender_or_guard(unit):
            guards.append(unit_id)
    return guards


_DIRECTION_DELTAS = {
    "up": (0, -1),
    "down": (0, 1),
    "left": (-1, 0),
    "right": (1, 0),
}


def get_ranged_hit_target_id(
    state: GameState,
    shooter_id: str,
    direction: str,
    max_steps: int,
) -> Optional[str]:
    """
    Resolve the first unit hit by a ranged projectile.
    """
    shooter_pos = _get_unit_position(state, shooter_id)
    if shooter_pos is None:
        return None

    delta = _DIRECTION_DELTAS.get(direction)
    if delta is None:
        return None
    dx, dy = delta

    for step in range(1, max_steps + 1):
        try:
            pos = Position(shooter_pos.x + (dx * step), shooter_pos.y + (dy * step))
        except ValueError:
            break

        square = state.board.get_square(pos)
        if square is not None:
            for unit_id in square.units_on_surface:
                if unit_id != shooter_id:
                    return unit_id

        if pos == _get_unit_position(state, state.p1_avatar.card.instance_id):
            if shooter_id != state.p1_avatar.card.instance_id:
                return state.p1_avatar.card.instance_id
        if pos == _get_unit_position(state, state.p2_avatar.card.instance_id):
            if shooter_id != state.p2_avatar.card.instance_id:
                return state.p2_avatar.card.instance_id

    return None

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
    Validate Avatar's "Tap â†’ Play or draw a site" ability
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
    Validate a basic 1-step movement (surface only, current)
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
    
    # Find moving unit
    minion = state.get_card(minion_id)
    if not minion:
        return ValidationResult.fail("Minion not found")

    if minion.owner != player:
        return ValidationResult.fail("Not your minion")

    if is_monument_artifact(minion):
        return ValidationResult.fail("Monument cannot move")

    if minion.type not in {CardType.MINION, CardType.ARTIFACT}:
        return ValidationResult.fail("Only units can move")

    if minion.type == CardType.ARTIFACT and not is_automaton_artifact(minion):
        return ValidationResult.fail("Only Automaton artifacts can move")

    if minion.tapped:
        return ValidationResult.fail("Minion is tapped")
    
    if minion.summoning_sick and not _can_act_while_summoning_sick(minion):
        return ValidationResult.fail("Minion has summoning sickness")
    
    # Find current position
    current_pos = state.board.find_minion_position(minion_id)
    if not current_pos:
        return ValidationResult.fail("Minion not on board")
    
    # Check adjacency
    if not current_pos.is_adjacent(target_position):
        return ValidationResult.fail("Target not adjacent")
    
    # Check target has a site (surface only)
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
    player: str,
    ignore_turn_restrictions: bool = False,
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
    if not ignore_turn_restrictions:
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

    if attacker.type not in {CardType.MINION, CardType.AVATAR, CardType.ARTIFACT}:
        return ValidationResult.fail("Only units can attack")

    if attacker.type == CardType.ARTIFACT and not is_automaton_artifact(attacker):
        return ValidationResult.fail("Only Automaton artifacts can attack")

    if is_monument_artifact(attacker):
        return ValidationResult.fail("Monument cannot attack")
    
    if attacker.tapped:
        return ValidationResult.fail("Attacker is tapped")
    
    if attacker.summoning_sick and not _can_act_while_summoning_sick(attacker):
        return ValidationResult.fail("Attacker has summoning sickness")

    if not _unit_can_initiate_attack(attacker):
        return ValidationResult.fail("Defender/Guard units cannot initiate attacks")
    
    # Find attacker position
    attacker_pos = _get_card_surface_position(state, attacker_id)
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
        
        # Check target is at same location (including avatars and artifacts).
        target_pos = _get_card_surface_position(state, target_id)
        if target_pos != attacker_pos:
            return ValidationResult.fail("Target not at same location")

        enemy_guards = _enemy_guard_units_at_position(state, attacker_pos, player)
        if enemy_guards and target_id not in enemy_guards:
            return ValidationResult.fail("Must target an enemy Defender/Guard unit first")

        if not can_be_targeted_by_attack(target, attacker):
            return ValidationResult.fail("Cannot target this unit with this attacker")
    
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

        enemy_guards = _enemy_guard_units_at_position(state, attacker_pos, player)
        if enemy_guards:
            return ValidationResult.fail("Cannot attack site while enemy Defender/Guard is present")
    
    else:
        return ValidationResult.fail("Must specify target")
    
    return ValidationResult.ok()


def validate_use_ranged(
    state: GameState,
    shooter_id: str,
    direction: Literal["up", "down", "left", "right"],
    player: str,
    ignore_turn_restrictions: bool = False,
) -> ValidationResult:
    """
    Validate Ranged keyword activated ability.
    Tap -> shoot a projectile up to ranged distance; first hit unit is struck.
    """
    if not ignore_turn_restrictions:
        if state.active_player != player:
            return ValidationResult.fail("Not your turn")
        if state.phase != Phase.MAIN:
            return ValidationResult.fail("Can only use ranged in main phase")

    shooter = state.get_card(shooter_id)
    if shooter is None:
        return ValidationResult.fail("Shooter not found")
    if shooter.owner != player:
        return ValidationResult.fail("Not your unit")

    if shooter.type not in {CardType.MINION, CardType.AVATAR, CardType.ARTIFACT}:
        return ValidationResult.fail("Only units can use ranged")
    if shooter.type == CardType.ARTIFACT and not is_automaton_artifact(shooter):
        return ValidationResult.fail("Only Automaton artifacts can use ranged")
    if is_monument_artifact(shooter):
        return ValidationResult.fail("Monument cannot use ranged")

    if shooter.tapped:
        return ValidationResult.fail("Shooter is tapped")
    if shooter.summoning_sick and not _can_act_while_summoning_sick(shooter):
        return ValidationResult.fail("Shooter has summoning sickness")

    keywords = get_card_keywords(shooter)
    if keywords.ranged <= 0:
        return ValidationResult.fail("Unit does not have Ranged")

    if direction not in _DIRECTION_DELTAS:
        return ValidationResult.fail("Invalid direction")

    if _get_unit_position(state, shooter_id) is None:
        return ValidationResult.fail("Shooter not on board")

    hit_target_id = get_ranged_hit_target_id(state, shooter_id, direction, keywords.ranged)
    if hit_target_id is None:
        return ValidationResult.fail("No unit hit by ranged projectile")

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
    Execute casting a minion spell.
    Returns (new_state, validation_result).
    Minion enters untapped but with summoning sickness (pg 19).
    
    Now triggers Genesis when minion enters
    Uses state_consistency to ensure card moves hand â†’ board correctly
    """
    # Validate
    validation = validate_minion_summon(state, minion_card, target_position, player)
    if not validation:
        return state, validation

    # Create new state
    from copy import deepcopy
    new_state = deepcopy(state)

    # Pay mana cost
    if minion_card.cost is not None:
        current_mana = new_state.get_active_mana()
        new_state.set_active_mana(current_mana - minion_card.cost)

    # Set summoning sickness
    minion_card.summoning_sick = True
    minion_card.tapped = False  # Enters untapped (pg 19)

    # Get target square
    square = new_state.board.get_square(target_position)
    
    # CRITICAL: Use state_consistency to move card hand â†’ board
    from state_consistency import move_card_from_hand_to_board
    move_card_from_hand_to_board(new_state, minion_card, square.units_on_surface)

    # Register card
    new_state.register_card(minion_card)
    
    # Trigger Genesis
    try:
        from triggers import check_and_trigger_genesis
        new_state, genesis_log = check_and_trigger_genesis(
            new_state, minion_card.instance_id, player
        )
        # TODO: Return genesis_log for game runner to display
    except ImportError:
        pass  # Triggers not available

    return new_state, ValidationResult.ok()

def cast_magic(
    state: GameState,
    magic_card: Card,
    player: str,
    **targets
) -> Tuple[GameState, ValidationResult]:
    """
    Execute casting a magic spell (pg 9).
    Magic resolves immediately and goes to graveyard.

    CRITICAL: Must ensure card moves hand -> cemetery, never duplicates.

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

    try:
        from magic_spells import (
            can_cast_magic_spell,
            execute_magic_effect,
            get_spell_targeting_info,
        )
    except ImportError as exc:
        return state, ValidationResult.fail(f"Magic system unavailable: {exc}")

    if not can_cast_magic_spell(magic_card.name):
        return state, ValidationResult.fail(
            f"Magic spell '{magic_card.name}' not implemented yet (cast disabled)"
        )

    normalized_targets = dict(targets)
    targeting_info = get_spell_targeting_info(magic_card.name)
    if targeting_info and targeting_info.get("requires_target"):
        target_type = targeting_info.get("target_type")
        if (
            target_type == "minion"
            and "target_minion_id" not in normalized_targets
            and "target_unit_id" in normalized_targets
        ):
            normalized_targets["target_minion_id"] = normalized_targets.pop("target_unit_id")
        elif (
            target_type == "unit"
            and "target_unit_id" not in normalized_targets
            and "target_minion_id" in normalized_targets
        ):
            normalized_targets["target_unit_id"] = normalized_targets.pop("target_minion_id")

    # Create new state only after confirming this cast is currently supported.
    from copy import deepcopy
    new_state = deepcopy(state)

    # Pay mana cost.
    if magic_card.cost is not None:
        current_mana = new_state.get_active_mana()
        new_state.set_active_mana(current_mana - magic_card.cost)

    # Get caster ID (default to avatar in current model).
    avatar = new_state.p1_avatar if player == "p1" else new_state.p2_avatar
    caster_id = avatar.card.instance_id

    # Execute effect. Invalid targets/effect aborts this cast.
    new_state, effect_result = execute_magic_effect(
        new_state, magic_card, caster_id, **normalized_targets
    )
    if not effect_result.valid:
        return state, effect_result

    # CRITICAL: Move card hand -> graveyard using state_consistency
    from state_consistency import move_card_from_hand_to_graveyard
    move_card_from_hand_to_graveyard(new_state, magic_card)

    return new_state, ValidationResult.ok()


def validate_cast_artifact(
    state: GameState,
    artifact_card: Card,
    target_position: Position,
    player: str,
) -> ValidationResult:
    """
    Validate casting an artifact onto a controlled site.
    """
    spell_valid = validate_spell_cast(state, artifact_card, player)
    if not spell_valid:
        return spell_valid

    if artifact_card.type != CardType.ARTIFACT:
        return ValidationResult.fail("Card is not an artifact")

    square = state.board.get_square(target_position)
    if square is None:
        return ValidationResult.fail("No site at target position")
    if square.owner != player:
        return ValidationResult.fail("You don't control that site")

    return ValidationResult.ok()


def cast_artifact(
    state: GameState,
    artifact_card: Card,
    target_position: Position,
    player: str,
) -> Tuple[GameState, ValidationResult]:
    """
    Cast an artifact as a permanent.

    - Automaton: enters as a unit on surface.
    - Other artifacts (including Monument): enter on artifact surface slot.
    """
    validation = validate_cast_artifact(state, artifact_card, target_position, player)
    if not validation:
        return state, validation

    new_state = deepcopy(state)

    if artifact_card.cost is not None:
        current_mana = new_state.get_active_mana()
        new_state.set_active_mana(current_mana - artifact_card.cost)

    square = new_state.board.get_square(target_position)

    from state_consistency import remove_card_from_hand

    remove_card_from_hand(new_state, artifact_card)
    artifact_card.bearer_id = None
    artifact_card.carried_artifact_ids = []
    artifact_card.tapped = False

    if is_automaton_artifact(artifact_card):
        artifact_card.summoning_sick = True
        if artifact_card.instance_id not in square.units_on_surface:
            square.units_on_surface.append(artifact_card.instance_id)
    else:
        artifact_card.summoning_sick = False
        if artifact_card.instance_id not in square.artifacts_on_surface:
            square.artifacts_on_surface.append(artifact_card.instance_id)

    new_state.register_card(artifact_card)
    return new_state, ValidationResult.ok()

def move_minion(
    state: GameState,
    minion_id: str,
    target_position: Position,
    player: str
) -> Tuple[GameState, ValidationResult]:
    """
    Execute moving a minion (taps it)
    1 step, surface only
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
    
    # Track that this unit moved this turn (for drop artifact validation)
    new_state.units_that_moved_this_turn.add(minion_id)

    return new_state, ValidationResult.ok()


def validate_pick_up_artifact(
    state: GameState,
    unit_id: str,
    artifact_id: str,
    player: str,
) -> ValidationResult:
    """
    Validate pick up artifact action.

    Rules:
    - Active player's main phase
    - Unit controlled by player
    - Artifact on same square
    - Artifact currently has no bearer
    - Unit hasn't picked up this turn (once per turn, pg 25)
    """
    if state.active_player != player:
        return ValidationResult.fail("Not your turn")
    if state.phase != Phase.MAIN:
        return ValidationResult.fail("Can only pick up artifacts in main phase")

    unit = state.get_card(unit_id)
    if unit is None:
        return ValidationResult.fail("Unit not found")
    if unit.owner != player:
        return ValidationResult.fail("Not your unit")
    if unit.type not in {CardType.MINION, CardType.AVATAR}:
        return ValidationResult.fail("Only units can pick up artifacts")
    
    # Once per turn validation (pg 25)
    if unit_id in state.units_picked_up_this_turn:
        return ValidationResult.fail("Unit has already picked up an artifact this turn")

    artifact = state.get_card(artifact_id)
    if artifact is None:
        return ValidationResult.fail("Artifact not found")
    if artifact.type != CardType.ARTIFACT:
        return ValidationResult.fail("Target is not an artifact")
    if is_automaton_artifact(artifact) or is_monument_artifact(artifact):
        return ValidationResult.fail("This artifact type cannot be picked up")
    if artifact.bearer_id is not None:
        return ValidationResult.fail("Artifact already has a bearer")

    unit_pos = _get_unit_position(state, unit_id)
    if unit_pos is None:
        return ValidationResult.fail("Unit is not on board")
    artifact_pos = state.board.find_artifact_position(artifact_id)
    if artifact_pos is None:
        return ValidationResult.fail("Artifact is not on board")
    if artifact_pos != unit_pos:
        return ValidationResult.fail("Artifact must be on the same square as unit")

    return ValidationResult.ok()


def pick_up_artifact(
    state: GameState,
    unit_id: str,
    artifact_id: str,
    player: str,
) -> Tuple[GameState, ValidationResult]:
    """
    Execute pick up artifact action.
    """
    validation = validate_pick_up_artifact(state, unit_id, artifact_id, player)
    if not validation:
        return state, validation

    new_state = deepcopy(state)
    unit = new_state.get_card(unit_id)
    artifact = new_state.get_card(artifact_id)
    artifact_pos = new_state.board.find_artifact_position(artifact_id)
    square = new_state.board.get_square(artifact_pos)

    if artifact_id in square.artifacts_on_surface:
        square.artifacts_on_surface.remove(artifact_id)
    artifact.bearer_id = unit_id
    if artifact_id not in unit.carried_artifact_ids:
        unit.carried_artifact_ids.append(artifact_id)
    
    # Track that this unit picked up this turn (once per turn rule)
    new_state.units_picked_up_this_turn.add(unit_id)

    return new_state, ValidationResult.ok()


def validate_drop_artifact(
    state: GameState,
    unit_id: str,
    artifact_id: str,
    player: str,
) -> ValidationResult:
    """
    Validate drop artifact action.
    
    Rules (pg 25):
    - Once per turn per unit
    - Unit hasn't interacted with the realm this turn (moved, attacked, etc)
    """
    if state.active_player != player:
        return ValidationResult.fail("Not your turn")
    if state.phase != Phase.MAIN:
        return ValidationResult.fail("Can only drop artifacts in main phase")

    unit = state.get_card(unit_id)
    if unit is None:
        return ValidationResult.fail("Unit not found")
    if unit.owner != player:
        return ValidationResult.fail("Not your unit")
    if unit.type not in {CardType.MINION, CardType.AVATAR}:
        return ValidationResult.fail("Only units can drop artifacts")
    
    # Once per turn validation (pg 25)
    if unit_id in state.units_dropped_this_turn:
        return ValidationResult.fail("Unit has already dropped an artifact this turn")
    
    # Cannot drop if unit has interacted with realm this turn (pg 25)
    if unit_id in state.units_that_moved_this_turn:
        return ValidationResult.fail("Unit has moved this turn and cannot drop artifacts")

    artifact = state.get_card(artifact_id)
    if artifact is None:
        return ValidationResult.fail("Artifact not found")
    if artifact.type != CardType.ARTIFACT:
        return ValidationResult.fail("Target is not an artifact")
    if is_automaton_artifact(artifact) or is_monument_artifact(artifact):
        return ValidationResult.fail("This artifact type cannot be dropped")
    if artifact.bearer_id != unit_id:
        return ValidationResult.fail("Artifact is not carried by this unit")
    if artifact_id not in unit.carried_artifact_ids:
        return ValidationResult.fail("Unit does not carry this artifact")

    unit_pos = _get_unit_position(state, unit_id)
    if unit_pos is None:
        return ValidationResult.fail("Unit is not on board")
    if state.board.get_square(unit_pos) is None:
        return ValidationResult.fail("Cannot drop artifact to void")

    return ValidationResult.ok()


def drop_artifact(
    state: GameState,
    unit_id: str,
    artifact_id: str,
    player: str,
) -> Tuple[GameState, ValidationResult]:
    """
    Execute drop artifact action.
    """
    validation = validate_drop_artifact(state, unit_id, artifact_id, player)
    if not validation:
        return state, validation

    new_state = deepcopy(state)
    unit = new_state.get_card(unit_id)
    artifact = new_state.get_card(artifact_id)
    unit_pos = _get_unit_position(new_state, unit_id)
    square = new_state.board.get_square(unit_pos)

    artifact.bearer_id = None
    unit.carried_artifact_ids = [aid for aid in unit.carried_artifact_ids if aid != artifact_id]
    if artifact_id not in square.artifacts_on_surface:
        square.artifacts_on_surface.append(artifact_id)
    
    # Track that this unit dropped this turn (once per turn rule)
    new_state.units_dropped_this_turn.add(unit_id)

    return new_state, ValidationResult.ok()

def attack_unit(
    state: GameState,
    attacker_id: str,
    defender_id: str,
    player: str,
    ignore_turn_restrictions: bool = False,
) -> Tuple[GameState, ValidationResult]:
    """
    Execute attack on enemy unit or avatar.
    Both units strike simultaneously (pg 22).
    
    Now uses combat.py for proper keyword handling (Strike First, Lethal, etc)
          and ensures IMMEDIATE death checking after combat.
    """
    # Special case: Attacking avatar directly
    defender_is_avatar = False
    if defender_id == state.p1_avatar.card.instance_id or defender_id == state.p2_avatar.card.instance_id:
        defender_is_avatar = True
    
    if defender_is_avatar:
        # Validate basic attack
        validation = validate_attack(
            state,
            attacker_id,
            defender_id,
            None,
            player,
            ignore_turn_restrictions=ignore_turn_restrictions,
        )
        if not validation:
            return state, validation
        
        # Create new state
        from copy import deepcopy
        new_state = deepcopy(state)
        
        # Tap attacker
        attacker = new_state.get_card(attacker_id)
        attacker.tapped = True
        
        # Avatar takes damage (pg 11, 23)
        if attacker.attack:
            target_player = "p1" if defender_id == new_state.p1_avatar.card.instance_id else "p2"
            new_state = apply_damage_to_avatar(new_state, target_player, attacker.attack)
        
        # Check win conditions (might be death blow)
        new_state.check_win_conditions()
        
        return new_state, ValidationResult.ok()
    
    # Normal unit vs unit combat - use advanced combat system
    try:
        from combat import execute_attack_with_keywords
        new_state, validation, combat_log = execute_attack_with_keywords(
            state,
            attacker_id,
            defender_id,
            player,
            ignore_turn_restrictions=ignore_turn_restrictions,
        )
        return new_state, validation
    except ImportError:
        # Fallback: Simple combat without keywords
        # Validate
        validation = validate_attack(
            state,
            attacker_id,
            defender_id,
            None,
            player,
            ignore_turn_restrictions=ignore_turn_restrictions,
        )
        if not validation:
            return state, validation

        # Create new state
        from copy import deepcopy
        new_state = deepcopy(state)

        # Tap attacker
        attacker = new_state.get_card(attacker_id)
        attacker.tapped = True

        # Get defender
        defender = new_state.get_card(defender_id)
        if not defender:
            return state, ValidationResult.fail("Defender not found")

        # Fight: simultaneous strikes (pg 22)
        if attacker.attack:
            defender.damage += attacker.attack
        
        if defender.attack and defender.type in {CardType.MINION, CardType.ARTIFACT}:
            attacker.damage += defender.attack

        # CRITICAL: Check for deaths IMMEDIATELY after combat
        new_state = check_minion_deaths(new_state)
        
        # Check win conditions (might be death blow)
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

    # Avatar loses life equal to attacker's power (pg 23)
    # Important: This is LIFE LOSS, not damage, so cannot deliver death blow
    if attacker.attack:
        new_state = apply_life_loss_to_avatar(new_state, site_owner, attacker.attack)

    # No need to check win conditions - life loss cannot cause death blow
    
    return new_state, ValidationResult.ok()


def use_ranged(
    state: GameState,
    shooter_id: str,
    direction: Literal["up", "down", "left", "right"],
    player: str,
    ignore_turn_restrictions: bool = False,
) -> Tuple[GameState, ValidationResult]:
    """
    Execute the Ranged keyword activated ability.
    """
    validation = validate_use_ranged(
        state=state,
        shooter_id=shooter_id,
        direction=direction,
        player=player,
        ignore_turn_restrictions=ignore_turn_restrictions,
    )
    if not validation.valid:
        return state, validation

    new_state = deepcopy(state)
    shooter = new_state.get_card(shooter_id)
    shooter_keywords = get_card_keywords(shooter)

    hit_target_id = get_ranged_hit_target_id(
        new_state, shooter_id, direction, shooter_keywords.ranged
    )
    if hit_target_id is None:
        return state, ValidationResult.fail("No unit hit by ranged projectile")

    shooter.tapped = True
    damage = shooter.attack or 0
    if damage > 0:
        from combat import deal_damage_to_card

        new_state = deal_damage_to_card(
            new_state,
            hit_target_id,
            damage,
            source_card_id=shooter_id,
        )
    else:
        new_state.check_win_conditions()

    return new_state, ValidationResult.ok()

def check_minion_deaths(state: GameState) -> GameState:
    """
    Check destructible permanents for death (damage >= defence) and move to graveyard.
    Returns updated state.
    """
    from copy import deepcopy
    new_state = deepcopy(state)

    def _is_destroyed(card: Card) -> bool:
        if card.defence is None:
            return False
        if card.defence == 0:
            return card.damage > 0
        return card.damage >= card.defence

    all_destroyed_cards: list[tuple[str, Card, Position]] = []

    # PHASE 1: Find destroyed cards on board.
    for pos, square in new_state.board.squares.items():
        if square is None:
            continue

        # Units on board (minions + unit-like artifacts such as automatons).
        for region_name, region_list in [
            ("surface", square.units_on_surface),
            ("underground", square.units_underground),
            ("underwater", square.units_underwater)
        ]:
            for unit_id in list(region_list):
                unit = new_state.get_card(unit_id)
                if not unit:
                    print(f"WARNING: Unit {unit_id} on board but not found in state!")
                    continue

                if unit.type not in {CardType.MINION, CardType.ARTIFACT}:
                    continue
                if _is_destroyed(unit):
                    all_destroyed_cards.append((unit_id, unit, pos))

        # Surface artifact permanents (includes monuments).
        for artifact_id in list(square.artifacts_on_surface):
            artifact = new_state.get_card(artifact_id)
            if artifact is None or artifact.type != CardType.ARTIFACT:
                continue
            if _is_destroyed(artifact):
                all_destroyed_cards.append((artifact_id, artifact, pos))

    # PHASE 2: Process destruction/death.
    processed: set[str] = set()
    for card_id, card, pos in all_destroyed_cards:
        if card_id in processed:
            continue
        processed.add(card_id)

        # Trigger Deathrite only for minions.
        if card.type == CardType.MINION:
            try:
                from triggers import check_and_trigger_deathrite
                new_state, _ = check_and_trigger_deathrite(new_state, card_id, card.owner)
            except (ImportError, Exception):
                pass

        # Drop carried artifacts when a bearing unit dies.
        death_square = new_state.board.get_square(pos)
        if death_square is not None and card.carried_artifact_ids:
            for artifact_id in list(card.carried_artifact_ids):
                artifact = new_state.get_card(artifact_id)
                if artifact is None or artifact.type != CardType.ARTIFACT:
                    continue
                artifact.bearer_id = None
                if artifact_id not in death_square.artifacts_on_surface:
                    death_square.artifacts_on_surface.append(artifact_id)
            card.carried_artifact_ids = []

        # Remove reverse bearer link if destroyed card is an artifact currently carried.
        if card.type == CardType.ARTIFACT and card.bearer_id is not None:
            bearer = new_state.get_card(card.bearer_id)
            if bearer is not None:
                bearer.carried_artifact_ids = [
                    aid for aid in bearer.carried_artifact_ids if aid != card_id
                ]
            card.bearer_id = None

        # Remove from all board containers.
        for check_pos, check_square in new_state.board.squares.items():
            if check_square is None:
                continue

            for region_list in [
                check_square.units_on_surface,
                check_square.units_underground,
                check_square.units_underwater,
            ]:
                while card_id in region_list:
                    region_list.remove(card_id)

            while card_id in check_square.artifacts_on_surface:
                check_square.artifacts_on_surface.remove(card_id)

        # Move to graveyard and ensure card not in hand.
        if card.owner == "p1":
            new_state.p1_zones.hand = [c for c in new_state.p1_zones.hand if c.instance_id != card_id]
            if not any(c.instance_id == card_id for c in new_state.p1_zones.graveyard):
                new_state.p1_zones.graveyard.append(card)
        else:
            new_state.p2_zones.hand = [c for c in new_state.p2_zones.hand if c.instance_id != card_id]
            if not any(c.instance_id == card_id for c in new_state.p2_zones.graveyard):
                new_state.p2_zones.graveyard.append(card)

    return new_state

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
    
    # Clear artifact action tracking (once per turn resets)
    new_state.units_picked_up_this_turn.clear()
    new_state.units_dropped_this_turn.clear()
    new_state.units_that_moved_this_turn.clear()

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

"""
Sorcery: Contested Realm - Game Actions
Pure functions that validate and execute game actions

"""

from typing import Optional, Tuple, List, Literal

from models import (
    GameState, Card, CardType, Phase, Position, SiteSquare,
    Region, Avatar, Location, effective_attack, ActiveEffect,
)
from abilities import (
    can_be_targeted_by_attack,
    has_burrowing,
    has_charge,
    has_submerge,
    has_voidwalk,
    get_ranged_value,
)
from effects import Effect, EffectType, resolve_effect, resolve_effects
from execution_mode import ExecutionMode
from location_helpers import (
    are_locations_adjacent,
    get_card_location as resolve_card_location,
    get_card_position as resolve_card_position,
)
from targeting import Target, TargetKind, TargetSpec, validate_target
from storyline import (
    StorylineEvent,
    StorylineEventType,
    enqueue_storyline_event,
    resolve_storyline_events,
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
    avatar_id = state.p1_avatar.card.instance_id if avatar_owner == "p1" else state.p2_avatar.card.instance_id
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.DEAL_DAMAGE,
            amount=damage,
            target_card_id=avatar_id,
        ),
        avatar_owner,
    )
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
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.LIFE_LOSS,
            amount=life_loss,
            target_player=avatar_owner,
        ),
        avatar_owner,
    )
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
    Resolve board position for a unit (minion/avatar/artifact unit).
    """
    return resolve_card_position(state, unit_id)


def _get_card_location(state: GameState, card_id: str) -> Optional[Location]:
    """
    Resolve full board location (position + region) for avatars, units, and board artifacts.
    """
    return resolve_card_location(state, card_id)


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
    location = _get_card_location(state, card_id)
    if location is None or location.region != Region.SURFACE:
        return None
    return location.position


def _can_act_while_summoning_sick(card: Card) -> bool:
    """
    Charge allows paying tap-cost abilities on summon turn.
    """
    return has_charge(card)


def _unit_can_initiate_attack(_card: Card) -> bool:
    """All units can attack — Defender/Guard are not in the Sorcery rulebook."""
    return True


def _enemy_guard_units_at_position(
    _state: GameState,
    _position: Position,
    _attacking_player: str,
) -> list[str]:
    """
    Defender/Guard keywords are not in the Sorcery rulebook and no implemented cards
    use them. Always returns an empty list.
    """
    return []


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
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    avatar_pos = avatar.position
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
    player: str,
    caster_id: Optional[str] = None,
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

    # Check card is in hand or castable from graveyard
    zones = state.get_active_zones() if player == state.active_player else state.get_inactive_zones()
    from models import Keyword
    is_in_hand = card in zones.hand
    is_castable_from_grave = card in zones.graveyard and Keyword.CAST_FROM_GRAVEYARD in card.keywords
    is_castable_from_collection = card in zones.collection and Keyword.CAST_FROM_COLLECTION in card.keywords
    if not (is_in_hand or is_castable_from_grave or is_castable_from_collection):
        return ValidationResult.fail("Card not in hand and cannot be cast from cemetery or collection")

    # Check mana cost
    if card.cost is not None:
        available_mana = state.get_active_mana()
        if available_mana < card.cost:
            return ValidationResult.fail(
                f"Insufficient mana: need {card.cost}, have {available_mana}"
            )

    # Check elemental threshold — only sites provide threshold (pg 18)
    affinity = state.compute_threshold(player)
    if not (card.thresholds <= affinity):
        return ValidationResult.fail(
            f"Insufficient elemental affinity"
        )

    # Magic spells can be cast by Avatar or eligible allied spellcasters.
    if card.type == CardType.MAGIC:
        if caster_id is None:
            caster_id = (
                state.p1_avatar.card.instance_id
                if player == "p1"
                else state.p2_avatar.card.instance_id
            )
        try:
            from magic_spells import get_valid_spellcasters
        except Exception as exc:
            return ValidationResult.fail(f"Magic system unavailable: {exc}")

        valid_casters = set(get_valid_spellcasters(state, card, player))
        if caster_id not in valid_casters:
            return ValidationResult.fail("Selected caster cannot cast this spell")

        if _get_card_location(state, caster_id) is None:
            return ValidationResult.fail("Selected caster is not in the realm")

    return ValidationResult.ok()

# ============================================================================
# MINION SUMMONING VALIDATION (pg 19)
# ============================================================================

def validate_minion_summon(
    state: GameState,
    card: Card,
    target_position: Position,
    player: str,
    target_region: Region = Region.SURFACE,
) -> ValidationResult:
    """
    Validate that a minion can be summoned
    Requirements (pg 19):
    - Must pass spell casting validation
    - Must target a site you control
    - Target region must be legal for this summon
    """
    if isinstance(target_region, str):
        try:
            target_region = Region(target_region)
        except ValueError:
            return ValidationResult.fail(f"Invalid target region: {target_region}")

    # First validate as spell
    spell_valid = validate_spell_cast(state, card, player)
    if not spell_valid:
        return spell_valid

    # Check card is a minion
    if card.type != CardType.MINION:
        return ValidationResult.fail("Card is not a minion")

    site_target_ok, site_error, _, _ = validate_target(
        state,
        player=player,
        source_id=None,
        target=Target(position=target_position),
        spec=TargetSpec(
            kind=TargetKind.SITE_POSITION,
            site_owner_relation="ally",
        ),
    )
    if not site_target_ok:
        return ValidationResult.fail(site_error or "Invalid summon target")

    square = state.board.get_square(target_position)
    if square is None:
        return ValidationResult.fail("Invalid summon target")

    if target_region == Region.SURFACE:
        return ValidationResult.ok()

    if target_region == Region.UNDERGROUND:
        if not square.is_land_site():
            return ValidationResult.fail("Can only summon underground at land sites")
        if not has_burrowing(card):
            return ValidationResult.fail("Only Burrowing minions can be summoned underground")
        return ValidationResult.ok()

    if target_region == Region.UNDERWATER:
        if not square.is_water_site():
            return ValidationResult.fail("Can only summon underwater at water sites")
        if not has_submerge(card):
            return ValidationResult.fail("Only Submerge minions can be summoned underwater")
        return ValidationResult.ok()

    return ValidationResult.fail("Summoning to this region is not implemented")

def validate_move_vertical(
    state: GameState,
    minion_id: str,
    target_region: Region,
    player: str,
) -> ValidationResult:
    """
    Validate vertical movement on the same site (surface <-> subsurface).
    """
    if isinstance(target_region, str):
        try:
            target_region = Region(target_region)
        except ValueError:
            return ValidationResult.fail(f"Invalid target region: {target_region}")

    if state.active_player != player:
        return ValidationResult.fail("Not your turn")

    if state.phase != Phase.MAIN:
        return ValidationResult.fail("Can only move in main phase")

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

    current_location = _get_card_location(state, minion_id)
    if current_location is None:
        return ValidationResult.fail("Minion not on board")

    if current_location.region == target_region:
        return ValidationResult.fail("Unit is already in that region")

    allowed_regions = {Region.SURFACE, Region.UNDERGROUND, Region.UNDERWATER}
    if current_location.region not in allowed_regions or target_region not in allowed_regions:
        return ValidationResult.fail("Only surface <-> subsurface movement is implemented")

    if current_location.region == Region.UNDERGROUND and target_region == Region.UNDERWATER:
        return ValidationResult.fail("Cannot move directly between underground and underwater")
    if current_location.region == Region.UNDERWATER and target_region == Region.UNDERGROUND:
        return ValidationResult.fail("Cannot move directly between underwater and underground")

    square = state.board.get_square(current_location.position)
    if square is None:
        return ValidationResult.fail("No site at unit position")

    if target_region == Region.UNDERGROUND or current_location.region == Region.UNDERGROUND:
        if not square.is_land_site():
            return ValidationResult.fail("Burrowing only works on land sites")
        if not has_burrowing(minion):
            return ValidationResult.fail("Unit must have Burrowing to move underground")

    if target_region == Region.UNDERWATER or current_location.region == Region.UNDERWATER:
        if not square.is_water_site():
            return ValidationResult.fail("Submerge only works on water sites")
        if not has_submerge(minion):
            return ValidationResult.fail("Unit must have Submerge to move underwater")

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

    # Check card is in hand or castable from graveyard
    zones = state.get_active_zones()
    from models import Keyword
    is_in_hand = site_card in zones.hand
    is_castable_from_grave = site_card in zones.graveyard and Keyword.CAST_FROM_GRAVEYARD in site_card.keywords
    is_castable_from_collection = site_card in zones.collection and Keyword.CAST_FROM_COLLECTION in site_card.keywords
    if not (is_in_hand or is_castable_from_grave or is_castable_from_collection):
        return ValidationResult.fail("Site not in hand and cannot be cast from cemetery or collection")

    # Validate placement
    return validate_site_placement(state, target_position, player)

# ============================================================================
# MOVEMENT VALIDATION (pg 21)
# ============================================================================

def validate_move(
    state: GameState,
    minion_id: str,
    target_position: Position,
    player: str,
    target_region: Region = Region.SURFACE,
) -> ValidationResult:
    """
    Validate a basic 1-step movement.
    Requirements:
    - Must be your turn
    - Must be main phase  
    - Minion must exist and be controlled by player
    - Minion must not be tapped
    - Minion must not have summoning sickness
    - Target must be adjacent
    - Target region must be legal for this move
    """
    if isinstance(target_region, str):
        try:
            target_region = Region(target_region)
        except ValueError:
            return ValidationResult.fail(f"Invalid target region: {target_region}")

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

    if minion.type not in {CardType.MINION, CardType.ARTIFACT, CardType.AVATAR}:
        return ValidationResult.fail("Only units can move")

    if minion.type == CardType.ARTIFACT and not is_automaton_artifact(minion):
        return ValidationResult.fail("Only Automaton artifacts can move")

    if minion.tapped:
        return ValidationResult.fail("Minion is tapped")

    if minion.summoning_sick and not _can_act_while_summoning_sick(minion):
        return ValidationResult.fail("Minion has summoning sickness")

    current_location = _get_card_location(state, minion_id)
    if current_location is None:
        return ValidationResult.fail("Minion not on board")

    current_pos = current_location.position
    if current_pos == target_position:
        return ValidationResult.fail("Target position must be different")

    # Check adjacency
    if not current_pos.is_adjacent(target_position):
        return ValidationResult.fail("Target not adjacent")

    if target_region == Region.SURFACE:
        if current_location.region == Region.SURFACE:
            site_target_ok, _, _, _ = validate_target(
                state,
                player=player,
                source_id=minion_id,
                target=Target(position=target_position),
                spec=TargetSpec(kind=TargetKind.SITE_POSITION),
            )
            if not site_target_ok:
                return ValidationResult.fail("Cannot move to void")
            return ValidationResult.ok()

        if current_location.region == Region.VOID:
            if not has_voidwalk(minion):
                return ValidationResult.fail("Only Voidwalk units can move from void to surface")
            site_target_ok, _, _, _ = validate_target(
                state,
                player=player,
                source_id=minion_id,
                target=Target(position=target_position),
                spec=TargetSpec(kind=TargetKind.SITE_POSITION),
            )
            if not site_target_ok:
                return ValidationResult.fail("Cannot surface onto void")
            return ValidationResult.ok()

        return ValidationResult.fail("Cannot change region mid-horizontal-move; use a vertical move_to in MOVE_AND_ATTACK")

    if target_region == Region.UNDERGROUND:
        if current_location.region == Region.UNDERGROUND:
            if not has_burrowing(minion):
                return ValidationResult.fail("Only Burrowing units can move underground")
        elif current_location.region == Region.VOID:
            if not (has_voidwalk(minion) and has_burrowing(minion)):
                return ValidationResult.fail(
                    "Need Voidwalk + Burrowing to move from void to underground"
                )
        else:
            return ValidationResult.fail("Cannot change region mid-horizontal-move; use a vertical move_to in MOVE_AND_ATTACK")

        source_square = state.board.get_square(current_pos)
        target_square = state.board.get_square(target_position)
        if target_square is None:
            return ValidationResult.fail("Cannot move to void")
        if current_location.region == Region.UNDERGROUND and source_square is None:
            return ValidationResult.fail("Cannot move from void")
        if current_location.region == Region.UNDERGROUND and not source_square.is_land_site():
            return ValidationResult.fail("Burrowing only works on land sites")
        if not target_square.is_land_site():
            return ValidationResult.fail("Burrowing only works on land sites")
        return ValidationResult.ok()

    if target_region == Region.UNDERWATER:
        if current_location.region == Region.UNDERWATER:
            if not has_submerge(minion):
                return ValidationResult.fail("Only Submerge units can move underwater")
        elif current_location.region == Region.VOID:
            if not (has_voidwalk(minion) and has_submerge(minion)):
                return ValidationResult.fail(
                    "Need Voidwalk + Submerge to move from void to underwater"
                )
        else:
            return ValidationResult.fail("Cannot change region mid-horizontal-move; use a vertical move_to in MOVE_AND_ATTACK")

        source_square = state.board.get_square(current_pos)
        target_square = state.board.get_square(target_position)
        if target_square is None:
            return ValidationResult.fail("Cannot move to void")
        if current_location.region == Region.UNDERWATER and source_square is None:
            return ValidationResult.fail("Cannot move from void")
        if current_location.region == Region.UNDERWATER and not source_square.is_water_site():
            return ValidationResult.fail("Submerge only works on water sites")
        if not target_square.is_water_site():
            return ValidationResult.fail("Submerge only works on water sites")
        return ValidationResult.ok()

    if target_region == Region.VOID:
        if not has_voidwalk(minion):
            return ValidationResult.fail("Only Voidwalk units can move in the void")

        target_square = state.board.get_square(target_position)
        if target_square is not None:
            return ValidationResult.fail("Void movement target must be a void square")

        if current_location.region == Region.VOID:
            return ValidationResult.ok()
        if current_location.region == Region.SURFACE:
            return ValidationResult.ok()
        if current_location.region == Region.UNDERGROUND:
            if not has_burrowing(minion):
                return ValidationResult.fail("Need Burrowing to move from underground into void")
            return ValidationResult.ok()
        if current_location.region == Region.UNDERWATER:
            if not has_submerge(minion):
                return ValidationResult.fail("Need Submerge to move from underwater into void")
            return ValidationResult.ok()
        return ValidationResult.fail("Movement from this region into void is not supported")

    return ValidationResult.fail("Movement in this region is not implemented")


def _can_burrowing_attack_adjacent_underground(
    state: GameState,
    attacker: Card,
    attacker_location: Location,
    target_location: Location,
) -> bool:
    """
    Burrowing attack step: underground attacker may step to an adjacent underground location.
    """
    if attacker_location.region != Region.UNDERGROUND or target_location.region != Region.UNDERGROUND:
        return False
    if attacker_location.position == target_location.position:
        return False
    from location_helpers import is_card_adjacent_to_location
    if not is_card_adjacent_to_location(state, attacker.instance_id, target_location, require_same_region=True):
        return False
    if not has_burrowing(attacker):
        return False

    source_square = state.board.get_square(attacker_location.position)
    target_square = state.board.get_square(target_location.position)
    if source_square is None or target_square is None:
        return False
    if not source_square.is_land_site() or not target_square.is_land_site():
        return False

    return True


def _can_submerge_attack_adjacent_underwater(
    state: GameState,
    attacker: Card,
    attacker_location: Location,
    target_location: Location,
) -> bool:
    """
    Submerge attack step: underwater attacker may step to an adjacent underwater location.
    """
    if attacker_location.region != Region.UNDERWATER or target_location.region != Region.UNDERWATER:
        return False
    if attacker_location.position == target_location.position:
        return False
    from location_helpers import is_card_adjacent_to_location
    if not is_card_adjacent_to_location(state, attacker.instance_id, target_location, require_same_region=True):
        return False
    if not has_submerge(attacker):
        return False

    source_square = state.board.get_square(attacker_location.position)
    target_square = state.board.get_square(target_location.position)
    if source_square is None or target_square is None:
        return False
    if not source_square.is_water_site() or not target_square.is_water_site():
        return False
    return True


def _can_voidwalk_attack_adjacent_void(
    state: GameState,
    attacker: Card,
    attacker_location: Location,
    target_location: Location,
) -> bool:
    """
    Voidwalk attack step: a void attacker may step to an adjacent void location.
    """
    if attacker_location.region != Region.VOID or target_location.region != Region.VOID:
        return False
    if attacker_location.position == target_location.position:
        return False
    from location_helpers import is_card_adjacent_to_location
    if not is_card_adjacent_to_location(state, attacker.instance_id, target_location, require_same_region=True):
        return False
    if not has_voidwalk(attacker):
        return False
    if state.board.get_square(attacker_location.position) is not None:
        return False
    if state.board.get_square(target_location.position) is not None:
        return False
    return True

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
    
    # Find attacker location
    attacker_location = _get_card_location(state, attacker_id)
    if attacker_location is None:
        return ValidationResult.fail("Attacker not on board")

    # Validate target
    if target_id:
        card_target_ok, target_error, target, target_pos = validate_target(
            state,
            player=player,
            source_id=attacker_id,
            target=Target(card_id=target_id),
            spec=TargetSpec(
                kind=TargetKind.CARD,
                allow_avatar=True,
                allowed_card_types=(CardType.MINION, CardType.ARTIFACT, CardType.AVATAR),
                owner_relation="enemy",
            ),
        )
        if not card_target_ok:
            return ValidationResult.fail(target_error or "Invalid attack target")

        target_location = _get_card_location(state, target_id)
        if target_location is None:
            return ValidationResult.fail("Target not on board")

        if attacker_location != target_location:
            if not (
                _can_burrowing_attack_adjacent_underground(
                    state,
                    attacker,
                    attacker_location,
                    target_location,
                )
                or _can_submerge_attack_adjacent_underwater(
                    state,
                    attacker,
                    attacker_location,
                    target_location,
                )
                or _can_voidwalk_attack_adjacent_void(
                    state,
                    attacker,
                    attacker_location,
                    target_location,
                )
            ):
                return ValidationResult.fail("Target not at same location")

        enemy_guards = _enemy_guard_units_at_position(state, attacker_location.position, player)
        if enemy_guards and target_id not in enemy_guards:
            return ValidationResult.fail("Must target an enemy Defender/Guard unit first")

        if not can_be_targeted_by_attack(target, attacker):
            return ValidationResult.fail("Cannot target this unit with this attacker")
    
    elif target_position:
        site_target_ok, site_error, _, _ = validate_target(
            state,
            player=player,
            source_id=attacker_id,
            target=Target(position=target_position),
            spec=TargetSpec(
                kind=TargetKind.SITE_POSITION,
                site_owner_relation="enemy",
            ),
        )
        if not site_target_ok:
            return ValidationResult.fail(site_error or "Invalid site target")

        if attacker_location.region != Region.SURFACE:
            return ValidationResult.fail("Only units on the surface can attack sites")

        # Check attacker is at that site
        if target_position != attacker_location.position:
            return ValidationResult.fail("Must be at site to attack it")

        enemy_guards = _enemy_guard_units_at_position(state, attacker_location.position, player)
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

    if get_ranged_value(shooter) <= 0:
        return ValidationResult.fail("Unit does not have Ranged")

    if direction not in _DIRECTION_DELTAS:
        return ValidationResult.fail("Invalid direction")

    if _get_unit_position(state, shooter_id) is None:
        return ValidationResult.fail("Shooter not on board")

    hit_target_id = get_ranged_hit_target_id(state, shooter_id, direction, get_ranged_value(shooter))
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
    player: str,
    on_enter_optional_choices: Optional[dict[str, bool]] = None,
    on_enter_target_position: Optional[Position] = None,
) -> Tuple[GameState, ValidationResult]:
    """
    Execute playing a site using Avatar's ability
    Returns (state, validation_result)
    If validation fails, returns original state unchanged
    """
    # Validate
    validation = validate_avatar_play_site(state, site_card, target_position, player)
    if not validation:
        return state, validation

    # Create new state (immutable update)

    # Remove from hand (or graveyard)
    from state_consistency import remove_card_from_hand
    remove_card_from_hand(state, site_card)

    # Create site square
    site_square = SiteSquare(
        position=target_position,
        site=site_card,
        owner=player
    )

    # Place on board
    state.board.place_site(target_position, site_square)

    # Create permanent provides_threshold effect when site enters the realm (pg 18).
    # Static effects still have a lifecycle: created on enter, removed on leave.
    t = site_card.thresholds
    threshold_meta = {k: getattr(t, k) for k in ("air", "earth", "fire", "water") if getattr(t, k, 0) > 0}
    if threshold_meta:
        site_card.active_effects.append(
            ActiveEffect(effect_type="provides_threshold", metadata=threshold_meta, expires_turn=None)
        )

    # Tap avatar (pg 20)
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    state, _ = resolve_effect(
        state,
        Effect(effect_type=EffectType.TAP_CARD, target_card_id=avatar.card.instance_id),
        player,
    )

    # Register site card in lookup table
    state.register_card(site_card)

    # Fire on_enter trigger (Genesis + mana, pg 17)
    from triggers import check_and_trigger_on_enter
    effect_context = None
    if on_enter_optional_choices or on_enter_target_position is not None:
        effect_context = {}
        if on_enter_optional_choices:
            effect_context["optional_choices"] = on_enter_optional_choices
        if on_enter_target_position is not None:
            effect_context["target_position"] = on_enter_target_position
    state, on_enter_log = check_and_trigger_on_enter(
        state,
        site_card.instance_id,
        player,
        effect_context=effect_context,
    )
    for line in on_enter_log:
        print(f"[on_enter] {line}")

    return state, ValidationResult.ok()

def cast_minion(
    state: GameState,
    minion_card: Card,
    target_position: Position,
    player: str,
    caster_id: Optional[str] = None,  # Which spellcaster casts it (default: avatar)
    target_region: Region = Region.SURFACE,
    mode: ExecutionMode = None,
    on_enter_target_card_id: Optional[str] = None,
) -> Tuple[GameState, ValidationResult]:
    """
    Execute casting a minion spell.
    Returns (state, validation_result).
    Minion enters untapped but with summoning sickness (pg 19).
    
    Now triggers Genesis when minion enters
    Uses state_consistency to ensure card moves hand â†’ board correctly
    """
    if isinstance(target_region, str):
        try:
            target_region = Region(target_region)
        except ValueError:
            return state, ValidationResult.fail(f"Invalid target region: {target_region}")

    # Validate
    validation = validate_minion_summon(
        state,
        minion_card,
        target_position,
        player,
        target_region=target_region,
    )
    if not validation:
        return state, validation

    # Pay mana cost
    if minion_card.cost is not None:
        current_mana = state.get_active_mana()
        state.set_active_mana(current_mana - minion_card.cost)

    state.register_card(minion_card)
    state, _ = resolve_effects(
        state,
        [
            Effect(
                effect_type=EffectType.UNTAP_CARD,
                target_card_id=minion_card.instance_id,
            ),
            Effect(
                effect_type=EffectType.SET_SUMMONING_SICKNESS,
                target_card_id=minion_card.instance_id,
                metadata={"value": True},
            ),
        ],
        player,
    )

    # Get target square
    square = state.board.get_square(target_position)

    target_container = square.units_on_surface
    if target_region == Region.UNDERGROUND:
        target_container = square.units_underground
    elif target_region == Region.UNDERWATER:
        target_container = square.units_underwater
    
    # CRITICAL: Use state_consistency to move card hand â†’ board
    from state_consistency import move_card_from_hand_to_board
    move_card_from_hand_to_board(state, minion_card, target_container)

    # Fire on_enter trigger (handles both Charge and Genesis effects)
    from triggers import check_and_trigger_on_enter
    effect_context = None
    if on_enter_target_card_id is not None:
        effect_context = {"target_card_id": on_enter_target_card_id}
    state, on_enter_log = check_and_trigger_on_enter(
        state, minion_card.instance_id, player,
        effect_context=effect_context,
    )
    if mode is None or mode == ExecutionMode.REAL:
        for line in on_enter_log:
            print(f"[on_enter] {line}")

    return state, ValidationResult.ok()


def cast_magic(
    state: GameState,
    magic_card: Card,
    player: str,
    caster_id: Optional[str] = None,
    casting_region: Optional[Region] = None,
    target_position: Optional[Position] = None,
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
        (state, validation_result)
    """
    # Validate as spell
    validation = validate_spell_cast(state, magic_card, player, caster_id=caster_id)
    if not validation:
        return state, validation

    # Check it's a magic
    if magic_card.type != CardType.MAGIC:
        return state, ValidationResult.fail("Card is not a magic")

    try:
        from magic_spells import execute_magic_effect
    except ImportError as exc:
        return state, ValidationResult.fail(f"Magic system unavailable: {exc}")

    if not magic_card.effects_for_trigger("on_cast"):
        return state, ValidationResult.fail(
            f"Magic spell '{magic_card.name}' not implemented yet (cast disabled)"
        )

    normalized_targets = dict(targets)
    if target_position is not None:
        normalized_targets["target_position"] = target_position

    if caster_id is None:
        avatar = state.p1_avatar if player == "p1" else state.p2_avatar
        caster_id = avatar.card.instance_id

    caster_location = _get_card_location(state, caster_id)
    if caster_location is None:
        return state, ValidationResult.fail("Selected caster is not in the realm")
    if casting_region is not None and caster_location.region != casting_region:
        return state, ValidationResult.fail("Selected casting region is not available for this caster")

    # Pay mana cost.
    if magic_card.cost is not None:
        current_mana = state.get_active_mana()
        state.set_active_mana(current_mana - magic_card.cost)

    # Execute effect. Invalid targets/effect aborts this cast.
    state, effect_result = execute_magic_effect(
        state, magic_card, caster_id, **normalized_targets
    )
    if not effect_result.valid:
        return state, effect_result

    # CRITICAL: Move card hand -> graveyard using state_consistency
    from state_consistency import move_card_from_hand_to_graveyard
    move_card_from_hand_to_graveyard(state, magic_card)

    return state, ValidationResult.ok()


def validate_cast_aura(
    state: GameState,
    aura_card: Card,
    target_position: Position,
    player: str,
) -> ValidationResult:
    """Validate casting an aura onto a controlled site."""
    spell_valid = validate_spell_cast(state, aura_card, player)
    if not spell_valid:
        return spell_valid

    if aura_card.type != CardType.AURA:
        return ValidationResult.fail("Card is not an aura")

    site_target_ok, site_error, _, _ = validate_target(
        state,
        player=player,
        source_id=None,
        target=Target(position=target_position),
        spec=TargetSpec(
            kind=TargetKind.SITE_POSITION,
            site_owner_relation="ally",
        ),
    )
    if not site_target_ok:
        return ValidationResult.fail(site_error or "Invalid aura placement target")

    return ValidationResult.ok()

def cast_aura(
    state: GameState,
    aura_card: Card,
    target_position: Position,
    player: str,
) -> Tuple[GameState, ValidationResult]:
    """Cast an aura permanent."""
    validation = validate_cast_aura(state, aura_card, target_position, player)
    if not validation:
        return state, validation

    if aura_card.cost is not None:
        current_mana = state.get_active_mana()
        state.set_active_mana(current_mana - aura_card.cost)

    from state_consistency import remove_card_from_hand
    remove_card_from_hand(state, aura_card)
    state.register_card(aura_card)
    
    state, _ = resolve_effects(
        state,
        [
            Effect(
                effect_type=EffectType.MOVE_CARD_LOCATION,
                target_card_id=aura_card.instance_id,
                target_position=target_position,
                metadata={
                    "target_region": Region.SURFACE.value,
                    "use_aura_surface": True,
                },
            ),
        ],
        player,
    )
    return state, ValidationResult.ok()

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

    site_target_ok, site_error, _, _ = validate_target(
        state,
        player=player,
        source_id=None,
        target=Target(position=target_position),
        spec=TargetSpec(
            kind=TargetKind.SITE_POSITION,
            site_owner_relation="ally",
        ),
    )
    if not site_target_ok:
        return ValidationResult.fail(site_error or "Invalid artifact placement target")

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


    if artifact_card.cost is not None:
        current_mana = state.get_active_mana()
        state.set_active_mana(current_mana - artifact_card.cost)

    from state_consistency import remove_card_from_hand

    remove_card_from_hand(state, artifact_card)
    state.register_card(artifact_card)
    automaton = is_automaton_artifact(artifact_card)
    state, _ = resolve_effects(
        state,
        [
            Effect(
                effect_type=EffectType.RESET_ARTIFACT_STATE,
                target_card_id=artifact_card.instance_id,
            ),
            Effect(
                effect_type=EffectType.UNTAP_CARD,
                target_card_id=artifact_card.instance_id,
            ),
            Effect(
                effect_type=EffectType.SET_SUMMONING_SICKNESS,
                target_card_id=artifact_card.instance_id,
                metadata={"value": automaton},
            ),
            Effect(
                effect_type=EffectType.MOVE_CARD_LOCATION,
                target_card_id=artifact_card.instance_id,
                target_position=target_position,
                metadata={
                    "target_region": Region.SURFACE.value,
                    "use_artifact_surface": not automaton,
                },
            ),
        ],
        player,
    )
    return state, ValidationResult.ok()

def move_minion(
    state: GameState,
    minion_id: str,
    target_position: Position,
    player: str,
    target_region: Region = Region.SURFACE,
    skip_tap: bool = False,
) -> Tuple[GameState, ValidationResult]:
    """
    Execute moving a minion (taps it)
    1 step in a legal region
    """
    if isinstance(target_region, str):
        try:
            target_region = Region(target_region)
        except ValueError:
            return state, ValidationResult.fail(f"Invalid target region: {target_region}")

    # Validate
    validation = validate_move(
        state,
        minion_id,
        target_position,
        player,
        target_region=target_region,
    )
    if not validation:
        return state, validation

    # Create new state

    move_effects = [
        Effect(
            effect_type=EffectType.MOVE_CARD_LOCATION,
            target_card_id=minion_id,
            target_position=target_position,
            metadata={"target_region": target_region.value},
        ),
    ]
    if not skip_tap:
        move_effects.append(
            Effect(
                effect_type=EffectType.TAP_CARD,
                target_card_id=minion_id,
            )
        )
    state, _ = resolve_effects(state, move_effects, player)

    # Track that this unit moved this turn (for drop artifact validation)
    state.units_that_moved_this_turn.add(minion_id)

    return state, ValidationResult.ok()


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

    unit_target_ok, unit_error, unit, _ = validate_target(
        state,
        player=player,
        source_id=None,
        target=Target(card_id=unit_id),
        spec=TargetSpec(
            kind=TargetKind.CARD,
            allow_avatar=True,
            allowed_card_types=(CardType.MINION, CardType.AVATAR),
            owner_relation="ally",
        ),
    )
    if not unit_target_ok or unit is None:
        return ValidationResult.fail(unit_error or "Unit not found")
    
    # Once per turn validation (pg 25)
    if unit_id in state.units_picked_up_this_turn:
        return ValidationResult.fail("Unit has already picked up an artifact this turn")

    artifact_target_ok, artifact_error, artifact, _ = validate_target(
        state,
        player=player,
        source_id=unit_id,
        target=Target(card_id=artifact_id),
        spec=TargetSpec(
            kind=TargetKind.CARD,
            allowed_card_types=(CardType.ARTIFACT,),
        ),
    )
    if not artifact_target_ok or artifact is None:
        return ValidationResult.fail(artifact_error or "Artifact not found")
    if is_automaton_artifact(artifact) or is_monument_artifact(artifact):
        return ValidationResult.fail("This artifact type cannot be picked up")
    if artifact.bearer_id is not None:
        return ValidationResult.fail("Artifact already has a bearer")

    unit_location = _get_card_location(state, unit_id)
    if unit_location is None:
        return ValidationResult.fail("Unit is not on board")
    artifact_location = _get_card_location(state, artifact_id)
    if artifact_location is None:
        return ValidationResult.fail("Artifact is not on board")
    if unit_location != artifact_location:
        return ValidationResult.fail("Artifact must be at the same location as unit")
    if artifact_location.region != Region.SURFACE:
        return ValidationResult.fail("Artifacts can only be picked up from the surface")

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

    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            source_card_id=unit_id,
            target_card_id=artifact_id,
            metadata={"track_turn": True},
        ),
        player,
    )

    return state, ValidationResult.ok()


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

    unit_target_ok, unit_error, unit, _ = validate_target(
        state,
        player=player,
        source_id=None,
        target=Target(card_id=unit_id),
        spec=TargetSpec(
            kind=TargetKind.CARD,
            allow_avatar=True,
            allowed_card_types=(CardType.MINION, CardType.AVATAR),
            owner_relation="ally",
        ),
    )
    if not unit_target_ok or unit is None:
        return ValidationResult.fail(unit_error or "Unit not found")
    
    # Once per turn validation (pg 25)
    if unit_id in state.units_dropped_this_turn:
        return ValidationResult.fail("Unit has already dropped an artifact this turn")
    
    # Cannot drop if unit has interacted with realm this turn (pg 25)
    if unit_id in state.units_that_moved_this_turn:
        return ValidationResult.fail("Unit has moved this turn and cannot drop artifacts")

    artifact_target_ok, artifact_error, artifact, _ = validate_target(
        state,
        player=player,
        source_id=unit_id,
        target=Target(card_id=artifact_id),
        spec=TargetSpec(
            kind=TargetKind.CARD,
            allowed_card_types=(CardType.ARTIFACT,),
        ),
    )
    if not artifact_target_ok or artifact is None:
        return ValidationResult.fail(artifact_error or "Artifact not found")
    if is_automaton_artifact(artifact) or is_monument_artifact(artifact):
        return ValidationResult.fail("This artifact type cannot be dropped")
    if artifact.bearer_id != unit_id:
        return ValidationResult.fail("Artifact is not carried by this unit")
    if artifact_id not in unit.carried_artifact_ids:
        return ValidationResult.fail("Unit does not carry this artifact")

    unit_location = _get_card_location(state, unit_id)
    if unit_location is None:
        return ValidationResult.fail("Unit is not on board")
    if unit_location.region != Region.SURFACE:
        return ValidationResult.fail("Can only drop artifacts while on the surface")
    if state.board.get_square(unit_location.position) is None:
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

    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.DROP_ARTIFACT,
            source_card_id=unit_id,
            target_card_id=artifact_id,
            metadata={"track_turn": True},
        ),
        player,
    )

    return state, ValidationResult.ok()

def _consume_attack_action(
    state: GameState,
    attacker_id: str,
    player: str,
    skip_tap: bool = False,
) -> GameState:
    """
    Apply standard attack action consumption (tap attacker).
    skip_tap=True when called from execute_move_and_attack which taps once at the end.
    """
    if not skip_tap:
        state, _ = resolve_effect(
            state,
            Effect(effect_type=EffectType.TAP_CARD, target_card_id=attacker_id),
            player,
        )
    return state


def _register_attacker_has_acted(state: GameState, _attacker_id: str) -> GameState:
    """
    Shared hook for per-turn attacker bookkeeping.

    Current engine behavior uses tapped state as the action-consumption marker.
    """
    return state


def _verify_attack_reactive_windows(
    state: GameState,
    attacker_id: str,
    player: str,
) -> ValidationResult:
    """
    Verify reactive window enumeration can be built for this attack.

    Reactive resolution is selected by orchestration/bot policy.
    """
    attacker_location = _get_card_location(state, attacker_id)
    if attacker_location is None:
        return ValidationResult.fail("Attacker not on board")

    try:
        from action_enumeration import enumerate_reactive_actions
    except Exception:
        return ValidationResult.ok()

    opponent = "p2" if player == "p1" else "p1"
    context = {"attack_location": attacker_location}
    try:
        _ = enumerate_reactive_actions(state, opponent, context=context)
    except Exception:
        return ValidationResult.ok()
    return ValidationResult.ok()


def _dispatch_attack_storyline_event(
    state: GameState,
    *,
    event_type: StorylineEventType,
    attacker_id: str,
    controller: str,
    effects: list[Effect],
    target_id: Optional[str] = None,
    target_position: Optional[Position] = None,
) -> GameState:
    event = StorylineEvent(
        event_type=event_type,
        source_card_id=attacker_id,
        controller=controller,
        effects=effects,
        metadata={
            "target_id": target_id,
            "target_position": target_position,
        },
    )
    event_queue = enqueue_storyline_event(event)
    state, _ = resolve_storyline_events(state, event_queue)
    return state


def resolve_attack_unit(
    state: GameState,
    attacker_id: str,
    target_unit_id: str,
    player: str,
    ignore_turn_restrictions: bool = False,
    mode: ExecutionMode = ExecutionMode.REAL,
    skip_tap: bool = False,
) -> Tuple[GameState, ValidationResult]:
    """
    Canonical ATTACK_UNIT resolver.

    - validates attack target
    - verifies reactive window availability
    - resolves combat/damage via effects
    - dispatches storyline attack event(s)
    """
    validation = validate_attack(
        state,
        attacker_id,
        target_unit_id,
        None,
        player,
        ignore_turn_restrictions=ignore_turn_restrictions,
    )
    if not validation:
        return state, validation

    attacker_card = state.get_card(attacker_id)
    attacker_location = _get_card_location(state, attacker_id)
    target_location = _get_card_location(state, target_unit_id)
    if (
        attacker_card is not None
        and attacker_location is not None
        and target_location is not None
        and (
            _can_burrowing_attack_adjacent_underground(
                state,
                attacker_card,
                attacker_location,
                target_location,
            )
            or _can_submerge_attack_adjacent_underwater(
                state,
                attacker_card,
                attacker_location,
                target_location,
            )
            or _can_voidwalk_attack_adjacent_void(
                state,
                attacker_card,
                attacker_location,
                target_location,
            )
        )
    ):
        target_region = target_location.region
        state, _ = resolve_effect(
            state,
            Effect(
                effect_type=EffectType.MOVE_CARD_LOCATION,
                target_card_id=attacker_id,
                target_position=target_location.position,
                metadata={"target_region": target_region.value},
            ),
            player,
        )

    if mode == ExecutionMode.REAL:
        reactive_validation = _verify_attack_reactive_windows(state, attacker_id, player)
        if not reactive_validation.valid:
            return state, reactive_validation

    # All unit attacks (including avatar as defender) resolve through simultaneous combat.
    staged_state = _dispatch_attack_storyline_event(
        # ATTACK_UNIT storyline events are currently metadata-only in this flow
        # (no effect payload), so we can stage from the input state directly and
        # let the combat layer own the first state clone.
        state,
        event_type=StorylineEventType.ATTACK_UNIT,
        attacker_id=attacker_id,
        controller=player,
        effects=[],
        target_id=target_unit_id,
    )
    try:
        from combat import execute_attack_with_keywords

        state, combat_validation, _ = execute_attack_with_keywords(
            staged_state,
            attacker_id,
            target_unit_id,
            player,
            ignore_turn_restrictions=ignore_turn_restrictions,
            skip_tap=skip_tap,
        )
        return state, combat_validation
    except ImportError:
        # Fallback: deterministic simultaneous combat.
        state = _consume_attack_action(staged_state, attacker_id, player, skip_tap=skip_tap)
        state = _register_attacker_has_acted(state, attacker_id)

        attacker = state.get_card(attacker_id)
        defender = state.get_card(target_unit_id)
        if attacker is None or defender is None:
            return state, ValidationResult.fail("Combatant not found")

        exchange_effects: list[Effect] = []
        atk_a = effective_attack(attacker, state)
        if atk_a > 0:
            exchange_effects.append(
                Effect(
                    effect_type=EffectType.DEAL_DAMAGE,
                    amount=atk_a,
                    target_card_id=target_unit_id,
                    source_card_id=attacker_id,
                )
            )
        atk_d = effective_attack(defender, state)
        if atk_d > 0 and defender.type in {CardType.MINION, CardType.ARTIFACT}:
            exchange_effects.append(
                Effect(
                    effect_type=EffectType.DEAL_DAMAGE,
                    amount=atk_d,
                    target_card_id=attacker_id,
                    source_card_id=target_unit_id,
                )
            )
        if exchange_effects:
            state, _ = resolve_effects(state, exchange_effects, player)

        state = check_minion_deaths(state)
        state.check_win_conditions()
        return state, ValidationResult.ok()


def resolve_attack_site(
    state: GameState,
    attacker_id: str,
    target_site_position: Position,
    player: str,
    mode: ExecutionMode = ExecutionMode.REAL,
    skip_tap: bool = False,
) -> Tuple[GameState, ValidationResult]:
    """
    Canonical ATTACK_SITE resolver.

    - validates attack target site
    - verifies reactive window availability
    - applies life-loss effect to site controller via storyline/effects
    - never applies damage to the attacker
    """
    validation = validate_attack(state, attacker_id, None, target_site_position, player)
    if not validation:
        return state, validation

    if mode == ExecutionMode.REAL:
        reactive_validation = _verify_attack_reactive_windows(state, attacker_id, player)
        if not reactive_validation.valid:
            return state, reactive_validation

    state = _consume_attack_action(state, attacker_id, player, skip_tap=skip_tap)
    state = _register_attacker_has_acted(state, attacker_id)

    attacker = state.get_card(attacker_id)
    site_square = state.board.get_square(target_site_position)
    if attacker is None or site_square is None:
        return state, ValidationResult.fail("Invalid site attack state")

    life_loss_amount = effective_attack(attacker, state)
    effects: list[Effect] = []
    if life_loss_amount > 0:
        effects.append(
            Effect(
                effect_type=EffectType.LIFE_LOSS,
                amount=life_loss_amount,
                target_player=site_square.owner,
                source_card_id=attacker_id,
            )
        )

    state = _dispatch_attack_storyline_event(
        state,
        event_type=StorylineEventType.ATTACK_SITE,
        attacker_id=attacker_id,
        controller=player,
        effects=effects,
        target_position=target_site_position,
    )
    return state, ValidationResult.ok()


def execute_move_and_attack(
    state: GameState,
    action,
    player: str,
    mode: ExecutionMode = ExecutionMode.REAL,
) -> Tuple[GameState, ValidationResult]:
    """
    Execute a MOVE_AND_ATTACK composite action with a single tap.

    Sequence:
      1. Move the unit to move_to (if set), without tapping.
      2. Attack the target (if set), without tapping.
      3. Tap the unit exactly once.

    metadata keys expected on action:
      move_to               – Location | None
      attack_type           – "unit" | "site" | None
      attack_target_id      – str | None  (unit attacks)
      attack_target_position – Position | None  (site attacks)
    """
    unit_id = action.source_id
    meta = action.metadata or {}
    move_to: Optional[Location] = meta.get("move_to")
    attack_type: Optional[str] = meta.get("attack_type")
    attack_target_id: Optional[str] = meta.get("attack_target_id")
    attack_target_position: Optional[Position] = meta.get("attack_target_position")

    # Pre-condition: unit must exist and be untapped.
    unit = state.get_card(unit_id)
    if unit is None:
        for av in (state.p1_avatar, state.p2_avatar):
            if av is not None and av.card.instance_id == unit_id:
                unit = av.card
                break
    if unit is None:
        return state, ValidationResult.fail("Unit not found for move_and_attack")
    if unit.tapped:
        return state, ValidationResult.fail("Unit is already tapped")

    # 1. Move (without tapping).
    if move_to is not None:
        current_loc = _get_card_location(state, unit_id)
        if current_loc is not None and current_loc.position == move_to.position:
            # Vertical movement: same square, different region (burrow/unburrow).
            validation = validate_move_vertical(state, unit_id, move_to.region, player)
            if not validation.valid:
                return state, validation
            state, _ = resolve_effects(
                state,
                [Effect(
                    effect_type=EffectType.MOVE_CARD_LOCATION,
                    target_card_id=unit_id,
                    target_position=move_to.position,
                    metadata={"target_region": move_to.region.value},
                )],
                player,
            )
            state.units_that_moved_this_turn.add(unit_id)
        else:
            # Horizontal movement.
            state, result = move_minion(
                state, unit_id, move_to.position, player,
                target_region=move_to.region, skip_tap=True,
            )
            if not result.valid:
                return state, result

    # 2. Attack (without tapping).
    if attack_type == "unit" and attack_target_id is not None:
        state, result = resolve_attack_unit(
            state, unit_id, attack_target_id, player,
            mode=mode, skip_tap=True,
        )
        if not result.valid:
            return state, result
    elif attack_type == "site" and attack_target_position is not None:
        state, result = resolve_attack_site(
            state, unit_id, attack_target_position, player,
            mode=mode, skip_tap=True,
        )
        if not result.valid:
            return state, result

    # 3. Tap once.
    state, _ = resolve_effect(
        state,
        Effect(effect_type=EffectType.TAP_CARD, target_card_id=unit_id),
        player,
    )

    return state, ValidationResult.ok()


def attack_unit(
    state: GameState,
    attacker_id: str,
    defender_id: str,
    player: str,
    ignore_turn_restrictions: bool = False,
) -> Tuple[GameState, ValidationResult]:
    """
    Backward-compatible shim to canonical ATTACK_UNIT resolver.
    """
    return resolve_attack_unit(
        state=state,
        attacker_id=attacker_id,
        target_unit_id=defender_id,
        player=player,
        ignore_turn_restrictions=ignore_turn_restrictions,
    )


def attack_site(
    state: GameState,
    attacker_id: str,
    target_position: Position,
    player: str
) -> Tuple[GameState, ValidationResult]:
    """
    Backward-compatible shim to canonical ATTACK_SITE resolver.
    """
    return resolve_attack_site(
        state=state,
        attacker_id=attacker_id,
        target_site_position=target_position,
        player=player,
    )


def attack_avatar(
    state: GameState,
    attacker_id: str,
    avatar_id: str,
    player: str,
    ignore_turn_restrictions: bool = False,
) -> Tuple[GameState, ValidationResult]:
    """
    Deprecated compatibility shim.

    Avatar attacks are canonicalized as ATTACK_UNIT targeting the avatar ID.
    """
    return resolve_attack_unit(
        state=state,
        attacker_id=attacker_id,
        target_unit_id=avatar_id,
        player=player,
        ignore_turn_restrictions=ignore_turn_restrictions,
    )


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

    shooter = state.get_card(shooter_id)
    ranged_value = get_ranged_value(shooter)

    hit_target_id = get_ranged_hit_target_id(
        state, shooter_id, direction, ranged_value
    )
    if hit_target_id is None:
        return state, ValidationResult.fail("No unit hit by ranged projectile")

    state, _ = resolve_effect(
        state,
        Effect(effect_type=EffectType.TAP_CARD, target_card_id=shooter_id),
        player,
    )
    shooter = state.get_card(shooter_id)
    damage = effective_attack(shooter, state)
    if damage > 0:
        from combat import deal_damage_to_card

        state = deal_damage_to_card(
            state,
            hit_target_id,
            damage,
            source_card_id=shooter_id,
        )
    else:
        state.check_win_conditions()

    return state, ValidationResult.ok()

def check_minion_deaths(state: GameState) -> GameState:
    """
    Check destructible permanents for death (damage >= defence) and move to graveyard.
    Returns updated state.

    Performance note:
    - This resolver intentionally mutates the provided state object in-place.
    - Callers should pass the action-result state they want to continue from.
    - Avoiding an internal deepcopy prevents very expensive copy cascades during
      bot simulation and state-based effect resolution.
    """
    state = state

    def _is_destroyed(card: Card) -> bool:
        if card.defence is None:
            return False
        if card.defence == 0:
            return card.damage > 0
        return card.damage >= card.defence

    all_destroyed_cards: list[tuple[str, Card, Position]] = []

    # PHASE 1: Find destroyed cards on board.
    for pos, square in state.board.squares.items():
        if square is None:
            continue

        # Units on board (minions + unit-like artifacts such as automatons).
        for region_name, region_list in [
            ("surface", square.units_on_surface),
            ("underground", square.units_underground),
            ("underwater", square.units_underwater)
        ]:
            for unit_id in list(region_list):
                unit = state.get_card(unit_id)
                if not unit:
                    print(f"WARNING: Unit {unit_id} on board but not found in state!")
                    continue

                if unit.type not in {CardType.MINION, CardType.ARTIFACT}:
                    continue
                if region_name == "underground":
                    underground_hostile = (
                        (unit.type == CardType.MINION and not has_burrowing(unit))
                        or (
                            unit.type == CardType.ARTIFACT
                            and is_automaton_artifact(unit)
                            and not has_burrowing(unit)
                        )
                    )
                    if underground_hostile:
                        all_destroyed_cards.append((unit_id, unit, pos))
                        continue
                if region_name == "underwater":
                    underwater_hostile = (
                        (unit.type == CardType.MINION and not has_submerge(unit))
                        or (
                            unit.type == CardType.ARTIFACT
                            and is_automaton_artifact(unit)
                            and not has_submerge(unit)
                        )
                    )
                    if underwater_hostile:
                        all_destroyed_cards.append((unit_id, unit, pos))
                        continue
                if _is_destroyed(unit):
                    all_destroyed_cards.append((unit_id, unit, pos))

        # Surface artifact permanents (includes monuments).
        for artifact_id in list(square.artifacts_on_surface):
            artifact = state.get_card(artifact_id)
            if artifact is None or artifact.type != CardType.ARTIFACT:
                continue
            if _is_destroyed(artifact):
                all_destroyed_cards.append((artifact_id, artifact, pos))

    for pos, unit_ids in state.void_units.items():
        for unit_id in list(unit_ids):
            unit = state.get_card(unit_id)
            if not unit:
                print(f"WARNING: Unit {unit_id} in void but not found in state!")
                continue

            if unit.type not in {CardType.MINION, CardType.ARTIFACT}:
                continue

            void_hostile = (
                (unit.type == CardType.MINION and not has_voidwalk(unit))
                or (
                    unit.type == CardType.ARTIFACT
                    and is_automaton_artifact(unit)
                    and not has_voidwalk(unit)
                )
            )
            if void_hostile:
                all_destroyed_cards.append((unit_id, unit, pos))
                continue

            if _is_destroyed(unit):
                all_destroyed_cards.append((unit_id, unit, pos))

    # PHASE 2: Process destruction/death.
    processed: set[str] = set()
    for card_id, card, pos in all_destroyed_cards:
        if card_id in processed:
            continue
        processed.add(card_id)

        # Trigger on_destroy (Deathrite) only for minions.
        if card.type == CardType.MINION:
            from triggers import check_and_trigger_on_destroy
            state, _ = check_and_trigger_on_destroy(state, card_id, card.owner)

        state, _ = resolve_effect(
            state,
            Effect(
                effect_type=EffectType.DESTROY_CARD,
                target_card_id=card_id,
            ),
            card.owner,
        )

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
    player = state.active_player
    zones = state.get_active_zones()
    avatar = state.get_active_avatar()

    # Step 0: Remove expired temporary effects for the active player
    for square in state.board.squares.values():
        if square is not None:
            # Clean up expired effects on sites owned by the active player
            if square.owner == player:
                site = square.site
                expired_site = [
                    e for e in site.active_effects
                    if e.expires_turn is not None
                    and state.turn >= e.expires_turn
                ]
                site.active_effects = [
                    e for e in site.active_effects if e not in expired_site
                ]

            # Clean up expired effects on units
            for unit_id in (
                square.units_on_surface
                + square.units_underground
                + square.units_underwater
            ):
                unit = state.get_card(unit_id)
                if unit is None:
                    continue
                expired = [
                    e for e in unit.active_effects
                    if e.expires_turn is not None
                    and state.turn >= e.expires_turn
                    and e.metadata.get("controller") == player
                ]
                for e in expired:
                    if e.effect_type == "keyword_grant" and e.keyword is not None:
                        unit.keywords.discard(e.keyword)
                    elif e.effect_type == "modify_power":
                        amt = e.metadata.get("amount", 0)
                        unit.attack = (unit.attack or 0) - amt
                unit.active_effects = [
                    e for e in unit.active_effects if e not in expired
                ]

    # Step 1: Untap all cards and reset once-per-turn ability tracking
    state, _ = resolve_effect(
        state,
        Effect(effect_type=EffectType.UNTAP_CARD, target_card_id=avatar.card.instance_id),
        player,
    )
    avatar.card.abilities_used_this_turn.clear()

    # Untap cards in hand
    for card in zones.hand:
        state, _ = resolve_effect(
            state,
            Effect(effect_type=EffectType.UNTAP_CARD, target_card_id=card.instance_id),
            player,
        )

    # Untap units on board and remove summoning sickness
    for square in state.board.squares.values():
        if square is not None:
            for unit_id in (
                square.units_on_surface
                + square.units_underground
                + square.units_underwater
            ):
                unit = state.get_card(unit_id)
                if unit:
                    state, _ = resolve_effects(
                        state,
                        [
                            Effect(effect_type=EffectType.UNTAP_CARD, target_card_id=unit_id),
                            Effect(
                                effect_type=EffectType.SET_SUMMONING_SICKNESS,
                                target_card_id=unit_id,
                                metadata={"value": False},
                            ),
                        ],
                        unit.owner,
                    )
                    unit.abilities_used_this_turn.clear()

    # Step 2: Reset mana pool; sites will add mana via on_start_of_turn
    state.set_active_mana(0)

    # Step 3: Trigger start-of-turn abilities (sites add mana, minions fire abilities)
    from triggers import trigger_on_start_of_turn
    state, _ = trigger_on_start_of_turn(state, player)

    # Step 4: Draw a card
    if not (state.first_turn_no_draw and player == "p1"):
        if draw_from == "atlas":
            if len(zones.atlas) > 0:
                state, _ = resolve_effect(
                    state,
                    Effect(
                        effect_type=EffectType.DRAW_SITE,
                        count=1,
                        target_player=player,
                    ),
                    player,
                )
            else:
                # Empty deck = loss
                state.winner = "p2" if player == "p1" else "p1"
                state.game_over = True
        elif draw_from == "spellbook":
            if len(zones.spellbook) > 0:
                state, _ = resolve_effect(
                    state,
                    Effect(
                        effect_type=EffectType.DRAW_SPELL,
                        count=1,
                        target_player=player,
                    ),
                    player,
                )
            else:
                # Empty deck = loss
                state.winner = "p2" if player == "p1" else "p1"
                state.game_over = True
        # else draw_from == "none": skip draw

    # Clear first turn flag after first player's first turn
    if state.turn == 1 and player == "p1":
        state.first_turn_no_draw = False

    # Move to main phase
    state.phase = Phase.MAIN

    return state

def end_phase(state: GameState) -> GameState:
    """
    Execute end phase (pg 16):
    1. TODO: Trigger end-of-turn abilities
    2. Remove damage from minions
    3. End turn effects
    4. Pass turn to other player
    """

    # Step 1: Trigger end-of-turn abilities
    from triggers import trigger_on_end_of_turn
    state, _ = trigger_on_end_of_turn(state, state.active_player)

    # Step 2: Remove damage from units
    for square in state.board.squares.values():
        if square is not None:
            for unit_id in (
                square.units_on_surface
                + square.units_underground
                + square.units_underwater
            ):
                card = state.get_card(unit_id)
                if card and card.type == CardType.MINION:
                    state, _ = resolve_effect(
                        state,
                        Effect(
                            effect_type=EffectType.SET_CARD_DAMAGE,
                            target_card_id=unit_id,
                            amount=0,
                        ),
                        card.owner,
                    )

    # Step 3: Remove all expired "this turn" effects for the active player
    player = state.active_player
    for square in state.board.squares.values():
        if square is not None:
            # Clean up expired effects on sites owned by the active player
            if square.owner == player:
                site = square.site
                expired_site = [
                    e for e in site.active_effects
                    if e.expires_turn is not None
                    and state.turn >= e.expires_turn
                ]
                site.active_effects = [
                    e for e in site.active_effects if e not in expired_site
                ]

            # Clean up expired effects on units (keyword grants, etc.)
            for unit_id in (
                square.units_on_surface
                + square.units_underground
                + square.units_underwater
            ):
                unit = state.get_card(unit_id)
                if unit is None:
                    continue
                expired = [
                    e for e in unit.active_effects
                    if e.expires_turn is not None
                    and state.turn >= e.expires_turn
                    and e.metadata.get("controller") == player
                ]
                for e in expired:
                    if e.effect_type == "keyword_grant" and e.keyword is not None:
                        unit.keywords.discard(e.keyword)
                    elif e.effect_type == "modify_power":
                        amt = e.metadata.get("amount", 0)
                        unit.attack = (unit.attack or 0) - amt
                unit.active_effects = [
                    e for e in unit.active_effects if e not in expired
                ]

    # Reset both players' mana before passing turn
    state.p1_mana = 0
    state.p2_mana = 0
    
    # Clear artifact action tracking (once per turn resets)
    state.units_picked_up_this_turn.clear()
    state.units_dropped_this_turn.clear()
    state.units_that_moved_this_turn.clear()

    # Step 4: Pass turn
    state.active_player = "p2" if state.active_player == "p1" else "p1"
    
    # Increment turn when p1 starts their turn (full round completed)
    if state.active_player == "p1":
        state.turn += 1
    
    state.phase = Phase.START

    return state

def advance_phase(state: GameState, draw_from: Literal["atlas", "spellbook", "none"] = "spellbook") -> GameState:
    """
    Advance to next phase based on current phase
    draw_from only matters in START phase
    """
    if state.phase == Phase.START:
        return start_phase(state, draw_from)
    elif state.phase == Phase.MAIN:
        # Transition to end phase
        state.phase = Phase.END
        return state
    elif state.phase == Phase.END:
        return end_phase(state)
    return state

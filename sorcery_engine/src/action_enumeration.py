"""
Action Enumeration - COMPLETE REFACTOR
Enumerate ALL legal actions that the engine can execute.

CRITICAL PRINCIPLES:
1. ❌ NO implicit choices - everything explicit
2. ❌ NO "choose target later" - enumerate NOW
3. ❌ NO invented rules - use engine validation only
4. ✅ EVERY action engine supports MUST appear
5. ✅ Each valid choice = distinct Action

Design:
- If engine can execute it → must enumerate it
- If spell has 3 valid targets → 3 distinct Actions
- If unit can move to 5 locations → 5 distinct Actions
- No shortcuts. No assumptions. Complete fidelity.

"""

from typing import List, Literal, Optional
from copy import deepcopy

from models import GameState, CardType, Position, Location, Region, Phase, Card
from action_types import (
    Action, ActionType,
    make_pass_action,
    make_play_site_action,
    make_cast_minion_action,
    make_cast_magic_action,
    make_cast_artifact_action,
    make_move_action,
    make_attack_unit_action,
    make_attack_site_action,
    make_pick_up_artifact_action,
    make_drop_artifact_action,
    make_use_ranged_action,
    make_choose_draw_source_action,
    make_intercept_action,
)

# Import validation from engine
from actions import (
    validate_avatar_play_site,
    validate_minion_summon,
    validate_cast_artifact,
    validate_attack,
    validate_move,
    validate_use_ranged,
    validate_pick_up_artifact,
    validate_drop_artifact,
    find_closest_void_to_avatar,
    get_ranged_hit_target_id,
    is_automaton_artifact,
    is_monument_artifact,
)
from abilities import get_card_keywords

# Import magic spell helpers
from magic_spells import (
    can_cast_magic_spell,
    get_valid_spell_targets,
    get_spell_targeting_info
)

# ============================================================================
# HELPERS: AFFORDABILITY & CASTING
# ============================================================================

def can_afford_spell(state: GameState, card: Card, player: Literal["p1", "p2"]) -> bool:
    """
    Check if player can afford to cast a spell (mana + threshold).
    
    Uses engine's existing logic (pg 17-18).
    """
    # Get player resources
    mana = state.p1_mana if player == "p1" else state.p2_mana
    
    # Check mana cost
    if card.cost and card.cost > mana:
        return False
    
    # Check threshold
    # Get player's affinity from sites
    affinity = state.get_elemental_affinity(player)
    
    # Check if threshold is met
    if card.thresholds:
        if not (card.thresholds <= affinity):
            return False
    
    return True

def get_avatar_position(state: GameState, player: Literal["p1", "p2"]) -> Optional[Position]:
    """
    Get avatar's current position on board.
    
    TODO: This should be stored in GameState.
    For now, reconstruct from setup.
    """
    from setup import get_avatar_starting_position
    return get_avatar_starting_position(player)


def _enumerate_choose_draw_source_actions(
    state: GameState, player: Literal["p1", "p2"]
) -> List[Action]:
    """
    Enumerate START-phase draw source choices.
    """
    actions: List[Action] = []

    if state.phase != Phase.START:
        return actions
    if state.active_player != player:
        return actions
    if state.is_game_over():
        return actions

    zones = state.p1_zones if player == "p1" else state.p2_zones

    if len(zones.atlas) > 0:
        actions.append(make_choose_draw_source_action(player, "atlas"))
    if len(zones.spellbook) > 0:
        actions.append(make_choose_draw_source_action(player, "spellbook"))

    if not actions:
        actions.append(make_choose_draw_source_action(player, "none"))

    return actions

# ============================================================================
# ENUMERATION: STRUCTURAL ACTIONS
# ============================================================================

def _enumerate_play_site_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal play_site actions.
    
    Uses engine validation: validate_avatar_play_site()
    """
    actions = []
    
    # Check avatar can activate ability
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    if avatar.card.tapped:
        return actions
    
    # Get sites in hand
    zones = state.p1_zones if player == "p1" else state.p2_zones
    sites_in_hand = [card for card in zones.hand if card.type == CardType.SITE]
    
    if not sites_in_hand:
        return actions
    
    # Get candidate positions (from existing helper)
    controlled_sites = [
        sq for sq in state.board.squares.values()
        if sq is not None and sq.owner == player
    ]
    
    if not controlled_sites:
        # First site: closest to avatar
        candidate_positions = find_closest_void_to_avatar(state, player)
    else:
        # Subsequent sites: adjacent to controlled site
        candidate_positions = []
        for pos, square in state.board.squares.items():
            if square is not None:
                continue  # Not void
            
            # Check if adjacent to any controlled site
            for ctrl_sq in controlled_sites:
                if pos.is_adjacent(ctrl_sq.position):
                    candidate_positions.append(pos)
                    break
    
    # Enumerate: site × position
    for site_card in sites_in_hand:
        for position in candidate_positions:
            if validate_avatar_play_site(state, site_card, position, player).valid:
                actions.append(make_play_site_action(player, site_card, position))
    
    return actions

def _enumerate_cast_minion_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal cast_minion actions.
    
    Uses engine validation: validate_minion_summon()
    """
    actions = []
    
    # Get minions in hand
    zones = state.p1_zones if player == "p1" else state.p2_zones
    minions_in_hand = [card for card in zones.hand if card.type == CardType.MINION]
    
    if not minions_in_hand:
        return actions
    
    # Get controlled sites
    controlled_sites = [
        sq for sq in state.board.squares.values()
        if sq is not None and sq.owner == player
    ]
    
    if not controlled_sites:
        return actions
    
    # Enumerate: minion × site
    for minion_card in minions_in_hand:
        # Quick check: can afford?
        if not can_afford_spell(state, minion_card, player):
            continue
        
        for site_square in controlled_sites:
            if validate_minion_summon(state, minion_card, site_square.position, player).valid:
                actions.append(make_cast_minion_action(player, minion_card, site_square.position))
    
    return actions

def _enumerate_cast_magic_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal cast_magic actions WITH EXPLICIT TARGETS.
    
    CRITICAL: Each target creates a distinct Action.
    NO "pick target later". Enumerate NOW.
    
    Uses:
    - can_cast_magic_spell() to check if implemented
    - get_valid_spell_targets() to enumerate targets
    - can_afford_spell() to check resources
    """
    actions = []
    
    # Get magic spells in hand
    zones = state.p1_zones if player == "p1" else state.p2_zones
    magics_in_hand = [card for card in zones.hand if card.type == CardType.MAGIC]
    
    if not magics_in_hand:
        return actions
    
    # Enumerate each magic spell
    for magic_card in magics_in_hand:
        # Check if implemented
        if not can_cast_magic_spell(magic_card.name):
            # Spell not implemented - skip
            # (Could log this as TODO)
            continue
        
        # Check affordability
        if not can_afford_spell(state, magic_card, player):
            continue
        
        # Get targeting info
        targeting_info = get_spell_targeting_info(magic_card.name)
        if not targeting_info:
            continue
        
        if targeting_info["requires_target"]:
            # Enumerate ALL valid targets
            valid_targets = get_valid_spell_targets(state, magic_card, player)
            
            for target_id in valid_targets:
                # Each target = distinct Action
                actions.append(make_cast_magic_action(
                    player, magic_card, target_id
                ))
        else:
            # No target required
            actions.append(make_cast_magic_action(
                player, magic_card, None
            ))
    
    return actions

def _enumerate_cast_artifact_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal cast_artifact actions.
    
    Artifacts can be:
    - Placed at controlled site
    - Equipped to unit (if equippable)
    - Some artifacts (Monuments) have restrictions
    
    Artifacts are cast to controlled sites.
    - Automaton enters as a unit.
    - Monument/other artifacts enter as artifact permanents.
    """
    actions = []
    
    # Get artifacts in hand
    zones = state.p1_zones if player == "p1" else state.p2_zones
    artifacts_in_hand = [card for card in zones.hand if card.type == CardType.ARTIFACT]
    
    if not artifacts_in_hand:
        return actions
    
    # Get controlled sites
    controlled_sites = [
        sq for sq in state.board.squares.values()
        if sq is not None and sq.owner == player
    ]
    
    if not controlled_sites:
        return actions
    
    # Enumerate: artifact × site
    for artifact_card in artifacts_in_hand:
        # Check affordability
        if not can_afford_spell(state, artifact_card, player):
            continue
        
        for site_square in controlled_sites:
            if validate_cast_artifact(state, artifact_card, site_square.position, player).valid:
                actions.append(make_cast_artifact_action(
                    player, artifact_card, site_square.position
                ))
    
    return actions

# ============================================================================
# ENUMERATION: MOVEMENT
# ============================================================================

def _enumerate_move_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal move actions.
    
    Enumerate only moves that pass engine validation.
    Each legal destination = distinct Action.
    """
    actions = []
    
    # Find all our units on board
    for square in state.board.squares.values():
        if square is None:
            continue
        
        # Check surface units
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if not unit or unit.owner != player:
                continue
            
            # Skip if can't move
            keywords = get_card_keywords(unit)
            if unit.tapped:
                continue
            if unit.summoning_sick and not keywords.charge:
                continue
            
            current_pos = square.position
            
            # Try neighboring squares and delegate legality to validate_move().
            for dx in [-1, 0, 1]:
                for dy in [-1, 0, 1]:
                    if dx == 0 and dy == 0:
                        continue
                    
                    try:
                        target_pos = Position(current_pos.x + dx, current_pos.y + dy)
                        target_loc = Location(target_pos, Region.SURFACE)
                        
                        if validate_move(state, unit_id, target_pos, player).valid:
                            actions.append(make_move_action(
                                player, unit_id, target_loc
                            ))
                    
                    except ValueError:
                        # Out of bounds
                        continue
    
    return actions

# ============================================================================
# ENUMERATION: COMBAT
# ============================================================================

def _enumerate_attack_unit_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal attack_unit actions.
    
    Includes:
    - Minion attacking minion
    - Minion attacking avatar
    - Avatar attacking minion
    - Avatar attacking avatar
    """
    actions = []
    
    # Helper to enumerate attacks from a unit
    def enumerate_attacks_from(attacker_id: str, attacker_pos: Position):
        """Helper: enumerate attacks from this attacker"""
        attacker = state.get_card(attacker_id)
        if not attacker:
            # Try avatar
            if attacker_id == state.p1_avatar.card.instance_id:
                attacker = state.p1_avatar.card
            elif attacker_id == state.p2_avatar.card.instance_id:
                attacker = state.p2_avatar.card
            else:
                return
        
        if attacker.tapped:
            return
        
        # Check summoning sickness for minions
        attacker_keywords = get_card_keywords(attacker)
        if attacker.type == CardType.MINION and attacker.summoning_sick and not attacker_keywords.charge:
            return
        
        # Get square
        square = state.board.get_square(attacker_pos)
        if not square:
            return
        
        # Attack enemy units at same location
        for defender_id in square.units_on_surface:
            defender = state.get_card(defender_id)
            if not defender or defender.owner == player:
                continue
            
            if validate_attack(state, attacker_id, defender_id, None, player).valid:
                actions.append(make_attack_unit_action(
                    player, attacker_id, defender_id
                ))

        # Monuments can be attacked and destroyed.
        for artifact_id in square.artifacts_on_surface:
            artifact = state.get_card(artifact_id)
            if artifact is None or artifact.owner == player:
                continue
            if not is_monument_artifact(artifact):
                continue
            if validate_attack(state, attacker_id, artifact_id, None, player).valid:
                actions.append(make_attack_unit_action(
                    player, attacker_id, artifact_id
                ))
        
        # Attack enemy avatar at same location
        enemy_avatar = state.p2_avatar if player == "p1" else state.p1_avatar
        enemy_avatar_pos = get_avatar_position(state, enemy_avatar.card.owner)
        
        if enemy_avatar_pos == attacker_pos:
            # Avatar at same position - can attack
            if validate_attack(state, attacker_id, enemy_avatar.card.instance_id, None, player).valid:
                actions.append(make_attack_unit_action(
                    player, attacker_id, enemy_avatar.card.instance_id
                ))
    
    # Enumerate from all our minions
    for square in state.board.squares.values():
        if square is None:
            continue
        
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if (
                unit
                and unit.owner == player
                and (unit.type == CardType.MINION or is_automaton_artifact(unit))
            ):
                enumerate_attacks_from(unit_id, square.position)
    
    # Enumerate from our avatar
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    avatar_pos = get_avatar_position(state, player)
    if avatar_pos:
        enumerate_attacks_from(avatar.card.instance_id, avatar_pos)
    
    return actions

def _enumerate_attack_site_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal attack_site actions.
    
    Includes:
    - Minion attacking site
    - Avatar attacking site
    """
    actions = []
    
    # Helper
    def enumerate_site_attacks_from(attacker_id: str, attacker_pos: Position):
        """Helper: enumerate site attacks from this attacker"""
        attacker = state.get_card(attacker_id)
        if not attacker:
            # Try avatar
            if attacker_id == state.p1_avatar.card.instance_id:
                attacker = state.p1_avatar.card
            elif attacker_id == state.p2_avatar.card.instance_id:
                attacker = state.p2_avatar.card
            else:
                return
        
        if attacker.tapped:
            return
        
        attacker_keywords = get_card_keywords(attacker)
        if attacker.type == CardType.MINION and attacker.summoning_sick and not attacker_keywords.charge:
            return
        
        # Get square
        square = state.board.get_square(attacker_pos)
        if not square:
            return
        
        # Check if enemy site
        if square.owner and square.owner != player:
            if validate_attack(state, attacker_id, None, attacker_pos, player).valid:
                actions.append(make_attack_site_action(
                    player, attacker_id, attacker_pos
                ))
    
    # From minions
    for square in state.board.squares.values():
        if square is None:
            continue
        
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if (
                unit
                and unit.owner == player
                and (unit.type == CardType.MINION or is_automaton_artifact(unit))
            ):
                enumerate_site_attacks_from(unit_id, square.position)
    
    # From avatar
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    avatar_pos = get_avatar_position(state, player)
    if avatar_pos:
        enumerate_site_attacks_from(avatar.card.instance_id, avatar_pos)
    
    return actions


def _enumerate_use_ranged_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal use_ranged actions.
    """
    actions: List[Action] = []
    directions = ("up", "down", "left", "right")

    for square in state.board.squares.values():
        if square is None:
            continue
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if unit is None or unit.owner != player:
                continue
            if unit.type == CardType.ARTIFACT and not is_automaton_artifact(unit):
                continue

            keywords = get_card_keywords(unit)
            if keywords.ranged <= 0:
                continue

            for direction in directions:
                if validate_use_ranged(state, unit_id, direction, player).valid:
                    hit_target_id = get_ranged_hit_target_id(
                        state, unit_id, direction, keywords.ranged
                    )
                    actions.append(
                        make_use_ranged_action(
                            player,
                            unit_id,
                            direction,
                            hit_target_id=hit_target_id,
                        )
                    )

    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    avatar_keywords = get_card_keywords(avatar.card)
    if avatar_keywords.ranged > 0:
        for direction in directions:
            if validate_use_ranged(state, avatar.card.instance_id, direction, player).valid:
                hit_target_id = get_ranged_hit_target_id(
                    state,
                    avatar.card.instance_id,
                    direction,
                    avatar_keywords.ranged,
                )
                actions.append(
                    make_use_ranged_action(
                        player,
                        avatar.card.instance_id,
                        direction,
                        hit_target_id=hit_target_id,
                    )
                )

    return actions


def _enumerate_pick_up_artifact_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal pick_up_artifact actions.
    """
    actions: List[Action] = []

    # Minions on board.
    for square in state.board.squares.values():
        if square is None:
            continue
        if not square.artifacts_on_surface:
            continue

        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if unit is None or unit.owner != player:
                continue

            for artifact_id in square.artifacts_on_surface:
                if validate_pick_up_artifact(state, unit_id, artifact_id, player).valid:
                    actions.append(
                        make_pick_up_artifact_action(
                            player=player,
                            unit_id=unit_id,
                            artifact_id=artifact_id,
                        )
                    )

    # Avatar as unit at its starting square.
    from setup import get_avatar_starting_position

    avatar_id = state.p1_avatar.card.instance_id if player == "p1" else state.p2_avatar.card.instance_id
    avatar_pos = get_avatar_starting_position(player)
    avatar_square = state.board.get_square(avatar_pos)
    if avatar_square is not None:
        for artifact_id in avatar_square.artifacts_on_surface:
            if validate_pick_up_artifact(state, avatar_id, artifact_id, player).valid:
                actions.append(
                    make_pick_up_artifact_action(
                        player=player,
                        unit_id=avatar_id,
                        artifact_id=artifact_id,
                    )
                )

    return actions


def _enumerate_drop_artifact_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal drop_artifact actions.
    """
    actions: List[Action] = []

    # Minions on board.
    for square in state.board.squares.values():
        if square is None:
            continue
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if unit is None or unit.owner != player:
                continue
            for artifact_id in unit.carried_artifact_ids:
                if validate_drop_artifact(state, unit_id, artifact_id, player).valid:
                    actions.append(
                        make_drop_artifact_action(
                            player=player,
                            unit_id=unit_id,
                            artifact_id=artifact_id,
                        )
                    )

    # Avatar as unit.
    avatar_card = state.p1_avatar.card if player == "p1" else state.p2_avatar.card
    for artifact_id in avatar_card.carried_artifact_ids:
        if validate_drop_artifact(state, avatar_card.instance_id, artifact_id, player).valid:
            actions.append(
                make_drop_artifact_action(
                    player=player,
                    unit_id=avatar_card.instance_id,
                    artifact_id=artifact_id,
                )
            )

    return actions

# ============================================================================
# MAIN ENUMERATION FUNCTION
# ============================================================================

def enumerate_legal_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate ALL legal actions for a player.
    
    COMPLETE REFACTOR:
    - Covers all action types engine supports
    - Explicit targeting for spells
    - Avatar attacks included
    - Movement with keywords (basic for now)
    - No implicit choices
    
    Returns:
        List of ALL legal actions (may be empty)
        Does NOT include pass (caller should add)
    
    Phase restrictions:
    - MAIN phase: all actions
    - Other phases: no actions (handled by advance_phase)
    """
    all_actions = []
    
    # Only active player
    if state.active_player != player:
        return all_actions

    # Game over check
    if state.is_game_over():
        return all_actions

    # START phase choices (draw source selection).
    if state.phase == Phase.START:
        all_actions.extend(_enumerate_choose_draw_source_actions(state, player))
        return all_actions

    # MAIN phase actions.
    if state.phase != Phase.MAIN:
        return all_actions
    
    # Enumerate each type
    all_actions.extend(_enumerate_play_site_actions(state, player))
    all_actions.extend(_enumerate_cast_minion_actions(state, player))
    all_actions.extend(_enumerate_cast_magic_actions(state, player))     # NEW
    all_actions.extend(_enumerate_cast_artifact_actions(state, player))
    all_actions.extend(_enumerate_move_actions(state, player))
    all_actions.extend(_enumerate_use_ranged_actions(state, player))
    all_actions.extend(_enumerate_attack_unit_actions(state, player))
    all_actions.extend(_enumerate_attack_site_actions(state, player))
    all_actions.extend(_enumerate_pick_up_artifact_actions(state, player))
    all_actions.extend(_enumerate_drop_artifact_actions(state, player))
    
    # TODO: Add when implemented:
    # - _enumerate_defend_actions (reactive - needs trigger)
    # - _enumerate_intercept_actions (reactive)
    
    return all_actions


def enumerate_reactive_actions(
    state: GameState,
    player: Literal["p1", "p2"],
    context: Optional[dict] = None
) -> List[Action]:
    """
    Enumerate reactive actions for the given player in a reaction window.

    Supported now:
    - defend (when context provides an attack location)

    TODO:
    - intercept (no execution path in actions.py yet)
    """
    if context is None:
        return []

    reactive_actions: List[Action] = []

    attack_location = context.get("attack_location")
    if attack_location is not None:
        from defend import enumerate_defend_actions
        from action_types import make_defend_action

        incoming_action = context.get("incoming_action")
        attacker_id = incoming_action.source_id if incoming_action is not None else None

        defend_tuples = enumerate_defend_actions(
            state,
            attack_location,
            player,
            attacker_id=attacker_id,
        )
        for defender_id, location, remove_original in defend_tuples:
            reactive_actions.append(
                make_defend_action(
                    player=player,
                    defender_id=defender_id,
                    attack_location=location,
                    remove_original_target=remove_original,
                )
            )

    moving_unit_id = context.get("moving_unit_id")
    if moving_unit_id is not None:
        from intercept import enumerate_intercept_actions

        intercept_tuples = enumerate_intercept_actions(state, moving_unit_id, player)
        for interceptor_id, target_id in intercept_tuples:
            reactive_actions.append(
                make_intercept_action(
                    player=player,
                    interceptor_id=interceptor_id,
                    moving_unit_id=target_id,
                )
            )

    return reactive_actions

def enumerate_legal_actions_with_pass(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal actions including pass.
    Convenience wrapper.
    """
    actions = enumerate_legal_actions(state, player)
    if state.phase == Phase.MAIN and state.active_player == player:
        actions.append(make_pass_action(player))
    return actions

# ============================================================================
# DIAGNOSTICS
# ============================================================================

def enumerate_and_categorize(state: GameState, player: Literal["p1", "p2"]) -> dict:
    """
    Enumerate actions and categorize by type.
    Useful for debugging and analysis.
    
    Returns:
        Dict mapping action type to list of actions
    """
    actions = enumerate_legal_actions(state, player)
    
    categorized = {}
    for action in actions:
        action_type = action.type.value
        if action_type not in categorized:
            categorized[action_type] = []
        categorized[action_type].append(action)
    
    return categorized

def print_action_summary(state: GameState, player: Literal["p1", "p2"]):
    """Print summary of available actions (debugging)"""
    categorized = enumerate_and_categorize(state, player)
    
    print(f"\n=== Available Actions for {player} ===")
    print(f"Phase: {state.phase.value}, Turn: {state.turn}")
    
    total = 0
    for action_type, action_list in sorted(categorized.items()):
        print(f"  {action_type}: {len(action_list)}")
        total += len(action_list)
        
        # Show first few actions
        for action in action_list[:3]:
            print(f"    - {action}")
        if len(action_list) > 3:
            print(f"    ... and {len(action_list) - 3} more")
    
    print(f"Total: {total} actions")
    print()

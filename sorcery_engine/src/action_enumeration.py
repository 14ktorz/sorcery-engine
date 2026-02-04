"""
Action Enumeration - Enumerate all legal actions in a given state
Uses existing validation functions from actions.py to determine legality.
Does NOT execute actions, only enumerates them.
"""

from typing import List, Literal
from models import GameState, CardType, Position
from actions import (
    validate_avatar_play_site,
    validate_minion_summon,
    validate_move,
    validate_attack,
    find_closest_void_to_avatar
)
from action_types import (
    Action,
    make_play_site_action,
    make_cast_minion_action,
    make_move_action,
    make_attack_unit_action,
    make_attack_site_action,
    make_pass_action
)


# ============================================================================
# HELPER: CANDIDATE SITE POSITIONS
# ============================================================================

def _get_candidate_site_positions(state: GameState, player: Literal["p1", "p2"]) -> List[Position]:
    """
    Get all positions where a site could potentially be placed.
    Based on the placement rules (adjacent to controlled site or closest to avatar).
    """
    controlled_sites = [
        square for square in state.board.squares.values()
        if square is not None and square.owner == player
    ]
    
    if not controlled_sites:
        # First site: must be as close as possible to avatar
        return find_closest_void_to_avatar(state, player)
    
    # Subsequent sites: must be adjacent to a controlled site
    candidates = []
    for pos, square in state.board.squares.items():
        if square is not None:
            continue  # Not void
        
        # Check if adjacent to any controlled site
        for controlled_square in controlled_sites:
            if pos.is_adjacent(controlled_square.position):
                candidates.append(pos)
                break
    
    return candidates


# ============================================================================
# ENUMERATION BY ACTION TYPE
# ============================================================================

def _enumerate_play_site_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal play_site actions.
    Requires: avatar not tapped, site in hand, valid position.
    """
    actions = []
    
    # Check if avatar can activate ability
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    if avatar.card.tapped:
        return actions  # Avatar tapped, can't use ability
    
    # Get sites in hand
    zones = state.p1_zones if player == "p1" else state.p2_zones
    sites_in_hand = [card for card in zones.hand if card.type == CardType.SITE]
    
    if not sites_in_hand:
        return actions  # No sites to play
    
    # Get candidate positions
    candidate_positions = _get_candidate_site_positions(state, player)
    
    # Try each site at each position
    for site_card in sites_in_hand:
        for position in candidate_positions:
            # Validate using engine's validation function
            if validate_avatar_play_site(state, site_card, position, player).valid:
                actions.append(make_play_site_action(player, site_card, position))
    
    return actions


def _enumerate_cast_minion_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal cast_minion actions.
    Requires: minion in hand, sufficient mana, elemental affinity, controlled site.
    """
    actions = []
    
    # Get minions in hand
    zones = state.p1_zones if player == "p1" else state.p2_zones
    minions_in_hand = [card for card in zones.hand if card.type == CardType.MINION]
    
    if not minions_in_hand:
        return actions  # No minions to cast
    
    # Get controlled sites (can summon on any controlled site)
    controlled_sites = [
        square for square in state.board.squares.values()
        if square is not None and square.owner == player
    ]
    
    if not controlled_sites:
        return actions  # No sites to summon on
    
    # Try each minion at each controlled site
    for minion_card in minions_in_hand:
        for site_square in controlled_sites:
            # Validate using engine's validation function
            if validate_minion_summon(state, minion_card, site_square.position, player).valid:
                actions.append(make_cast_minion_action(player, minion_card, site_square.position))
    
    return actions


def _enumerate_move_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal move actions.
    Requires: controlled minion, not tapped, not summoning sick, valid destination.
    """
    actions = []
    
    # Find all our minions on board
    for square in state.board.squares.values():
        if square is None:
            continue
        
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if not unit or unit.owner != player or unit.type != CardType.MINION:
                continue
            
            # Skip if can't move (tapped or summoning sick)
            if unit.tapped or unit.summoning_sick:
                continue
            
            current_pos = state.board.find_minion_position(unit_id)
            if not current_pos:
                continue
            
            # Try all adjacent positions (8 directions)
            for dx in [-1, 0, 1]:
                for dy in [-1, 0, 1]:
                    if dx == 0 and dy == 0:
                        continue  # Can't move to same position
                    
                    try:
                        target_pos = Position(current_pos.x + dx, current_pos.y + dy)
                        
                        # Validate using engine's validation function
                        if validate_move(state, unit_id, target_pos, player).valid:
                            actions.append(make_move_action(player, unit_id, target_pos))
                    
                    except ValueError:
                        # Invalid position (out of bounds)
                        continue
    
    return actions


def _enumerate_attack_unit_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal attack_unit actions.
    Requires: controlled minion, not tapped, enemy unit at same position.
    """
    actions = []
    
    # Find all our minions on board
    for square in state.board.squares.values():
        if square is None:
            continue
        
        for attacker_id in square.units_on_surface:
            attacker = state.get_card(attacker_id)
            if not attacker or attacker.owner != player or attacker.type != CardType.MINION:
                continue
            
            # Skip if tapped or summoning sick
            if attacker.tapped or attacker.summoning_sick:
                continue
            
            # Find enemy units at same position
            for defender_id in square.units_on_surface:
                defender = state.get_card(defender_id)
                if not defender or defender.owner == player:
                    continue
                
                # Validate using engine's validation function
                if validate_attack(state, attacker_id, defender_id, None, player).valid:
                    actions.append(make_attack_unit_action(player, attacker_id, defender_id))
            
            # TODO: Also check for avatar attacks when avatar is at same position
            # This requires knowing avatar positions, which may not be fully implemented
            # For now, mark as TODO in comments
    
    return actions


def _enumerate_attack_site_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal attack_site actions.
    Requires: controlled minion, not tapped, at enemy site position.
    """
    actions = []
    
    # Find all our minions on board
    for square in state.board.squares.values():
        if square is None:
            continue
        
        for attacker_id in square.units_on_surface:
            attacker = state.get_card(attacker_id)
            if not attacker or attacker.owner != player or attacker.type != CardType.MINION:
                continue
            
            # Skip if tapped or summoning sick
            if attacker.tapped or attacker.summoning_sick:
                continue
            
            # Check if we're on an enemy site
            if square.owner != player:
                # Can attack this site
                if validate_attack(state, attacker_id, None, square.position, player).valid:
                    actions.append(make_attack_site_action(player, attacker_id, square.position))
    
    return actions


# ============================================================================
# MAIN ENUMERATION FUNCTION
# ============================================================================

def enumerate_legal_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate ALL legal actions for a player in the given state.
    
    This function:
    - Uses existing validation functions from actions.py
    - Does NOT execute actions
    - Returns empty list if no actions possible (caller should add pass)
    
    Note: This only enumerates actions that can be taken in the current phase.
    Phase transitions (start/end phase) are handled separately by the game runner.
    
    Args:
        state: Current game state
        player: Player to enumerate actions for
    
    Returns:
        List of all legal Action objects. Empty if no actions possible.
        Note: The caller should always add a "pass" action as a fallback.
    """
    all_actions = []
    
    # Only enumerate actions during MAIN phase
    # (Start/End phases are automatic and handled by advance_phase)
    from models import Phase
    if state.phase != Phase.MAIN:
        # Can't take actions in START or END phase
        return all_actions
    
    # Only active player can take actions
    if state.active_player != player:
        return all_actions
    
    # Game over check
    if state.is_game_over():
        return all_actions
    
    # Enumerate each type of action
    all_actions.extend(_enumerate_play_site_actions(state, player))
    all_actions.extend(_enumerate_cast_minion_actions(state, player))
    all_actions.extend(_enumerate_move_actions(state, player))
    all_actions.extend(_enumerate_attack_unit_actions(state, player))
    all_actions.extend(_enumerate_attack_site_actions(state, player))
    
    # Note: We don't add "pass" here - that's always available and should be
    # added by the caller as a fallback option
    
    return all_actions


def enumerate_legal_actions_with_pass(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal actions including pass.
    Convenience wrapper that always includes pass as final option.
    
    Returns at least [pass] even if no other actions are possible.
    """
    actions = enumerate_legal_actions(state, player)
    actions.append(make_pass_action(player))
    return actions

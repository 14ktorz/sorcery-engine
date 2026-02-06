"""
Improved bot for Sorcery: Contested Realm.
Adds movement and combat to the basic bot.
Priority: play_site -> cast_minion -> move_and_attack -> pass
"""

from typing import Tuple, Any, List, Optional

from models import GameState, Card, CardType, Phase, Position
from actions import (
    validate_avatar_play_site, validate_minion_summon, 
    validate_move, validate_attack
)
from setup import get_avatar_starting_position


def _candidate_site_positions(state: GameState, player: str) -> List[Position]:
    """Candidate positions to place a site (void and adjacent to our site or avatar)."""
    controlled = [
        sq for sq in state.board.squares.values()
        if sq is not None and sq.owner == player
    ]
    if not controlled:
        # No sites yet: closest to avatar
        from actions import find_closest_void_to_avatar
        return find_closest_void_to_avatar(state, player)
    
    # Void and adjacent to at least one of our sites
    candidates = []
    for pos, sq in state.board.squares.items():
        if sq is not None:
            continue
        if any(pos.is_adjacent(s.position) for s in controlled):
            candidates.append(pos)
    return candidates


def _find_enemy_targets(state: GameState, player: str, attacker_pos: Position) -> List[Tuple[str, str]]:
    """
    Find enemy targets at the attacker's position
    Returns list of (target_type, target_id) where type is 'unit' or 'site'
    """
    targets = []
    
    # Check for enemy units at same position
    square = state.board.get_square(attacker_pos)
    if square:
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if unit and unit.owner != player:
                targets.append(('unit', unit_id))
    
    # Check if we're on an enemy site (can attack the site)
    if square and square.owner != player:
        targets.append(('site', f"{attacker_pos.x},{attacker_pos.y}"))
    
    return targets


def _find_enemy_positions(state: GameState, player: str) -> List[Position]:
    """Find positions with enemy units or sites"""
    enemy_positions = []
    for pos, square in state.board.squares.items():
        if square is None:
            continue
        
        # Enemy site
        if square.owner != player:
            enemy_positions.append(pos)
        
        # Enemy units
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if unit and unit.owner != player:
                if pos not in enemy_positions:
                    enemy_positions.append(pos)
    
    return enemy_positions


def _find_move_towards_enemy(
    state: GameState, 
    player: str, 
    minion_id: str, 
    current_pos: Position
) -> Optional[Position]:
    """Find a move that gets us closer to an enemy"""
    enemy_positions = _find_enemy_positions(state, player)
    if not enemy_positions:
        return None
    
    # Find closest enemy
    min_dist = float('inf')
    closest_enemy = None
    for enemy_pos in enemy_positions:
        dist = current_pos.manhattan_distance(enemy_pos)
        if dist < min_dist:
            min_dist = dist
            closest_enemy = enemy_pos
    
    if not closest_enemy:
        return None
    
    # Try moves that get us closer
    best_target = None
    best_new_dist = float('inf')
    
    for dx in [-1, 0, 1]:
        for dy in [-1, 0, 1]:
            if dx == 0 and dy == 0:
                continue
            
            try:
                target = Position(current_pos.x + dx, current_pos.y + dy)
                
                # Validate move
                if validate_move(state, minion_id, target, player).valid:
                    # How close does this get us to enemy?
                    new_dist = target.manhattan_distance(closest_enemy)
                    if new_dist < best_new_dist:
                        best_new_dist = new_dist
                        best_target = target
            except ValueError:
                continue
    
    return best_target


def choose_action(state: GameState) -> Tuple[str, Any]:
    """
    Choose a valid action for the active player.
    Only acts in MAIN phase. 
    Priority: play_site -> cast_minion -> move_and_attack -> pass
    
    Returns:
        ("play_site", (site_card, target_position, player))
        ("cast_minion", (minion_card, target_position, player))
        ("move", (minion_id, target_position, player))
        ("attack_unit", (attacker_id, defender_id, player))
        ("attack_site", (attacker_id, site_position, player))
        ("pass", None)
    """
    if state.phase != Phase.MAIN:
        return ("pass", None)

    player = state.active_player
    zones = state.get_active_zones()

    # 1) Try play_site
    sites_in_hand = [c for c in zones.hand if c.type == CardType.SITE]
    avatar = state.get_active_avatar()
    if not avatar.card.tapped and sites_in_hand:
        for site_card in sites_in_hand:
            for pos in _candidate_site_positions(state, player):
                if validate_avatar_play_site(state, site_card, pos, player).valid:
                    return ("play_site", (site_card, pos, player))

    # 2) Try cast_minion
    minions_in_hand = [c for c in zones.hand if c.type == CardType.MINION]
    our_sites = [
        sq for sq in state.board.squares.values()
        if sq is not None and sq.owner == player
    ]
    for minion_card in minions_in_hand:
        for sq in our_sites:
            if validate_minion_summon(state, minion_card, sq.position, player).valid:
                return ("cast_minion", (minion_card, sq.position, player))
    
    # 2.5) Try cast_magic
    magics_in_hand = [c for c in zones.hand if c.type == CardType.MAGIC]
    if magics_in_hand:
        try:
            from magic_spells import can_cast_magic_spell, get_valid_spell_targets, get_spell_targeting_info
            from action_enumeration import can_afford_spell
            
            for magic_card in magics_in_hand:
                # Check if implemented
                if not can_cast_magic_spell(magic_card.name):
                    continue
                
                # Check affordability
                if not can_afford_spell(state, magic_card, player):
                    continue
                
                # Get targeting info
                targeting_info = get_spell_targeting_info(magic_card.name)
                if not targeting_info:
                    continue
                
                if targeting_info["requires_target"]:
                    # Get valid targets
                    valid_targets = get_valid_spell_targets(state, magic_card, player)
                    if valid_targets:
                        # Pick first valid target (simple heuristic)
                        return ("cast_magic", (magic_card, valid_targets[0], player))
                else:
                    # No target required - cast it
                    return ("cast_magic", (magic_card, None, player))
        except ImportError:
            pass  # Magic spells not available

    # 3) Try move and attack with untapped minions
    for square in state.board.squares.values():
        if square is None or square.owner != player:
            continue
        
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if not unit or unit.owner != player or unit.type != CardType.MINION:
                continue
            if unit.tapped or unit.summoning_sick:
                continue
            
            current_pos = state.board.find_minion_position(unit_id)
            if not current_pos:
                continue
            
            # First check if we can attack from current position
            targets = _find_enemy_targets(state, player, current_pos)
            if targets:
                target_type, target_id = targets[0]  # Attack first target
                if target_type == 'unit':
                    if validate_attack(state, unit_id, target_id, None, player).valid:
                        return ("attack_unit", (unit_id, target_id, player))
                elif target_type == 'site':
                    # Parse position from "x,y"
                    x, y = map(int, target_id.split(','))
                    site_pos = Position(x, y)
                    if validate_attack(state, unit_id, None, site_pos, player).valid:
                        return ("attack_site", (unit_id, site_pos, player))
            
            # Otherwise try to move towards enemy
            target_pos = _find_move_towards_enemy(state, player, unit_id, current_pos)
            if target_pos:
                if validate_move(state, unit_id, target_pos, player).valid:
                    return ("move", (unit_id, target_pos, player))

    # 4) Nothing to do
    return ("pass", None)

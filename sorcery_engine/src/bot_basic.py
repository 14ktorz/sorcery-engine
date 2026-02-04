"""
Basic bot for Sorcery: Contested Realm.
Takes a GameState, acts only in MAIN phase and only as the active player.
Priority: play_site -> cast_minion -> pass.
Uses only existing engine functions (play_site, cast_minion, advance_phase).
"""

from typing import Tuple, Any, List

from models import GameState, Card, CardType, Phase, Position
from actions import validate_avatar_play_site, validate_minion_summon
from setup import get_avatar_starting_position


def _candidate_site_positions(state: GameState, player: str) -> List[Position]:
    """Candidate positions to place a site (void and adjacent to our site or avatar)."""
    controlled = [
        sq for sq in state.board.squares.values()
        if sq is not None and sq.owner == player
    ]
    if not controlled:
        # No sites yet: rule is "as close as possible to avatar" (pg 20).
        # Adjacent includes the avatar's own square (distance 0) and the 3x3 around it.
        avatar_pos = get_avatar_starting_position(player)
        candidates = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                try:
                    p = Position(avatar_pos.x + dx, avatar_pos.y + dy)
                    if state.board.is_void(p):
                        candidates.append(p)
                except ValueError:
                    pass
        return candidates
    # Void and adjacent to at least one of our sites
    candidates = []
    for pos, sq in state.board.squares.items():
        if sq is not None:
            continue
        if any(pos.is_adjacent(s.position) for s in controlled):
            candidates.append(pos)
    return candidates


def choose_action(state: GameState) -> Tuple[str, Any]:
    """
    Choose a valid action for the active player.
    Only acts in MAIN phase. Priority: play_site -> cast_minion -> pass.

    Returns:
        ("play_site", (site_card, target_position, player))
        ("cast_minion", (minion_card, target_position, player))
        ("pass", None)
    """
    if state.phase != Phase.MAIN:
        return ("pass", None)

    player = state.active_player
    zones = state.get_active_zones()

    # 1) Try play_site: site in hand, avatar not tapped, valid position
    sites_in_hand = [c for c in zones.hand if c.type == CardType.SITE]
    avatar = state.get_active_avatar()
    if not avatar.card.tapped and sites_in_hand:
        for site_card in sites_in_hand:
            for pos in _candidate_site_positions(state, player):
                if validate_avatar_play_site(state, site_card, pos, player):
                    return ("play_site", (site_card, pos, player))

    # 2) Try cast_minion: first valid minion on one of our sites
    minions_in_hand = [c for c in zones.hand if c.type == CardType.MINION]
    our_sites = [
        sq for sq in state.board.squares.values()
        if sq is not None and sq.owner == player
    ]
    for minion_card in minions_in_hand:
        for sq in our_sites:
            if validate_minion_summon(state, minion_card, sq.position, player):
                return ("cast_minion", (minion_card, sq.position, player))

    # 3) Nothing to do
    return ("pass", None)

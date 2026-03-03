"""
Unified board-location helpers.

This module centralizes card location and location-relation logic so gameplay
systems do not rely on surface-only lookups.
"""

from __future__ import annotations

from typing import Optional

from models import CardType, GameState, Location, Position, Region, SiteSquare


def get_avatar_location(state: GameState, player: str) -> Location:
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    return Location(avatar.position, Region.SURFACE)


def get_card_location(state: GameState, card_id: str) -> Optional[Location]:
    """
    Resolve full location for avatars, units, and board artifacts.
    """
    if state.p1_avatar is not None and card_id == state.p1_avatar.card.instance_id:
        return get_avatar_location(state, "p1")
    if state.p2_avatar is not None and card_id == state.p2_avatar.card.instance_id:
        return get_avatar_location(state, "p2")

    card = state.get_card(card_id)
    if card is not None and card.type == CardType.ARTIFACT and card.bearer_id is not None:
        if card.bearer_id == card_id:
            return None
        bearer_location = get_card_location(state, card.bearer_id)
        if bearer_location is not None:
            return bearer_location

    void_units = getattr(state, "void_units", None)
    if void_units is not None:
        for pos, unit_ids in void_units.items():
            if card_id in unit_ids:
                return Location(pos, Region.VOID)

    for pos, square in state.board.squares.items():
        if square is None:
            continue
        if card_id in square.units_on_surface:
            return Location(pos, Region.SURFACE)
        if card_id in square.units_underground:
            return Location(pos, Region.UNDERGROUND)
        if card_id in square.units_underwater:
            return Location(pos, Region.UNDERWATER)
        if card_id in square.artifacts_on_surface:
            return Location(pos, Region.SURFACE)
        if square.site is not None and square.site.instance_id == card_id:
            return Location(pos, Region.SURFACE)
    return None


def get_card_position(state: GameState, card_id: str) -> Optional[Position]:
    location = get_card_location(state, card_id)
    if location is None:
        return None
    return location.position


def get_card_region(state: GameState, card_id: str) -> Optional[Region]:
    location = get_card_location(state, card_id)
    if location is None:
        return None
    return location.region


def get_region_unit_container(square: SiteSquare, region: Region):
    if region == Region.SURFACE:
        return square.units_on_surface
    if region == Region.UNDERGROUND:
        return square.units_underground
    if region == Region.UNDERWATER:
        return square.units_underwater
    return None


def are_locations_adjacent(
    source: Location,
    target: Location,
    *,
    require_same_region: bool = True,
) -> bool:
    """
    Region-aware adjacency check at location granularity.
    """
    if require_same_region and source.region != target.region:
        return False
    return source.position.is_adjacent(target.position)


def are_locations_nearby(
    source: Location,
    target: Location,
    *,
    require_same_region: bool = True,
) -> bool:
    """
    Region-aware nearby check at location granularity.
    """
    if require_same_region and source.region != target.region:
        return False
    return source.position.is_nearby(target.position)

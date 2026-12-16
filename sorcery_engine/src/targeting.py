"""
Canonical target model and validation helpers.

All gameplay systems should validate targets through Target + TargetSpec instead
of ad-hoc checks scattered across action handlers.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal, Optional

from location_helpers import get_card_location
from models import Card, CardType, GameState, Position, Region, Rarity
from abilities import has_stealth


class TargetKind(Enum):
    CARD = "card"
    SITE_POSITION = "site_position"


@dataclass(frozen=True)
class Target:
    card_id: Optional[str] = None
    position: Optional[Position] = None


@dataclass(frozen=True)
class TargetSpec:
    kind: TargetKind
    allow_avatar: bool = False
    allowed_card_types: tuple[CardType, ...] = ()
    allowed_subtypes: tuple[str, ...] = ()
    allowed_rarities: tuple[Rarity, ...] = ()
    max_range: Optional[int] = None
    owner_relation: Optional[Literal["ally", "enemy"]] = None
    require_same_surface_as_source: bool = False
    require_same_location_as_source: bool = False
    require_same_region_as_source: bool = False
    site_owner_relation: Optional[Literal["ally", "enemy"]] = None


def _surface_position_for_card(state: GameState, card_id: str) -> Optional[Position]:
    location = get_card_location(state, card_id)
    if location is None or location.region != Region.SURFACE:
        return None
    return location.position


def resolve_target_card(
    state: GameState,
    target_id: str,
    *,
    allow_avatar: bool,
) -> Optional[Card]:
    card = state.get_card(target_id)
    if card is not None:
        return card

    if not allow_avatar:
        return None

    if target_id == state.p1_avatar.card.instance_id:
        return state.p1_avatar.card
    if target_id == state.p2_avatar.card.instance_id:
        return state.p2_avatar.card
    return None


def validate_target(
    state: GameState,
    *,
    player: Literal["p1", "p2"],
    source_id: Optional[str],
    target: Target,
    spec: TargetSpec,
) -> tuple[bool, Optional[str], Optional[Card], Optional[Position]]:
    """
    Validate a target against a declarative target spec.

    Returns:
    - is_valid
    - error message if invalid
    - resolved target card (for card targets)
    - resolved target position (for site/position targets)
    """
    if spec.kind == TargetKind.CARD:
        if target.card_id is None:
            return False, "Missing card target", None, None

        resolved = resolve_target_card(
            state,
            target.card_id,
            allow_avatar=spec.allow_avatar,
        )
        if resolved is None:
            return False, "Target not found", None, None

        if spec.allowed_card_types and resolved.type not in spec.allowed_card_types:
            return False, "Target has invalid card type", None, None

        if spec.allowed_subtypes:
            if not resolved.sub_types:
                return False, "Target has no subtype", None, None
            card_subtypes = [s.strip().lower() for s in resolved.sub_types.split(",")]
            if not any(st.lower() in card_subtypes for st in spec.allowed_subtypes):
                return False, "Target has invalid subtype", None, None

        if spec.allowed_rarities and resolved.rarity not in spec.allowed_rarities:
            return False, "Target has invalid rarity", None, None

        if spec.owner_relation == "ally" and resolved.owner != player:
            return False, "Target must be allied", None, None
        if spec.owner_relation == "enemy" and resolved.owner == player:
            return False, "Target must be enemy", None, None

        if resolved.owner != player and has_stealth(resolved):
            return False, "Cannot target enemy unit with Stealth", None, None

        if (
            spec.require_same_surface_as_source
            or spec.require_same_location_as_source
            or spec.require_same_region_as_source
        ):
            if source_id is None:
                return False, "Missing source for target validation", None, None
            source_location = get_card_location(state, source_id)
            target_location = get_card_location(state, target.card_id)
            if source_location is None:
                return False, "Source not on board", None, None
            if target_location is None:
                return False, "Target not on board", None, None

            if spec.require_same_surface_as_source:
                if (
                    source_location.region != Region.SURFACE
                    or target_location.region != Region.SURFACE
                    or source_location.position != target_location.position
                ):
                    return False, "Target not at same surface location", None, None

            if spec.require_same_location_as_source and source_location != target_location:
                return False, "Target not at same location", None, None

            if spec.require_same_region_as_source and source_location.region != target_location.region:
                return False, "Target not in same region as source", None, None

        if spec.max_range is not None:
            if source_id is None:
                return False, "Missing source for range validation", None, None
            source_location = get_card_location(state, source_id)
            target_location = get_card_location(state, target.card_id)
            if source_location is None or target_location is None:
                return False, "Source or target not on board for range validation", None, None
            if source_location.position.manhattan_distance(target_location.position) > spec.max_range:
                return False, f"Target out of range (max {spec.max_range})", None, None

        target_location = get_card_location(state, target.card_id)
        target_pos = target_location.position if target_location is not None else None
        return True, None, resolved, target_pos

    if spec.kind == TargetKind.SITE_POSITION:
        if target.position is None:
            return False, "Missing target position", None, None

        square = state.board.get_square(target.position)
        if square is None:
            return False, "No site at target position", None, None

        if spec.site_owner_relation == "ally" and square.owner != player:
            return False, "You don't control that site", None, None
        if spec.site_owner_relation == "enemy" and square.owner == player:
            return False, "Cannot target your own site", None, None

        if spec.max_range is not None:
            if source_id is None:
                return False, "Missing source for range validation", None, None
            source_location = get_card_location(state, source_id)
            if source_location is None:
                return False, "Source not on board for range validation", None, None
            if source_location.position.manhattan_distance(target.position) > spec.max_range:
                return False, f"Target out of range (max {spec.max_range})", None, None

        return True, None, None, target.position

    return False, "Unsupported target kind", None, None

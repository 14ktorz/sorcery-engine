"""
Intercept reactive action support.

Minimal deterministic model:
- Triggered after an enemy move.
- A unit at the moved unit's location may intercept.
- Intercept resolves as immediate combat.
"""

from __future__ import annotations

from typing import List, Tuple

from abilities import can_intercept, has_charge
from actions import ValidationResult
from combat import execute_attack_with_keywords
from location_helpers import get_avatar_location, get_card_location, get_region_unit_container
from models import CardType, GameState, Region


def validate_intercept(
    state: GameState,
    interceptor_id: str,
    moving_unit_id: str,
    player: str,
) -> ValidationResult:
    interceptor = state.get_card(interceptor_id)
    if interceptor is None:
        return ValidationResult.fail("Interceptor not found")
    if interceptor.owner != player:
        return ValidationResult.fail("Not your interceptor")
    if interceptor.type not in {CardType.MINION, CardType.AVATAR, CardType.ARTIFACT}:
        return ValidationResult.fail("Only units can intercept")
    if interceptor.tapped:
        return ValidationResult.fail("Interceptor is tapped")

    if interceptor.summoning_sick and not has_charge(interceptor):
        return ValidationResult.fail("Interceptor has summoning sickness")

    moving_unit = state.get_card(moving_unit_id)
    if moving_unit is None:
        return ValidationResult.fail("Moving unit not found")
    if moving_unit.owner == player:
        return ValidationResult.fail("Cannot intercept your own unit")
    if moving_unit.type not in {CardType.MINION, CardType.AVATAR, CardType.ARTIFACT}:
        return ValidationResult.fail("Moving card is not a unit")

    interceptor_location = get_card_location(state, interceptor_id)
    moving_location = get_card_location(state, moving_unit_id)
    if interceptor_location is None or moving_location is None:
        return ValidationResult.fail("Both units must be on board")
    if interceptor_location != moving_location:
        return ValidationResult.fail("Interceptor must share location with moving unit")

    if not can_intercept(interceptor, moving_unit):
        return ValidationResult.fail("Interceptor cannot target moving unit")

    return ValidationResult.ok()


def enumerate_intercept_actions(
    state: GameState,
    moving_unit_id: str,
    intercepting_player: str,
) -> List[Tuple[str, str]]:
    """
    Return tuples of (interceptor_id, moving_unit_id).
    """
    actions: List[Tuple[str, str]] = []
    moving_location = get_card_location(state, moving_unit_id)
    if moving_location is None:
        return actions

    square = state.board.get_square(moving_location.position)
    if moving_location.region == Region.VOID:
        interceptors = state.void_units.get(moving_location.position, [])
    else:
        if square is None:
            return actions
        interceptors = get_region_unit_container(square, moving_location.region)
        if interceptors is None:
            return actions

    for interceptor_id in interceptors:
        interceptor = state.get_card(interceptor_id)
        if interceptor is None or interceptor.owner != intercepting_player:
            continue
        if validate_intercept(state, interceptor_id, moving_unit_id, intercepting_player).valid:
            actions.append((interceptor_id, moving_unit_id))

    # Avatar also occupies a surface location and can intercept there.
    if moving_location.region == Region.SURFACE:
        avatar_id = (
            state.p1_avatar.card.instance_id
            if intercepting_player == "p1"
            else state.p2_avatar.card.instance_id
        )
        avatar_location = get_avatar_location(state, intercepting_player)
        if avatar_location == moving_location:
            if validate_intercept(state, avatar_id, moving_unit_id, intercepting_player).valid:
                actions.append((avatar_id, moving_unit_id))

    return actions


def execute_intercept(
    state: GameState,
    interceptor_id: str,
    moving_unit_id: str,
    player: str,
):
    """
    Execute one intercept as immediate combat.
    """
    validation = validate_intercept(state, interceptor_id, moving_unit_id, player)
    if not validation.valid:
        return state, validation, []
    return execute_attack_with_keywords(
        state,
        interceptor_id,
        moving_unit_id,
        player,
        ignore_turn_restrictions=True,
    )

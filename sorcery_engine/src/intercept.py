"""
Intercept reactive action support.

Minimal deterministic model:
- Triggered after an enemy move.
- A unit at the moved unit's location may intercept.
- Intercept resolves as immediate combat.
"""

from __future__ import annotations

from typing import List, Tuple

from abilities import can_intercept, get_card_keywords, has_defender_or_guard
from actions import ValidationResult
from combat import execute_attack_with_keywords
from models import CardType, GameState
from setup import get_avatar_starting_position


def _get_surface_position(state: GameState, unit_id: str):
    if unit_id == state.p1_avatar.card.instance_id:
        return get_avatar_starting_position("p1")
    if unit_id == state.p2_avatar.card.instance_id:
        return get_avatar_starting_position("p2")
    return state.board.find_minion_position(unit_id)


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

    interceptor_keywords = get_card_keywords(interceptor)
    if interceptor.summoning_sick and not interceptor_keywords.charge:
        return ValidationResult.fail("Interceptor has summoning sickness")

    moving_unit = state.get_card(moving_unit_id)
    if moving_unit is None:
        return ValidationResult.fail("Moving unit not found")
    if moving_unit.owner == player:
        return ValidationResult.fail("Cannot intercept your own unit")
    if moving_unit.type not in {CardType.MINION, CardType.AVATAR, CardType.ARTIFACT}:
        return ValidationResult.fail("Moving card is not a unit")

    interceptor_pos = _get_surface_position(state, interceptor_id)
    moving_pos = _get_surface_position(state, moving_unit_id)
    if interceptor_pos is None or moving_pos is None:
        return ValidationResult.fail("Both units must be on board")
    if interceptor_pos != moving_pos:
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
    moving_pos = _get_surface_position(state, moving_unit_id)
    if moving_pos is None:
        return actions

    square = state.board.get_square(moving_pos)
    if square is None:
        return actions

    for interceptor_id in square.units_on_surface:
        interceptor = state.get_card(interceptor_id)
        if interceptor is None or interceptor.owner != intercepting_player:
            continue
        if validate_intercept(state, interceptor_id, moving_unit_id, intercepting_player).valid:
            actions.append((interceptor_id, moving_unit_id))

    guard_actions = [
        action
        for action in actions
        if (
            state.get_card(action[0]) is not None
            and has_defender_or_guard(state.get_card(action[0]))
        )
    ]
    if guard_actions:
        return guard_actions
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

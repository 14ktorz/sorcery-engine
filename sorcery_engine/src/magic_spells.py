"""
Magic spell execution — data-driven.

Spells declare their effects in implemented_cards.json (cast_effects +
targeting_info).  The engine executes them generically via execute_effect_specs()
with no per-spell Python functions and no card-name checks.

Golden rule: never invent cards, keywords, or effects.
If an effect cannot be faithfully implemented, keep it in DISABLED_SPELLS_TODO.
"""

from typing import Literal, Optional, Tuple

from actions import ValidationResult
from effects import execute_effect_specs
from models import Card, CardType, GameState, Position
from setup import get_avatar_starting_position

# Canonical cards present in cards_database.json but intentionally disabled.
# Reason: implementing them now would simulate incorrect behavior.
DISABLED_SPELLS_TODO: dict[str, str] = {
    "Disintegrate": "Needs nearby banish + carried artifacts handling.",
    "Gift of the Raven": "Needs allied-minion choice + delayed heal trigger + draw spell.",
    "Riptide": "Needs water-site target + pull + draw card.",
    "Begone!": "Needs non-targeting selection of Evil minion anywhere in realm.",
}


def _get_surface_position(state: GameState, card_id: str) -> Optional[Position]:
    """Resolve a surface position for a unit (avatar or minion)."""
    if card_id == state.p1_avatar.card.instance_id:
        return get_avatar_starting_position("p1")
    if card_id == state.p2_avatar.card.instance_id:
        return get_avatar_starting_position("p2")
    pos = state.board.find_minion_position(card_id)
    if pos is not None:
        return pos
    return state.board.find_artifact_position(card_id)


def execute_magic_effect(
    state: GameState,
    magic_card: Card,
    caster_id: str,
    **targets,
) -> Tuple[GameState, ValidationResult]:
    """
    Execute a magic spell's effects from card.cast_effects.

    The card must have cast_effects populated (from implemented_cards.json).
    target_unit_id or target_minion_id in **targets provides the chosen target.
    Proximity constraints from targeting_info are enforced here.
    """
    if not magic_card.cast_effects:
        return state, ValidationResult.fail(
            f"Magic spell '{magic_card.name}' has no effects defined (not implemented)"
        )

    info = magic_card.targeting_info
    controller = magic_card.owner
    target_card_id: Optional[str] = (
        targets.get("target_unit_id") or targets.get("target_minion_id")
    )

    if info.get("range") == "nearby" and target_card_id:
        caster_pos = _get_surface_position(state, caster_id)
        target_pos = _get_surface_position(state, target_card_id)
        if caster_pos is None:
            return state, ValidationResult.fail("Caster position not found")
        if target_pos is None:
            return state, ValidationResult.fail("Target position not found")
        if not caster_pos.is_nearby(target_pos):
            return state, ValidationResult.fail("Target must be nearby caster")

    if info.get("target_type") == "wounded_minion" and target_card_id:
        target_card = state.get_card(target_card_id)
        if target_card is None or target_card.damage <= 0:
            return state, ValidationResult.fail("Target minion is not wounded")

    state, _ = execute_effect_specs(
        state,
        magic_card.cast_effects,
        controller,
        target_card_id=target_card_id,
        source_card_id=caster_id,
    )
    return state, ValidationResult.ok()


def get_valid_spell_targets(
    state: GameState,
    spell_card: Card,
    caster_player: Literal["p1", "p2"],
) -> list[str]:
    """
    Enumerate legal targets for a spell from its targeting_info.

    Reads spell_card.targeting_info (populated from implemented_cards.json).
    Returns an empty list for no-target or non-targeting spells.
    """
    info = spell_card.targeting_info
    if not info or not info.get("requires_target"):
        return []

    target_type = info.get("target_type")
    targets: list[str] = []

    if target_type in {"unit", "minion", "wounded_minion"}:
        for square in state.board.squares.values():
            if square is None:
                continue
            for unit_id in square.units_on_surface:
                unit = state.get_card(unit_id)
                if unit is None or unit.type != CardType.MINION:
                    continue
                if target_type == "wounded_minion" and unit.damage <= 0:
                    continue
                targets.append(unit_id)

        if target_type == "unit":
            targets.append(state.p1_avatar.card.instance_id)
            targets.append(state.p2_avatar.card.instance_id)

    if info.get("range") == "nearby":
        avatar_id = (
            state.p1_avatar.card.instance_id
            if caster_player == "p1"
            else state.p2_avatar.card.instance_id
        )
        caster_pos = _get_surface_position(state, avatar_id)
        if caster_pos is None:
            return []

        filtered: list[str] = []
        for target_id in targets:
            target_pos = _get_surface_position(state, target_id)
            if target_pos is not None and caster_pos.is_nearby(target_pos):
                filtered.append(target_id)
        targets = filtered

    return targets

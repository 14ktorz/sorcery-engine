"""
Deterministic action -> effect preview.

Preview is intentionally partial and never executes game logic.
Unsupported actions return an empty list.
"""

from __future__ import annotations

from typing import List

from action_types import Action, ActionType
from effects import Effect, EffectType, _SPEC_TYPE_MAP
from models import GameState, effective_attack
from actions import get_ranged_hit_target_id
from abilities import get_ranged_value


def _predict_attack_unit_effects(state: GameState, action: Action) -> List[Effect]:
    attacker_id = action.source_id
    defender_id = action.target_id
    if attacker_id is None or defender_id is None:
        return []

    attacker = state.get_card(attacker_id)
    if attacker is None:
        return []

    attack_value = effective_attack(attacker, state)
    if attack_value <= 0:
        return []

    effects: List[Effect] = [
        Effect(
            effect_type=EffectType.DEAL_DAMAGE,
            amount=attack_value,
            target_card_id=defender_id,
        )
    ]

    defender = state.get_card(defender_id)
    if defender is not None:
        defender_attack = effective_attack(defender, state)
        if defender_attack > 0:
            effects.append(
                Effect(
                    effect_type=EffectType.DEAL_DAMAGE,
                    amount=defender_attack,
                    target_card_id=attacker_id,
                )
            )
    return effects


def _predict_attack_site_effects(state: GameState, action: Action) -> List[Effect]:
    if action.source_id is None or action.target_position is None:
        return []

    attacker = state.get_card(action.source_id)
    if attacker is None:
        return []

    attack_value = effective_attack(attacker, state)
    if attack_value <= 0:
        return []

    square = state.board.get_square(action.target_position)
    if square is None or square.owner is None:
        return []

    return [
        Effect(
            effect_type=EffectType.LIFE_LOSS,
            amount=attack_value,
            target_player=square.owner,
        )
    ]


def _predict_cast_minion_effects(action: Action) -> List[Effect]:
    """Return Effect objects predicted from on_enter triggered_effects (preview only)."""
    if action.source_card is None:
        return []
    results: List[Effect] = []
    for spec in action.source_card.effects_for_trigger("on_enter"):
        etype = _SPEC_TYPE_MAP.get(spec.get("type", ""))
        if etype is None:
            continue
        results.append(Effect(
            effect_type=etype,
            count=spec.get("count", 1),
            amount=spec.get("amount"),
            target_player=spec.get("target", "controller"),
        ))
    return results


def _predict_use_ranged_effects(state: GameState, action: Action) -> List[Effect]:
    shooter_id = action.source_id
    direction = action.metadata.get("direction")
    if shooter_id is None or direction is None:
        return []

    shooter = state.get_card(shooter_id)
    if shooter is None:
        return []

    if get_ranged_value(shooter) <= 0:
        return []

    hit_target_id = action.metadata.get("hit_target_id")
    if hit_target_id is None:
        hit_target_id = get_ranged_hit_target_id(state, shooter_id, direction, keywords.ranged)
    if hit_target_id is None:
        return []

    damage = effective_attack(shooter, state)
    if damage <= 0:
        return []

    return [
        Effect(
            effect_type=EffectType.DEAL_DAMAGE,
            amount=damage,
            target_card_id=hit_target_id,
            source_card_id=shooter_id,
        )
    ]


def _predict_cast_magic_effects(action: Action) -> List[Effect]:
    """Derive preview effects data-driven from on_cast triggered_effects — no card-name checks."""
    if action.source_card is None:
        return []

    target_id = action.target_id
    results: List[Effect] = []
    for spec in action.source_card.effects_for_trigger("on_cast"):
        etype = _SPEC_TYPE_MAP.get(spec.get("type", ""))
        if etype is None:
            continue
        target = spec.get("target", "controller")
        resolved_card_id = target_id if target in {"chosen_unit", "chosen_card", "chosen_artifact"} else None
        resolved_player = target if target in {"controller", "opponent"} else None
        results.append(Effect(
            effect_type=etype,
            amount=spec.get("amount"),
            count=spec.get("count", 1),
            target_card_id=resolved_card_id,
            target_player=resolved_player,
        ))
    return results


def predict_effects(action: Action, state: GameState) -> List[Effect]:
    """
    Predict effects for an action without executing the action.

    Current supported previews:
    - move_and_attack with attack_type="unit" (basic damage preview)
    - attack_site (life-loss preview)
    - cast_minion (structured migrated Genesis effects only)
    """
    if action.type == ActionType.MOVE_AND_ATTACK:
        meta = action.metadata or {}
        attack_type = meta.get("attack_type")
        if attack_type == "unit":
            # Build a synthetic action view for the helper
            target_id = meta.get("attack_target_id")
            import dataclasses
            proxy = dataclasses.replace(
                action,
                source_id=action.source_id,
                target_id=target_id,
            )
            return _predict_attack_unit_effects(state, proxy)
        return []
    if action.type == ActionType.ATTACK_SITE:
        return _predict_attack_site_effects(state, action)
    if action.type == ActionType.CAST_MINION:
        return _predict_cast_minion_effects(action)
    if action.type == ActionType.USE_RANGED:
        return _predict_use_ranged_effects(state, action)
    if action.type == ActionType.CAST_MAGIC:
        return _predict_cast_magic_effects(action)
    return []

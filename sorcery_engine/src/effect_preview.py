"""
Deterministic action -> effect preview.

Preview is intentionally partial and never executes game logic.
Unsupported actions return an empty list.
"""

from __future__ import annotations

from typing import List

from action_types import Action, ActionType
from effects import Effect, EffectType
from models import GameState
from storyline_genesis_effects import get_genesis_effects_for_card
from actions import get_ranged_hit_target_id
from abilities import get_card_keywords


def _predict_attack_unit_effects(state: GameState, action: Action) -> List[Effect]:
    attacker_id = action.source_id
    defender_id = action.target_id
    if attacker_id is None or defender_id is None:
        return []

    attacker = state.get_card(attacker_id)
    if attacker is None:
        return []

    attack_value = attacker.attack or 0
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
        defender_attack = defender.attack or 0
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

    attack_value = attacker.attack or 0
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
    if action.source_card is None:
        return []
    return get_genesis_effects_for_card(action.source_card)


def _predict_use_ranged_effects(state: GameState, action: Action) -> List[Effect]:
    shooter_id = action.source_id
    direction = action.metadata.get("direction")
    if shooter_id is None or direction is None:
        return []

    shooter = state.get_card(shooter_id)
    if shooter is None:
        return []

    keywords = get_card_keywords(shooter)
    if keywords.ranged <= 0:
        return []

    hit_target_id = action.metadata.get("hit_target_id")
    if hit_target_id is None:
        hit_target_id = get_ranged_hit_target_id(state, shooter_id, direction, keywords.ranged)
    if hit_target_id is None:
        return []

    damage = shooter.attack or 0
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
    if action.source_card is None:
        return []

    spell_name = action.source_card.name
    target_id = action.target_id
    if target_id is None:
        return []

    if spell_name == "Zap!":
        return [Effect(effect_type=EffectType.DEAL_DAMAGE, amount=1, target_card_id=target_id)]
    if spell_name == "Trial by Fire":
        return [Effect(effect_type=EffectType.DEAL_DAMAGE, amount=3, target_card_id=target_id)]
    if spell_name == "Immolation":
        return [Effect(effect_type=EffectType.DEAL_DAMAGE, amount=7, target_card_id=target_id)]
    return []


def predict_effects(action: Action, state: GameState) -> List[Effect]:
    """
    Predict effects for an action without executing the action.

    Current supported previews:
    - attack_unit (basic damage preview)
    - attack_site (life-loss preview)
    - cast_minion (structured migrated Genesis effects only)
    """
    if action.type == ActionType.ATTACK_UNIT:
        return _predict_attack_unit_effects(state, action)
    if action.type == ActionType.ATTACK_SITE:
        return _predict_attack_site_effects(state, action)
    if action.type == ActionType.CAST_MINION:
        return _predict_cast_minion_effects(action)
    if action.type == ActionType.USE_RANGED:
        return _predict_use_ranged_effects(state, action)
    if action.type == ActionType.CAST_MAGIC:
        return _predict_cast_magic_effects(action)
    return []

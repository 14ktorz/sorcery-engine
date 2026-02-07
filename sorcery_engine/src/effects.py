"""
Minimal structured effect model + deterministic resolver.

Effects are data, not logic. Resolution is centralized here.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal, Optional

from actions import apply_life_loss_to_avatar, can_avatar_gain_life
from combat import deal_damage_to_card
from models import GameState
from state_consistency import move_card_from_deck_to_hand


class EffectType(Enum):
    DRAW_SITE = "draw_site"
    DRAW_SPELL = "draw_spell"
    GAIN_LIFE = "gain_life"
    LOSE_LIFE = "lose_life"
    DEAL_DAMAGE = "deal_damage"


@dataclass(frozen=True)
class Effect:
    effect_type: EffectType
    amount: Optional[int] = None
    count: Optional[int] = None
    target_player: Optional[Literal["controller", "opponent", "p1", "p2"]] = None
    target_card_id: Optional[str] = None


def _resolve_target_player(
    controller: Literal["p1", "p2"],
    target_player: Optional[Literal["controller", "opponent", "p1", "p2"]],
) -> Literal["p1", "p2"]:
    if target_player is None or target_player == "controller":
        return controller
    if target_player == "opponent":
        return "p2" if controller == "p1" else "p1"
    return target_player


def _draw_from_deck(
    state: GameState,
    player: Literal["p1", "p2"],
    deck_type: Literal["atlas", "spellbook"],
    count: int,
) -> tuple[GameState, list[str]]:
    zones = state.p1_zones if player == "p1" else state.p2_zones
    deck = zones.atlas if deck_type == "atlas" else zones.spellbook

    drawn_names: list[str] = []
    for _ in range(max(0, count)):
        if not deck:
            break
        card = deck[0]
        move_card_from_deck_to_hand(state, card, deck)
        state.register_card(card)
        drawn_names.append(card.name)
    return state, drawn_names


def resolve_effect(
    state: GameState,
    effect: Effect,
    controller: Literal["p1", "p2"],
) -> tuple[GameState, list[str]]:
    """
    Resolve one effect deterministically.
    """
    target_player = _resolve_target_player(controller, effect.target_player)

    if effect.effect_type == EffectType.DRAW_SITE:
        count = effect.count if effect.count is not None else 1
        state, drawn = _draw_from_deck(state, target_player, "atlas", count)
        return state, [f"  Effect DRAW_SITE: drew {len(drawn)} site card(s)."]

    if effect.effect_type == EffectType.DRAW_SPELL:
        count = effect.count if effect.count is not None else 1
        state, drawn = _draw_from_deck(state, target_player, "spellbook", count)
        return state, [f"  Effect DRAW_SPELL: drew {len(drawn)} spell card(s)."]

    if effect.effect_type == EffectType.GAIN_LIFE:
        amount = effect.amount if effect.amount is not None else 0
        avatar = state.p1_avatar if target_player == "p1" else state.p2_avatar
        if not can_avatar_gain_life(avatar):
            return state, ["  Effect GAIN_LIFE: no life gained (Death's Door)."]
        before = avatar.life
        avatar.life = min(avatar.max_life, avatar.life + max(0, amount))
        gained = avatar.life - before
        return state, [f"  Effect GAIN_LIFE: gained {gained} life."]

    if effect.effect_type == EffectType.LOSE_LIFE:
        amount = effect.amount if effect.amount is not None else 0
        state = apply_life_loss_to_avatar(state, target_player, max(0, amount))
        return state, [f"  Effect LOSE_LIFE: lost {max(0, amount)} life."]

    if effect.effect_type == EffectType.DEAL_DAMAGE:
        amount = effect.amount if effect.amount is not None else 0
        if not effect.target_card_id:
            return state, ["  Effect DEAL_DAMAGE: TODO missing target_card_id."]
        state = deal_damage_to_card(state, effect.target_card_id, max(0, amount))
        return state, [f"  Effect DEAL_DAMAGE: dealt {max(0, amount)} damage."]

    return state, [f"  TODO: Unsupported effect type: {effect.effect_type.value}"]


def resolve_effects(
    state: GameState,
    effects: list[Effect],
    controller: Literal["p1", "p2"],
) -> tuple[GameState, list[str]]:
    """
    Resolve a sequence of effects in order.
    """
    current_state = state
    logs: list[str] = []
    for effect in effects:
        current_state, effect_logs = resolve_effect(current_state, effect, controller)
        logs.extend(effect_logs)
    return current_state, logs


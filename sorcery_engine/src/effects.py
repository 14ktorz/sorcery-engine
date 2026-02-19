"""
Structured effect model + deterministic resolver.

All gameplay mutations should flow through Effect.apply().
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal, Optional

from abilities import is_lethal_damage
from models import Card, CardType, GameState, Position, Region
from state_consistency import move_card_from_deck_to_hand


class EffectType(Enum):
    DRAW_SITE = "draw_site"
    DRAW_SPELL = "draw_spell"
    GAIN_LIFE = "gain_life"
    LIFE_LOSS = "life_loss"
    LOSE_LIFE = "lose_life"
    DEAL_DAMAGE = "deal_damage"
    TAP_CARD = "tap_card"
    UNTAP_CARD = "untap_card"
    SET_SUMMONING_SICKNESS = "set_summoning_sickness"
    MOVE_CARD_LOCATION = "move_card_location"
    RESET_ARTIFACT_STATE = "reset_artifact_state"
    PICK_UP_ARTIFACT = "pick_up_artifact"
    DROP_ARTIFACT = "drop_artifact"
    DESTROY_CARD = "destroy_card"
    SET_CARD_DAMAGE = "set_card_damage"


@dataclass(frozen=True)
class Effect:
    effect_type: EffectType
    amount: Optional[int] = None
    count: Optional[int] = None
    target_player: Optional[Literal["controller", "opponent", "p1", "p2"]] = None
    target_card_id: Optional[str] = None
    source_card_id: Optional[str] = None
    target_position: Optional[Position] = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def apply(
        self,
        state: GameState,
        controller: Literal["p1", "p2"],
    ) -> tuple[GameState, list[str]]:
        return _apply_effect(state, self, controller)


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


def _get_avatar(state: GameState, owner: Literal["p1", "p2"]):
    return state.p1_avatar if owner == "p1" else state.p2_avatar


def _can_avatar_gain_life(state: GameState, owner: Literal["p1", "p2"]) -> bool:
    return not _get_avatar(state, owner).at_deaths_door


def _apply_avatar_damage(
    state: GameState,
    avatar_owner: Literal["p1", "p2"],
    damage: int,
) -> GameState:
    if damage <= 0:
        return state

    avatar = _get_avatar(state, avatar_owner)

    if avatar.at_deaths_door:
        if avatar.deaths_door_immunity_turn == state.turn:
            return state
        state.game_over = True
        state.winner = "p2" if avatar_owner == "p1" else "p1"
        return state

    avatar.life -= damage
    if avatar.life <= 0:
        avatar.life = 0
        avatar.at_deaths_door = True
        avatar.deaths_door_immunity_turn = state.turn
    return state


def _apply_avatar_life_loss(
    state: GameState,
    avatar_owner: Literal["p1", "p2"],
    life_loss: int,
) -> GameState:
    if life_loss <= 0:
        return state

    avatar = _get_avatar(state, avatar_owner)
    if avatar.at_deaths_door:
        return state

    avatar.life -= life_loss
    if avatar.life <= 0:
        avatar.life = 0
        avatar.at_deaths_door = True
        avatar.deaths_door_immunity_turn = state.turn
    return state


def _surface_position_for_card(state: GameState, card_id: str) -> Optional[Position]:
    if card_id == state.p1_avatar.card.instance_id:
        from setup import get_avatar_starting_position

        return get_avatar_starting_position("p1")
    if card_id == state.p2_avatar.card.instance_id:
        from setup import get_avatar_starting_position

        return get_avatar_starting_position("p2")

    pos = state.board.find_minion_position(card_id)
    if pos is not None:
        return pos
    return state.board.find_artifact_position(card_id)


def _get_region_container(square, region: Region):
    if region == Region.SURFACE:
        return square.units_on_surface
    if region == Region.UNDERGROUND:
        return square.units_underground
    if region == Region.UNDERWATER:
        return square.units_underwater
    return None


def _find_card_location(state: GameState, card_id: str) -> tuple[Optional[Position], Optional[Region]]:
    for pos, square in state.board.squares.items():
        if square is None:
            continue
        if card_id in square.units_on_surface:
            return pos, Region.SURFACE
        if card_id in square.units_underground:
            return pos, Region.UNDERGROUND
        if card_id in square.units_underwater:
            return pos, Region.UNDERWATER
        if card_id in square.artifacts_on_surface:
            return pos, Region.SURFACE
    return None, None


def _remove_card_from_board(state: GameState, card_id: str):
    for square in state.board.squares.values():
        if square is None:
            continue
        while card_id in square.units_on_surface:
            square.units_on_surface.remove(card_id)
        while card_id in square.units_underground:
            square.units_underground.remove(card_id)
        while card_id in square.units_underwater:
            square.units_underwater.remove(card_id)
        while card_id in square.artifacts_on_surface:
            square.artifacts_on_surface.remove(card_id)


def _is_destroyed(card: Card) -> bool:
    if card.defence is None:
        return False
    if card.defence == 0:
        return card.damage > 0
    return card.damage >= card.defence


def _apply_effect(
    state: GameState,
    effect: Effect,
    controller: Literal["p1", "p2"],
) -> tuple[GameState, list[str]]:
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
        amount = max(0, effect.amount if effect.amount is not None else 0)
        if not _can_avatar_gain_life(state, target_player):
            return state, ["  Effect GAIN_LIFE: no life gained (Death's Door)."]
        avatar = _get_avatar(state, target_player)
        before = avatar.life
        avatar.life = min(avatar.max_life, avatar.life + amount)
        gained = avatar.life - before
        return state, [f"  Effect GAIN_LIFE: gained {gained} life."]

    if effect.effect_type in {EffectType.LOSE_LIFE, EffectType.LIFE_LOSS}:
        amount = max(0, effect.amount if effect.amount is not None else 0)
        state = _apply_avatar_life_loss(state, target_player, amount)
        return state, [f"  Effect {effect.effect_type.name}: lost {amount} life."]

    if effect.effect_type == EffectType.DEAL_DAMAGE:
        amount = max(0, effect.amount if effect.amount is not None else 0)
        target_card_id = effect.target_card_id
        if target_card_id is None:
            return state, ["  Effect DEAL_DAMAGE: missing target_card_id."]

        if target_card_id == state.p1_avatar.card.instance_id:
            state = _apply_avatar_damage(state, "p1", amount)
            return state, [f"  Effect DEAL_DAMAGE: dealt {amount} damage."]
        if target_card_id == state.p2_avatar.card.instance_id:
            state = _apply_avatar_damage(state, "p2", amount)
            return state, [f"  Effect DEAL_DAMAGE: dealt {amount} damage."]

        target = state.get_card(target_card_id)
        if target is None:
            return state, [f"  Effect DEAL_DAMAGE: target not found ({target_card_id})."]

        is_lethal = False
        if effect.source_card_id is not None:
            source = state.get_card(effect.source_card_id)
            if source is not None:
                is_lethal = is_lethal_damage(source, amount)

        if is_lethal:
            target.damage = target.defence if target.defence is not None else 999
        else:
            target.damage += amount

        if bool(effect.metadata.get("check_destruction", False)) and _is_destroyed(target):
            state, _ = Effect(
                effect_type=EffectType.DESTROY_CARD,
                target_card_id=target_card_id,
            ).apply(state, controller)

        return state, [f"  Effect DEAL_DAMAGE: dealt {amount} damage."]

    if effect.effect_type in {EffectType.TAP_CARD, EffectType.UNTAP_CARD}:
        target_card_id = effect.target_card_id
        if target_card_id is None:
            return state, [f"  Effect {effect.effect_type.name}: missing target_card_id."]
        card = state.get_card(target_card_id)
        if card is None:
            return state, [f"  Effect {effect.effect_type.name}: target not found ({target_card_id})."]
        card.tapped = effect.effect_type == EffectType.TAP_CARD
        return state, [f"  Effect {effect.effect_type.name}: updated tapped state."]

    if effect.effect_type == EffectType.SET_SUMMONING_SICKNESS:
        target_card_id = effect.target_card_id
        if target_card_id is None:
            return state, ["  Effect SET_SUMMONING_SICKNESS: missing target_card_id."]
        card = state.get_card(target_card_id)
        if card is None:
            return state, [f"  Effect SET_SUMMONING_SICKNESS: target not found ({target_card_id})."]
        card.summoning_sick = bool(effect.metadata.get("value", False))
        return state, ["  Effect SET_SUMMONING_SICKNESS: updated."]

    if effect.effect_type == EffectType.MOVE_CARD_LOCATION:
        card_id = effect.target_card_id
        target_position = effect.target_position
        target_region_name = str(effect.metadata.get("target_region", "surface"))
        if card_id is None or target_position is None:
            return state, ["  Effect MOVE_CARD_LOCATION: missing card or destination."]

        target_region = Region(target_region_name)
        square = state.board.get_square(target_position)
        if target_region != Region.VOID and square is None:
            return state, ["  Effect MOVE_CARD_LOCATION: destination site not found."]

        current_pos, current_region = _find_card_location(state, card_id)
        if current_pos is not None and current_region is not None:
            current_square = state.board.get_square(current_pos)
            if current_square is not None:
                container = _get_region_container(current_square, current_region)
                if container is not None and card_id in container:
                    container.remove(card_id)

        if target_region != Region.VOID:
            if bool(effect.metadata.get("use_artifact_surface", False)):
                if card_id not in square.artifacts_on_surface:
                    square.artifacts_on_surface.append(card_id)
            else:
                target_container = _get_region_container(square, target_region)
                if target_container is not None and card_id not in target_container:
                    target_container.append(card_id)

        return state, ["  Effect MOVE_CARD_LOCATION: moved card."]

    if effect.effect_type == EffectType.RESET_ARTIFACT_STATE:
        artifact_id = effect.target_card_id
        if artifact_id is None:
            return state, ["  Effect RESET_ARTIFACT_STATE: missing target_card_id."]
        artifact = state.get_card(artifact_id)
        if artifact is None:
            return state, [f"  Effect RESET_ARTIFACT_STATE: target not found ({artifact_id})."]
        artifact.bearer_id = None
        artifact.carried_artifact_ids = []
        return state, ["  Effect RESET_ARTIFACT_STATE: cleared bearer links."]

    if effect.effect_type == EffectType.PICK_UP_ARTIFACT:
        unit_id = effect.source_card_id
        artifact_id = effect.target_card_id
        if unit_id is None or artifact_id is None:
            return state, ["  Effect PICK_UP_ARTIFACT: missing unit/artifact."]

        unit = state.get_card(unit_id)
        artifact = state.get_card(artifact_id)
        if unit is None or artifact is None:
            return state, ["  Effect PICK_UP_ARTIFACT: unit or artifact not found."]

        artifact_pos = state.board.find_artifact_position(artifact_id)
        if artifact_pos is None:
            return state, ["  Effect PICK_UP_ARTIFACT: artifact not on board."]

        square = state.board.get_square(artifact_pos)
        if square is None:
            return state, ["  Effect PICK_UP_ARTIFACT: invalid artifact square."]

        if artifact_id in square.artifacts_on_surface:
            square.artifacts_on_surface.remove(artifact_id)
        artifact.bearer_id = unit_id
        if artifact_id not in unit.carried_artifact_ids:
            unit.carried_artifact_ids.append(artifact_id)
        if bool(effect.metadata.get("track_turn", True)):
            state.units_picked_up_this_turn.add(unit_id)

        return state, ["  Effect PICK_UP_ARTIFACT: artifact picked up."]

    if effect.effect_type == EffectType.DROP_ARTIFACT:
        unit_id = effect.source_card_id
        artifact_id = effect.target_card_id
        if unit_id is None or artifact_id is None:
            return state, ["  Effect DROP_ARTIFACT: missing unit/artifact."]

        unit = state.get_card(unit_id)
        artifact = state.get_card(artifact_id)
        if unit is None or artifact is None:
            return state, ["  Effect DROP_ARTIFACT: unit or artifact not found."]

        unit_pos = _surface_position_for_card(state, unit_id)
        if unit_pos is None:
            return state, ["  Effect DROP_ARTIFACT: unit not on board."]

        square = state.board.get_square(unit_pos)
        if square is None:
            return state, ["  Effect DROP_ARTIFACT: cannot drop to void."]

        artifact.bearer_id = None
        unit.carried_artifact_ids = [aid for aid in unit.carried_artifact_ids if aid != artifact_id]
        if artifact_id not in square.artifacts_on_surface:
            square.artifacts_on_surface.append(artifact_id)
        if bool(effect.metadata.get("track_turn", True)):
            state.units_dropped_this_turn.add(unit_id)

        return state, ["  Effect DROP_ARTIFACT: artifact dropped."]

    if effect.effect_type == EffectType.DESTROY_CARD:
        card_id = effect.target_card_id
        if card_id is None:
            return state, ["  Effect DESTROY_CARD: missing target_card_id."]

        card = state.get_card(card_id)
        if card is None:
            return state, [f"  Effect DESTROY_CARD: target not found ({card_id})."]

        death_pos, _ = _find_card_location(state, card_id)
        death_square = state.board.get_square(death_pos) if death_pos is not None else None

        if death_square is not None and card.carried_artifact_ids:
            for artifact_id in list(card.carried_artifact_ids):
                artifact = state.get_card(artifact_id)
                if artifact is None or artifact.type != CardType.ARTIFACT:
                    continue
                artifact.bearer_id = None
                if artifact_id not in death_square.artifacts_on_surface:
                    death_square.artifacts_on_surface.append(artifact_id)
            card.carried_artifact_ids = []

        if card.type == CardType.ARTIFACT and card.bearer_id is not None:
            bearer = state.get_card(card.bearer_id)
            if bearer is not None:
                bearer.carried_artifact_ids = [
                    aid for aid in bearer.carried_artifact_ids if aid != card_id
                ]
            card.bearer_id = None

        _remove_card_from_board(state, card_id)

        if card.owner == "p1":
            state.p1_zones.hand = [c for c in state.p1_zones.hand if c.instance_id != card_id]
            if not any(c.instance_id == card_id for c in state.p1_zones.graveyard):
                state.p1_zones.graveyard.append(card)
        else:
            state.p2_zones.hand = [c for c in state.p2_zones.hand if c.instance_id != card_id]
            if not any(c.instance_id == card_id for c in state.p2_zones.graveyard):
                state.p2_zones.graveyard.append(card)

        return state, ["  Effect DESTROY_CARD: moved card to graveyard."]

    if effect.effect_type == EffectType.SET_CARD_DAMAGE:
        card_id = effect.target_card_id
        if card_id is None:
            return state, ["  Effect SET_CARD_DAMAGE: missing target_card_id."]
        card = state.get_card(card_id)
        if card is None:
            return state, [f"  Effect SET_CARD_DAMAGE: target not found ({card_id})."]
        card.damage = max(0, effect.amount or 0)
        return state, ["  Effect SET_CARD_DAMAGE: damage updated."]

    return state, [f"  Unsupported effect type: {effect.effect_type.value}"]


def resolve_effect(
    state: GameState,
    effect: Effect,
    controller: Literal["p1", "p2"],
) -> tuple[GameState, list[str]]:
    """
    Resolve one effect deterministically.
    """
    return effect.apply(state, controller)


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
        current_state, effect_logs = effect.apply(current_state, controller)
        logs.extend(effect_logs)
    return current_state, logs


_SPEC_TYPE_MAP: dict[str, EffectType] = {
    "deal_damage": EffectType.DEAL_DAMAGE,
    "destroy_card": EffectType.DESTROY_CARD,
    "draw_spell":   EffectType.DRAW_SPELL,
    "draw_site":    EffectType.DRAW_SITE,
    "gain_life":    EffectType.GAIN_LIFE,
    "lose_life":    EffectType.LOSE_LIFE,
}


def execute_effect_specs(
    state: GameState,
    specs: list[dict],
    controller: Literal["p1", "p2"],
    target_card_id: Optional[str] = None,
    source_card_id: Optional[str] = None,
) -> tuple[GameState, list[str]]:
    """
    Execute a list of effect spec dicts from card data.

    Each spec is a plain dict with at minimum a "type" key.  The "target"
    key resolves to either a card id ("chosen_unit") or a player
    ("controller" / "opponent").  Unknown types are logged as TODOs.
    """
    logs: list[str] = []
    for spec in specs:
        effect_type = _SPEC_TYPE_MAP.get(spec.get("type", ""))
        if effect_type is None:
            logs.append(f"  TODO: unknown effect type '{spec.get('type')}'")
            continue

        target = spec.get("target", "controller")
        resolved_target_card_id: Optional[str] = (
            target_card_id if target == "chosen_unit" else None
        )
        resolved_target_player: Optional[str] = (
            target if target in {"controller", "opponent"} else None
        )

        meta: dict = {}
        if effect_type == EffectType.DEAL_DAMAGE:
            meta["check_destruction"] = True

        effect = Effect(
            effect_type=effect_type,
            amount=spec.get("amount"),
            count=spec.get("count", 1),
            target_card_id=resolved_target_card_id,
            target_player=resolved_target_player,  # type: ignore[arg-type]
            source_card_id=source_card_id,
            metadata=meta,
        )
        state, effect_logs = resolve_effect(state, effect, controller)
        logs.extend(effect_logs)
    return state, logs

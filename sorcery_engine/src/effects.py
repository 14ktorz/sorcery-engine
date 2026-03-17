"""
Structured effect model + deterministic resolver.

All gameplay mutations should flow through Effect.apply().
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal, Optional

from abilities import is_lethal_damage
from location_helpers import (
    get_card_location,
    get_region_unit_container,
)
from models import ActiveEffect, Card, CardType, GameState, Keyword, Position, Region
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
    REMOVE_SUMMONING_SICKNESS = "remove_summoning_sickness"
    MOVE_CARD_LOCATION = "move_card_location"
    RESET_ARTIFACT_STATE = "reset_artifact_state"
    PICK_UP_ARTIFACT = "pick_up_artifact"
    DROP_ARTIFACT = "drop_artifact"
    BURROW_CARD = "burrow_card"
    UNBURROW_CARD = "unburrow_card"
    BURROW_SITE = "burrow_site"
    UNBURROW_SITE = "unburrow_site"
    DESTROY_CARD = "destroy_card"
    SET_CARD_DAMAGE = "set_card_damage"
    DEAL_DAMAGE_EACH = "deal_damage_each"  # AoE: all units at scope location
    GAIN_MANA = "gain_mana"
    GAIN_THRESHOLD = "gain_threshold"    # Temporary elemental threshold bonus (until end of turn)
    PROVIDE_THRESHOLD = "provide_threshold"  # Permanent elemental threshold (while source exists)
    CREATE_TOKEN = "create_token"  # Summon token card(s) to a target site position
    MODIFY_STRIKE_DAMAGE = "modify_strike_damage"  # Generic strike-damage modifier in combat context
    GRANT_KEYWORD = "grant_keyword"  # Temporarily grant a keyword to a unit
    MODIFY_POWER = "modify_power"  # Temporarily modify a unit's attack power
    STRIKE_EACH = "strike_each"  # Strike (attack-power damage + strike events) each unit at scope
    DRAW_CARD = "draw_card"  # Player's choice: spell or site (bot defaults to spell)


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


def _get_player_mana(state: GameState, player: Literal["p1", "p2"]) -> int:
    return state.p1_mana if player == "p1" else state.p2_mana


def _set_player_mana(state: GameState, player: Literal["p1", "p2"], mana: int) -> None:
    if player == "p1":
        state.p1_mana = mana
    else:
        state.p2_mana = mana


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
    location = get_card_location(state, card_id)
    if location is None or location.region != Region.SURFACE:
        return None
    return location.position


def _get_region_container(square, region: Region):
    return get_region_unit_container(square, region)


def _find_card_location(state: GameState, card_id: str) -> tuple[Optional[Position], Optional[Region]]:
    location = get_card_location(state, card_id)
    if location is None:
        return None, None
    return location.position, location.region


def _card_has_sub_type(card: Card, subtype: str) -> bool:
    if not card.sub_types:
        return False
    wanted = subtype.lower()
    return any(part.strip().lower() == wanted for part in card.sub_types.split(","))


def _is_automaton_artifact(card: Card) -> bool:
    return card.type == CardType.ARTIFACT and _card_has_sub_type(card, "Automaton")


def _clear_artifact_bearer_link(state: GameState, artifact: Card) -> None:
    if artifact.bearer_id is None:
        return
    bearer = state.get_card(artifact.bearer_id)
    if bearer is not None:
        bearer.carried_artifact_ids = [
            aid for aid in bearer.carried_artifact_ids if aid != artifact.instance_id
        ]
    artifact.bearer_id = None


def _force_move_card_to_region(
    state: GameState,
    card_id: str,
    target_position: Position,
    target_region: Region,
) -> tuple[bool, str]:
    card = state.get_card(card_id)
    if card is None:
        return False, f"card not found ({card_id})"
    if card.type not in {CardType.MINION, CardType.ARTIFACT}:
        return False, "only minions/artifacts can be force-moved"

    square = state.board.get_square(target_position)
    if square is None:
        return False, "destination site not found"

    if target_region == Region.UNDERGROUND and not square.is_land_site():
        return False, "can only burrow at land sites"
    if target_region == Region.UNDERWATER and not square.is_water_site():
        return False, "can only submerge at water sites"
    if target_region not in {Region.SURFACE, Region.UNDERGROUND, Region.UNDERWATER}:
        return False, "unsupported target region"

    if card.type == CardType.ARTIFACT:
        _clear_artifact_bearer_link(state, card)

    _remove_card_from_board(state, card_id)

    if card.type == CardType.ARTIFACT and target_region == Region.SURFACE and not _is_automaton_artifact(card):
        if card_id not in square.artifacts_on_surface:
            square.artifacts_on_surface.append(card_id)
        return True, "moved"

    target_container = _get_region_container(square, target_region)
    if target_container is None:
        return False, "target region container not found"
    if card_id not in target_container:
        target_container.append(card_id)
    return True, "moved"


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
    for unit_ids in state.void_units.values():
        while card_id in unit_ids:
            unit_ids.remove(card_id)


def _is_destroyed(card: Card) -> bool:
    if card.defence is None:
        return False
    if card.defence == 0:
        return card.damage > 0
    return card.damage >= card.defence


# ============================================================================
# Per-type effect handlers
# Each handler receives (state, effect, controller, target_player) and returns
# (state, list[str]).  Keeping them as small, focused functions makes each
# branch easy to read and test in isolation.
# ============================================================================

def _handle_draw_site(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    count = effect.count if effect.count is not None else 1
    state, drawn = _draw_from_deck(state, target_player, "atlas", count)
    return state, [f"  Effect DRAW_SITE: drew {len(drawn)} site card(s)."]


def _handle_draw_spell(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    count = effect.count if effect.count is not None else 1
    state, drawn = _draw_from_deck(state, target_player, "spellbook", count)
    return state, [f"  Effect DRAW_SPELL: drew {len(drawn)} spell card(s)."]


def _handle_draw_card(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    """'Draw a card' = player's choice of spell or site. Bot defaults to spell."""
    return _handle_draw_spell(state, effect, controller, target_player)


def _handle_gain_life(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    amount = max(0, effect.amount if effect.amount is not None else 0)
    if not _can_avatar_gain_life(state, target_player):
        return state, ["  Effect GAIN_LIFE: no life gained (Death's Door)."]
    avatar = _get_avatar(state, target_player)
    before = avatar.life
    avatar.life = min(avatar.max_life, avatar.life + amount)
    return state, [f"  Effect GAIN_LIFE: gained {avatar.life - before} life."]


def _handle_gain_mana(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    amount = max(0, effect.amount if effect.amount is not None else 0)
    state.set_active_mana(state.get_active_mana() + amount)
    return state, [f"  Effect GAIN_MANA: gained {amount} mana."]


def _handle_gain_threshold(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    meta = effect.metadata
    source_card_id = effect.source_card_id
    if source_card_id is None:
        return state, ["  Effect GAIN_THRESHOLD: no source_card_id; cannot attach threshold effect."]
    source = state.get_card(source_card_id)
    if source is None:
        return state, [f"  Effect GAIN_THRESHOLD: source card not found ({source_card_id})."]
    threshold_meta = {k: meta[k] for k in ("air", "earth", "fire", "water") if meta.get(k, 0) > 0}
    source.active_effects.append(
        ActiveEffect(
            effect_type="provides_threshold",
            metadata=threshold_meta,
            expires_turn=state.turn,
        )
    )
    parts = [f"{k}+{v}" for k, v in threshold_meta.items()]
    return state, [f"  Effect GAIN_THRESHOLD: +({', '.join(parts)}) this turn via {source.name}."]


def _handle_provide_threshold(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    """Attach a PERMANENT provides_threshold ActiveEffect to the source card.

    Used when a site enters the realm.  Unlike GAIN_THRESHOLD (which expires
    at end of turn), this effect has no expiry: it remains as long as the site
    card's active_effects list is not explicitly cleared.
    """
    meta = effect.metadata
    source_card_id = effect.source_card_id
    if source_card_id is None:
        return state, ["  Effect PROVIDE_THRESHOLD: no source_card_id; cannot attach threshold effect."]
    source = state.get_card(source_card_id)
    if source is None:
        return state, [f"  Effect PROVIDE_THRESHOLD: source card not found ({source_card_id})."]
    threshold_meta = {k: meta[k] for k in ("air", "earth", "fire", "water") if meta.get(k, 0) > 0}
    if not threshold_meta:
        return state, ["  Effect PROVIDE_THRESHOLD: no threshold values; nothing to attach."]
    source.active_effects.append(
        ActiveEffect(
            effect_type="provides_threshold",
            metadata=threshold_meta,
            expires_turn=None,  # permanent — active while the site is on the board
        )
    )
    parts = [f"{k}+{v}" for k, v in threshold_meta.items()]
    return state, [f"  Effect PROVIDE_THRESHOLD: +({', '.join(parts)}) permanently via {source.name}."]


def _handle_lose_life(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    amount = max(0, effect.amount if effect.amount is not None else 0)
    state = _apply_avatar_life_loss(state, target_player, amount)
    return state, [f"  Effect {effect.effect_type.name}: lost {amount} life."]


def _handle_deal_damage(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    amount = max(0, effect.amount if effect.amount is not None else 0)
    target_card_id = effect.target_card_id
    if target_card_id is None:
        return state, ["  Effect DEAL_DAMAGE: missing target_card_id."]

    if target_card_id == state.p1_avatar.card.instance_id:
        return _apply_avatar_damage(state, "p1", amount), [f"  Effect DEAL_DAMAGE: dealt {amount} damage."]
    if target_card_id == state.p2_avatar.card.instance_id:
        return _apply_avatar_damage(state, "p2", amount), [f"  Effect DEAL_DAMAGE: dealt {amount} damage."]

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


def _handle_deal_damage_each(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    """Deal X damage to every unit at scope location (here, nearby, or target_site)."""
    amount = max(0, effect.amount if effect.amount is not None else 0)
    source_id = effect.source_card_id
    scope = effect.metadata.get("scope", "here")
    exclude_self = effect.metadata.get("exclude_self", True)

    if source_id is None:
        return state, ["  Effect DEAL_DAMAGE_EACH: missing source_card_id."]

    # For target_site scope, use the provided target_position instead of source location
    if scope == "target_site":
        target_pos = effect.target_position
        if target_pos is None:
            return state, ["  Effect DEAL_DAMAGE_EACH (target_site): missing target_position."]
        target_ids: list[str] = []
        square = state.board.squares.get(target_pos)
        if square is not None:
            for uid in square.units_on_surface:
                if exclude_self and uid == source_id:
                    continue
                target_ids.append(uid)
    else:
        source_location = get_card_location(state, source_id)
        if source_location is None:
            return state, ["  Effect DEAL_DAMAGE_EACH: source not on board."]

        source_pos = source_location.position

        # Collect all unit IDs in scope, snapshotted before any damage resolves
        target_ids = []
        for pos, square in state.board.squares.items():
            if square is None:
                continue
            if scope == "here" and pos != source_pos:
                continue
            if scope == "nearby" and not source_pos.is_nearby(pos):
                continue
            for uid in square.units_on_surface:
                if exclude_self and uid == source_id:
                    continue
                target_ids.append(uid)

    logs: list[str] = [f"  Effect DEAL_DAMAGE_EACH ({scope}): dealing {amount} dmg to {len(target_ids)} units."]
    for uid in target_ids:
        sub_effect = Effect(
            effect_type=EffectType.DEAL_DAMAGE,
            target_card_id=uid,
            source_card_id=source_id,
            amount=amount,
            metadata={"check_destruction": True},
        )
        state, sub_logs = resolve_effect(state, sub_effect, controller)
        logs.extend(sub_logs)
    return state, logs


def _handle_strike_each(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    """Strike each unit at scope location using the source card's attack power.

    Supports metadata:
      - scope: "here" (default), "nearby", "adjacent"
      - exclude_self: bool (default True)
      - target_filter: "enemy" / "allied" / None (default None = all)
    Each strike fires on_strike_unit / on_after_strike_unit events via combat.apply_strike.
    """
    # Lazy import to avoid circular dependency (combat imports from effects)
    from combat import apply_strike

    source_id = effect.source_card_id
    scope = effect.metadata.get("scope", "here")
    exclude_self = effect.metadata.get("exclude_self", True)
    target_filter = effect.metadata.get("target_filter")

    if source_id is None:
        return state, ["  Effect STRIKE_EACH: missing source_card_id."]

    source = state.get_card(source_id)
    if source is None:
        return state, ["  Effect STRIKE_EACH: source card not found."]

    source_location = get_card_location(state, source_id)
    if source_location is None:
        return state, ["  Effect STRIKE_EACH: source not on board."]

    source_pos = source_location.position

    # Collect target unit IDs (snapshotted before any damage resolves)
    target_ids: list[str] = []
    for pos, square in state.board.squares.items():
        if square is None:
            continue
        if scope == "here" and pos != source_pos:
            continue
        if scope == "nearby" and not source_pos.is_nearby(pos):
            continue
        if scope == "adjacent" and not source_pos.is_adjacent(pos):
            continue
        for uid in square.units_on_surface:
            if exclude_self and uid == source_id:
                continue
            unit = state.get_card(uid)
            if unit is None:
                continue
            if target_filter == "enemy" and unit.owner == source.owner:
                continue
            if target_filter == "allied" and unit.owner != source.owner:
                continue
            target_ids.append(uid)

    logs: list[str] = [f"  Effect STRIKE_EACH ({scope}): striking {len(target_ids)} units."]
    for uid in target_ids:
        target = state.get_card(uid)
        if target is None:
            continue
        # Re-fetch source in case its state changed from prior strikes
        source = state.get_card(source_id)
        if source is None:
            break
        state = apply_strike(state, source, target, logs)
        # Check for destruction after each strike
        target = state.get_card(uid)
        if target is not None and _is_destroyed(target):
            destroy_effect = Effect(
                effect_type=EffectType.DESTROY_CARD,
                target_card_id=uid,
            )
            state, destroy_logs = resolve_effect(state, destroy_effect, controller)
            logs.extend(destroy_logs)
    return state, logs


def _handle_tap_untap(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    target_card_id = effect.target_card_id
    if target_card_id is None:
        return state, [f"  Effect {effect.effect_type.name}: missing target_card_id."]
    card = state.get_card(target_card_id)
    if card is None:
        return state, [f"  Effect {effect.effect_type.name}: target not found ({target_card_id})."]
    card.tapped = effect.effect_type == EffectType.TAP_CARD
    return state, [f"  Effect {effect.effect_type.name}: updated tapped state."]


def _handle_set_summoning_sickness(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    target_card_id = effect.target_card_id
    if target_card_id is None:
        return state, ["  Effect SET_SUMMONING_SICKNESS: missing target_card_id."]
    card = state.get_card(target_card_id)
    if card is None:
        return state, [f"  Effect SET_SUMMONING_SICKNESS: target not found ({target_card_id})."]
    card.summoning_sick = bool(effect.metadata.get("value", False))
    return state, ["  Effect SET_SUMMONING_SICKNESS: updated."]


def _handle_remove_summoning_sickness(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    target_card_id = effect.target_card_id
    if target_card_id is None:
        return state, ["  Effect REMOVE_SUMMONING_SICKNESS: missing target_card_id."]
    card = state.get_card(target_card_id)
    if card is None:
        return state, [f"  Effect REMOVE_SUMMONING_SICKNESS: target not found ({target_card_id})."]
    card.summoning_sick = False
    return state, ["  Effect REMOVE_SUMMONING_SICKNESS: cleared."]


def _handle_grant_keyword(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    target_card_id = effect.target_card_id
    if target_card_id is None:
        return state, ["  Effect GRANT_KEYWORD: missing target_card_id."]
    card = state.get_card(target_card_id)
    if card is None:
        return state, [f"  Effect GRANT_KEYWORD: target not found ({target_card_id})."]
    kw_map = {kw.value: kw for kw in Keyword}
    kw = kw_map.get(effect.metadata.get("keyword", ""))
    if kw is None:
        return state, [f"  Effect GRANT_KEYWORD: unknown keyword '{effect.metadata.get('keyword')}'."]
    already_had = kw in card.keywords
    card.keywords.add(kw)
    if not already_had:
        card.active_effects.append(
            ActiveEffect(
                effect_type="keyword_grant",
                keyword=kw,
                source_id=effect.source_card_id or "",
                expires_turn=effect.metadata.get("expires_turn"),
                metadata={"controller": controller},
            )
        )
    return state, [f"  Effect GRANT_KEYWORD: granted {kw.value} to {card.name}."]


def _handle_modify_power(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    target_card_id = effect.target_card_id
    if target_card_id is None:
        return state, ["  Effect MODIFY_POWER: missing target_card_id."]
    card = state.get_card(target_card_id)
    if card is None:
        return state, [f"  Effect MODIFY_POWER: target not found ({target_card_id})."]

    amount = int(effect.amount or 0)
    if amount == 0:
        return state, ["  Effect MODIFY_POWER: amount is 0; no-op."]

    card.attack = (card.attack or 0) + amount
    card.active_effects.append(
        ActiveEffect(
            effect_type="modify_power",
            metadata={"amount": amount, "controller": controller},
            source_id=effect.source_card_id or "",
            expires_turn=effect.metadata.get("expires_turn"),
        )
    )
    sign = "+" if amount > 0 else ""
    return state, [f"  Effect MODIFY_POWER: {card.name} gets {sign}{amount} power (now {card.attack})."]


def _handle_move_card_location(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    card_id = effect.target_card_id
    target_position = effect.target_position
    target_region_name = str(effect.metadata.get("target_region", "surface"))
    if card_id is None or target_position is None:
        return state, ["  Effect MOVE_CARD_LOCATION: missing card or destination."]

    # Avatars are not tracked in board containers — update their position field directly.
    for av in (state.p1_avatar, state.p2_avatar):
        if av is not None and av.card.instance_id == card_id:
            av.position = target_position
            return state, ["  Effect MOVE_CARD_LOCATION: updated avatar position."]

    target_region = Region(target_region_name)
    moving_card = state.get_card(card_id)
    if moving_card is not None and moving_card.type == CardType.ARTIFACT:
        _clear_artifact_bearer_link(state, moving_card)
    square = state.board.get_square(target_position)
    if target_region != Region.VOID and square is None:
        return state, ["  Effect MOVE_CARD_LOCATION: destination site not found."]

    current_pos, current_region = _find_card_location(state, card_id)
    if current_pos is not None and current_region is not None:
        if current_region == Region.VOID:
            void_units = state.void_units.setdefault(current_pos, [])
            if card_id in void_units:
                void_units.remove(card_id)
        else:
            current_square = state.board.get_square(current_pos)
            if current_square is not None:
                container = _get_region_container(current_square, current_region)
                if container is not None and card_id in container:
                    container.remove(card_id)

    if target_region == Region.VOID:
        void_units = state.void_units.setdefault(target_position, [])
        if card_id not in void_units:
            void_units.append(card_id)
    else:
        if bool(effect.metadata.get("use_artifact_surface", False)):
            if card_id not in square.artifacts_on_surface:
                square.artifacts_on_surface.append(card_id)
        else:
            target_container = _get_region_container(square, target_region)
            if target_container is not None and card_id not in target_container:
                target_container.append(card_id)

    return state, ["  Effect MOVE_CARD_LOCATION: moved card."]


def _handle_reset_artifact_state(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    artifact_id = effect.target_card_id
    if artifact_id is None:
        return state, ["  Effect RESET_ARTIFACT_STATE: missing target_card_id."]
    artifact = state.get_card(artifact_id)
    if artifact is None:
        return state, [f"  Effect RESET_ARTIFACT_STATE: target not found ({artifact_id})."]
    artifact.bearer_id = None
    artifact.carried_artifact_ids = []
    return state, ["  Effect RESET_ARTIFACT_STATE: cleared bearer links."]


def _handle_pick_up_artifact(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    unit_id = effect.source_card_id
    artifact_id = effect.target_card_id
    if unit_id is None or artifact_id is None:
        return state, ["  Effect PICK_UP_ARTIFACT: missing unit/artifact."]

    unit = state.get_card(unit_id)
    artifact = state.get_card(artifact_id)
    if unit is None or artifact is None:
        return state, ["  Effect PICK_UP_ARTIFACT: unit or artifact not found."]

    unit_location = get_card_location(state, unit_id)
    if unit_location is None:
        return state, ["  Effect PICK_UP_ARTIFACT: unit not on board."]
    artifact_location = get_card_location(state, artifact_id)
    if artifact_location is None:
        return state, ["  Effect PICK_UP_ARTIFACT: artifact not on board."]
    if artifact_location.region != Region.SURFACE:
        return state, ["  Effect PICK_UP_ARTIFACT: artifact is not on surface."]
    if unit_location != artifact_location:
        return state, ["  Effect PICK_UP_ARTIFACT: unit/artifact not at same location."]

    square = state.board.get_square(artifact_location.position)
    if square is None:
        return state, ["  Effect PICK_UP_ARTIFACT: invalid artifact square."]

    if artifact_id in square.artifacts_on_surface:
        square.artifacts_on_surface.remove(artifact_id)
    # Clean up old bearer if artifact was already carried by another unit.
    old_bearer_id = artifact.bearer_id
    if old_bearer_id and old_bearer_id != unit_id:
        old_bearer = state.get_card(old_bearer_id)
        if old_bearer and artifact_id in old_bearer.carried_artifact_ids:
            old_bearer.carried_artifact_ids.remove(artifact_id)
    artifact.bearer_id = unit_id
    if artifact_id not in unit.carried_artifact_ids:
        unit.carried_artifact_ids.append(artifact_id)
    # Apply bearer abilities declared by the artifact as active effects on the unit.
    _KW_MAP = {kw.value: kw for kw in Keyword}
    for spec in artifact.bearer_effects:
        spec_type = spec.get("type")
        if spec_type == "power_bonus":
            unit.active_effects.append(
                ActiveEffect(effect_type="power_bonus", amount=spec["amount"], source_id=artifact_id)
            )
        elif spec_type == "keyword_grant":
            kw = _KW_MAP.get(spec.get("keyword", ""))
            if kw is not None:
                already_had = kw in unit.keywords
                unit.keywords.add(kw)
                # Only track for revocation if the unit didn't already own this keyword.
                if not already_had:
                    unit.active_effects.append(
                        ActiveEffect(effect_type="keyword_grant", keyword=kw, source_id=artifact_id)
                    )
        elif spec_type == "ranged_grant":
            bonus = spec.get("amount", 0)
            if bonus > 0:
                unit.ranged_value += bonus
                unit.active_effects.append(
                    ActiveEffect(effect_type="ranged_grant", amount=bonus, source_id=artifact_id)
                )
    if bool(effect.metadata.get("track_turn", True)):
        state.units_picked_up_this_turn.add(unit_id)

    return state, ["  Effect PICK_UP_ARTIFACT: artifact picked up."]


def _handle_drop_artifact(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    unit_id = effect.source_card_id
    artifact_id = effect.target_card_id
    if unit_id is None or artifact_id is None:
        return state, ["  Effect DROP_ARTIFACT: missing unit/artifact."]

    unit = state.get_card(unit_id)
    artifact = state.get_card(artifact_id)
    if unit is None or artifact is None:
        return state, ["  Effect DROP_ARTIFACT: unit or artifact not found."]

    unit_location = get_card_location(state, unit_id)
    if unit_location is None:
        return state, ["  Effect DROP_ARTIFACT: unit not on board."]
    if unit_location.region != Region.SURFACE:
        return state, ["  Effect DROP_ARTIFACT: unit must be on surface."]

    square = state.board.get_square(unit_location.position)
    if square is None:
        return state, ["  Effect DROP_ARTIFACT: cannot drop to void."]

    artifact.bearer_id = None
    unit.carried_artifact_ids = [aid for aid in unit.carried_artifact_ids if aid != artifact_id]
    # Revoke keyword grants from this artifact before removing the active effects.
    for e in unit.active_effects:
        if e.source_id == artifact_id and e.effect_type == "keyword_grant" and e.keyword is not None:
            unit.keywords.discard(e.keyword)
        elif e.source_id == artifact_id and e.effect_type == "ranged_grant" and e.amount:
            unit.ranged_value = max(0, unit.ranged_value - e.amount)
    # Remove all active effects on the unit that were applied by this artifact.
    unit.active_effects = [e for e in unit.active_effects if e.source_id != artifact_id]
    if artifact_id not in square.artifacts_on_surface:
        square.artifacts_on_surface.append(artifact_id)
    if bool(effect.metadata.get("track_turn", True)):
        state.units_dropped_this_turn.add(unit_id)

    return state, ["  Effect DROP_ARTIFACT: artifact dropped."]


def _handle_burrow_card(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    card_id = effect.target_card_id
    if card_id is None:
        return state, ["  Effect BURROW_CARD: missing target_card_id."]

    current_location = get_card_location(state, card_id)
    if current_location is None:
        return state, [f"  Effect BURROW_CARD: target not on board ({card_id})."]
    if current_location.region == Region.UNDERGROUND:
        return state, ["  Effect BURROW_CARD: already underground."]

    ok, detail = _force_move_card_to_region(
        state,
        card_id,
        current_location.position,
        Region.UNDERGROUND,
    )
    if not ok:
        return state, [f"  Effect BURROW_CARD: {detail}."]
    return state, ["  Effect BURROW_CARD: moved to underground."]


def _handle_unburrow_card(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    card_id = effect.target_card_id
    if card_id is None:
        return state, ["  Effect UNBURROW_CARD: missing target_card_id."]

    current_location = get_card_location(state, card_id)
    if current_location is None:
        return state, [f"  Effect UNBURROW_CARD: target not on board ({card_id})."]
    if current_location.region != Region.UNDERGROUND:
        return state, ["  Effect UNBURROW_CARD: target is not underground."]

    ok, detail = _force_move_card_to_region(
        state,
        card_id,
        current_location.position,
        Region.SURFACE,
    )
    if not ok:
        return state, [f"  Effect UNBURROW_CARD: {detail}."]
    return state, ["  Effect UNBURROW_CARD: moved to surface."]


def _iter_carried_artifacts_at_location(
    state: GameState,
    position: Position,
    region: Region,
) -> list[str]:
    ids: list[str] = []
    for card in state.all_cards.values():
        if card.type != CardType.ARTIFACT or card.bearer_id is None:
            continue
        location = get_card_location(state, card.instance_id)
        if location is None:
            continue
        if location.position == position and location.region == region:
            ids.append(card.instance_id)
    return ids


def _handle_burrow_site(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    position = effect.target_position
    if position is None:
        return state, ["  Effect BURROW_SITE: missing target_position."]
    square = state.board.get_square(position)
    if square is None:
        return state, ["  Effect BURROW_SITE: site not found."]
    if not square.is_land_site():
        return state, ["  Effect BURROW_SITE: target must be a land site."]

    target_ids = list(square.units_on_surface)
    target_ids.extend(square.artifacts_on_surface)
    target_ids.extend(_iter_carried_artifacts_at_location(state, position, Region.SURFACE))

    moved = 0
    for card_id in list(dict.fromkeys(target_ids)):
        ok, _ = _force_move_card_to_region(
            state,
            card_id,
            position,
            Region.UNDERGROUND,
        )
        if ok:
            moved += 1

    return state, [f"  Effect BURROW_SITE: moved {moved} card(s) underground."]


def _handle_unburrow_site(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    position = effect.target_position
    if position is None:
        return state, ["  Effect UNBURROW_SITE: missing target_position."]
    square = state.board.get_square(position)
    if square is None:
        return state, ["  Effect UNBURROW_SITE: site not found."]
    if not square.is_land_site():
        return state, ["  Effect UNBURROW_SITE: target must be a land site."]

    target_ids = list(square.units_underground)
    target_ids.extend(_iter_carried_artifacts_at_location(state, position, Region.UNDERGROUND))

    moved = 0
    for card_id in list(dict.fromkeys(target_ids)):
        ok, _ = _force_move_card_to_region(
            state,
            card_id,
            position,
            Region.SURFACE,
        )
        if ok:
            moved += 1

    return state, [f"  Effect UNBURROW_SITE: moved {moved} card(s) to surface."]


def _handle_destroy_card(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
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

    # Tokens are banished (removed from game) instead of going to graveyard
    if card.is_token:
        state.all_cards.pop(card_id, None)
        return state, ["  Effect DESTROY_CARD: token banished (removed from game)."]

    if card.owner == "p1":
        state.p1_zones.hand = [c for c in state.p1_zones.hand if c.instance_id != card_id]
        if not any(c.instance_id == card_id for c in state.p1_zones.graveyard):
            state.p1_zones.graveyard.append(card)
    else:
        state.p2_zones.hand = [c for c in state.p2_zones.hand if c.instance_id != card_id]
        if not any(c.instance_id == card_id for c in state.p2_zones.graveyard):
            state.p2_zones.graveyard.append(card)

    return state, ["  Effect DESTROY_CARD: moved card to graveyard."]


def _handle_set_card_damage(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    card_id = effect.target_card_id
    if card_id is None:
        return state, ["  Effect SET_CARD_DAMAGE: missing target_card_id."]
    card = state.get_card(card_id)
    if card is None:
        return state, [f"  Effect SET_CARD_DAMAGE: target not found ({card_id})."]
    card.damage = max(0, effect.amount or 0)
    return state, ["  Effect SET_CARD_DAMAGE: damage updated."]


def _handle_modify_strike_damage(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    """Adjust in-flight strike damage via a combat-provided context dict.

    The combat layer passes a mutable dict in metadata["effect_context"] with
    key "strike_damage_mod". This effect increments that key.
    """
    context = effect.metadata.get("effect_context")
    if not isinstance(context, dict):
        return state, ["  Effect MODIFY_STRIKE_DAMAGE: missing effect_context; no-op."]

    amount = int(effect.amount or 0)
    context["strike_damage_mod"] = int(context.get("strike_damage_mod", 0)) + amount
    return state, [f"  Effect MODIFY_STRIKE_DAMAGE: strike damage {'+' if amount >= 0 else ''}{amount}."]


def _handle_create_token(
    state: GameState, effect: Effect, controller: Literal["p1", "p2"], target_player: Literal["p1", "p2"]
) -> tuple[GameState, list[str]]:
    """Create token card(s) at a target site position.

    Required metadata:
        token_name (str): Name of the token template in implemented_cards.json
        carry_to_source (bool): If true, auto-carry created artifact token(s)
            to source_card_id.
    Effect fields:
        count: Number of tokens to create (default 1)
        target_position: Board position of the target site
    """
    from implemented_cards_loader import create_token_card
    from triggers import check_and_trigger_on_enter

    token_name = effect.metadata.get("token_name")
    if not token_name:
        return state, ["  Effect CREATE_TOKEN: missing token_name in metadata."]

    target_pos = effect.target_position
    if target_pos is None:
        return state, ["  Effect CREATE_TOKEN: missing target_position."]

    square = state.board.get_square(target_pos)
    if square is None:
        return state, [f"  Effect CREATE_TOKEN: no site at position {target_pos}."]

    count = effect.count or 1
    carry_to_source = bool(effect.metadata.get("carry_to_source", False))
    source_id = effect.source_card_id
    logs: list[str] = []

    for i in range(count):
        state._next_token_seq += 1
        instance_id = f"{controller}_{token_name.lower().replace(' ', '_')}_token_{state._next_token_seq}"
        token_card = create_token_card(token_name, controller, instance_id)
        token_card.summoning_sick = token_card.type == CardType.MINION

        state.register_card(token_card)
        if token_card.type == CardType.MINION:
            square.units_on_surface.append(instance_id)
        elif token_card.type == CardType.ARTIFACT:
            square.artifacts_on_surface.append(instance_id)
        else:
            logs.append(
                f"  Effect CREATE_TOKEN: unsupported token type for {token_name} ({token_card.type.value})."
            )
            continue
        logs.append(f"  Effect CREATE_TOKEN: created {token_name} token ({instance_id}) at {target_pos}.")

        if carry_to_source:
            if source_id is None:
                logs.append("  Effect CREATE_TOKEN: carry_to_source requested but source_card_id missing.")
            elif token_card.type != CardType.ARTIFACT:
                logs.append("  Effect CREATE_TOKEN: carry_to_source only supports artifact tokens.")
            else:
                state, pickup_logs = resolve_effect(
                    state,
                    Effect(
                        effect_type=EffectType.PICK_UP_ARTIFACT,
                        target_card_id=instance_id,
                        source_card_id=source_id,
                        metadata={"track_turn": False},
                    ),
                    controller,
                )
                logs.extend(pickup_logs)

        state, enter_logs = check_and_trigger_on_enter(state, instance_id, controller)
        logs.extend(enter_logs)

    return state, logs


_EFFECT_DISPATCH: dict[EffectType, Any] = {
    EffectType.DRAW_SITE:                 _handle_draw_site,
    EffectType.DRAW_SPELL:                _handle_draw_spell,
    EffectType.DRAW_CARD:                 _handle_draw_card,
    EffectType.GAIN_LIFE:                 _handle_gain_life,
    EffectType.LOSE_LIFE:                 _handle_lose_life,
    EffectType.LIFE_LOSS:                 _handle_lose_life,
    EffectType.DEAL_DAMAGE:               _handle_deal_damage,
    EffectType.DEAL_DAMAGE_EACH:          _handle_deal_damage_each,
    EffectType.TAP_CARD:                  _handle_tap_untap,
    EffectType.UNTAP_CARD:                _handle_tap_untap,
    EffectType.SET_SUMMONING_SICKNESS:    _handle_set_summoning_sickness,
    EffectType.REMOVE_SUMMONING_SICKNESS: _handle_remove_summoning_sickness,
    EffectType.MOVE_CARD_LOCATION:        _handle_move_card_location,
    EffectType.RESET_ARTIFACT_STATE:      _handle_reset_artifact_state,
    EffectType.PICK_UP_ARTIFACT:          _handle_pick_up_artifact,
    EffectType.DROP_ARTIFACT:             _handle_drop_artifact,
    EffectType.BURROW_CARD:               _handle_burrow_card,
    EffectType.UNBURROW_CARD:             _handle_unburrow_card,
    EffectType.BURROW_SITE:               _handle_burrow_site,
    EffectType.UNBURROW_SITE:             _handle_unburrow_site,
    EffectType.DESTROY_CARD:              _handle_destroy_card,
    EffectType.SET_CARD_DAMAGE:           _handle_set_card_damage,
    EffectType.MODIFY_STRIKE_DAMAGE:      _handle_modify_strike_damage,
    EffectType.GAIN_MANA:                 _handle_gain_mana,
    EffectType.GAIN_THRESHOLD:            _handle_gain_threshold,
    EffectType.PROVIDE_THRESHOLD:         _handle_provide_threshold,
    EffectType.CREATE_TOKEN:              _handle_create_token,
    EffectType.GRANT_KEYWORD:             _handle_grant_keyword,
    EffectType.MODIFY_POWER:              _handle_modify_power,
    EffectType.STRIKE_EACH:               _handle_strike_each,
}


def _apply_effect(
    state: GameState,
    effect: Effect,
    controller: Literal["p1", "p2"],
) -> tuple[GameState, list[str]]:
    target_player = _resolve_target_player(controller, effect.target_player)
    handler = _EFFECT_DISPATCH.get(effect.effect_type)
    if handler is None:
        return state, [f"  Unsupported effect type: {effect.effect_type.value}"]
    return handler(state, effect, controller, target_player)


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
    "burrow_card":              EffectType.BURROW_CARD,
    "burrow_site":              EffectType.BURROW_SITE,
    "deal_damage":               EffectType.DEAL_DAMAGE,
    "deal_damage_each":          EffectType.DEAL_DAMAGE_EACH,
    "destroy_card":              EffectType.DESTROY_CARD,
    "draw_spell":                EffectType.DRAW_SPELL,
    "draw_site":                 EffectType.DRAW_SITE,
    "gain_life":                 EffectType.GAIN_LIFE,
    "gain_mana":                 EffectType.GAIN_MANA,
    "gain_threshold":            EffectType.GAIN_THRESHOLD,
    "provide_threshold":         EffectType.PROVIDE_THRESHOLD,
    "modify_strike_damage":      EffectType.MODIFY_STRIKE_DAMAGE,
    "lose_life":                 EffectType.LOSE_LIFE,
    "remove_summoning_sickness": EffectType.REMOVE_SUMMONING_SICKNESS,
    "tap_card":                 EffectType.TAP_CARD,
    "untap_card":               EffectType.UNTAP_CARD,
    "unburrow_card":            EffectType.UNBURROW_CARD,
    "unburrow_site":            EffectType.UNBURROW_SITE,
    "create_token":             EffectType.CREATE_TOKEN,
    "grant_keyword":            EffectType.GRANT_KEYWORD,
    "modify_power":             EffectType.MODIFY_POWER,
    "strike_each":              EffectType.STRIKE_EACH,
    "draw_card":                EffectType.DRAW_CARD,
    "move_card_location":       EffectType.MOVE_CARD_LOCATION,
}


def _resolve_optional_spec_decision(
    spec: dict,
    effect_context: Optional[dict[str, Any]],
) -> bool:
    """Resolve optional activation decision for a spec.

    Decision order:
      1) effect_context["optional_choices"][spec["id"]] when present
      2) spec["auto_activate"] when present
      3) default True (auto-activate)
    """
    choices = effect_context.get("optional_choices") if isinstance(effect_context, dict) else None
    spec_id = spec.get("id")
    if isinstance(choices, dict) and isinstance(spec_id, str) and spec_id in choices:
        return bool(choices[spec_id])
    if "auto_activate" in spec:
        return bool(spec.get("auto_activate"))
    return True


def execute_effect_specs(
    state: GameState,
    specs: list[dict],
    controller: Literal["p1", "p2"],
    target_card_id: Optional[str] = None,
    source_card_id: Optional[str] = None,
    target_position: Optional[Position] = None,
    effect_context: Optional[dict[str, Any]] = None,
) -> tuple[GameState, list[str]]:
    """
    Execute a list of effect spec dicts from card data.

    Each spec is a plain dict with at minimum a "type" key.  The "target"
    key resolves to either a card id ("chosen_unit") or a player
    ("controller" / "opponent").  Unknown types are logged as TODOs.

    Special wrapper spec:
      - optional_pay_mana:
          {
            "id": "optional_key",
            "type": "optional_pay_mana",
            "optional": true,
            "mana": 1,
            "effects": [ ... nested specs ... ]
          }
        If optional is true, the resolver checks effect_context["optional_choices"]
        for the spec id; absent explicit choice it auto-activates by default.
    """
    # Allow effect_context to provide a target_position (e.g. targeted genesis)
    if target_position is None and isinstance(effect_context, dict):
        ctx_tp = effect_context.get("target_position")
        if isinstance(ctx_tp, Position):
            target_position = ctx_tp

    # Allow effect_context to provide a target_card_id (e.g. targeted unit genesis)
    if target_card_id is None and isinstance(effect_context, dict):
        ctx_tcid = effect_context.get("target_card_id")
        if isinstance(ctx_tcid, str):
            target_card_id = ctx_tcid

    logs: list[str] = []
    for spec in specs:
        spec_type_name = spec.get("type", "")

        if spec_type_name == "optional_pay_mana":
            optional = bool(spec.get("optional", True))
            if optional and not _resolve_optional_spec_decision(spec, effect_context):
                logs.append("  Optional effect declined.")
                continue

            mana_cost = max(0, int(spec.get("mana", 0) or 0))
            current_mana = _get_player_mana(state, controller)
            if current_mana < mana_cost:
                logs.append(
                    f"  Optional effect skipped: insufficient mana (need {mana_cost}, have {current_mana})."
                )
                continue

            if mana_cost > 0:
                _set_player_mana(state, controller, current_mana - mana_cost)
                logs.append(f"  Optional effect paid {mana_cost} mana.")

            nested_specs = spec.get("effects", [])
            if not isinstance(nested_specs, list):
                logs.append("  Optional effect skipped: nested effects must be a list.")
                continue

            state, nested_logs = execute_effect_specs(
                state,
                nested_specs,
                controller,
                target_card_id=target_card_id,
                source_card_id=source_card_id,
                target_position=target_position,
                effect_context=effect_context,
            )
            logs.extend(nested_logs)
            continue

        effect_type = _SPEC_TYPE_MAP.get(spec.get("type", ""))
        if effect_type is None:
            logs.append(f"  TODO: unknown effect type '{spec.get('type')}'")
            continue

        target = spec.get("target", "controller")
        # "self" → the source card (e.g. remove_summoning_sickness targets itself)
        # "chosen_unit" → externally provided target_card_id (e.g. spell targeting a unit)
        if target == "self":
            resolved_target_card_id: Optional[str] = source_card_id
        elif target in {"chosen_unit", "chosen_card", "chosen_artifact", "chosen_adjacent_unit", "chosen_adjacent_allied_unit", "chosen_adjacent_enemy_minion", "chosen_nearby_unit", "chosen_here_minion"}:
            resolved_target_card_id = target_card_id
        else:
            resolved_target_card_id = None
        resolved_target_player: Optional[str] = (
            target if target in {"controller", "opponent"} else None
        )
        resolved_target_position: Optional[Position] = None
        if target in {"chosen_site", "chosen_position", "chosen_adjacent_location", "chosen_nearby_location"}:
            resolved_target_position = target_position
        elif effect_type == EffectType.CREATE_TOKEN and target == "self" and source_card_id is not None:
            source_location = get_card_location(state, source_card_id)
            if source_location is not None:
                resolved_target_position = source_location.position
        # Fallback: move_card_location targets a card but also needs a destination position
        # (e.g. Riptide: spell targets a site, effect moves a unit there).
        if resolved_target_position is None and target_position is not None:
            if effect_type == EffectType.MOVE_CARD_LOCATION:
                resolved_target_position = target_position

        meta: dict = {}
        if effect_type == EffectType.GAIN_THRESHOLD:
            for key in ("air", "earth", "fire", "water"):
                if key in spec:
                    meta[key] = spec[key]
        if effect_type == EffectType.DEAL_DAMAGE:
            meta["check_destruction"] = True
        if effect_type == EffectType.DEAL_DAMAGE_EACH:
            meta["scope"] = spec.get("scope", "here")
            meta["exclude_self"] = spec.get("exclude_self", True)
            meta["check_destruction"] = True
        if effect_type == EffectType.STRIKE_EACH:
            meta["scope"] = spec.get("scope", "here")
            meta["exclude_self"] = spec.get("exclude_self", True)
            meta["target_filter"] = spec.get("target_filter")
        if effect_type == EffectType.CREATE_TOKEN:
            meta["token_name"] = spec.get("token_name", "")
            if "carry_to_source" in spec:
                meta["carry_to_source"] = bool(spec.get("carry_to_source"))
            elif target == "self":
                meta["carry_to_source"] = True
        if effect_type in (EffectType.GRANT_KEYWORD, EffectType.MODIFY_POWER):
            if effect_type == EffectType.GRANT_KEYWORD:
                meta["keyword"] = spec.get("keyword", "")
            duration = spec.get("duration", "")
            if duration == "until_next_turn":
                meta["expires_turn"] = state.turn + 1
            elif duration == "end_of_turn":
                meta["expires_turn"] = state.turn
        if effect_type == EffectType.MODIFY_STRIKE_DAMAGE:
            meta["effect_context"] = effect_context
        # Resolve dynamic amount: if spec["amount"] is a string, look it up from effect_context.
        # E.g. amount: "strike_damage" → effect_context["strike_damage"]
        raw_amount = spec.get("amount")
        if isinstance(raw_amount, str) and isinstance(effect_context, dict):
            raw_amount = int(effect_context.get(raw_amount, 0))

        effect = Effect(
            effect_type=effect_type,
            amount=raw_amount,
            count=spec.get("count", 1),
            target_card_id=resolved_target_card_id,
            target_player=resolved_target_player,  # type: ignore[arg-type]
            source_card_id=source_card_id,
            target_position=resolved_target_position,
            metadata=meta,
        )
        state, effect_logs = resolve_effect(state, effect, controller)
        logs.extend(effect_logs)
    return state, logs

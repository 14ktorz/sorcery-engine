"""
Trigger entrypoints for card events (on_enter, on_destroy, on_end_of_turn, on_start_of_turn).

Trigger presence is determined by checking card.has_trigger() / card.effects_for_trigger()
against the structured triggered_effects data loaded from implemented_cards.json.
No text parsing, no Keyword enum checks for triggered abilities.

IMPORTANT — Deathrite (on_destroy):
  Fires ONLY when a card is destroyed (moved to graveyard).
  Must NOT fire on banish (card removed from game).
  The DESTROY_CARD effect calls this trigger; a future BANISH_CARD effect must not.
"""

from __future__ import annotations

from typing import Any

from models import Card, CardType, GameState
from storyline import (
    StorylineEvent,
    StorylineEventType,
    enqueue_storyline_event,
    resolve_storyline_events,
)


# ---------------------------------------------------------------------------
# Presence checks
# ---------------------------------------------------------------------------

def has_on_enter_effects(card: Card) -> bool:
    """True if this card has any on_enter triggered effects (Genesis, Charge, or both)."""
    return card.has_trigger("on_enter")


def has_on_destroy_effects(card: Card) -> bool:
    """True if this card has any on_destroy triggered effects (Deathrite)."""
    return card.has_trigger("on_destroy")


def has_on_end_of_turn_effects(card: Card) -> bool:
    """True if this card has any on_end_of_turn triggered effects."""
    return card.has_trigger("on_end_of_turn")


def has_on_start_of_turn_effects(card: Card) -> bool:
    """True if this card has any on_start_of_turn triggered effects."""
    return card.has_trigger("on_start_of_turn")


# ---------------------------------------------------------------------------
# Trigger entrypoints
# ---------------------------------------------------------------------------

def trigger_on_enter(
    state: GameState,
    card: Card,
    controller: str,
    effect_context: dict[str, Any] | None = None,
) -> tuple[GameState, list[str]]:
    """
    Fire the ON_ENTER storyline event for a card that just entered the realm.

    Covers both Charge (remove_summoning_sickness) and Genesis (other on_enter
    effects) — they are all on_enter effects resolved by the same storyline event.
    Cards with no on_enter triggered_effects are silently skipped.
    """
    if not has_on_enter_effects(card):
        return state, []

    metadata: dict[str, Any] = {}
    if effect_context is not None:
        metadata["effect_context"] = effect_context

    event = StorylineEvent(
        event_type=StorylineEventType.ON_ENTER,
        source_card_id=card.instance_id,
        controller=controller,
        metadata=metadata,
    )
    event_queue = enqueue_storyline_event(event)
    return resolve_storyline_events(state, event_queue)


def trigger_on_destroy(
    state: GameState,
    card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    """
    Fire the ON_DESTROY storyline event (Deathrite) before a card leaves the realm.

    CRITICAL: call this only from the DESTROY path. Never call from banish.
    The card must still be on the board when this fires so location-based
    effects (e.g. deal_damage_each scope=here) can resolve correctly.
    """
    if not has_on_destroy_effects(card):
        return state, []

    event = StorylineEvent(
        event_type=StorylineEventType.ON_DESTROY,
        source_card_id=card.instance_id,
        controller=controller,
    )
    event_queue = enqueue_storyline_event(event)
    return resolve_storyline_events(state, event_queue)


def trigger_on_end_of_turn(
    state: GameState,
    active_player: str,
) -> tuple[GameState, list[str]]:
    """
    Fire ON_END_OF_TURN events for:
      1. All board minions owned by active_player ("At the end of your turn").
      2. All artifact relics on artifacts_on_surface, regardless of owner
         ("At the end of each turn") — controller is the site's owner.

    Entries are collected first (snapshot), then resolved in board order.
    """
    logs: list[str] = []
    entries: list[tuple[str, str]] = []  # (card_id, controller)

    for square in state.board.squares.values():
        if square is None:
            continue
        # Minions: "at the end of YOUR turn" — only for the active player's units
        for uid in (
            square.units_on_surface
            + square.units_underground
            + square.units_underwater
        ):
            card = state.get_card(uid)
            if card and card.type == CardType.MINION and card.owner == active_player:
                if has_on_end_of_turn_effects(card):
                    entries.append((uid, card.owner))
        # Artifact relics: "at the end of EACH turn" — fires every turn,
        # controller = site owner (whoever controls the square the relic sits on)
        for artifact_id in square.artifacts_on_surface:
            card = state.get_card(artifact_id)
            if card and card.type == CardType.ARTIFACT and has_on_end_of_turn_effects(card):
                entries.append((artifact_id, square.owner))

    for card_id, controller in entries:
        card = state.get_card(card_id)
        if card is None:
            continue
        event = StorylineEvent(
            event_type=StorylineEventType.ON_END_OF_TURN,
            source_card_id=card_id,
            controller=controller,
        )
        state, event_logs = resolve_storyline_events(state, [event])
        logs.extend(event_logs)

    return state, logs


def trigger_on_start_of_turn(
    state: GameState,
    active_player: str,
) -> tuple[GameState, list[str]]:
    """
    Fire ON_START_OF_TURN events for:
      1. All sites owned by active_player (e.g. gain_mana).
      2. All board minions owned by active_player.
      3. Artifacts carried by those minions (controller = bearer's owner),
         e.g. Core cards that provide mana while carried.

    Sites fire first so mana is available when minion effects resolve.
    All entries are snapshotted before resolution.
    """
    logs: list[str] = []

    # Base rule: every owned site provides 1 mana at start of turn.
    # We queue a RESOURCE_GEN event for each site, which emits a GAIN_MANA effect.
    from effects import Effect, EffectType
    resource_events = []
    for square in state.board.squares.values():
        if square is not None and square.site is not None and square.owner == active_player:
            resource_events.append(StorylineEvent(
                event_type=StorylineEventType.RESOURCE_GEN,
                source_card_id=square.site.instance_id,
                controller=active_player,
                effects=[Effect(effect_type=EffectType.GAIN_MANA, amount=1, target_player=active_player)]
            ))
            
    if resource_events:
        state, event_logs = resolve_storyline_events(state, resource_events)
        logs.extend(event_logs)

    # Snapshot sites owned by active_player that have EXTRA on_start_of_turn effects
    site_entries: list[tuple[str, str]] = []
    for square in state.board.squares.values():
        if square is None or square.site is None:
            continue
        if square.owner == active_player:
            card = state.get_card(square.site.instance_id)
            if card and has_on_start_of_turn_effects(card):
                site_entries.append((square.site.instance_id, active_player))

    for card_id, owner in site_entries:
        card = state.get_card(card_id)
        if card is None:
            continue
        event = StorylineEvent(
            event_type=StorylineEventType.ON_START_OF_TURN,
            source_card_id=card_id,
            controller=owner,
        )
        state, event_logs = resolve_storyline_events(state, [event])
        logs.extend(event_logs)

    # Snapshot minions owned by active_player, plus their carried artifacts
    unit_entries: list[tuple[str, str]] = []
    for square in state.board.squares.values():
        if square is None:
            continue
        for uid in (
            square.units_on_surface
            + square.units_underground
            + square.units_underwater
        ):
            card = state.get_card(uid)
            if card and card.type == CardType.MINION and card.owner == active_player:
                if has_on_start_of_turn_effects(card):
                    unit_entries.append((uid, card.owner))
                # Carried artifacts: fire their on_start_of_turn with the
                # bearer's controller (rules: carried artifact controller =
                # bearer's controller; uncarried artifacts are uncontrolled).
                for artifact_id in card.carried_artifact_ids:
                    artifact = state.get_card(artifact_id)
                    if artifact and artifact.type == CardType.ARTIFACT and has_on_start_of_turn_effects(artifact):
                        unit_entries.append((artifact_id, card.owner))

    for card_id, owner in unit_entries:
        card = state.get_card(card_id)
        if card is None:
            continue
        event = StorylineEvent(
            event_type=StorylineEventType.ON_START_OF_TURN,
            source_card_id=card_id,
            controller=owner,
        )
        state, event_logs = resolve_storyline_events(state, [event])
        logs.extend(event_logs)

    return state, logs


# ---------------------------------------------------------------------------
# Convenience wrappers (look up card by ID then delegate)
# ---------------------------------------------------------------------------

def check_and_trigger_on_enter(
    state: GameState,
    card_id: str,
    controller: str,
    effect_context: dict[str, Any] | None = None,
) -> tuple[GameState, list[str]]:
    card = state.get_card(card_id)
    if not card:
        return state, []
    return trigger_on_enter(state, card, controller, effect_context=effect_context)


def check_and_trigger_on_destroy(
    state: GameState,
    card_id: str,
    controller: str,
) -> tuple[GameState, list[str]]:
    card = state.get_card(card_id)
    if not card:
        return state, []
    return trigger_on_destroy(state, card, controller)

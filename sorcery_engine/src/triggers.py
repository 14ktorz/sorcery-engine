"""
Trigger entrypoints for Genesis and Deathrite.

Keywords are checked via the structured set[Keyword] on each Card —
no text parsing, no cross-referencing the canonical database.
"""

from __future__ import annotations

from models import Card, GameState, Keyword
from storyline import (
    StorylineEvent,
    StorylineEventType,
    enqueue_storyline_event,
    resolve_storyline_events,
)


def has_genesis(card: Card) -> bool:
    """Check Genesis keyword via structured card data."""
    return Keyword.GENESIS in card.keywords


def has_deathrite(card: Card) -> bool:
    """Check Deathrite keyword via structured card data."""
    return Keyword.DEATHRITE in card.keywords


def trigger_genesis(
    state: GameState,
    card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    """
    Trigger Genesis after a card enters the realm.
    """
    if not has_genesis(card):
        return state, []

    event = StorylineEvent(
        event_type=StorylineEventType.GENESIS_ON_ENTER,
        source_card_id=card.instance_id,
        controller=controller,
    )
    event_queue = enqueue_storyline_event(event)
    return resolve_storyline_events(state, event_queue)


def trigger_deathrite(
    state: GameState,
    card: Card,
    _controller: str,
) -> tuple[GameState, list[str]]:
    """
    Trigger Deathrite before a card leaves the realm.

    Deathrite effects are intentionally not implemented yet.
    """
    if not has_deathrite(card):
        return state, []

    return state, [
        f"{card.name} Deathrite trigger",
        "  TODO: Deathrite effects not implemented yet.",
    ]


def check_and_trigger_genesis(
    state: GameState,
    card_id: str,
    controller: str,
) -> tuple[GameState, list[str]]:
    card = state.get_card(card_id)
    if not card:
        return state, []
    return trigger_genesis(state, card, controller)


def check_and_trigger_deathrite(
    state: GameState,
    card_id: str,
    controller: str,
) -> tuple[GameState, list[str]]:
    card = state.get_card(card_id)
    if not card:
        return state, []
    return trigger_deathrite(state, card, controller)

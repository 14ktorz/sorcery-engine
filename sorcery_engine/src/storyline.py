"""
Core storyline infrastructure.

This module is intentionally minimal: event modeling + dispatch only.
Card-specific Genesis effect resolution is isolated in a temporary module.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from models import GameState
from storyline_genesis_temp import resolve_genesis_temporary


class StorylineEventType(Enum):
    GENESIS_ON_ENTER = "genesis_on_enter"


@dataclass(frozen=True)
class StorylineEvent:
    event_type: StorylineEventType
    source_card_id: str
    controller: str


def resolve_storyline_event(
    state: GameState,
    event: StorylineEvent,
) -> tuple[GameState, list[str]]:
    source_card = state.get_card(event.source_card_id)
    if source_card is None:
        return state, [f"TODO: Storyline source card not found: {event.source_card_id}"]

    if event.event_type == StorylineEventType.GENESIS_ON_ENTER:
        return resolve_genesis_temporary(state, source_card, event.controller)

    return state, [f"TODO: Unsupported storyline event type: {event.event_type.value}"]


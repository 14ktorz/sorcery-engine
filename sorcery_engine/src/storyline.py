"""
Core storyline infrastructure.

This module is intentionally minimal:
- event modeling
- event queue processing
- effect resolution dispatch
- temporary fallback dispatch
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from effects import Effect, resolve_effects
from models import GameState
from storyline_genesis_effects import get_genesis_effects_for_card
from storyline_keywords import card_has_canonical_keyword, resolve_genesis_temporary


class StorylineEventType(Enum):
    GENESIS_ON_ENTER = "genesis_on_enter"
    ATTACK_UNIT = "attack_unit"
    ATTACK_SITE = "attack_site"


@dataclass(frozen=True)
class StorylineEvent:
    event_type: StorylineEventType
    source_card_id: str
    controller: str
    effects: list[Effect] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    use_temporary_fallback: bool = True


def _attach_effects_to_event(state: GameState, event: StorylineEvent) -> StorylineEvent:
    source_card = state.get_card(event.source_card_id)
    if source_card is None:
        return event

    if event.event_type == StorylineEventType.GENESIS_ON_ENTER:
        if not card_has_canonical_keyword(source_card, "Genesis"):
            return event
        effects = get_genesis_effects_for_card(source_card)
        if effects:
            return StorylineEvent(
                event_type=event.event_type,
                source_card_id=event.source_card_id,
                controller=event.controller,
                effects=effects,
                metadata=event.metadata,
                use_temporary_fallback=False,
            )
    return event


def enqueue_storyline_event(event: StorylineEvent) -> list[StorylineEvent]:
    """
    Minimal queue primitive for storyline integration.
    """
    return [event]


def resolve_storyline_events(
    state: GameState,
    events: list[StorylineEvent],
) -> tuple[GameState, list[str]]:
    """
    Resolve queued storyline events in FIFO order.
    """
    queue = list(events)
    current_state = state
    logs: list[str] = []

    while queue:
        event = queue.pop(0)
        source_card = current_state.get_card(event.source_card_id)
        if source_card is None:
            logs.append(f"TODO: Storyline source card not found: {event.source_card_id}")
            continue

        event = _attach_effects_to_event(current_state, event)

        if event.effects:
            if event.event_type == StorylineEventType.GENESIS_ON_ENTER:
                logs.append(f"{source_card.name} Genesis trigger")
            elif event.event_type == StorylineEventType.ATTACK_UNIT:
                logs.append(f"{source_card.name} attack-unit trigger")
            elif event.event_type == StorylineEventType.ATTACK_SITE:
                logs.append(f"{source_card.name} attack-site trigger")
            current_state, effect_logs = resolve_effects(
                current_state,
                event.effects,
                event.controller,
            )
            logs.extend(effect_logs)
            continue

        if event.use_temporary_fallback and event.event_type == StorylineEventType.GENESIS_ON_ENTER:
            current_state, fallback_logs = resolve_genesis_temporary(
                current_state,
                source_card,
                event.controller,
            )
            logs.extend(fallback_logs)
            continue

        if event.event_type in {StorylineEventType.ATTACK_UNIT, StorylineEventType.ATTACK_SITE}:
            logs.append(f"{source_card.name} {event.event_type.value} event")
            continue

        logs.append(f"TODO: Unsupported storyline event type: {event.event_type.value}")

    return current_state, logs


def resolve_storyline_event(
    state: GameState,
    event: StorylineEvent,
) -> tuple[GameState, list[str]]:
    """
    Backward-compatible single-event helper.
    """
    return resolve_storyline_events(state, [event])

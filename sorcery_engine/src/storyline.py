"""
Core storyline infrastructure.

RULEBOOK ALIGNMENT (codex.csv — "Storyline", "New Events Interrupt The Storyline"):
  - Spells, triggered abilities, and activated abilities use the storyline.
  - Replacement effects, prevention effects, and ongoing effects do NOT use the
    storyline — they are applied immediately.
  - NEW EVENTS INTERRUPT: when a resolving event triggers a new event, the new
    event is inserted at the FRONT of the remaining queue (not appended to the back).
    This is LIFO/interrupt for triggered events.
  - SIMULTANEOUS TRIGGERS: active player adds their events first (in their chosen
    order), then the inactive player. Because new events interrupt, the inactive
    player's events resolve first.

Current implementation status:
  - Basic FIFO queue with deque, ready for interrupt extension.
  - TODO [INTERRUPT]: execute_effect_specs() must return newly triggered events so
    they can be prepended to the front of the queue via deque.extendleft().
  - Simultaneous-trigger ordering is not yet modeled.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from effects import Effect, execute_effect_specs
from models import GameState


class StorylineEventType(Enum):
    ON_ENTER = "on_enter"             # Genesis / Charge: card enters the realm
    ON_DESTROY = "on_destroy"         # Deathrite: card is destroyed (NOT banish)
    ON_END_OF_TURN = "on_end_of_turn" # At the end of your turn
    ON_START_OF_TURN = "on_start_of_turn"  # At the start of your turn
    ATTACK_UNIT = "attack_unit"
    ATTACK_SITE = "attack_site"
    RESOURCE_GEN = "resource_gen"


# Maps event type → card trigger name used in card.triggered_effects
_EVENT_TRIGGER_MAP: dict[StorylineEventType, str] = {
    StorylineEventType.ON_ENTER:        "on_enter",
    StorylineEventType.ON_DESTROY:      "on_destroy",
    StorylineEventType.ON_END_OF_TURN:  "on_end_of_turn",
    StorylineEventType.ON_START_OF_TURN: "on_start_of_turn",
    # ATTACK events may carry card-level triggered_effects in the future;
    # for now they have no per-card specs to resolve.
}


@dataclass(frozen=True)
class StorylineEvent:
    event_type: StorylineEventType
    source_card_id: str
    controller: str
    # Pre-attached effects (used for attack events with computed effects).
    # ON_ENTER events no longer pre-attach effects — specs are read from
    # card.triggered_effects at resolution time, keeping the card as the source of truth.
    effects: list[Effect] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


def enqueue_storyline_event(event: StorylineEvent) -> list[StorylineEvent]:
    """
    Minimal queue primitive. Returns a single-element list for the caller to
    pass to resolve_storyline_events().
    """
    return [event]


def resolve_storyline_events(
    state: GameState,
    events: list[StorylineEvent],
) -> tuple[GameState, list[str]]:
    """
    Resolve queued storyline events.

    Processing order:
    - Events are resolved from the front of the queue (FIFO for the initial batch).
    - TODO [INTERRUPT]: newly triggered events should be prepended to the deque
      (interrupt), not appended. When execute_effect_specs() gains the ability to
      return new StorylineEvents, prepend them with:
          queue.extendleft(reversed(new_events))
    """
    queue: deque[StorylineEvent] = deque(events)
    current_state = state
    logs: list[str] = []

    while queue:
        event = queue.popleft()
        source_card = current_state.get_card(event.source_card_id)
        if source_card is None:
            logs.append(f"TODO: Storyline source card not found: {event.source_card_id}")
            continue

        # --- Resolve pre-attached effects (attack events, future use) ---
        if event.effects:
            logs.append(f"{source_card.name} {event.event_type.value} trigger")
            current_state, effect_logs = _resolve_effect_list(
                current_state, event.effects, event.controller
            )
            logs.extend(effect_logs)
            continue

        # --- Resolve triggered effects from card data ---
        trigger_name = _EVENT_TRIGGER_MAP.get(event.event_type)
        if trigger_name is not None:
            specs = source_card.effects_for_trigger(trigger_name)
            if specs:
                logs.append(f"{source_card.name} {trigger_name} trigger")
                event_effect_context = None
                if isinstance(event.metadata, dict):
                    ctx = event.metadata.get("effect_context")
                    if isinstance(ctx, dict):
                        event_effect_context = ctx
                current_state, effect_logs = execute_effect_specs(
                    current_state,
                    specs,
                    event.controller,
                    source_card_id=event.source_card_id,
                    effect_context=event_effect_context,
                )
                logs.extend(effect_logs)
                # TODO [INTERRUPT]: if execute_effect_specs returns new events,
                # prepend them: queue.extendleft(reversed(new_events))
            continue

        # --- Attack / other events with no per-card specs ---
        if event.event_type in {StorylineEventType.ATTACK_UNIT, StorylineEventType.ATTACK_SITE}:
            logs.append(f"{source_card.name} {event.event_type.value} event")
            continue

        logs.append(f"TODO: Unsupported storyline event type: {event.event_type.value}")

    return current_state, logs


def resolve_storyline_event(
    state: GameState,
    event: StorylineEvent,
) -> tuple[GameState, list[str]]:
    """Backward-compatible single-event helper."""
    return resolve_storyline_events(state, [event])


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _resolve_effect_list(
    state: GameState,
    effects: list[Effect],
    controller: str,
) -> tuple[GameState, list[str]]:
    """Resolve a pre-built list of Effect objects (used by attack event pre-attachment)."""
    from effects import resolve_effects
    return resolve_effects(state, effects, controller)

"""Generic event dispatch for triggered effects.

fire_event() collects matching triggered_effects from the source card and
its carried artifacts, then executes them via execute_effect_specs.
Combat and other systems call fire_event() instead of iterating artifacts
or checking trigger names themselves.
"""

from __future__ import annotations

from typing import Any, Literal, Optional

from effects import execute_effect_specs
from models import Card, CardType, GameState


def fire_event(
    state: GameState,
    trigger: str,
    source: Card,
    target: Optional[Card] = None,
    effect_context: Optional[dict[str, Any]] = None,
) -> tuple[GameState, list[str]]:
    """Fire a trigger event on a source card and its carried artifacts.

    1. Collect triggered_effects from *source* matching *trigger*.
    2. Collect triggered_effects from every carried artifact of *source*
       matching *trigger*.
    3. Execute all matching specs via execute_effect_specs.

    Returns (updated_state, logs).
    """
    logs: list[str] = []
    target_card_id = target.instance_id if target is not None else None
    controller: Literal["p1", "p2"] = source.owner  # type: ignore[assignment]

    # --- Source card's own triggered effects ---
    specs = source.effects_for_trigger(trigger)
    if specs:
        state, spec_logs = execute_effect_specs(
            state,
            specs,
            controller,
            target_card_id=target_card_id,
            source_card_id=source.instance_id,
            effect_context=effect_context,
        )
        logs.extend(spec_logs)

    # --- Carried artifacts' triggered effects ---
    for artifact_id in list(source.carried_artifact_ids):
        artifact = state.get_card(artifact_id)
        if artifact is None or artifact.type != CardType.ARTIFACT:
            continue
        if artifact.bearer_id != source.instance_id:
            continue

        artifact_specs = artifact.effects_for_trigger(trigger)
        if not artifact_specs:
            continue

        state, spec_logs = execute_effect_specs(
            state,
            artifact_specs,
            controller,
            target_card_id=target_card_id,
            source_card_id=artifact.instance_id,
            effect_context=effect_context,
        )
        logs.extend(spec_logs)

    return state, logs

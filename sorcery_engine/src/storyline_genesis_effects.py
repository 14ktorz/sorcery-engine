"""
Genesis effects resolved from structured card data.

get_genesis_effects_for_card() is the single entry point used by the
storyline dispatcher.  It reads card.genesis_effects (populated at load
time from implemented_cards.json) — no text parsing, no regex.
"""

from __future__ import annotations

from effects import Effect, EffectType
from models import Card


_SPEC_TYPE_MAP: dict[str, EffectType] = {
    "draw_spell": EffectType.DRAW_SPELL,
    "draw_site":  EffectType.DRAW_SITE,
    "gain_life":  EffectType.GAIN_LIFE,
    "lose_life":  EffectType.LOSE_LIFE,
}


def get_genesis_effects_for_card(card: Card) -> list[Effect]:
    """
    Return structured Genesis effects from card.genesis_effects.

    Returns an empty list when the card has no genesis_effects declared.
    No text parsing occurs here.
    """
    results: list[Effect] = []
    for spec in card.genesis_effects:
        etype = _SPEC_TYPE_MAP.get(spec.get("type", ""))
        if etype is None:
            continue
        results.append(Effect(
            effect_type=etype,
            count=spec.get("count", 1),
            amount=spec.get("amount"),
            target_player=spec.get("target", "controller"),  # type: ignore[arg-type]
        ))
    return results

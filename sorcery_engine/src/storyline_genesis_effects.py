"""
Structured Genesis effects registry (partial migration).

Only a small subset is migrated on purpose.
"""

from __future__ import annotations

from effects import Effect, EffectType
from models import Card


# Cards migrated from temporary text-based Genesis resolution to structured effects.
MIGRATED_GENESIS_CARDS: set[str] = {
    "Land Surveyor",
    "Grain Sparrow",
}


_GENESIS_EFFECTS_BY_CARD_NAME: dict[str, list[Effect]] = {
    "Land Surveyor": [
        Effect(
            effect_type=EffectType.DRAW_SITE,
            count=1,
            target_player="controller",
        )
    ],
    "Grain Sparrow": [
        Effect(
            effect_type=EffectType.GAIN_LIFE,
            amount=2,
            target_player="controller",
        )
    ],
}


def get_genesis_effects_for_card(card: Card) -> list[Effect]:
    """
    Return structured Genesis effects for migrated cards only.
    """
    return list(_GENESIS_EFFECTS_BY_CARD_NAME.get(card.name, []))


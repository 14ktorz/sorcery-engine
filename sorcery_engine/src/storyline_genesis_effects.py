"""
Genesis effects resolved via the generic text parser.

get_genesis_effects_for_card() is the single entry point used by the
storyline dispatcher.  It delegates entirely to genesis_effect_parser so that
no card-name-specific logic lives here.
"""

from __future__ import annotations

from effects import Effect
from genesis_effect_parser import parse_genesis_effects
from models import Card


def get_genesis_effects_for_card(card: Card) -> list[Effect]:
    """
    Return structured Genesis effects by parsing the card's rules text.

    Returns an empty list when the effect text is not yet supported by the
    parser (the caller will fall back to resolve_genesis_temporary).
    """
    effects = parse_genesis_effects(card)
    return effects if effects is not None else []

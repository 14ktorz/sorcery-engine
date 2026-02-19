"""
Generic Genesis effect parser.

Parses "Genesis → <effect>" from card rules text and returns structured
Effect objects.  No card-name-specific logic — any card whose Genesis clause
matches a recognised pattern is handled automatically.

Pattern coverage:
  Draw a spell.       → Effect(DRAW_SPELL, count=1)
  Draw N spells.      → Effect(DRAW_SPELL, count=N)
  Draw a site.        → Effect(DRAW_SITE,  count=1)
  Gain N life.        → Effect(GAIN_LIFE,  amount=N)
  Lose N life.        → Effect(LOSE_LIFE,  amount=N)
"""

from __future__ import annotations

import re
from typing import Optional

from effects import Effect, EffectType
from models import Card

# Matches "Genesis → <clause>." — the → may be the Unicode arrow U+2192 or ASCII "->".
_GENESIS_CLAUSE_RE = re.compile(
    r"Genesis\s*(?:\u2192|->)\s*(.+?)\.",
    re.IGNORECASE,
)


def parse_genesis_effects(card: Card) -> Optional[list[Effect]]:
    """
    Extract Genesis effects from card rules text.

    Returns:
        list[Effect]  – if the Genesis clause is recognised.
        None          – if the card has no Genesis clause or the clause
                        pattern is not yet supported (caller should fall back
                        to a TODO log).
    """
    text = (card.text or "").strip()
    match = _GENESIS_CLAUSE_RE.search(text)
    if not match:
        return None

    clause = match.group(1).strip().lower()

    # "Draw a spell."
    if re.fullmatch(r"draw\s+a\s+spell", clause):
        return [Effect(effect_type=EffectType.DRAW_SPELL, count=1, target_player="controller")]

    # "Draw N spells."
    m = re.fullmatch(r"draw\s+(\d+)\s+spells?", clause)
    if m:
        return [Effect(effect_type=EffectType.DRAW_SPELL, count=int(m.group(1)), target_player="controller")]

    # "Draw a site."
    if re.fullmatch(r"draw\s+a\s+site", clause):
        return [Effect(effect_type=EffectType.DRAW_SITE, count=1, target_player="controller")]

    # "Gain N life."
    m = re.fullmatch(r"gain\s+(\d+)\s+life", clause)
    if m:
        return [Effect(effect_type=EffectType.GAIN_LIFE, amount=int(m.group(1)), target_player="controller")]

    # "Lose N life."
    m = re.fullmatch(r"los[et]\s+(\d+)\s+life", clause)
    if m:
        return [Effect(effect_type=EffectType.LOSE_LIFE, amount=int(m.group(1)), target_player="controller")]

    return None  # Pattern not yet supported

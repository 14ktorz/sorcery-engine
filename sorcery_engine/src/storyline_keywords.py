"""
Canonical keyword-gated storyline helpers.

card_has_canonical_keyword — validates that a card's rules text matches the
canonical database before any keyword-triggered effect fires.

resolve_genesis_temporary — fallback called only when the generic parser in
genesis_effect_parser.py does not recognise the Genesis clause.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from models import Card, GameState


_DEFAULT_DB_PATH = Path(__file__).parent.parent / "data" / "cards_database.json"


@lru_cache(maxsize=1)
def _canonical_rules_by_name() -> dict[str, set[str]]:
    with _DEFAULT_DB_PATH.open("r", encoding="utf-8") as db_file:
        cards_data = json.load(db_file).get("cards", [])

    by_name: dict[str, set[str]] = {}
    for db_card in cards_data:
        name = db_card.get("name")
        text = db_card.get("rulesText")
        if not name or not text:
            continue
        by_name.setdefault(name, set()).add(text.strip())
    return by_name


def card_has_canonical_keyword(card: Card, keyword: str) -> bool:
    canonical_texts = _canonical_rules_by_name().get(card.name, set())
    if not canonical_texts:
        return False

    card_text = (card.text or "").strip()
    if card_text:
        if card_text not in canonical_texts:
            return False
        return keyword.lower() in card_text.lower()

    return any(keyword.lower() in text.lower() for text in canonical_texts)


def _card_name_has_keyword(card_name: str, keyword: str) -> bool:
    canonical_texts = _canonical_rules_by_name().get(card_name, set())
    return any(keyword.lower() in text.lower() for text in canonical_texts)


def _matches_canonical_text(card: Card) -> bool:
    card_text = (card.text or "").strip()
    canonical_texts = _canonical_rules_by_name().get(card.name, set())
    return card_text in canonical_texts


def resolve_genesis_temporary(
    state: GameState,
    card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    """
    Fallback Genesis resolver.

    Reached only when the generic parser in genesis_effect_parser.py could not
    recognise the effect clause.  Two sub-cases:

    1. Card text does not match the canonical database → text mismatch warning.
    2. Card text is canonical but the clause pattern is unsupported → TODO log.
    """
    if not _card_name_has_keyword(card.name, "Genesis"):
        return state, []

    logs = [f"{card.name} Genesis trigger"]

    if not _matches_canonical_text(card):
        logs.append("  TEMPORARY: card text mismatch vs canonical database; Genesis not resolved.")
        return state, logs

    logs.append(
        "  TODO: Genesis effect not implemented - "
        "add the clause pattern to genesis_effect_parser.py."
    )
    return state, logs

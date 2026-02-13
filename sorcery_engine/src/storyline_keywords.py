"""
Canonical keyword-gated storyline helpers.

This module keeps the existing text-gated Genesis behavior intact while living
under a stable, non-variant module name.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from effects import Effect, EffectType, resolve_effect
from models import Card, GameState
from storyline_genesis_effects import MIGRATED_GENESIS_CARDS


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


def _draw_from_deck(
    state: GameState,
    player: str,
    deck_type: str,
    count: int,
) -> tuple[GameState, int]:
    before_hand = len(state.p1_zones.hand if player == "p1" else state.p2_zones.hand)
    effect_type = EffectType.DRAW_SITE if deck_type == "atlas" else EffectType.DRAW_SPELL
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=effect_type,
            count=count,
            target_player=player,
        ),
        player,
    )
    after_hand = len(state.p1_zones.hand if player == "p1" else state.p2_zones.hand)
    return state, max(0, after_hand - before_hand)


def _genesis_land_surveyor(
    state: GameState,
    _card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    state, drawn = _draw_from_deck(state, controller, "atlas", 1)
    if drawn > 0:
        return state, [f"  Drew {drawn} site card."]
    return state, ["  TODO: Atlas is empty while resolving Genesis draw-site effect."]


def _genesis_apprentice_wizard(
    state: GameState,
    _card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    state, drawn = _draw_from_deck(state, controller, "spellbook", 1)
    if drawn > 0:
        return state, [f"  Drew {drawn} spell card."]
    return state, ["  TODO: Spellbook is empty while resolving Genesis draw-spell effect."]


def _genesis_grandmaster_wizard(
    state: GameState,
    _card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    state, drawn = _draw_from_deck(state, controller, "spellbook", 3)
    if drawn == 3:
        return state, [f"  Drew {drawn} spell cards."]
    return state, [
        f"  TODO: Spellbook had only {drawn} card(s) for Genesis draw-three effect."
    ]


def _genesis_grain_sparrow(
    state: GameState,
    _card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    before = (state.p1_avatar if controller == "p1" else state.p2_avatar).life
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.GAIN_LIFE,
            amount=2,
            target_player=controller,
        ),
        controller,
    )
    after = (state.p1_avatar if controller == "p1" else state.p2_avatar).life
    gained = max(0, after - before)
    if gained == 0:
        return state, ["  No life gained (avatar is at Death's Door)."]
    return state, [f"  Gained {gained} life."]


def _genesis_lesser_blood_demon(
    state: GameState,
    _card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.LIFE_LOSS,
            amount=2,
            target_player=controller,
        ),
        controller,
    )
    return state, ["  Lost 2 life."]


# Name-based implementation mapping kept for current behavior compatibility.
_IMPLEMENTED_GENESIS_HANDLERS = {
    "Land Surveyor": _genesis_land_surveyor,
    "Apprentice Wizard": _genesis_apprentice_wizard,
    "Grandmaster Wizard": _genesis_grandmaster_wizard,
    "Grain Sparrow": _genesis_grain_sparrow,
    "Lesser Blood Demon": _genesis_lesser_blood_demon,
}


def resolve_genesis_temporary(
    state: GameState,
    card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    """Genesis resolver with current text-gated fallback behavior."""
    if not _card_name_has_keyword(card.name, "Genesis"):
        return state, []

    logs = [f"{card.name} Genesis trigger"]

    if card.name in MIGRATED_GENESIS_CARDS:
        logs.append("  TEMPORARY: migrated Genesis card should resolve via structured effects.")
        return state, logs

    # Safety check: relies on rules text parity with DB.
    if not card_has_canonical_keyword(card, "Genesis") or not _matches_canonical_text(card):
        logs.append("  TEMPORARY: card text mismatch vs canonical database; Genesis not resolved.")
        return state, logs

    handler = _IMPLEMENTED_GENESIS_HANDLERS.get(card.name)
    if handler is None:
        logs.append("  TODO: Genesis effect not implemented for this canonical card yet.")
        return state, logs

    new_state, effect_logs = handler(state, card, controller)
    logs.extend(effect_logs)
    return new_state, logs

"""
TEMPORARY Genesis resolution module.

Why temporary:
- Current dispatch still uses card text checks for safety validation.
- This is intentionally contained outside core storyline infrastructure.
- Replace with canonical ability IDs/data-driven effect mapping in future.

Rules for this module:
- Do not invent effects.
- Do not expand coverage in this pass.
- Keep unsupported Genesis cards as TODO/no-op.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from actions import apply_life_loss_to_avatar, can_avatar_gain_life
from models import Card, GameState
from state_consistency import move_card_from_deck_to_hand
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
) -> tuple[GameState, list[str]]:
    zones = state.p1_zones if player == "p1" else state.p2_zones
    deck = zones.atlas if deck_type == "atlas" else zones.spellbook

    drawn_names: list[str] = []
    for _ in range(count):
        if not deck:
            break
        card = deck[0]
        move_card_from_deck_to_hand(state, card, deck)
        state.register_card(card)
        drawn_names.append(card.name)

    return state, drawn_names


def _genesis_land_surveyor(
    state: GameState,
    _card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    state, drawn = _draw_from_deck(state, controller, "atlas", 1)
    if drawn:
        return state, [f"  Drew site: {drawn[0]}"]
    return state, ["  TODO: Atlas is empty while resolving Genesis draw-site effect."]


def _genesis_apprentice_wizard(
    state: GameState,
    _card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    state, drawn = _draw_from_deck(state, controller, "spellbook", 1)
    if drawn:
        return state, [f"  Drew spell: {drawn[0]}"]
    return state, ["  TODO: Spellbook is empty while resolving Genesis draw-spell effect."]


def _genesis_grandmaster_wizard(
    state: GameState,
    _card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    state, drawn = _draw_from_deck(state, controller, "spellbook", 3)
    if len(drawn) == 3:
        return state, [f"  Drew 3 spells: {', '.join(drawn)}"]
    return state, [
        f"  TODO: Spellbook had only {len(drawn)} card(s) for Genesis draw-three effect."
    ]


def _genesis_grain_sparrow(
    state: GameState,
    _card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    avatar = state.p1_avatar if controller == "p1" else state.p2_avatar
    if not can_avatar_gain_life(avatar):
        return state, ["  No life gained (avatar is at Death's Door)."]

    before = avatar.life
    avatar.life = min(avatar.max_life, avatar.life + 2)
    gained = avatar.life - before
    return state, [f"  Gained {gained} life."]


def _genesis_lesser_blood_demon(
    state: GameState,
    _card: Card,
    controller: str,
) -> tuple[GameState, list[str]]:
    state = apply_life_loss_to_avatar(state, controller, 2)
    return state, ["  Lost 2 life."]


# TEMPORARY dispatch table: name-based implementation mapping.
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
    """
    TEMPORARY Genesis resolver.
    """
    if not _card_name_has_keyword(card.name, "Genesis"):
        return state, []

    logs = [f"{card.name} Genesis trigger"]

    if card.name in MIGRATED_GENESIS_CARDS:
        logs.append("  TEMPORARY: migrated Genesis card should resolve via structured effects.")
        return state, logs

    # TEMPORARY safety check: relies on rules text parity with DB.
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

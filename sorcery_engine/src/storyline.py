"""
Storyline system for triggered card abilities.

Current scope (v1.0-alpha):
- Dispatch Genesis-on-enter events.
- Execute only a small, explicit whitelist of canonical Genesis effects.
- Leave all other Genesis cards as TODO (no invented behavior).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Callable

from actions import apply_life_loss_to_avatar, can_avatar_gain_life
from models import Card, GameState
from state_consistency import move_card_from_deck_to_hand


_DEFAULT_DB_PATH = Path(__file__).parent.parent / "data" / "cards_database.json"


class StorylineEventType(Enum):
    GENESIS_ON_ENTER = "genesis_on_enter"


@dataclass(frozen=True)
class StorylineEvent:
    event_type: StorylineEventType
    source_card_id: str
    controller: str


GenesisHandler = Callable[[GameState, Card, str], tuple[GameState, list[str]]]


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


@lru_cache(maxsize=4)
def _canonical_keyword_names(keyword: str) -> set[str]:
    keyword_names: set[str] = set()
    keyword_lower = keyword.lower()
    for name, rules_texts in _canonical_rules_by_name().items():
        if any(keyword_lower in text.lower() for text in rules_texts):
            keyword_names.add(name)
    return keyword_names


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


_IMPLEMENTED_GENESIS_HANDLERS: dict[tuple[str, str], GenesisHandler] = {
    ("Land Surveyor", "Genesis \u2192 Draw a site."): _genesis_land_surveyor,
    (
        "Apprentice Wizard",
        "Spellcaster\n\nGenesis \u2192 Draw a spell.",
    ): _genesis_apprentice_wizard,
    (
        "Grandmaster Wizard",
        "Spellcaster\n\nGenesis \u2192 Draw three spells.",
    ): _genesis_grandmaster_wizard,
    ("Grain Sparrow", "Airborne\n\nGenesis \u2192 Gain 2 life."): _genesis_grain_sparrow,
    ("Lesser Blood Demon", "Genesis \u2192 Lose 2 life."): _genesis_lesser_blood_demon,
}


def _dispatch_genesis(state: GameState, card: Card, controller: str) -> tuple[GameState, list[str]]:
    if not card_has_canonical_keyword(card, "Genesis"):
        return state, []

    logs = [f"{card.name} Genesis trigger"]
    if not _matches_canonical_text(card):
        logs.append("  TODO: Card text does not match canonical database entry.")
        return state, logs

    card_text = (card.text or "").strip()
    handler = _IMPLEMENTED_GENESIS_HANDLERS.get((card.name, card_text))
    if handler is None:
        logs.append("  TODO: Genesis effect not implemented for this canonical card yet.")
        return state, logs

    new_state, effect_logs = handler(state, card, controller)
    logs.extend(effect_logs)
    return new_state, logs


def resolve_storyline_event(state: GameState, event: StorylineEvent) -> tuple[GameState, list[str]]:
    source_card = state.get_card(event.source_card_id)
    if source_card is None:
        return state, [f"TODO: Storyline source card not found: {event.source_card_id}"]

    if event.event_type == StorylineEventType.GENESIS_ON_ENTER:
        return _dispatch_genesis(state, source_card, event.controller)

    return state, [f"TODO: Unsupported storyline event type: {event.event_type.value}"]

"""Tests for Village sites (1151-1154) and Foot Soldier token (9103).

Humble Village, Simple Village, Rustic Village, Common Village:
  - Site, Earth, Ordinary, Village subtype
  - Provides 1 Earth threshold
  - Genesis -> You may pay (1) to summon a Foot Soldier token here.

Foot Soldier:
  - Token minion, 1/1, Earth, Mortal subtype

Tests cover:
  1. Foot Soldier token loads with correct stats
  2. All four villages load with correct stats
  3. Genesis on_enter trigger configuration
  4. With mana: play_site enumerates pay and decline branches
  5. Without mana: play_site enumerates only decline
  6. On enter with mana: pays 1 mana and creates Foot Soldier token
  7. Foot Soldier token has correct stats (1/1, no keywords)
  8. Foot Soldier token is summoning-sick
  9. Edge case: p2 owns the site
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from models import (
    Card,
    CardType,
    GameState,
    Phase,
    Position,
    Rarity,
    SiteSquare,
    Thresholds,
)
from implemented_cards_loader import load_implemented_cards, _convert_card_data_to_instance
from triggers import has_on_enter_effects, check_and_trigger_on_enter
from action_enumeration import enumerate_legal_actions
from action_types import ActionType
from setup import create_initial_game_state


# ---------------------------------------------------------------------------
# Village data for parametrized tests
# ---------------------------------------------------------------------------

VILLAGES = [
    (1151, "Humble Village", "humble_village_genesis_foot_soldier"),
    (1152, "Simple Village", "simple_village_genesis_foot_soldier"),
    (1153, "Rustic Village", "rustic_village_genesis_foot_soldier"),
    (1154, "Common Village", "common_village_genesis_foot_soldier"),
]

VILLAGE_NAMES = [v[1] for v in VILLAGES]
VILLAGE_IDS = [v[2] for v in VILLAGES]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _create_test_avatar(owner):
    return Card(
        instance_id=f"{owner}_avatar_1", card_id=1, name="Test Avatar",
        type=CardType.AVATAR, owner=owner, rarity=Rarity.UNIQUE,
        slug="test-avatar", variant_id=1, cost=None, attack=3, defence=3,
    )


def _create_test_decks(owner):
    atlas = []
    for i in range(30):
        th = Thresholds(earth=1) if i % 2 == 0 else Thresholds(fire=1)
        atlas.append(Card(
            instance_id=f"{owner}_site_{i}", card_id=100 + i, name=f"Site_{i}",
            type=CardType.SITE, owner=owner, rarity=Rarity.ORDINARY,
            slug="test-site", variant_id=100 + i, thresholds=th,
        ))
    spellbook = []
    for i in range(60):
        spellbook.append(Card(
            instance_id=f"{owner}_minion_{i}", card_id=200 + i, name=f"Minion_{i}",
            type=CardType.MINION, owner=owner, rarity=Rarity.ORDINARY,
            slug="test-minion", variant_id=200 + i, cost=2, attack=2, defence=2,
            thresholds=Thresholds(earth=1),
        ))
    return atlas, spellbook


def _setup_main_phase_state():
    p1_atlas, p1_spellbook = _create_test_decks("p1")
    p2_atlas, p2_spellbook = _create_test_decks("p2")
    state = create_initial_game_state(
        p1_id="p1", p2_id="p2",
        p1_avatar_card=_create_test_avatar("p1"),
        p2_avatar_card=_create_test_avatar("p2"),
        p1_atlas=p1_atlas, p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
    )
    state.phase = Phase.MAIN
    state.active_player = "p1"
    return state


def _load_card(name: str, owner: str, iid: str | None = None) -> Card:
    data = load_implemented_cards()
    card_data = next(c for c in data["cards"] if c["name"] == name)
    instance_id = iid or f"{owner}_{name.lower().replace(' ', '_')}_1"
    return _convert_card_data_to_instance(card_data, owner, instance_id)


# ---------------------------------------------------------------------------
# 1. Foot Soldier token loads correctly
# ---------------------------------------------------------------------------

def test_foot_soldier_token_loads():
    card = _load_card("Foot Soldier", "p1")
    assert card.name == "Foot Soldier"
    assert card.type == CardType.MINION
    assert card.attack == 1
    assert card.defence == 1
    assert card.is_token is True
    assert card.rarity == Rarity.ORDINARY
    assert card.cost == 0
    assert len(card.keywords) == 0
    assert "Mortal" in card.sub_types


# ---------------------------------------------------------------------------
# 2. Village loading and stats (parametrized over all 4)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("card_id,name,effect_id", VILLAGES)
def test_village_loads(card_id, name, effect_id):
    card = _load_card(name, "p1")
    assert card.name == name
    assert card.type == CardType.SITE
    assert card.thresholds.earth == 1
    assert card.thresholds.fire == 0
    assert card.thresholds.air == 0
    assert card.thresholds.water == 0
    assert card.rarity == Rarity.ORDINARY
    assert "Village" in card.sub_types


# ---------------------------------------------------------------------------
# 3. Genesis trigger configuration (parametrized)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("card_id,name,effect_id", VILLAGES)
def test_village_has_genesis(card_id, name, effect_id):
    card = _load_card(name, "p1")
    assert has_on_enter_effects(card)
    specs = card.effects_for_trigger("on_enter")
    assert len(specs) == 1
    assert specs[0]["type"] == "optional_pay_mana"
    assert specs[0]["mana"] == 1
    assert specs[0]["id"] == effect_id
    inner = specs[0]["effects"]
    assert len(inner) == 1
    assert inner[0]["type"] == "create_token"
    assert inner[0]["token_name"] == "Foot Soldier"


# ---------------------------------------------------------------------------
# 4. Enumeration: pay and decline branches (test with Humble Village)
# ---------------------------------------------------------------------------

def test_play_site_enumerates_pay_and_decline_with_mana():
    """With mana, village creates two action branches per position: pay or decline."""
    state = _setup_main_phase_state()
    state.p1_mana = 1

    village = _load_card("Humble Village", "p1", "p1_humble_village_enum_1")
    state.p1_zones.hand.append(village)
    state.register_card(village)

    actions = enumerate_legal_actions(state, "p1")
    village_actions = [
        a for a in actions
        if a.type == ActionType.PLAY_SITE
        and a.source_card is not None
        and a.source_card.instance_id == village.instance_id
    ]
    assert len(village_actions) > 0

    by_pos: dict[Position, list] = {}
    for action in village_actions:
        by_pos.setdefault(action.target_position, []).append(action)

    for pos, pos_actions in by_pos.items():
        choice_values = [
            bool((a.metadata or {}).get("on_enter_optional_choices", {}).get("humble_village_genesis_foot_soldier"))
            for a in pos_actions
        ]
        assert sorted(choice_values) == [False, True]


def test_play_site_enumerates_only_decline_without_mana():
    """With 0 mana, village only has the decline option."""
    state = _setup_main_phase_state()
    state.p1_mana = 0

    village = _load_card("Humble Village", "p1", "p1_humble_village_enum_2")
    state.p1_zones.hand.append(village)
    state.register_card(village)

    actions = enumerate_legal_actions(state, "p1")
    village_actions = [
        a for a in actions
        if a.type == ActionType.PLAY_SITE
        and a.source_card is not None
        and a.source_card.instance_id == village.instance_id
    ]
    assert len(village_actions) > 0
    for action in village_actions:
        choices = (action.metadata or {}).get("on_enter_optional_choices", {})
        assert choices.get("humble_village_genesis_foot_soldier") is False


# ---------------------------------------------------------------------------
# 5. On enter: pays mana and creates Foot Soldier token
# ---------------------------------------------------------------------------

def test_on_enter_pays_mana_and_summons_foot_soldier():
    """Village genesis pays 1 mana and creates a Foot Soldier token at its position."""
    state = _setup_main_phase_state()
    pos = Position(2, 1)

    village = _load_card("Humble Village", "p1", "p1_humble_village_enter_1")
    state.register_card(village)
    state.board.place_site(pos, SiteSquare(position=pos, site=village, owner="p1"))
    state.p1_mana = 1

    state, _ = check_and_trigger_on_enter(state, village.instance_id, "p1")

    square = state.board.get_square(pos)
    soldier_ids = [uid for uid in square.units_on_surface if "foot_soldier" in uid]
    assert state.p1_mana == 0
    assert len(soldier_ids) == 1
    soldier = state.get_card(soldier_ids[0])
    assert soldier is not None
    assert soldier.name == "Foot Soldier"
    assert soldier.is_token is True


# ---------------------------------------------------------------------------
# 6. Foot Soldier token has correct stats when created
# ---------------------------------------------------------------------------

def test_foot_soldier_token_has_correct_stats():
    state = _setup_main_phase_state()
    pos = Position(2, 1)

    village = _load_card("Humble Village", "p1", "p1_humble_village_stats_1")
    state.register_card(village)
    state.board.place_site(pos, SiteSquare(position=pos, site=village, owner="p1"))
    state.p1_mana = 1

    state, _ = check_and_trigger_on_enter(state, village.instance_id, "p1")

    square = state.board.get_square(pos)
    soldier_ids = [uid for uid in square.units_on_surface if "foot_soldier" in uid]
    soldier = state.get_card(soldier_ids[0])
    assert soldier.attack == 1
    assert soldier.defence == 1
    assert len(soldier.keywords) == 0
    assert "Mortal" in soldier.sub_types


# ---------------------------------------------------------------------------
# 7. Foot Soldier token is summoning-sick
# ---------------------------------------------------------------------------

def test_foot_soldier_token_is_summoning_sick():
    state = _setup_main_phase_state()
    pos = Position(2, 1)

    village = _load_card("Humble Village", "p1", "p1_humble_village_sick_1")
    state.register_card(village)
    state.board.place_site(pos, SiteSquare(position=pos, site=village, owner="p1"))
    state.p1_mana = 1

    state, _ = check_and_trigger_on_enter(state, village.instance_id, "p1")

    square = state.board.get_square(pos)
    soldier_ids = [uid for uid in square.units_on_surface if "foot_soldier" in uid]
    soldier = state.get_card(soldier_ids[0])
    assert soldier.summoning_sick is True


# ---------------------------------------------------------------------------
# 8. Edge case: p2 owns the site
# ---------------------------------------------------------------------------

def test_foot_soldier_token_owned_by_controller():
    state = _setup_main_phase_state()
    state.active_player = "p2"
    pos = Position(3, 3)

    village = _load_card("Rustic Village", "p2", "p2_rustic_village_1")
    state.register_card(village)
    state.board.place_site(pos, SiteSquare(position=pos, site=village, owner="p2"))
    state.p2_mana = 1

    state, _ = check_and_trigger_on_enter(state, village.instance_id, "p2")

    square = state.board.get_square(pos)
    soldier_ids = [uid for uid in square.units_on_surface if "foot_soldier" in uid]
    assert len(soldier_ids) == 1
    soldier = state.get_card(soldier_ids[0])
    assert soldier.owner == "p2"

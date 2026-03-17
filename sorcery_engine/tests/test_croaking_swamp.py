"""Tests for Croaking Swamp (card_id 1147).

Croaking Swamp:
  - Site, Water, Ordinary
  - Provides 1 Water threshold
  - Genesis -> You may pay (1) to summon a Frog token here.

Tests cover:
  1. Card loading and stats
  2. Genesis on_enter trigger configuration
  3. With mana: play_site enumerates pay and decline branches
  4. Without mana: play_site enumerates only decline
  5. On enter with mana: pays 1 mana and creates Frog token
  6. Frog token has correct stats (0/1, Submerge keyword)
  7. Frog token is summoning-sick
  8. Edge case: p2 owns the site
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from models import (
    ActiveEffect,
    Avatar,
    Board,
    Card,
    CardType,
    GameState,
    Keyword,
    Phase,
    PlayerZones,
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
        th = Thresholds(water=1) if i % 2 == 0 else Thresholds(fire=1)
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
            thresholds=Thresholds(water=1),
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


def _load_croaking_swamp(owner: str, iid: str | None = None) -> Card:
    data = load_implemented_cards()
    card_data = next(c for c in data["cards"] if c["name"] == "Croaking Swamp")
    instance_id = iid or f"{owner}_croaking_swamp_1"
    return _convert_card_data_to_instance(card_data, owner, instance_id)


# ---------------------------------------------------------------------------
# 1. Card loading and stats
# ---------------------------------------------------------------------------

def test_croaking_swamp_loads():
    card = _load_croaking_swamp("p1")
    assert card.name == "Croaking Swamp"
    assert card.type == CardType.SITE
    assert card.thresholds.water == 1
    assert card.thresholds.fire == 0
    assert card.thresholds.air == 0
    assert card.thresholds.earth == 0
    assert card.rarity == Rarity.ORDINARY


def test_croaking_swamp_has_genesis():
    card = _load_croaking_swamp("p1")
    assert has_on_enter_effects(card)
    specs = card.effects_for_trigger("on_enter")
    assert len(specs) == 1
    assert specs[0]["type"] == "optional_pay_mana"
    assert specs[0]["mana"] == 1
    inner = specs[0]["effects"]
    assert len(inner) == 1
    assert inner[0]["type"] == "create_token"
    assert inner[0]["token_name"] == "Frog"


# ---------------------------------------------------------------------------
# 2. Enumeration: pay and decline branches
# ---------------------------------------------------------------------------

def test_play_site_enumerates_pay_and_decline_with_mana():
    """With mana, Croaking Swamp creates two action branches per position: pay or decline."""
    state = _setup_main_phase_state()
    state.p1_mana = 1

    swamp = _load_croaking_swamp("p1", "p1_croaking_swamp_enum_1")
    state.p1_zones.hand.append(swamp)
    state.register_card(swamp)

    actions = enumerate_legal_actions(state, "p1")
    swamp_actions = [
        a for a in actions
        if a.type == ActionType.PLAY_SITE
        and a.source_card is not None
        and a.source_card.instance_id == swamp.instance_id
    ]
    assert len(swamp_actions) > 0

    by_pos: dict[Position, list] = {}
    for action in swamp_actions:
        by_pos.setdefault(action.target_position, []).append(action)

    for pos, pos_actions in by_pos.items():
        choice_values = [
            bool((a.metadata or {}).get("on_enter_optional_choices", {}).get("croaking_swamp_genesis_frog"))
            for a in pos_actions
        ]
        assert sorted(choice_values) == [False, True]


def test_play_site_enumerates_only_decline_without_mana():
    """With 0 mana, Croaking Swamp only has the decline option."""
    state = _setup_main_phase_state()
    state.p1_mana = 0

    swamp = _load_croaking_swamp("p1", "p1_croaking_swamp_enum_2")
    state.p1_zones.hand.append(swamp)
    state.register_card(swamp)

    actions = enumerate_legal_actions(state, "p1")
    swamp_actions = [
        a for a in actions
        if a.type == ActionType.PLAY_SITE
        and a.source_card is not None
        and a.source_card.instance_id == swamp.instance_id
    ]
    assert len(swamp_actions) > 0
    for action in swamp_actions:
        choices = (action.metadata or {}).get("on_enter_optional_choices", {})
        assert choices.get("croaking_swamp_genesis_frog") is False


# ---------------------------------------------------------------------------
# 3. On enter: pays mana and creates Frog token
# ---------------------------------------------------------------------------

def test_on_enter_pays_mana_and_summons_frog():
    """Croaking Swamp genesis pays 1 mana and creates a Frog token at its position."""
    state = _setup_main_phase_state()
    pos = Position(2, 1)

    swamp = _load_croaking_swamp("p1", "p1_croaking_swamp_enter_1")
    state.register_card(swamp)
    state.board.place_site(pos, SiteSquare(position=pos, site=swamp, owner="p1"))
    state.p1_mana = 1

    state, _ = check_and_trigger_on_enter(state, swamp.instance_id, "p1")

    square = state.board.get_square(pos)
    frog_ids = [uid for uid in square.units_on_surface if "frog" in uid]
    assert state.p1_mana == 0
    assert len(frog_ids) == 1
    frog = state.get_card(frog_ids[0])
    assert frog is not None
    assert frog.name == "Frog"
    assert frog.is_token is True


def test_frog_token_has_correct_stats():
    state = _setup_main_phase_state()
    pos = Position(2, 1)

    swamp = _load_croaking_swamp("p1", "p1_croaking_swamp_stats_1")
    state.register_card(swamp)
    state.board.place_site(pos, SiteSquare(position=pos, site=swamp, owner="p1"))
    state.p1_mana = 1

    state, _ = check_and_trigger_on_enter(state, swamp.instance_id, "p1")

    square = state.board.get_square(pos)
    frog_ids = [uid for uid in square.units_on_surface if "frog" in uid]
    frog = state.get_card(frog_ids[0])
    assert frog.attack == 0
    assert frog.defence == 1
    assert Keyword.SUBMERGE in frog.keywords


def test_frog_token_is_summoning_sick():
    state = _setup_main_phase_state()
    pos = Position(2, 1)

    swamp = _load_croaking_swamp("p1", "p1_croaking_swamp_sick_1")
    state.register_card(swamp)
    state.board.place_site(pos, SiteSquare(position=pos, site=swamp, owner="p1"))
    state.p1_mana = 1

    state, _ = check_and_trigger_on_enter(state, swamp.instance_id, "p1")

    square = state.board.get_square(pos)
    frog_ids = [uid for uid in square.units_on_surface if "frog" in uid]
    frog = state.get_card(frog_ids[0])
    assert frog.summoning_sick is True


# ---------------------------------------------------------------------------
# 4. Edge case: p2 owns the site
# ---------------------------------------------------------------------------

def test_frog_token_owned_by_controller():
    state = _setup_main_phase_state()
    state.active_player = "p2"
    pos = Position(3, 3)

    swamp = _load_croaking_swamp("p2", "p2_croaking_swamp_1")
    state.register_card(swamp)
    state.board.place_site(pos, SiteSquare(position=pos, site=swamp, owner="p2"))
    state.p2_mana = 1

    state, _ = check_and_trigger_on_enter(state, swamp.instance_id, "p2")

    square = state.board.get_square(pos)
    frog_ids = [uid for uid in square.units_on_surface if "frog" in uid]
    assert len(frog_ids) == 1
    frog = state.get_card(frog_ids[0])
    assert frog.owner == "p2"

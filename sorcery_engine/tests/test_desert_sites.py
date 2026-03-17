"""Tests for Desert sites (1155-1158): Arid, Red, Remote, Vast Desert.

All four share the same ability:
  Genesis -> Deal 1 damage to each minion atop target nearby site.

Fire sites, fire_threshold 1, Ordinary rarity.

Tests cover:
  1. Card loads with correct stats (parametrized over all 4)
  2. Genesis trigger configuration
  3. Genesis deals 1 damage to each minion at chosen nearby site
  4. Multiple minions at target site all take 1 damage
  5. Minions at non-target nearby sites are unaffected
  6. 1 HP minion killed by desert genesis
  7. No minions at target site — no error
  8. Action enumeration produces one action per nearby target site
  9. No nearby sites — action has no target, genesis does nothing
  10. p2 can use desert genesis
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from models import (
    ActiveEffect,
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
# Desert data for parametrized tests
# ---------------------------------------------------------------------------

DESERTS = [
    (1155, "Arid Desert", "Desert"),
    (1156, "Red Desert", "Desert"),
    (1157, "Remote Desert", "Desert"),
    (1158, "Vast Desert", ""),
]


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
        atlas.append(Card(
            instance_id=f"{owner}_site_{i}", card_id=100 + i, name=f"Site_{i}",
            type=CardType.SITE, owner=owner, rarity=Rarity.ORDINARY,
            slug="test-site", variant_id=100 + i, thresholds=Thresholds(fire=1),
        ))
    spellbook = []
    for i in range(60):
        spellbook.append(Card(
            instance_id=f"{owner}_minion_{i}", card_id=200 + i, name=f"Minion_{i}",
            type=CardType.MINION, owner=owner, rarity=Rarity.ORDINARY,
            slug="test-minion", variant_id=200 + i, cost=2, attack=2, defence=2,
            thresholds=Thresholds(fire=1),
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


def _place_site(state: GameState, pos: Position, owner: str, thresholds: Thresholds) -> None:
    site = Card(
        instance_id=f"{owner}_site_{pos.x}_{pos.y}",
        card_id=9000 + (pos.x * 10) + pos.y,
        name="Test Site",
        type=CardType.SITE,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="test-site",
        variant_id=1,
        thresholds=thresholds,
    )
    state.register_card(site)
    square = SiteSquare(position=pos, site=site, owner=owner)
    state.board.squares[pos] = square
    threshold_meta = {k: getattr(thresholds, k) for k in ("air", "earth", "fire", "water") if getattr(thresholds, k, 0) > 0}
    if threshold_meta:
        site.active_effects.append(ActiveEffect(effect_type="provides_threshold", metadata=threshold_meta, expires_turn=None))


def _place_minion(state: GameState, pos: Position, owner: str, name: str = "TestMinion",
                  attack: int = 2, defence: int = 3, idx: int = 0) -> Card:
    minion = Card(
        instance_id=f"{owner}_{name.lower()}_{idx}",
        card_id=8000 + idx,
        name=name,
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="test-minion",
        variant_id=1,
        cost=2,
        attack=attack,
        defence=defence,
        thresholds=Thresholds(fire=1),
    )
    state.register_card(minion)
    square = state.board.get_square(pos)
    if square is not None:
        square.units_on_surface.append(minion.instance_id)
    return minion


# ---------------------------------------------------------------------------
# 1. Card loads with correct stats (parametrized)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("card_id,name,sub_types", DESERTS)
def test_desert_loads(card_id, name, sub_types):
    card = _load_card(name, "p1")
    assert card.name == name
    assert card.type == CardType.SITE
    assert card.thresholds.fire == 1
    assert card.thresholds.water == 0
    assert card.thresholds.air == 0
    assert card.thresholds.earth == 0
    assert card.rarity == Rarity.ORDINARY
    assert card.sub_types == sub_types


# ---------------------------------------------------------------------------
# 2. Genesis trigger configuration (parametrized)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("card_id,name,sub_types", DESERTS)
def test_desert_has_genesis(card_id, name, sub_types):
    card = _load_card(name, "p1")
    assert has_on_enter_effects(card)
    specs = card.effects_for_trigger("on_enter")
    assert len(specs) == 1
    assert specs[0]["type"] == "deal_damage_each"
    assert specs[0]["amount"] == 1
    assert specs[0]["scope"] == "target_site"
    assert specs[0]["target"] == "chosen_site"


# ---------------------------------------------------------------------------
# 3. Genesis deals 1 damage to minion at chosen nearby site
# ---------------------------------------------------------------------------

def test_genesis_deals_1_damage_to_target_site_minion():
    state = _setup_main_phase_state()
    desert_pos = Position(2, 2)
    target_pos = Position(3, 2)  # nearby

    # Place desert site
    desert = _load_card("Arid Desert", "p1", "p1_arid_desert_1")
    state.register_card(desert)
    state.board.place_site(desert_pos, SiteSquare(position=desert_pos, site=desert, owner="p1"))

    # Place a target site with a minion
    _place_site(state, target_pos, "p2", Thresholds(fire=1))
    minion = _place_minion(state, target_pos, "p2", idx=1)
    original_damage = minion.damage

    # Fire genesis with target_position
    effect_context = {"target_position": target_pos}
    state, logs = check_and_trigger_on_enter(state, desert.instance_id, "p1", effect_context=effect_context)

    assert minion.damage == original_damage + 1


# ---------------------------------------------------------------------------
# 4. Multiple minions at target site all take 1 damage
# ---------------------------------------------------------------------------

def test_genesis_damages_all_minions_at_target():
    state = _setup_main_phase_state()
    desert_pos = Position(2, 2)
    target_pos = Position(3, 2)

    desert = _load_card("Red Desert", "p1", "p1_red_desert_1")
    state.register_card(desert)
    state.board.place_site(desert_pos, SiteSquare(position=desert_pos, site=desert, owner="p1"))

    _place_site(state, target_pos, "p2", Thresholds(fire=1))
    m1 = _place_minion(state, target_pos, "p2", name="MinA", idx=1)
    m2 = _place_minion(state, target_pos, "p2", name="MinB", idx=2)
    m3 = _place_minion(state, target_pos, "p1", name="MinC", idx=3)  # allied minion also hit

    effect_context = {"target_position": target_pos}
    state, logs = check_and_trigger_on_enter(state, desert.instance_id, "p1", effect_context=effect_context)

    assert m1.damage == 1
    assert m2.damage == 1
    assert m3.damage == 1


# ---------------------------------------------------------------------------
# 5. Minions at non-target nearby sites are unaffected
# ---------------------------------------------------------------------------

def test_genesis_does_not_damage_non_target_site():
    state = _setup_main_phase_state()
    desert_pos = Position(2, 2)
    target_pos = Position(3, 2)
    other_pos = Position(1, 2)  # also nearby but not targeted

    desert = _load_card("Remote Desert", "p1", "p1_remote_desert_1")
    state.register_card(desert)
    state.board.place_site(desert_pos, SiteSquare(position=desert_pos, site=desert, owner="p1"))

    _place_site(state, target_pos, "p2", Thresholds(fire=1))
    target_minion = _place_minion(state, target_pos, "p2", idx=1)

    _place_site(state, other_pos, "p2", Thresholds(fire=1))
    other_minion = _place_minion(state, other_pos, "p2", idx=2)

    effect_context = {"target_position": target_pos}
    state, logs = check_and_trigger_on_enter(state, desert.instance_id, "p1", effect_context=effect_context)

    assert target_minion.damage == 1
    assert other_minion.damage == 0


# ---------------------------------------------------------------------------
# 6. 1 HP minion killed by desert genesis
# ---------------------------------------------------------------------------

def test_genesis_kills_1hp_minion():
    state = _setup_main_phase_state()
    desert_pos = Position(2, 2)
    target_pos = Position(3, 2)

    desert = _load_card("Vast Desert", "p1", "p1_vast_desert_1")
    state.register_card(desert)
    state.board.place_site(desert_pos, SiteSquare(position=desert_pos, site=desert, owner="p1"))

    _place_site(state, target_pos, "p2", Thresholds(fire=1))
    weak = _place_minion(state, target_pos, "p2", name="Weakling", attack=1, defence=1, idx=1)

    effect_context = {"target_position": target_pos}
    state, logs = check_and_trigger_on_enter(state, desert.instance_id, "p1", effect_context=effect_context)

    # Minion should be destroyed (removed from board)
    square = state.board.get_square(target_pos)
    assert weak.instance_id not in square.units_on_surface


# ---------------------------------------------------------------------------
# 7. No minions at target site — no error
# ---------------------------------------------------------------------------

def test_genesis_no_minions_at_target_is_fine():
    state = _setup_main_phase_state()
    desert_pos = Position(2, 2)
    target_pos = Position(3, 2)

    desert = _load_card("Arid Desert", "p1", "p1_arid_desert_2")
    state.register_card(desert)
    state.board.place_site(desert_pos, SiteSquare(position=desert_pos, site=desert, owner="p1"))

    _place_site(state, target_pos, "p2", Thresholds(fire=1))
    # No minions placed at target_pos

    effect_context = {"target_position": target_pos}
    state, logs = check_and_trigger_on_enter(state, desert.instance_id, "p1", effect_context=effect_context)
    # No error, just 0 units damaged
    assert any("0 units" in line or "DEAL_DAMAGE_EACH" in line for line in logs)


# ---------------------------------------------------------------------------
# 8. Action enumeration: one action per nearby target site
# ---------------------------------------------------------------------------

def test_enumeration_produces_actions_per_nearby_site():
    state = _setup_main_phase_state()
    state.p1_mana = 0

    # Place two existing sites for p1 so there are adjacent voids
    site_pos1 = Position(2, 1)
    site_pos2 = Position(3, 1)
    _place_site(state, site_pos1, "p1", Thresholds(fire=1))
    _place_site(state, site_pos2, "p1", Thresholds(fire=1))

    # Put a desert in hand
    desert = _load_card("Arid Desert", "p1", "p1_arid_desert_enum_1")
    state.p1_zones.hand.append(desert)
    state.register_card(desert)

    actions = enumerate_legal_actions(state, "p1")
    desert_actions = [
        a for a in actions
        if a.type == ActionType.PLAY_SITE
        and a.source_card is not None
        and a.source_card.instance_id == desert.instance_id
    ]
    assert len(desert_actions) > 0

    # For each placement position, check that there's one action per nearby site
    by_placement: dict[Position, list] = {}
    for a in desert_actions:
        by_placement.setdefault(a.target_position, []).append(a)

    for placement_pos, pos_actions in by_placement.items():
        # Count how many nearby sites exist for this placement position
        nearby_sites = 0
        for pos, sq in state.board.squares.items():
            if sq is not None and pos != placement_pos and placement_pos.is_nearby(pos):
                nearby_sites += 1

        if nearby_sites > 0:
            # Each action should have a target position in metadata
            for a in pos_actions:
                assert a.metadata is not None
                assert "on_enter_target_position" in a.metadata
            # Number of actions should equal number of nearby sites
            assert len(pos_actions) == nearby_sites
        else:
            # No nearby sites — one action with no target
            assert len(pos_actions) == 1


# ---------------------------------------------------------------------------
# 9. No nearby sites — genesis does nothing (no target)
# ---------------------------------------------------------------------------

def test_genesis_no_nearby_sites_does_nothing():
    state = _setup_main_phase_state()
    desert_pos = Position(2, 2)

    desert = _load_card("Arid Desert", "p1", "p1_arid_desert_3")
    state.register_card(desert)
    state.board.place_site(desert_pos, SiteSquare(position=desert_pos, site=desert, owner="p1"))

    # No nearby sites, no effect_context target
    state, logs = check_and_trigger_on_enter(state, desert.instance_id, "p1")
    # Should not error — just logs missing target_position
    assert any("missing target_position" in line or "target_site" in line for line in logs)


# ---------------------------------------------------------------------------
# 10. p2 can use desert genesis
# ---------------------------------------------------------------------------

def test_p2_desert_genesis():
    state = _setup_main_phase_state()
    state.active_player = "p2"
    desert_pos = Position(3, 3)
    target_pos = Position(2, 3)

    desert = _load_card("Red Desert", "p2", "p2_red_desert_1")
    state.register_card(desert)
    state.board.place_site(desert_pos, SiteSquare(position=desert_pos, site=desert, owner="p2"))

    _place_site(state, target_pos, "p1", Thresholds(fire=1))
    minion = _place_minion(state, target_pos, "p1", idx=1)

    effect_context = {"target_position": target_pos}
    state, logs = check_and_trigger_on_enter(state, desert.instance_id, "p2", effect_context=effect_context)

    assert minion.damage == 1

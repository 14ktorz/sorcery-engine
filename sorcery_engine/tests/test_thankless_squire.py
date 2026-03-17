"""Tests for Thankless Squire — Lance, Lance, Lance, Immobile."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from action_enumeration import enumerate_legal_actions_with_pass
from actions import cast_minion, resolve_attack_unit
from implemented_cards_loader import _convert_card_data_to_instance, load_implemented_cards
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


def _make_state() -> GameState:
    p1_avatar = Card(
        instance_id="p1_avatar",
        card_id=1,
        name="P1 Avatar",
        type=CardType.AVATAR,
        owner="p1",
        rarity=Rarity.UNIQUE,
        slug="p1-avatar",
        variant_id=1,
    )
    p2_avatar = Card(
        instance_id="p2_avatar",
        card_id=2,
        name="P2 Avatar",
        type=CardType.AVATAR,
        owner="p2",
        rarity=Rarity.UNIQUE,
        slug="p2-avatar",
        variant_id=1,
    )

    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=Avatar(card=p1_avatar, life=20, max_life=20),
        p2_avatar=Avatar(card=p2_avatar, life=20, max_life=20),
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        phase=Phase.MAIN,
        p1_mana=10,
    )
    state.register_card(p1_avatar)
    state.register_card(p2_avatar)
    return state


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

    threshold_meta = {
        k: getattr(thresholds, k)
        for k in ("air", "earth", "fire", "water")
        if getattr(thresholds, k, 0) > 0
    }
    if threshold_meta:
        site.active_effects.append(
            ActiveEffect(effect_type="provides_threshold", metadata=threshold_meta, expires_turn=None)
        )


def _load_impl_card(name: str, owner: str, instance_id: str) -> Card:
    data = load_implemented_cards()
    card_data = next((c for c in data["cards"] if c["name"] == name), None)
    assert card_data is not None, f"{name} missing from implemented cards"
    return _convert_card_data_to_instance(card_data, owner, instance_id)


def _make_minion(owner: str, iid: str, attack: int, defence: int) -> Card:
    return Card(
        instance_id=iid,
        card_id=9900,
        name=iid,
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=iid,
        variant_id=1,
        attack=attack,
        defence=defence,
        summoning_sick=False,
    )


# ── Card loading tests ─────────────────────────────────────────────

def test_thankless_squire_loads_correctly():
    """Thankless Squire loads with correct stats, Lance + Immobile keywords."""
    card = _load_impl_card("Thankless Squire", "p1", "p1_squire_1")
    assert card.name == "Thankless Squire"
    assert card.type == CardType.MINION
    assert card.attack == 1
    assert card.defence == 1
    assert card.cost == 5
    assert card.thresholds.earth == 2
    assert Keyword.LANCE in card.keywords
    assert Keyword.IMMOBILE in card.keywords


def test_thankless_squire_has_on_enter_lance_trigger():
    """Thankless Squire has an on_enter trigger to create 3 Lance tokens."""
    card = _load_impl_card("Thankless Squire", "p1", "p1_squire_1")
    on_enter = [te for te in card.triggered_effects if te["trigger"] == "on_enter"]
    assert len(on_enter) == 1
    effects = on_enter[0]["effects"]
    lance_effects = [e for e in effects if e.get("type") == "create_token" and e.get("token_name") == "Lance"]
    assert len(lance_effects) == 1
    assert lance_effects[0].get("count") == 3


# ── Genesis: 3 Lance tokens on enter ──────────────────────────────

def test_thankless_squire_enters_with_three_lances():
    """When cast, Thankless Squire should enter carrying 3 Lance tokens."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=2))

    squire = _load_impl_card("Thankless Squire", "p1", "p1_squire_1")
    state.p1_zones.hand.append(squire)
    state.register_card(squire)

    state, result = cast_minion(state, squire, pos, "p1")
    assert result.valid, result.error

    unit = state.get_card("p1_squire_1")
    assert unit is not None
    assert len(unit.carried_artifact_ids) == 3

    for lance_id in unit.carried_artifact_ids:
        lance = state.get_card(lance_id)
        assert lance is not None
        assert lance.name == "Lance"
        assert lance.is_token is True
        assert lance.bearer_id == "p1_squire_1"


def test_thankless_squire_has_strike_first_from_lance():
    """Thankless Squire should have STRIKE_FIRST granted by Lance bearer effect."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=2))

    squire = _load_impl_card("Thankless Squire", "p1", "p1_squire_1")
    state.p1_zones.hand.append(squire)
    state.register_card(squire)

    state, result = cast_minion(state, squire, pos, "p1")
    assert result.valid, result.error

    unit = state.get_card("p1_squire_1")
    assert Keyword.STRIKE_FIRST in unit.keywords


# ── Immobile: cannot move ─────────────────────────────────────────

def test_thankless_squire_cannot_move():
    """Immobile squire should have no move actions enumerated."""
    state = _make_state()
    pos = Position(2, 1)
    adj_pos = Position(3, 1)
    _place_site(state, pos, "p1", Thresholds(earth=2))
    _place_site(state, adj_pos, "p1", Thresholds(earth=1))

    squire = _load_impl_card("Thankless Squire", "p1", "p1_squire_1")
    state.p1_zones.hand.append(squire)
    state.register_card(squire)

    state, result = cast_minion(state, squire, pos, "p1")
    assert result.valid, result.error

    unit = state.get_card("p1_squire_1")
    unit.summoning_sick = False

    actions = enumerate_legal_actions_with_pass(state, "p1")
    squire_moves = [
        a for a in actions
        if a.source_id == "p1_squire_1"
        and a.metadata.get("move_to") is not None
    ]
    assert len(squire_moves) == 0, "Immobile unit should have no move actions"


def test_thankless_squire_can_attack_from_current_position():
    """Immobile squire can still attack enemies at its location."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=2))

    squire = _load_impl_card("Thankless Squire", "p1", "p1_squire_1")
    state.p1_zones.hand.append(squire)
    state.register_card(squire)

    state, result = cast_minion(state, squire, pos, "p1")
    assert result.valid, result.error

    unit = state.get_card("p1_squire_1")
    unit.summoning_sick = False

    enemy = _make_minion("p2", "p2_enemy", attack=1, defence=10)
    state.register_card(enemy)
    state.board.squares[pos].units_on_surface.append(enemy.instance_id)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    squire_attacks = [
        a for a in actions
        if a.source_id == "p1_squire_1"
        and a.metadata.get("attack_target_id") == "p2_enemy"
    ]
    assert len(squire_attacks) > 0, "Immobile unit should still be able to attack at its location"


# ── Combat: 3 Lances fire for +3 damage ──────────────────────────

def test_thankless_squire_three_lances_add_three_damage():
    """All 3 Lances fire on strike: 1 (base) + 3 (lances) = 4 total damage."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=2))

    squire = _load_impl_card("Thankless Squire", "p1", "p1_squire_1")
    state.p1_zones.hand.append(squire)
    state.register_card(squire)

    state, result = cast_minion(state, squire, pos, "p1")
    assert result.valid, result.error

    unit = state.get_card("p1_squire_1")
    unit.summoning_sick = False
    lance_ids = list(unit.carried_artifact_ids)
    assert len(lance_ids) == 3

    enemy = _make_minion("p2", "p2_target", attack=0, defence=10)
    state.register_card(enemy)
    state.board.squares[pos].units_on_surface.append(enemy.instance_id)

    state, atk_result = resolve_attack_unit(state, "p1_squire_1", "p2_target", "p1")
    assert atk_result.valid, atk_result.error

    # All 3 lances should be destroyed
    for lid in lance_ids:
        assert state.get_card(lid) is None, f"Lance {lid} should be destroyed after striking"

    unit = state.get_card("p1_squire_1")
    assert unit.carried_artifact_ids == []

    # Enemy took 1 (base) + 3 (lances) = 4 damage
    enemy = state.get_card("p2_target")
    assert enemy.damage == 4


def test_thankless_squire_base_stats_after_lances_consumed():
    """After all Lances are consumed in combat, squire is a 1/1."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=2))

    squire = _load_impl_card("Thankless Squire", "p1", "p1_squire_1")
    state.p1_zones.hand.append(squire)
    state.register_card(squire)

    state, result = cast_minion(state, squire, pos, "p1")
    assert result.valid, result.error

    unit = state.get_card("p1_squire_1")
    unit.summoning_sick = False

    # Fight a weak enemy so squire survives (strike first kills enemy before retaliation)
    enemy = _make_minion("p2", "p2_weak", attack=0, defence=3)
    state.register_card(enemy)
    state.board.squares[pos].units_on_surface.append(enemy.instance_id)

    state, atk_result = resolve_attack_unit(state, "p1_squire_1", "p2_weak", "p1")
    assert atk_result.valid, atk_result.error

    unit = state.get_card("p1_squire_1")
    assert unit is not None, "Squire should survive fighting a 0-attack enemy"
    assert unit.carried_artifact_ids == []
    assert unit.attack == 1
    assert unit.defence == 1


# ── Mana / threshold requirement ──────────────────────────────────

def test_thankless_squire_requires_5_mana_and_earth_threshold():
    """Cannot cast Thankless Squire without 5 mana or 2 Earth threshold."""
    state = _make_state()
    pos = Position(2, 1)

    # Only 1 Earth threshold — should fail
    _place_site(state, pos, "p1", Thresholds(earth=1))

    squire = _load_impl_card("Thankless Squire", "p1", "p1_squire_1")
    state.p1_zones.hand.append(squire)
    state.register_card(squire)

    state.p1_mana = 5
    state, result = cast_minion(state, squire, pos, "p1")
    assert not result.valid, "Should fail with insufficient Earth threshold"

    # Now with enough threshold but not enough mana
    state2 = _make_state()
    _place_site(state2, pos, "p1", Thresholds(earth=2))
    squire2 = _load_impl_card("Thankless Squire", "p1", "p1_squire_2")
    state2.p1_zones.hand.append(squire2)
    state2.register_card(squire2)
    state2.p1_mana = 4

    state2, result2 = cast_minion(state2, squire2, pos, "p1")
    assert not result2.valid, "Should fail with insufficient mana"

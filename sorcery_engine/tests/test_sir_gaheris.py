"""Tests for Sir Gaheris — Lance keyword + untaps at end of your turn."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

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
from triggers import trigger_on_end_of_turn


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

def test_sir_gaheris_loads_correctly():
    """Sir Gaheris loads with correct stats, Lance keyword, and triggered effects."""
    card = _load_impl_card("Sir Gaheris", "p1", "p1_gaheris_1")
    assert card.name == "Sir Gaheris"
    assert card.type == CardType.MINION
    assert card.attack == 3
    assert card.defence == 5
    assert card.cost == 4
    assert card.thresholds.fire == 1
    assert card.thresholds.water == 2
    assert Keyword.LANCE in card.keywords


def test_sir_gaheris_has_on_enter_lance_trigger():
    """Sir Gaheris has an on_enter trigger to create a Lance token."""
    card = _load_impl_card("Sir Gaheris", "p1", "p1_gaheris_1")
    on_enter = [te for te in card.triggered_effects if te["trigger"] == "on_enter"]
    assert len(on_enter) == 1
    effects = on_enter[0]["effects"]
    assert any(e.get("type") == "create_token" and e.get("token_name") == "Lance" for e in effects)


def test_sir_gaheris_has_on_end_of_turn_untap_trigger():
    """Sir Gaheris has an on_end_of_turn trigger to untap self."""
    card = _load_impl_card("Sir Gaheris", "p1", "p1_gaheris_1")
    on_eot = [te for te in card.triggered_effects if te["trigger"] == "on_end_of_turn"]
    assert len(on_eot) == 1
    effects = on_eot[0]["effects"]
    assert any(e.get("type") == "untap_card" and e.get("target") == "self" for e in effects)


# ── Lance on enter tests ───────────────────────────────────────────

def test_sir_gaheris_enters_with_lance():
    """When cast, Sir Gaheris should enter carrying a Lance token."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(fire=1, water=2))

    gaheris = _load_impl_card("Sir Gaheris", "p1", "p1_gaheris_1")
    state.p1_zones.hand.append(gaheris)
    state.register_card(gaheris)

    state, result = cast_minion(state, gaheris, pos, "p1")
    assert result.valid, result.error

    unit = state.get_card("p1_gaheris_1")
    assert unit is not None
    assert len(unit.carried_artifact_ids) == 1

    lance_id = unit.carried_artifact_ids[0]
    lance = state.get_card(lance_id)
    assert lance is not None
    assert lance.name == "Lance"
    assert lance.is_token is True
    assert lance.bearer_id == "p1_gaheris_1"


# ── End-of-turn untap tests ───────────────────────────────────────

def test_sir_gaheris_untaps_at_end_of_turn():
    """Sir Gaheris untaps at the end of his owner's turn."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(fire=1, water=2))

    gaheris = _load_impl_card("Sir Gaheris", "p1", "p1_gaheris_1")
    state.p1_zones.hand.append(gaheris)
    state.register_card(gaheris)

    state, result = cast_minion(state, gaheris, pos, "p1")
    assert result.valid, result.error

    # Manually tap Sir Gaheris (simulating he attacked or used an ability)
    unit = state.get_card("p1_gaheris_1")
    unit.tapped = True
    assert unit.tapped is True

    # Trigger end of turn for p1
    state, logs = trigger_on_end_of_turn(state, "p1")

    unit = state.get_card("p1_gaheris_1")
    assert unit.tapped is False, "Sir Gaheris should untap at end of owner's turn"


def test_sir_gaheris_does_not_untap_on_opponent_turn():
    """Sir Gaheris should NOT untap at end of opponent's turn."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(fire=1, water=2))

    gaheris = _load_impl_card("Sir Gaheris", "p1", "p1_gaheris_1")
    state.p1_zones.hand.append(gaheris)
    state.register_card(gaheris)

    state, result = cast_minion(state, gaheris, pos, "p1")
    assert result.valid, result.error

    unit = state.get_card("p1_gaheris_1")
    unit.tapped = True

    # Trigger end of turn for p2 (opponent)
    state, logs = trigger_on_end_of_turn(state, "p2")

    unit = state.get_card("p1_gaheris_1")
    assert unit.tapped is True, "Sir Gaheris should stay tapped during opponent's end of turn"


def test_sir_gaheris_untaps_after_attacking():
    """Sir Gaheris can attack, get tapped, and untap at end of turn."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(fire=1, water=2))

    gaheris = _load_impl_card("Sir Gaheris", "p1", "p1_gaheris_1")
    state.p1_zones.hand.append(gaheris)
    state.register_card(gaheris)
    state, result = cast_minion(state, gaheris, pos, "p1")
    assert result.valid, result.error

    # Remove summoning sickness so he can attack
    unit = state.get_card("p1_gaheris_1")
    unit.summoning_sick = False

    # Place an enemy minion to attack
    enemy = _make_minion("p2", "p2_enemy", attack=1, defence=2)
    state.register_card(enemy)
    state.board.squares[pos].units_on_surface.append(enemy.instance_id)

    # Attack the enemy
    state, atk_result = resolve_attack_unit(state, "p1_gaheris_1", "p2_enemy", "p1")
    assert atk_result.valid, atk_result.error

    # After attacking, Gaheris should be tapped
    unit = state.get_card("p1_gaheris_1")
    assert unit.tapped is True

    # End of turn: should untap
    state, logs = trigger_on_end_of_turn(state, "p1")

    unit = state.get_card("p1_gaheris_1")
    assert unit.tapped is False, "Sir Gaheris should untap after attacking at end of turn"


def test_sir_gaheris_already_untapped_stays_untapped():
    """If Sir Gaheris is already untapped at end of turn, nothing bad happens."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(fire=1, water=2))

    gaheris = _load_impl_card("Sir Gaheris", "p1", "p1_gaheris_1")
    state.p1_zones.hand.append(gaheris)
    state.register_card(gaheris)
    state, result = cast_minion(state, gaheris, pos, "p1")
    assert result.valid, result.error

    unit = state.get_card("p1_gaheris_1")
    unit.tapped = False

    # End of turn should not error
    state, logs = trigger_on_end_of_turn(state, "p1")

    unit = state.get_card("p1_gaheris_1")
    assert unit.tapped is False


def test_sir_gaheris_lance_breaks_after_unit_strike():
    """Sir Gaheris's Lance should break after striking a unit (inherited Lance behavior)."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(fire=1, water=2))

    gaheris = _load_impl_card("Sir Gaheris", "p1", "p1_gaheris_1")
    state.p1_zones.hand.append(gaheris)
    state.register_card(gaheris)
    state, result = cast_minion(state, gaheris, pos, "p1")
    assert result.valid, result.error

    unit = state.get_card("p1_gaheris_1")
    unit.summoning_sick = False
    assert len(unit.carried_artifact_ids) == 1
    lance_id = unit.carried_artifact_ids[0]

    # Place enemy
    enemy = _make_minion("p2", "p2_target", attack=1, defence=10)
    state.register_card(enemy)
    state.board.squares[pos].units_on_surface.append(enemy.instance_id)

    # Attack — Lance should grant +1 damage and strike first, then break
    state, atk_result = resolve_attack_unit(state, "p1_gaheris_1", "p2_target", "p1")
    assert atk_result.valid, atk_result.error

    # Lance should be destroyed
    assert state.get_card(lance_id) is None
    unit = state.get_card("p1_gaheris_1")
    assert unit.carried_artifact_ids == []

    # Enemy took 3 (base) + 1 (lance) = 4 damage
    enemy = state.get_card("p2_target")
    assert enemy.damage == 4

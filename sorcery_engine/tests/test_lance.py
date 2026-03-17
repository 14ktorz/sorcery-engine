"""Tests for Lance token behavior and Lance keyword pilot card (Blue Knight)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from actions import cast_minion, resolve_attack_site, resolve_attack_unit
from effects import Effect, EffectType, resolve_effect
from implemented_cards_loader import _convert_card_data_to_instance, create_token_card, load_implemented_cards
from models import (
    ActiveEffect,
    Avatar,
    Board,
    Card,
    CardType,
    GameState,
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
        owner=owner,  # type: ignore[arg-type]
        rarity=Rarity.ORDINARY,
        slug="test-site",
        variant_id=1,
        thresholds=thresholds,
    )
    state.register_card(site)
    square = SiteSquare(position=pos, site=site, owner=owner)  # type: ignore[arg-type]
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
        owner=owner,  # type: ignore[arg-type]
        rarity=Rarity.ORDINARY,
        slug=iid,
        variant_id=1,
        attack=attack,
        defence=defence,
        summoning_sick=False,
    )


def _attach_lance_to_unit(
    state: GameState,
    unit_id: str,
    lance_id: str,
    owner: str,
    pos: Position,
) -> GameState:
    lance = create_token_card("Lance", owner, lance_id)
    state.register_card(lance)
    state.board.squares[pos].artifacts_on_surface.append(lance_id)
    state, logs = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            source_card_id=unit_id,
            target_card_id=lance_id,
            metadata={"track_turn": False},
        ),
        owner,  # type: ignore[arg-type]
    )
    assert not any("not found" in line.lower() for line in logs)
    return state


def test_create_token_card_lance():
    lance = create_token_card("Lance", "p1", "p1_lance_token_1")
    assert lance.is_token is True
    assert lance.type == CardType.ARTIFACT
    assert lance.sub_types == "Weapon"
    assert lance.bearer_effects == [{"type": "keyword_grant", "keyword": "strike_first"}]
    assert lance.effects_for_trigger("on_strike_unit") == [
        {"type": "modify_strike_damage", "amount": 1},
        {"type": "destroy_card", "target": "self"},
    ]


def test_blue_knight_enters_with_attached_lance():
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(water=1, air=1))

    blue_knight = _load_impl_card("Blue Knight", "p1", "p1_blue_knight_1")
    state.p1_zones.hand.append(blue_knight)
    state.register_card(blue_knight)

    state, result = cast_minion(state, blue_knight, pos, "p1")
    assert result.valid, result.error

    unit_after = state.get_card(blue_knight.instance_id)
    assert unit_after is not None
    assert len(unit_after.carried_artifact_ids) == 1

    lance_id = unit_after.carried_artifact_ids[0]
    lance = state.get_card(lance_id)
    assert lance is not None
    assert lance.name == "Lance"
    assert lance.is_token is True
    assert lance.bearer_id == blue_knight.instance_id

    square = state.board.get_square(pos)
    assert lance_id not in square.artifacts_on_surface


def test_lance_adds_damage_and_strike_first_then_breaks():
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds())

    attacker = _make_minion("p1", "p1_lancer", attack=2, defence=2)
    defender = _make_minion("p2", "p2_guard", attack=2, defence=2)
    state.register_card(attacker)
    state.register_card(defender)
    state.board.squares[pos].units_on_surface.extend([attacker.instance_id, defender.instance_id])

    state = _attach_lance_to_unit(state, attacker.instance_id, "p1_lance_token_1", "p1", pos)

    state, result = resolve_attack_unit(state, attacker.instance_id, defender.instance_id, "p1")
    assert result.valid, result.error

    square = state.board.get_square(pos)
    assert defender.instance_id not in square.units_on_surface
    assert attacker.instance_id in square.units_on_surface
    assert state.get_card(attacker.instance_id).damage == 0

    assert state.get_card("p1_lance_token_1") is None
    assert state.get_card(attacker.instance_id).carried_artifact_ids == []


def test_multiple_lances_stack_damage_and_all_break():
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds())

    attacker = _make_minion("p1", "p1_multi_lancer", attack=1, defence=5)
    defender = _make_minion("p2", "p2_target", attack=0, defence=3)
    state.register_card(attacker)
    state.register_card(defender)
    state.board.squares[pos].units_on_surface.extend([attacker.instance_id, defender.instance_id])

    state = _attach_lance_to_unit(state, attacker.instance_id, "p1_lance_token_1", "p1", pos)
    state = _attach_lance_to_unit(state, attacker.instance_id, "p1_lance_token_2", "p1", pos)
    assert len(state.get_card(attacker.instance_id).carried_artifact_ids) == 2

    state, result = resolve_attack_unit(state, attacker.instance_id, defender.instance_id, "p1")
    assert result.valid, result.error

    square = state.board.get_square(pos)
    assert defender.instance_id not in square.units_on_surface
    assert attacker.instance_id in square.units_on_surface

    assert state.get_card("p1_lance_token_1") is None
    assert state.get_card("p1_lance_token_2") is None
    assert state.get_card(attacker.instance_id).carried_artifact_ids == []


def test_lance_does_not_bonus_or_break_on_site_attack():
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p2", Thresholds())

    attacker = _make_minion("p1", "p1_site_attacker", attack=2, defence=3)
    state.register_card(attacker)
    state.board.squares[pos].units_on_surface.append(attacker.instance_id)

    state = _attach_lance_to_unit(state, attacker.instance_id, "p1_lance_token_1", "p1", pos)
    p2_life_before = state.p2_avatar.life

    state, result = resolve_attack_site(state, attacker.instance_id, pos, "p1")
    assert result.valid, result.error

    assert state.p2_avatar.life == p2_life_before - 2
    assert state.get_card("p1_lance_token_1") is not None
    assert "p1_lance_token_1" in state.get_card(attacker.instance_id).carried_artifact_ids

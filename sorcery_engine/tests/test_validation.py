"""
Tests for canonical magic registry and trigger integration.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from actions import cast_minion
from magic_spells import IMPLEMENTED_SPELLS, can_cast_magic, get_implemented_spells
from models import (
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
)
from triggers import check_and_trigger_genesis, has_deathrite, has_genesis


def _load_card_database() -> list[dict]:
    possible_paths = [
        Path("cards_database.json"),
        Path("data/cards_database.json"),
        Path("../cards_database.json"),
        Path("../data/cards_database.json"),
        Path("../../cards_database.json"),
    ]

    for path in possible_paths:
        if path.exists():
            with path.open("r", encoding="utf-8") as handle:
                return json.load(handle)["cards"]
    return []


def _make_avatar(owner: str, instance_id: str) -> Avatar:
    avatar_card = Card(
        instance_id=instance_id,
        card_id=999,
        name=f"Avatar {owner}",
        type=CardType.AVATAR,
        owner=owner,
        rarity=Rarity.UNIQUE,
        slug=f"avatar-{owner}",
        variant_id=1,
    )
    return Avatar(card=avatar_card, life=25, max_life=25)


def _make_basic_state() -> GameState:
    p1_avatar = _make_avatar("p1", "p1_avatar")
    p2_avatar = _make_avatar("p2", "p2_avatar")
    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=p1_avatar,
        p2_avatar=p2_avatar,
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        phase=Phase.MAIN,
        p1_mana=10,
    )
    state.register_card(p1_avatar.card)
    state.register_card(p2_avatar.card)
    return state


def test_no_invented_spells():
    cards = _load_card_database()
    if not cards:
        pytest.skip("cards_database.json not found")

    magic_names = {c["name"] for c in cards if c.get("type") == "Magic"}
    implemented = get_implemented_spells()

    for spell_name in implemented.keys():
        assert spell_name in magic_names, f"Implemented spell not in canonical DB: {spell_name}"


def test_spell_registry_structure():
    spells = get_implemented_spells()
    assert len(spells) > 0
    for name, text in spells.items():
        assert isinstance(name, str) and name
        assert isinstance(text, str) and text


def test_can_cast_magic():
    if "Zap!" in IMPLEMENTED_SPELLS:
        assert can_cast_magic("Zap!")
    assert not can_cast_magic("NonexistentSpell")
    assert not can_cast_magic("")


def test_genesis_detection_uses_canonical_cards():
    land_surveyor = Card(
        instance_id="ls1",
        card_id=1,
        name="Land Surveyor",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="land-surveyor",
        variant_id=1,
        text="Genesis \u2192 Draw a site.",
    )
    assert has_genesis(land_surveyor) is True

    fake_card = Card(
        instance_id="fake1",
        card_id=2,
        name="Fake Genesis Unit",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="fake",
        variant_id=1,
        text="Genesis - totally custom text",
    )
    assert has_genesis(fake_card) is False


def test_deathrite_detection_uses_canonical_cards():
    mordred = Card(
        instance_id="mordred1",
        card_id=3,
        name="Sir Mordred",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.UNIQUE,
        slug="sir-mordred",
        variant_id=1,
        text="Genesis & Deathrite \u2192 Kill target adjacent enemy minion.",
    )
    assert has_deathrite(mordred) is True

    no_deathrite = Card(
        instance_id="ls2",
        card_id=4,
        name="Land Surveyor",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="land-surveyor",
        variant_id=2,
        text="Genesis \u2192 Draw a site.",
    )
    assert has_deathrite(no_deathrite) is False


def test_trigger_integration_supported_genesis_draws_site():
    state = _make_basic_state()

    land_surveyor = Card(
        instance_id="ls3",
        card_id=5,
        name="Land Surveyor",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="land-surveyor",
        variant_id=3,
        text="Genesis \u2192 Draw a site.",
        attack=1,
        defence=1,
    )
    state.register_card(land_surveyor)

    site_to_draw = Card(
        instance_id="site_draw_1",
        card_id=6,
        name="Test Site",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="test-site",
        variant_id=1,
    )
    state.p1_zones.atlas.append(site_to_draw)
    state.register_card(site_to_draw)

    new_state, log = check_and_trigger_genesis(state, land_surveyor.instance_id, "p1")
    assert new_state is state
    assert len(log) >= 1
    assert any("Genesis trigger" in line for line in log)
    assert len(state.p1_zones.atlas) == 0
    assert len(state.p1_zones.hand) == 1
    assert state.p1_zones.hand[0].instance_id == "site_draw_1"


def test_cast_minion_triggers_supported_genesis():
    state = _make_basic_state()
    target_position = Position(2, 1)

    board_site_card = Card(
        instance_id="board_site_1",
        card_id=7,
        name="Board Site",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="board-site",
        variant_id=1,
    )
    state.register_card(board_site_card)
    state.board.place_site(
        target_position,
        SiteSquare(position=target_position, site=board_site_card, owner="p1"),
    )

    minion = Card(
        instance_id="ls_cast_1",
        card_id=8,
        name="Land Surveyor",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="land-surveyor",
        variant_id=4,
        cost=2,
        attack=1,
        defence=1,
        text="Genesis \u2192 Draw a site.",
    )
    state.p1_zones.hand.append(minion)
    state.register_card(minion)

    atlas_site = Card(
        instance_id="atlas_site_1",
        card_id=9,
        name="Atlas Site",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="atlas-site",
        variant_id=1,
    )
    state.p1_zones.atlas.append(atlas_site)
    state.register_card(atlas_site)

    new_state, result = cast_minion(state, minion, target_position, "p1")
    assert result.valid
    assert minion.instance_id in new_state.board.get_square(target_position).units_on_surface
    assert all(card.instance_id != minion.instance_id for card in new_state.p1_zones.hand)
    assert any(card.instance_id == "atlas_site_1" for card in new_state.p1_zones.hand)


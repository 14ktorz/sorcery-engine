"""
Tests for canonical magic registry, spell data, and trigger integration.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from actions import cast_minion
from models import (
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


def _load_implemented_cards() -> list[dict]:
    possible_paths = [
        Path("data/implemented_cards.json"),
        Path("../data/implemented_cards.json"),
        Path("implemented_cards.json"),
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
    canonical = _load_card_database()
    implemented = _load_implemented_cards()
    if not canonical or not implemented:
        pytest.skip("cards_database.json or implemented_cards.json not found")

    canonical_magic_names = {c["name"] for c in canonical if c.get("type") == "Magic"}
    for card in implemented:
        if card.get("type") == "Magic":
            assert card["name"] in canonical_magic_names, (
                f"Implemented spell not in canonical DB: {card['name']}"
            )


def test_all_spells_have_cast_effects():
    implemented = _load_implemented_cards()
    if not implemented:
        pytest.skip("implemented_cards.json not found")

    for card in implemented:
        if card.get("type") == "Magic":
            assert card.get("cast_effects"), (
                f"Magic card '{card['name']}' has no cast_effects"
            )


def test_all_spells_have_targeting_info():
    implemented = _load_implemented_cards()
    if not implemented:
        pytest.skip("implemented_cards.json not found")

    for card in implemented:
        if card.get("type") == "Magic":
            assert card.get("targeting_info"), (
                f"Magic card '{card['name']}' has no targeting_info"
            )


def test_cast_effects_schema():
    """Each cast_effect must have a 'type' key with a known value."""
    known_types = {"deal_damage", "destroy_card", "draw_spell", "draw_site",
                   "gain_life", "lose_life"}
    implemented = _load_implemented_cards()
    if not implemented:
        pytest.skip("implemented_cards.json not found")

    for card in implemented:
        for spec in card.get("cast_effects", []):
            assert spec.get("type") in known_types, (
                f"Unknown effect type '{spec.get('type')}' in '{card['name']}'"
            )


def test_zap_is_castable():
    implemented = _load_implemented_cards()
    if not implemented:
        pytest.skip("implemented_cards.json not found")
    zap = next((c for c in implemented if c["name"] == "Zap!"), None)
    assert zap is not None
    assert bool(zap.get("cast_effects")), "Zap! has no cast_effects"


def test_genesis_detection_uses_keywords():
    """has_genesis() reads from card.keywords — not card.text."""
    with_genesis = Card(
        instance_id="wg1",
        card_id=1,
        name="Test Minion",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="test-minion",
        variant_id=1,
        keywords={Keyword.GENESIS},
    )
    assert has_genesis(with_genesis) is True

    without_genesis = Card(
        instance_id="wog1",
        card_id=2,
        name="Plain Minion",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="plain-minion",
        variant_id=1,
        keywords=set(),
    )
    assert has_genesis(without_genesis) is False


def test_deathrite_detection_uses_keywords():
    """has_deathrite() reads from card.keywords — not card.text."""
    with_dr = Card(
        instance_id="dr1",
        card_id=3,
        name="Test Deathrite",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.UNIQUE,
        slug="test-deathrite",
        variant_id=1,
        keywords={Keyword.DEATHRITE},
    )
    assert has_deathrite(with_dr) is True

    without_dr = Card(
        instance_id="nodr1",
        card_id=4,
        name="No Deathrite",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="no-deathrite",
        variant_id=2,
        keywords={Keyword.GENESIS},
    )
    assert has_deathrite(without_dr) is False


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
        attack=1,
        defence=1,
        keywords={Keyword.GENESIS},
        genesis_effects=[{"type": "draw_site", "count": 1, "target": "controller"}],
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
        keywords={Keyword.GENESIS},
        genesis_effects=[{"type": "draw_site", "count": 1, "target": "controller"}],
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

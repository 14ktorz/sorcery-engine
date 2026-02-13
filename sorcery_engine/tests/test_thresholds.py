"""
Threshold validation tests for multi-element cards.
"""

from pathlib import Path

from action_enumeration import can_afford_spell
from actions import validate_spell_cast
from card_loader import CardDatabase, db_card_to_engine_card
from models import Avatar, Board, Card, CardType, GameState, PlayerZones, Position, Rarity, SiteSquare, Thresholds, Phase


def _make_state() -> GameState:
    p1_avatar_card = Card(
        instance_id="p1_avatar",
        card_id=1,
        name="P1 Avatar",
        type=CardType.AVATAR,
        owner="p1",
        rarity=Rarity.UNIQUE,
        slug="p1-avatar",
        variant_id=1,
    )
    p2_avatar_card = Card(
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
        p1_avatar=Avatar(card=p1_avatar_card, life=20, max_life=20),
        p2_avatar=Avatar(card=p2_avatar_card, life=20, max_life=20),
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        phase=Phase.MAIN,
        p1_mana=20,
    )
    state.register_card(p1_avatar_card)
    state.register_card(p2_avatar_card)
    return state


def _add_site(state: GameState, pos: Position, owner: str, thresholds: Thresholds):
    site = Card(
        instance_id=f"site_{pos.x}_{pos.y}_{owner}",
        card_id=100 + pos.x * 10 + pos.y,
        name=f"Site {pos.x},{pos.y}",
        type=CardType.SITE,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="site",
        variant_id=1,
        thresholds=thresholds,
    )
    state.board.squares[pos] = SiteSquare(position=pos, site=site, owner=owner)
    state.register_card(site)


def _load_card(name: str, owner: str, counter: int) -> Card:
    db_path = Path(__file__).resolve().parents[1] / "data" / "cards_database.json"
    db = CardDatabase(str(db_path))
    db_card = next(card for card in db.cards if card["name"] == name)
    return db_card_to_engine_card(db_card, owner, counter)


def test_black_knight_requires_fire_and_water_thresholds():
    card = _load_card("Black Knight", "p1", 9001)

    state_missing = _make_state()
    _add_site(state_missing, Position(2, 1), "p1", Thresholds(fire=1))
    state_missing.p1_zones.hand.append(card)
    state_missing.register_card(card)

    result_missing = validate_spell_cast(state_missing, card, "p1")
    assert not result_missing.valid
    assert can_afford_spell(state_missing, card, "p1") is False

    state_ok = _make_state()
    _add_site(state_ok, Position(2, 1), "p1", Thresholds(fire=1))
    _add_site(state_ok, Position(2, 2), "p1", Thresholds(water=1))
    state_ok.p1_zones.hand.append(card)
    state_ok.register_card(card)

    result_ok = validate_spell_cast(state_ok, card, "p1")
    assert result_ok.valid
    assert can_afford_spell(state_ok, card, "p1") is True


def test_sir_lancelot_requires_two_earth_and_two_fire_thresholds():
    card = _load_card("Sir Lancelot", "p1", 9002)

    state_missing = _make_state()
    _add_site(state_missing, Position(2, 1), "p1", Thresholds(fire=1))
    _add_site(state_missing, Position(2, 2), "p1", Thresholds(fire=1))
    _add_site(state_missing, Position(3, 1), "p1", Thresholds(earth=1))
    state_missing.p1_zones.hand.append(card)
    state_missing.register_card(card)

    result_missing = validate_spell_cast(state_missing, card, "p1")
    assert not result_missing.valid
    assert can_afford_spell(state_missing, card, "p1") is False

    state_ok = _make_state()
    _add_site(state_ok, Position(2, 1), "p1", Thresholds(fire=1))
    _add_site(state_ok, Position(2, 2), "p1", Thresholds(fire=1))
    _add_site(state_ok, Position(3, 1), "p1", Thresholds(earth=1))
    _add_site(state_ok, Position(3, 2), "p1", Thresholds(earth=1))
    state_ok.p1_zones.hand.append(card)
    state_ok.register_card(card)

    result_ok = validate_spell_cast(state_ok, card, "p1")
    assert result_ok.valid
    assert can_afford_spell(state_ok, card, "p1") is True

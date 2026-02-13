"""
Authoritative combat-death regression tests.
"""

from actions import attack_unit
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


def _build_state() -> tuple[GameState, str, str, Position]:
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
    )
    state.register_card(p1_avatar_card)
    state.register_card(p2_avatar_card)

    pos = Position(2, 1)
    site = Card(
        instance_id="site_2_1",
        card_id=10,
        name="Arena",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="arena",
        variant_id=1,
    )
    state.board.squares[pos] = SiteSquare(position=pos, site=site, owner="p1")
    state.register_card(site)

    attacker = Card(
        instance_id="attacker",
        card_id=20,
        name="Warrior A",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="warrior-a",
        variant_id=1,
        attack=2,
        defence=2,
        summoning_sick=False,
    )
    defender = Card(
        instance_id="defender",
        card_id=21,
        name="Warrior B",
        type=CardType.MINION,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="warrior-b",
        variant_id=1,
        attack=2,
        defence=2,
        summoning_sick=False,
    )
    state.register_card(attacker)
    state.register_card(defender)
    state.board.squares[pos].units_on_surface.extend([attacker.instance_id, defender.instance_id])
    return state, attacker.instance_id, defender.instance_id, pos


def test_both_minions_die_and_leave_board_after_simultaneous_combat():
    state, attacker_id, defender_id, pos = _build_state()
    new_state, result = attack_unit(state, attacker_id, defender_id, "p1")

    assert result.valid
    assert attacker_id not in new_state.board.squares[pos].units_on_surface
    assert defender_id not in new_state.board.squares[pos].units_on_surface
    assert any(card.instance_id == attacker_id for card in new_state.p1_zones.graveyard)
    assert any(card.instance_id == defender_id for card in new_state.p2_zones.graveyard)

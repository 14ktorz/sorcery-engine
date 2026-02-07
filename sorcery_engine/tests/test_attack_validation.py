"""
Attack validation tests.
"""

from action_enumeration import enumerate_legal_actions
from action_types import ActionType
from models import Avatar, Board, Card, CardType, GameState, Phase, PlayerZones, Position, Rarity, SiteSquare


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
    )
    state.register_card(p1_avatar_card)
    state.register_card(p2_avatar_card)
    return state


def test_enumeration_excludes_ground_attack_on_airborne_target():
    state = _make_state()
    pos = Position(2, 1)

    site = Card(
        instance_id="site_1",
        card_id=10,
        name="Site",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="site",
        variant_id=1,
    )
    square = SiteSquare(position=pos, site=site, owner="p1")
    state.board.squares[pos] = square
    state.register_card(site)

    attacker = Card(
        instance_id="ground_attacker",
        card_id=11,
        name="Ground Attacker",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="ground-attacker",
        variant_id=1,
        attack=2,
        defence=2,
        summoning_sick=False,
        text="",
    )
    airborne_target = Card(
        instance_id="airborne_target",
        card_id=12,
        name="Airborne Target",
        type=CardType.MINION,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="airborne-target",
        variant_id=1,
        attack=1,
        defence=1,
        summoning_sick=False,
        text="Airborne",
    )
    state.register_card(attacker)
    state.register_card(airborne_target)
    square.units_on_surface.extend([attacker.instance_id, airborne_target.instance_id])

    actions = enumerate_legal_actions(state, "p1")
    illegal_attacks = [
        action
        for action in actions
        if action.type == ActionType.ATTACK_UNIT
        and action.source_id == attacker.instance_id
        and action.target_id == airborne_target.instance_id
    ]
    assert not illegal_attacks


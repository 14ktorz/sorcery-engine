"""
Tests for defend/intercept reactive action integration.
"""

from action_enumeration import enumerate_reactive_actions
from action_types import ActionType, make_attack_unit_action, make_move_action
from decision_engine import execute_action
from models import (
    Avatar,
    Board,
    Card,
    CardType,
    GameState,
    Location,
    Phase,
    PlayerZones,
    Position,
    Rarity,
    Region,
    SiteSquare,
)


def _base_state() -> GameState:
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


def _ensure_site(state: GameState, pos: Position, owner: str):
    site = Card(
        instance_id=f"site_{pos.x}_{pos.y}",
        card_id=100 + (pos.x * 10) + pos.y,
        name=f"Site {pos.x},{pos.y}",
        type=CardType.SITE,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="site",
        variant_id=1,
    )
    state.board.squares[pos] = SiteSquare(position=pos, site=site, owner=owner)
    state.register_card(site)


def test_enumerate_and_execute_defend_action():
    state = _base_state()
    attack_pos = Position(2, 1)
    defender_start = Position(2, 2)
    _ensure_site(state, attack_pos, "p1")
    _ensure_site(state, defender_start, "p2")

    attacker = Card(
        instance_id="attacker",
        card_id=10,
        name="Attacker",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="attacker",
        variant_id=1,
        attack=3,
        defence=3,
        summoning_sick=False,
    )
    target = Card(
        instance_id="target",
        card_id=11,
        name="Target",
        type=CardType.MINION,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="target",
        variant_id=1,
        attack=1,
        defence=1,
        summoning_sick=False,
    )
    defender = Card(
        instance_id="defender",
        card_id=12,
        name="Defender",
        type=CardType.MINION,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="defender",
        variant_id=1,
        attack=2,
        defence=2,
        summoning_sick=False,
    )
    for card in [attacker, target, defender]:
        state.register_card(card)

    state.board.squares[attack_pos].units_on_surface.extend([attacker.instance_id, target.instance_id])
    state.board.squares[defender_start].units_on_surface.append(defender.instance_id)

    incoming = make_attack_unit_action("p1", attacker.instance_id, target.instance_id)
    reactive_actions = enumerate_reactive_actions(
        state,
        "p2",
        context={
            "attack_location": Location(attack_pos, Region.SURFACE),
            "incoming_action": incoming,
        },
    )

    defend_actions = [a for a in reactive_actions if a.type == ActionType.DEFEND]
    assert defend_actions

    defend_action = defend_actions[0]
    new_state, validation = execute_action(state, defend_action)
    assert validation.valid

    defender_square = new_state.board.get_square(attack_pos)
    assert defender.instance_id in defender_square.units_on_surface
    assert new_state.get_card(defender.instance_id).tapped is True


def test_enumerate_and_execute_intercept_action():
    state = _base_state()
    start_pos = Position(1, 1)
    end_pos = Position(2, 1)
    _ensure_site(state, start_pos, "p1")
    _ensure_site(state, end_pos, "p2")

    mover = Card(
        instance_id="mover",
        card_id=20,
        name="Mover",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="mover",
        variant_id=1,
        attack=2,
        defence=2,
        summoning_sick=False,
    )
    interceptor = Card(
        instance_id="interceptor",
        card_id=21,
        name="Interceptor",
        type=CardType.MINION,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="interceptor",
        variant_id=1,
        attack=2,
        defence=2,
        summoning_sick=False,
    )
    state.register_card(mover)
    state.register_card(interceptor)
    state.board.squares[start_pos].units_on_surface.append(mover.instance_id)
    state.board.squares[end_pos].units_on_surface.append(interceptor.instance_id)

    move_action = make_move_action("p1", mover.instance_id, Location(end_pos, Region.SURFACE))
    moved_state, move_validation = execute_action(state, move_action)
    assert move_validation.valid

    reactive_actions = enumerate_reactive_actions(
        moved_state,
        "p2",
        context={"moving_unit_id": mover.instance_id, "incoming_action": move_action},
    )
    intercept_actions = [a for a in reactive_actions if a.type == ActionType.INTERCEPT]
    assert intercept_actions

    intercept_action = intercept_actions[0]
    after_intercept, intercept_validation = execute_action(moved_state, intercept_action)
    assert intercept_validation.valid
    assert after_intercept.get_card(interceptor.instance_id).tapped is True
    assert after_intercept.get_card(mover.instance_id).damage > 0 or after_intercept.get_card(interceptor.instance_id).damage > 0


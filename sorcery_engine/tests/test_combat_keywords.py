"""
Combat keyword integration tests.
"""

from action_enumeration import enumerate_legal_actions, enumerate_reactive_actions
from action_types import ActionType, make_attack_unit_action, make_move_action
from actions import validate_attack, validate_move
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


def _make_minion(
    owner: str,
    instance_id: str,
    *,
    attack: int = 2,
    defence: int = 2,
    text: str | None = None,
    summoning_sick: bool = False,
) -> Card:
    return Card(
        instance_id=instance_id,
        card_id=1000 + len(instance_id),
        name=instance_id,
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=instance_id,
        variant_id=1,
        attack=attack,
        defence=defence,
        text=text,
        summoning_sick=summoning_sick,
    )


def test_charge_allows_move_and_attack_on_summon_turn():
    state = _base_state()
    here = Position(2, 1)
    there = Position(2, 2)
    _ensure_site(state, here, "p1")
    _ensure_site(state, there, "p1")

    charger = _make_minion("p1", "charger", text="Charge", summoning_sick=True)
    enemy = _make_minion("p2", "enemy")
    state.register_card(charger)
    state.register_card(enemy)
    state.board.squares[here].units_on_surface.extend([charger.instance_id, enemy.instance_id])

    assert validate_move(state, charger.instance_id, there, "p1").valid
    assert validate_attack(state, charger.instance_id, enemy.instance_id, None, "p1").valid

    actions = enumerate_legal_actions(state, "p1")
    move_actions = [
        a for a in actions
        if a.type == ActionType.MOVE and a.source_id == charger.instance_id
    ]
    attack_actions = [
        a for a in actions
        if a.type == ActionType.ATTACK_UNIT
        and a.source_id == charger.instance_id
        and a.target_id == enemy.instance_id
    ]
    assert move_actions
    assert attack_actions


def test_ranged_action_enumeration_and_execution_hits_first_unit_only():
    state = _base_state()
    shooter_pos = Position(1, 1)
    near_target_pos = Position(1, 2)
    far_target_pos = Position(1, 3)
    _ensure_site(state, shooter_pos, "p1")
    _ensure_site(state, near_target_pos, "p2")
    _ensure_site(state, far_target_pos, "p2")

    shooter = _make_minion("p1", "shooter", attack=3, text="Ranged 2")
    near_target = _make_minion("p2", "near_target", defence=2)
    far_target = _make_minion("p2", "far_target", defence=4)
    for card in [shooter, near_target, far_target]:
        state.register_card(card)

    state.board.squares[shooter_pos].units_on_surface.append(shooter.instance_id)
    state.board.squares[near_target_pos].units_on_surface.append(near_target.instance_id)
    state.board.squares[far_target_pos].units_on_surface.append(far_target.instance_id)

    legal_actions = enumerate_legal_actions(state, "p1")
    ranged_actions = [
        action for action in legal_actions
        if action.type == ActionType.USE_RANGED
        and action.source_id == shooter.instance_id
        and action.metadata.get("direction") == "down"
    ]
    assert ranged_actions

    new_state, validation = execute_action(state, ranged_actions[0])
    assert validation.valid
    assert new_state.get_card(shooter.instance_id).tapped is True
    assert any(card.instance_id == near_target.instance_id for card in new_state.p2_zones.graveyard)
    assert all(card.instance_id != far_target.instance_id for card in new_state.p2_zones.graveyard)
    assert new_state.get_card(shooter.instance_id).damage == 0


def test_ranged_attacker_can_attack_airborne_target():
    state = _base_state()
    pos = Position(2, 1)
    _ensure_site(state, pos, "p1")

    ranged_attacker = _make_minion("p1", "ranged_attacker", text="Ranged")
    airborne_target = _make_minion("p2", "airborne_target", text="Airborne")
    state.register_card(ranged_attacker)
    state.register_card(airborne_target)
    state.board.squares[pos].units_on_surface.extend(
        [ranged_attacker.instance_id, airborne_target.instance_id]
    )

    assert validate_attack(
        state,
        ranged_attacker.instance_id,
        airborne_target.instance_id,
        None,
        "p1",
    ).valid


def test_defender_keyword_cannot_initiate_attack():
    state = _base_state()
    pos = Position(2, 1)
    _ensure_site(state, pos, "p1")

    defender_unit = _make_minion("p1", "defender_unit", text="Defender")
    enemy = _make_minion("p2", "enemy")
    state.register_card(defender_unit)
    state.register_card(enemy)
    state.board.squares[pos].units_on_surface.extend([defender_unit.instance_id, enemy.instance_id])

    result = validate_attack(state, defender_unit.instance_id, enemy.instance_id, None, "p1")
    assert not result.valid


def test_guard_units_must_be_targeted_before_other_targets():
    state = _base_state()
    pos = Position(2, 1)
    _ensure_site(state, pos, "p2")

    attacker = _make_minion("p1", "attacker")
    guard = _make_minion("p2", "guard", text="Guard")
    other_enemy = _make_minion("p2", "other_enemy")
    for card in [attacker, guard, other_enemy]:
        state.register_card(card)
    state.board.squares[pos].units_on_surface.extend(
        [attacker.instance_id, guard.instance_id, other_enemy.instance_id]
    )

    assert not validate_attack(state, attacker.instance_id, other_enemy.instance_id, None, "p1").valid
    assert validate_attack(state, attacker.instance_id, guard.instance_id, None, "p1").valid
    assert not validate_attack(state, attacker.instance_id, None, pos, "p1").valid

    legal_actions = enumerate_legal_actions(state, "p1")
    legal_attack_targets = {
        action.target_id
        for action in legal_actions
        if action.type == ActionType.ATTACK_UNIT and action.source_id == attacker.instance_id
    }
    assert guard.instance_id in legal_attack_targets
    assert other_enemy.instance_id not in legal_attack_targets
    assert not any(
        action.type == ActionType.ATTACK_SITE and action.source_id == attacker.instance_id
        for action in legal_actions
    )


def test_defend_reactive_actions_prioritize_guard_defenders():
    state = _base_state()
    attack_pos = Position(2, 1)
    defender_pos = Position(2, 2)
    _ensure_site(state, attack_pos, "p1")
    _ensure_site(state, defender_pos, "p2")

    attacker = _make_minion("p1", "attacker")
    target = _make_minion("p2", "target")
    guard_defender = _make_minion("p2", "guard_defender", text="Guard")
    normal_defender = _make_minion("p2", "normal_defender")
    for card in [attacker, target, guard_defender, normal_defender]:
        state.register_card(card)

    state.board.squares[attack_pos].units_on_surface.extend([attacker.instance_id, target.instance_id])
    state.board.squares[defender_pos].units_on_surface.extend(
        [guard_defender.instance_id, normal_defender.instance_id]
    )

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
    assert all(a.source_id == guard_defender.instance_id for a in defend_actions)


def test_intercept_reactive_actions_prioritize_guard_interceptors():
    state = _base_state()
    start_pos = Position(1, 1)
    end_pos = Position(2, 1)
    _ensure_site(state, start_pos, "p1")
    _ensure_site(state, end_pos, "p2")

    mover = _make_minion("p1", "mover")
    guard_interceptor = _make_minion("p2", "guard_interceptor", text="Guard")
    normal_interceptor = _make_minion("p2", "normal_interceptor")
    for card in [mover, guard_interceptor, normal_interceptor]:
        state.register_card(card)

    state.board.squares[start_pos].units_on_surface.append(mover.instance_id)
    state.board.squares[end_pos].units_on_surface.extend(
        [guard_interceptor.instance_id, normal_interceptor.instance_id]
    )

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
    assert all(a.source_id == guard_interceptor.instance_id for a in intercept_actions)

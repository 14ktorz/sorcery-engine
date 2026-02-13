"""
Tests for bot strategy policy module.
"""

import bot_strategy as bot_strategy_module

from action_types import (
    ActionType,
    make_attack_avatar_action,
    make_attack_site_action,
    make_attack_unit_action,
    make_choose_draw_source_action,
    make_move_action,
    make_pass_action,
)
from action_enumeration import enumerate_legal_actions_with_pass
from bot_strategy import choose_action, evaluate_action
from models import Location, Position, Region, SiteSquare
from setup import get_avatar_starting_position
from tests.helpers import create_test_minion, create_test_site


def test_choose_draw_source_prefers_atlas_without_sites_in_hand(game_state_start):
    state = game_state_start
    state.active_player = "p1"
    state.p1_zones.hand = [create_test_minion("p1", "SpellOnly")]
    state.p1_zones.atlas = [create_test_site("p1", "AtlasSite")]
    state.p1_zones.spellbook = [create_test_minion("p1", "SpellbookCard")]

    legal_actions = [
        make_choose_draw_source_action("p1", "atlas"),
        make_choose_draw_source_action("p1", "spellbook"),
    ]
    chosen = choose_action(state, legal_actions)
    assert chosen.type == ActionType.CHOOSE_DRAW_SOURCE
    assert chosen.metadata.get("source") == "atlas"


def test_choose_draw_source_prefers_spellbook_after_domain_develops(game_state_start):
    state = game_state_start
    state.active_player = "p1"
    state.p1_zones.hand = [create_test_site("p1", "HandSite")]
    state.p1_zones.atlas = [create_test_site("p1", "AtlasSite")]
    state.p1_zones.spellbook = [create_test_minion("p1", "SpellbookCard")]

    for idx in range(4):
        pos = Position(idx, 0)
        state.board.squares[pos] = SiteSquare(position=pos, site=None, owner="p1")

    legal_actions = [
        make_choose_draw_source_action("p1", "atlas"),
        make_choose_draw_source_action("p1", "spellbook"),
    ]
    chosen = choose_action(state, legal_actions)
    assert chosen.type == ActionType.CHOOSE_DRAW_SOURCE
    assert chosen.metadata.get("source") == "spellbook"


def test_main_phase_prefers_attack_over_pass(game_state_main):
    state = game_state_main
    attacker = create_test_minion("p1", "Attacker", power=4)
    attacker.summoning_sick = False
    defender = create_test_minion("p2", "Defender", power=1)
    defender.summoning_sick = False

    state.register_card(attacker)
    state.register_card(defender)
    pos = Position(2, 1)
    state.board.squares[pos] = SiteSquare(
        position=pos,
        site=create_test_site("p2", "Fight Site"),
        owner="p2",
        units_on_surface=[attacker.instance_id, defender.instance_id],
    )

    attack_action = make_attack_unit_action("p1", attacker.instance_id, defender.instance_id)
    pass_action = make_pass_action("p1")
    chosen = choose_action(state, [pass_action, attack_action])
    assert chosen.type == ActionType.ATTACK_UNIT


def test_main_phase_prioritizes_avatar_attack_when_opponent_at_deaths_door(game_state_main):
    state = game_state_main
    attacker = create_test_minion("p1", "Attacker")
    attacker.summoning_sick = False
    state.register_card(attacker)

    state.p2_avatar.at_deaths_door = True
    state.p2_avatar.deaths_door_immunity_turn = state.turn - 1

    avatar_pos = get_avatar_starting_position("p2")
    state.board.squares[avatar_pos] = SiteSquare(
        position=avatar_pos,
        site=create_test_site("p2", "Avatar Site"),
        owner="p2",
        units_on_surface=[attacker.instance_id],
    )

    attack_avatar = make_attack_avatar_action("p1", attacker.instance_id, state.p2_avatar.card.instance_id)
    attack_site = make_attack_site_action("p1", attacker.instance_id, avatar_pos)

    chosen = choose_action(state, [attack_site, attack_avatar])
    assert chosen.type == ActionType.ATTACK_UNIT
    assert chosen.target_id == state.p2_avatar.card.instance_id


def test_main_phase_prioritizes_attack_unit_targeting_avatar_at_deaths_door(game_state_main):
    state = game_state_main
    attacker = create_test_minion("p1", "Attacker")
    attacker.summoning_sick = False
    state.register_card(attacker)

    state.p2_avatar.at_deaths_door = True
    state.p2_avatar.deaths_door_immunity_turn = state.turn - 1

    avatar_pos = get_avatar_starting_position("p2")
    state.board.squares[avatar_pos] = SiteSquare(
        position=avatar_pos,
        site=create_test_site("p2", "Avatar Site"),
        owner="p2",
        units_on_surface=[attacker.instance_id],
    )

    attack_unit_avatar = make_attack_unit_action(
        "p1",
        attacker.instance_id,
        state.p2_avatar.card.instance_id,
    )
    attack_site = make_attack_site_action("p1", attacker.instance_id, avatar_pos)

    chosen = choose_action(state, [attack_site, attack_unit_avatar])
    assert chosen.type == ActionType.ATTACK_UNIT
    assert chosen.target_id == state.p2_avatar.card.instance_id


def test_main_phase_prefers_move_closer_over_attack_site_when_opponent_at_deaths_door(game_state_main):
    state = game_state_main
    attacker = create_test_minion("p1", "Attacker")
    attacker.summoning_sick = False
    state.register_card(attacker)
    state.p2_avatar.at_deaths_door = True
    state.p2_avatar.deaths_door_immunity_turn = state.turn - 1

    start_pos = Position(2, 1)
    state.board.squares[start_pos] = SiteSquare(
        position=start_pos,
        site=create_test_site("p2", "Enemy Site"),
        owner="p2",
        units_on_surface=[attacker.instance_id],
    )
    state.board.squares[Position(2, 2)] = SiteSquare(
        position=Position(2, 2),
        site=create_test_site("p1", "Closer Site"),
        owner="p1",
    )

    move_closer = make_move_action(
        "p1",
        attacker.instance_id,
        Location(Position(2, 2), Region.SURFACE),
    )
    attack_site = make_attack_site_action("p1", attacker.instance_id, start_pos)

    chosen = choose_action(state, [attack_site, move_closer])
    assert chosen.type == ActionType.MOVE
    assert chosen.target_location.position == Position(2, 2)


def test_main_phase_with_real_enumeration_prefers_move_closer_over_site_attack_at_deaths_door(
    game_state_main,
):
    state = game_state_main
    state.p2_avatar.at_deaths_door = True

    attacker = create_test_minion("p1", "Attacker")
    attacker.summoning_sick = False
    attacker.tapped = False
    state.register_card(attacker)

    enemy_site_pos = Position(2, 1)
    closer_site_pos = Position(2, 2)

    state.board.squares[enemy_site_pos] = SiteSquare(
        position=enemy_site_pos,
        site=create_test_site("p2", "Enemy Site"),
        owner="p2",
        units_on_surface=[attacker.instance_id],
    )
    state.board.squares[closer_site_pos] = SiteSquare(
        position=closer_site_pos,
        site=create_test_site("p1", "Closer Site"),
        owner="p1",
    )

    legal_actions = enumerate_legal_actions_with_pass(state, "p1")
    chosen = choose_action(state, legal_actions)
    best = max(legal_actions, key=lambda action: (evaluate_action(state, action), str(action)))
    assert chosen == best


def test_evaluate_action_does_not_open_reactive_windows(game_state_main, monkeypatch):
    state = game_state_main
    attacker = create_test_minion("p1", "Attacker", power=3)
    attacker.summoning_sick = False
    defender = create_test_minion("p2", "Defender", power=1)
    defender.summoning_sick = False

    state.register_card(attacker)
    state.register_card(defender)
    pos = Position(2, 1)
    state.board.squares[pos] = SiteSquare(
        position=pos,
        site=create_test_site("p2", "Fight Site"),
        owner="p2",
        units_on_surface=[attacker.instance_id, defender.instance_id],
    )

    attack_action = make_attack_unit_action("p1", attacker.instance_id, defender.instance_id)

    def _fail_if_reactive_invoked(*_args, **_kwargs):
        raise AssertionError("Reactive window should not be opened during simulation scoring")

    monkeypatch.setattr(
        bot_strategy_module,
        "choose_reactive_action",
        _fail_if_reactive_invoked,
    )

    score = evaluate_action(state, attack_action)
    assert score != float("-inf")

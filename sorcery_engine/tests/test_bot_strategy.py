"""
Tests for bot strategy policy module.
"""

from action_types import (
    ActionType,
    make_attack_avatar_action,
    make_attack_site_action,
    make_attack_unit_action,
    make_choose_draw_source_action,
    make_pass_action,
)
from bot_strategy import choose_action
from models import Position, SiteSquare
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
    attacker = create_test_minion("p1", "Attacker")
    defender = create_test_minion("p2", "Defender")

    state.register_card(attacker)
    state.register_card(defender)

    attack_action = make_attack_unit_action("p1", attacker.instance_id, defender.instance_id)
    pass_action = make_pass_action("p1")
    chosen = choose_action(state, [pass_action, attack_action])
    assert chosen.type == ActionType.ATTACK_UNIT


def test_main_phase_prioritizes_avatar_attack_when_opponent_at_deaths_door(game_state_main):
    state = game_state_main
    attacker = create_test_minion("p1", "Attacker")
    state.register_card(attacker)

    state.p2_avatar.at_deaths_door = True

    attack_avatar = make_attack_avatar_action("p1", attacker.instance_id, state.p2_avatar.card.instance_id)
    attack_site = make_attack_site_action("p1", attacker.instance_id, Position(2, 2))

    chosen = choose_action(state, [attack_site, attack_avatar])
    assert chosen.type == ActionType.ATTACK_AVATAR

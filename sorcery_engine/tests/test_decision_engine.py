"""
Tests for the decision engine architecture.
Aligned with the current action/state APIs.
"""

import pytest

from models import (
    GameState,
    Card,
    CardType,
    Phase,
    Position,
    Rarity,
    Avatar,
    PlayerZones,
    Board,
    Location,
    Region,
)
from action_types import (
    Action,
    ActionType,
    make_play_site_action,
    make_move_and_attack_action,
    make_pass_action,
)
from action_enumeration import (
    enumerate_legal_actions,
    enumerate_legal_actions_with_pass,
)
from state_evaluation import evaluate_state, evaluate_state_delta
from decision_engine import choose_action, execute_action, evaluate_all_actions

def create_minimal_state() -> GameState:
    """Create a minimal valid state for architecture-level tests."""
    p1_avatar_card = Card(
        instance_id="avatar_p1",
        card_id=1,
        name="Avatar P1",
        type=CardType.AVATAR,
        owner="p1",
        rarity=Rarity.UNIQUE,
        slug="avatar-p1",
        variant_id=1,
        attack=3,
        defence=25,
    )
    p2_avatar_card = Card(
        instance_id="avatar_p2",
        card_id=2,
        name="Avatar P2",
        type=CardType.AVATAR,
        owner="p2",
        rarity=Rarity.UNIQUE,
        slug="avatar-p2",
        variant_id=1,
        attack=3,
        defence=25,
    )

    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=Avatar(card=p1_avatar_card, life=20, max_life=20),
        p2_avatar=Avatar(card=p2_avatar_card, life=20, max_life=20),
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        phase=Phase.START,
    )
    state.register_card(p1_avatar_card)
    state.register_card(p2_avatar_card)
    return state

def test_action_representation():
    """Test that Action objects are created correctly."""
    site = Card(
        instance_id="site1",
        card_id=1,
        name="Test Site",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="test-site",
        variant_id=1,
    )
    pos = Position(0, 0)
    action = make_play_site_action("p1", site, pos)

    assert action.type == ActionType.PLAY_SITE
    assert action.player == "p1"
    assert action.source_card == site
    assert action.target_position == pos

    with pytest.raises(Exception):
        action.player = "p2"

def test_action_string_representation():
    """Test that Actions have readable string representations."""
    site = Card(
        instance_id="site1",
        card_id=1,
        name="Forest",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="forest",
        variant_id=1,
    )
    action = make_play_site_action("p1", site, Position(0, 0))
    assert "play_site" in str(action)
    assert "Forest" in str(action)

    action = make_move_and_attack_action("p1", "minion1", move_to=Location(Position(1, 1), Region.SURFACE))
    assert "move" in str(action)

    action = make_pass_action("p1")
    assert "pass" in str(action)

def test_enumerate_empty_state():
    """Test enumeration on a basic state."""
    state = create_minimal_state()

    actions = enumerate_legal_actions(state, "p1")
    assert isinstance(actions, list)
    assert len(actions) >= 1
    assert all(a.type == ActionType.CHOOSE_DRAW_SOURCE for a in actions)

    actions_with_pass = enumerate_legal_actions_with_pass(state, "p1")
    assert len(actions_with_pass) >= 1
    assert any(a.type == ActionType.CHOOSE_DRAW_SOURCE for a in actions_with_pass)

def test_evaluate_initial_state():
    """Test that state evaluation works on initial state."""
    state = create_minimal_state()

    p1_eval = evaluate_state(state, "p1")
    p2_eval = evaluate_state(state, "p2")

    assert isinstance(p1_eval, (int, float))
    assert isinstance(p2_eval, (int, float))
    assert abs(p1_eval - p2_eval) < 100

def test_evaluate_winning_state():
    """Test that winning states have very high evaluation."""
    state = create_minimal_state()

    state.winner = "p1"
    state.game_over = True

    p1_eval = evaluate_state(state, "p1")
    p2_eval = evaluate_state(state, "p2")

    assert p1_eval > 1000
    assert p2_eval < -1000

def test_evaluate_state_delta():
    """Test that state delta calculation works."""
    state1 = create_minimal_state()
    state2 = create_minimal_state()

    state2.p1_avatar.life += 5

    delta = evaluate_state_delta(state1, state2, "p1")
    assert delta > 0

def test_execute_pass_action():
    """Test that pass action executes correctly."""
    state = create_minimal_state()

    action = make_pass_action("p1")
    new_state, validation = execute_action(state, action)

    assert validation.valid
    assert new_state == state

def test_choose_action_returns_valid_action():
    """Test that choose_action returns a valid Action."""
    state = create_minimal_state()
    state.phase = Phase.MAIN

    action = choose_action(state, "p1")

    assert isinstance(action, Action)
    assert action.player == "p1"

    if action.type != ActionType.PASS:
        _, validation = execute_action(state, action)
        assert validation.valid


def test_evaluate_all_actions():
    """Test that evaluate_all_actions returns sorted results."""
    state = create_minimal_state()
    state.phase = Phase.MAIN

    evaluations = evaluate_all_actions(state, "p1")

    assert isinstance(evaluations, list)
    assert len(evaluations) > 0

    for action, score, new_state in evaluations:
        assert isinstance(action, Action)
        assert isinstance(score, (int, float))
        assert isinstance(new_state, GameState)

    scores = [score for _, score, _ in evaluations]
    assert scores == sorted(scores, reverse=True)

def test_enumeration_respects_phase():
    """Test phase-aware action enumeration."""
    state = create_minimal_state()

    assert state.phase == Phase.START
    start_actions = enumerate_legal_actions(state, "p1")
    assert len(start_actions) >= 1
    assert all(a.type == ActionType.CHOOSE_DRAW_SOURCE for a in start_actions)

    state.phase = Phase.MAIN
    actions_with_pass = enumerate_legal_actions_with_pass(state, "p1")
    assert len(actions_with_pass) >= 1

def test_enumeration_respects_active_player():
    """Test that only active player can enumerate actions."""
    state = create_minimal_state()
    state.phase = Phase.MAIN

    assert state.active_player == "p1"

    p1_actions = enumerate_legal_actions_with_pass(state, "p1")
    assert len(p1_actions) >= 1

    p2_actions = enumerate_legal_actions_with_pass(state, "p2")
    assert all(a.type == ActionType.PASS for a in p2_actions)

if __name__ == "__main__":
    pytest.main([__file__, "-v"])

"""
Tests for the decision engine architecture
Validates that action enumeration, evaluation, and decision making work correctly
"""

import pytest
from models import GameState, Card, CardType, Phase, Position, Thresholds, Rarity
from action_types import (
    Action, make_play_site_action, make_cast_minion_action,
    make_move_action, make_attack_unit_action, make_attack_site_action,
    make_pass_action
)
from action_enumeration import (
    enumerate_legal_actions, enumerate_legal_actions_with_pass
)
from state_evaluation import evaluate_state, evaluate_state_delta
from decision_engine import choose_action, execute_action, evaluate_all_actions


def test_action_representation():
    """Test that Action objects are created correctly"""
    # Test play_site action
    site = Card(
        instance_id="site1",
        card_id=1,
        name="Test Site",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="test-site",
        variant_id=1
    )
    pos = Position(0, 0)
    action = make_play_site_action("p1", site, pos)
    
    assert action.type == "play_site"
    assert action.player == "p1"
    assert action.card == site
    assert action.target_position == pos
    
    # Test that Action is immutable (frozen dataclass)
    with pytest.raises(Exception):  # Should raise FrozenInstanceError
        action.player = "p2"


def test_action_string_representation():
    """Test that Actions have readable string representations"""
    # Play site
    site = Card(
        instance_id="site1", card_id=1, name="Forest",
        type=CardType.SITE, owner="p1", rarity=Rarity.ORDINARY,
        slug="forest", variant_id=1
    )
    action = make_play_site_action("p1", site, Position(0, 0))
    assert "PlaySite" in str(action)
    assert "Forest" in str(action)
    
    # Move
    action = make_move_action("p1", "minion1", Position(1, 1))
    assert "Move" in str(action)
    
    # Pass
    action = make_pass_action("p1")
    assert "Pass" in str(action)


def test_enumerate_empty_state():
    """Test enumeration on a basic state with no actions available"""
    from setup import create_initial_state
    state = create_initial_state()
    
    # At start of game, in START phase, no actions should be enumerable
    actions = enumerate_legal_actions(state, "p1")
    
    # Should return empty list (only pass is available, and pass isn't enumerated)
    assert isinstance(actions, list)
    # Length might be 0 in START phase, but with_pass should always have at least 1
    
    # With pass should always have at least one action
    actions_with_pass = enumerate_legal_actions_with_pass(state, "p1")
    assert len(actions_with_pass) >= 1
    assert any(a.type == "pass" for a in actions_with_pass)


def test_evaluate_initial_state():
    """Test that state evaluation works on initial state"""
    from setup import create_initial_state
    state = create_initial_state()
    
    # Both players should start with roughly equal evaluation
    p1_eval = evaluate_state(state, "p1")
    p2_eval = evaluate_state(state, "p2")
    
    # Evaluations should be finite numbers
    assert isinstance(p1_eval, (int, float))
    assert isinstance(p2_eval, (int, float))
    
    # Initial state should be roughly balanced (within some margin)
    # Note: exact equality isn't required, just reasonable balance
    assert abs(p1_eval - p2_eval) < 100  # Arbitrary margin


def test_evaluate_winning_state():
    """Test that winning states have very high evaluation"""
    from setup import create_initial_state
    state = create_initial_state()
    
    # Simulate p1 winning
    state.winner = "p1"
    state.game_over = True
    
    p1_eval = evaluate_state(state, "p1")
    p2_eval = evaluate_state(state, "p2")
    
    # p1 should have very high eval (winning)
    assert p1_eval > 1000
    
    # p2 should have very low eval (losing)
    assert p2_eval < -1000


def test_evaluate_state_delta():
    """Test that state delta calculation works"""
    from setup import create_initial_state
    state1 = create_initial_state()
    state2 = create_initial_state()
    
    # Make state2 better for p1 (more life)
    state2.p1_avatar.life += 5
    
    delta = evaluate_state_delta(state1, state2, "p1")
    
    # Delta should be positive (state2 is better for p1)
    assert delta > 0


def test_execute_pass_action():
    """Test that pass action executes correctly"""
    from setup import create_initial_state
    state = create_initial_state()
    
    action = make_pass_action("p1")
    new_state, validation = execute_action(state, action)
    
    assert validation.valid
    # Pass doesn't change state
    assert new_state == state


def test_choose_action_returns_valid_action():
    """Test that choose_action returns a valid Action"""
    from setup import create_initial_state
    state = create_initial_state()
    
    # Move to MAIN phase where actions are possible
    from actions import start_phase
    state = start_phase(state)
    
    action = choose_action(state, "p1")
    
    # Should return an Action object
    assert isinstance(action, Action)
    assert action.player == "p1"
    
    # Action should be valid (pass is always valid)
    if action.type != "pass":
        # Try to execute it and verify it's legal
        _, validation = execute_action(state, action)
        assert validation.valid


def test_evaluate_all_actions():
    """Test that evaluate_all_actions returns sorted results"""
    from setup import create_initial_state
    from actions import start_phase
    
    state = create_initial_state()
    state = start_phase(state)
    
    evaluations = evaluate_all_actions(state, "p1")
    
    # Should return a list of tuples
    assert isinstance(evaluations, list)
    assert len(evaluations) > 0
    
    # Each element should be (Action, score, GameState)
    for action, score, new_state in evaluations:
        assert isinstance(action, Action)
        assert isinstance(score, (int, float))
        assert isinstance(new_state, GameState)
    
    # Should be sorted by score (descending)
    scores = [score for _, score, _ in evaluations]
    assert scores == sorted(scores, reverse=True)


def test_enumeration_respects_phase():
    """Test that actions are only enumerated in MAIN phase"""
    from setup import create_initial_state
    
    state = create_initial_state()
    
    # In START phase, no actions should be enumerated
    assert state.phase == Phase.START
    actions = enumerate_legal_actions(state, "p1")
    assert len(actions) == 0
    
    # Move to MAIN phase
    from actions import start_phase
    state = start_phase(state)
    assert state.phase == Phase.MAIN
    
    # Now actions might be available (at least pass)
    actions_with_pass = enumerate_legal_actions_with_pass(state, "p1")
    assert len(actions_with_pass) >= 1


def test_enumeration_respects_active_player():
    """Test that only active player can enumerate actions"""
    from setup import create_initial_state
    from actions import start_phase
    
    state = create_initial_state()
    state = start_phase(state)
    
    assert state.active_player == "p1"
    
    # p1 should have actions
    p1_actions = enumerate_legal_actions_with_pass(state, "p1")
    assert len(p1_actions) >= 1
    
    # p2 should only have pass (it's not their turn)
    p2_actions = enumerate_legal_actions_with_pass(state, "p2")
    # Should only be pass
    assert all(a.type == "pass" for a in p2_actions)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

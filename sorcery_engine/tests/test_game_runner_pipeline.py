"""
Tests for game_runner pipeline orchestration.
"""

import pytest

from actions import ValidationResult
from action_types import Action, ActionType
from game_runner import GameLogger, execute_bot_action
from tests.helpers import create_test_minion


def test_execute_bot_action_uses_pipeline_order(monkeypatch, game_state_main):
    state = game_state_main
    action = Action(type=ActionType.CAST_MAGIC, player=state.active_player)
    logger = GameLogger()
    calls: list[str] = []

    def fake_enumerate(s, p):
        calls.append("enumerate")
        assert s is state
        assert p == state.active_player
        return [action]

    def fake_choose(s, legal_actions):
        calls.append("choose")
        assert s is state
        assert legal_actions == [action]
        return action

    def fake_execute(s, chosen_action, mode=None, canonical_actions=None, **kwargs):
        calls.append("execute")
        assert s is state
        assert chosen_action == action
        return s, ValidationResult.ok()

    def fake_resolve(s):
        calls.append("resolve")
        return s

    def fake_validate(s):
        calls.append("validate")
        return True, []

    monkeypatch.setattr("game_runner.enumerate_legal_actions_with_pass", fake_enumerate)
    monkeypatch.setattr("game_runner.choose_bot_action", fake_choose)
    monkeypatch.setattr("game_runner.execute_action", fake_execute)
    monkeypatch.setattr("game_runner.resolve_state_based_effects", fake_resolve)
    monkeypatch.setattr("game_runner.validate_state_debug", fake_validate)

    new_state, should_end_main = execute_bot_action(state, logger, debug_validate=True)

    assert new_state is state
    assert should_end_main is False
    assert calls == ["enumerate", "choose", "execute", "resolve", "validate"]


def test_execute_bot_action_pass_ends_main_phase(monkeypatch, game_state_main):
    state = game_state_main
    action = Action(type=ActionType.PASS, player=state.active_player)
    logger = GameLogger()

    monkeypatch.setattr("game_runner.enumerate_legal_actions_with_pass", lambda s, p: [action])
    monkeypatch.setattr("game_runner.choose_bot_action", lambda s, legal_actions: action)
    monkeypatch.setattr(
        "game_runner.execute_action",
        lambda s, chosen_action, mode=None, canonical_actions=None, **kw: (s, ValidationResult.ok()),
    )
    monkeypatch.setattr("game_runner.resolve_state_based_effects", lambda s: s)
    monkeypatch.setattr("game_runner.validate_state_debug", lambda s: (True, []))

    _, should_end_main = execute_bot_action(state, logger, debug_validate=True)
    assert should_end_main is True


def test_execute_bot_action_raises_on_debug_invariant_failure(monkeypatch, game_state_main):
    state = game_state_main
    action = Action(type=ActionType.MOVE, player=state.active_player)
    logger = GameLogger()

    monkeypatch.setattr("game_runner.enumerate_legal_actions_with_pass", lambda s, p: [action])
    monkeypatch.setattr("game_runner.choose_bot_action", lambda s, legal_actions: action)
    monkeypatch.setattr(
        "game_runner.execute_action",
        lambda s, chosen_action, mode=None, canonical_actions=None, **kw: (s, ValidationResult.ok()),
    )
    monkeypatch.setattr("game_runner.resolve_state_based_effects", lambda s: s)
    monkeypatch.setattr("game_runner.validate_state_debug", lambda s: (False, ["broken state"]))

    with pytest.raises(RuntimeError):
        execute_bot_action(state, logger, debug_validate=True)

    assert any(log.action == "STATE_INVALID" for log in logger.logs)


def test_attack_logs_include_minion_names(monkeypatch, game_state_main):
    state = game_state_main
    attacker = create_test_minion("p1", "Attacker")
    defender = create_test_minion("p2", "Defender")
    state.register_card(attacker)
    state.register_card(defender)

    action = Action(
        type=ActionType.ATTACK_UNIT,
        player=state.active_player,
        source_id=attacker.instance_id,
        target_id=defender.instance_id,
    )
    logger = GameLogger()

    monkeypatch.setattr("game_runner.enumerate_legal_actions_with_pass", lambda s, p: [action])
    monkeypatch.setattr("game_runner.choose_bot_action", lambda s, legal_actions: action)
    monkeypatch.setattr(
        "game_runner.execute_action",
        lambda s, chosen_action, mode=None, canonical_actions=None, **kw: (s, ValidationResult.ok()),
    )
    monkeypatch.setattr("game_runner.resolve_state_based_effects", lambda s: s)
    monkeypatch.setattr("game_runner.validate_state_debug", lambda s: (True, []))

    execute_bot_action(state, logger, debug_validate=True)

    assert logger.logs[-1].action == "attack_unit"
    assert "Attacker" in logger.logs[-1].details
    assert "Defender" in logger.logs[-1].details

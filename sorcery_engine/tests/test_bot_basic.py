"""
Tests for the basic bot (bot_basic.choose_action).
"""

import pytest

from models import Phase, CardType, Position
from actions import play_site, cast_minion, advance_phase
from setup import get_avatar_starting_position
from bot_basic import choose_action
from tests.helpers import create_test_avatar, create_test_site, create_test_minion, create_test_decks
from setup import create_initial_game_state


def test_bot_returns_pass_when_not_main_phase(game_state_start):
    """In START phase the bot should return pass."""
    assert game_state_start.phase == Phase.START
    action, params = choose_action(game_state_start)
    assert action == "pass"
    assert params is None


def test_bot_returns_play_site_when_possible(game_state_main):
    """In MAIN, with site in hand and avatar not tapped, bot should choose play_site."""
    action, params = choose_action(game_state_main)
    assert action == "play_site"
    assert params is not None
    site_card, target_position, player = params
    assert site_card.type == CardType.SITE
    assert player == game_state_main.active_player
    # Executing the action should be valid
    new_state, result = play_site(game_state_main, site_card, target_position, player)
    assert result.valid


def test_bot_after_site_played_returns_cast_minion_or_pass(game_state_main):
    """With avatar tapped (site already played), bot cannot play_site; returns cast_minion or pass."""
    state = game_state_main
    site_card = next(c for c in state.p1_zones.hand if c.type == CardType.SITE)
    avatar_pos = get_avatar_starting_position("p1")
    state, _ = play_site(state, site_card, avatar_pos, "p1")
    assert state.p1_avatar.card.tapped
    action, params = choose_action(state)
    assert action in ("cast_minion", "pass")
    if action == "cast_minion":
        minion_card, target_position, player = params
        assert minion_card.type == CardType.MINION
        assert player == state.active_player
        new_state, result = cast_minion(state, minion_card, target_position, player)
        assert result.valid


def test_bot_returns_pass_when_nothing_to_do():
    """If not MAIN or no valid action, returns pass."""
    # State in END phase
    p1_avatar = create_test_avatar("p1")
    p2_avatar = create_test_avatar("p2")
    p1_atlas, p1_spellbook = create_test_decks("p1")
    p2_atlas, p2_spellbook = create_test_decks("p2")
    state = create_initial_game_state(
        p1_id="p1", p2_id="p2",
        p1_avatar_card=p1_avatar, p2_avatar_card=p2_avatar,
        p1_atlas=p1_atlas, p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
        first_player="p1", shuffle_seed=99,
    )
    state = advance_phase(state)  # START -> MAIN
    state = advance_phase(state)  # MAIN -> END
    assert state.phase == Phase.END
    action, params = choose_action(state)
    assert action == "pass"
    assert params is None


def test_bot_action_format():
    """Return must be (str, tuple) or (str, None)."""
    from setup import create_initial_game_state
    p1_avatar = create_test_avatar("p1")
    p2_avatar = create_test_avatar("p2")
    p1_atlas, p1_spellbook = create_test_decks("p1")
    p2_atlas, p2_spellbook = create_test_decks("p2")
    state = create_initial_game_state(
        p1_id="p1", p2_id="p2",
        p1_avatar_card=p1_avatar, p2_avatar_card=p2_avatar,
        p1_atlas=p1_atlas, p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
        first_player="p1", shuffle_seed=42,
    )
    state = advance_phase(state)
    action, params = choose_action(state)
    assert isinstance(action, str)
    assert action in ("play_site", "cast_minion", "pass")
    if action == "pass":
        assert params is None
    else:
        assert isinstance(params, tuple)
        assert len(params) == 3  # (card, position, player)

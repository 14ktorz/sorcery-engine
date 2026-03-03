"""
Pytest configuration and shared fixtures.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from setup import create_initial_game_state
from actions import advance_phase
from tests.helpers import (
    create_test_avatar,
    create_test_site,
    create_test_minion,
    create_test_decks,
)

@pytest.fixture
def game_state_start():
    """Initial game state (START phase, p1 active)."""
    p1_avatar = create_test_avatar("p1", "Fire Avatar")
    p2_avatar = create_test_avatar("p2", "Water Avatar")
    p1_atlas, p1_spellbook = create_test_decks("p1")
    p2_atlas, p2_spellbook = create_test_decks("p2")
    return create_initial_game_state(
        p1_id="p1",
        p2_id="p2",
        p1_avatar_card=p1_avatar,
        p2_avatar_card=p2_avatar,
        p1_atlas=p1_atlas,
        p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas,
        p2_spellbook=p2_spellbook,
        first_player="p1",
        shuffle_seed=42,
    )

@pytest.fixture
def game_state_main(game_state_start):
    """State in MAIN phase, player p1, ready to play site or minion."""
    return advance_phase(game_state_start)

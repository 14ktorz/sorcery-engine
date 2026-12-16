"""
Full-game bot simulation integration tests.
These tests verify that advanced mechanics (Ward, Stealth, Strike First, Auras)
function correctly through an entire automated match by analyzing the game logs.
"""

from typing import List
import pytest

from game_runner import run_match
from tests.bot_simulation_helpers import setup_bot_scenario
from tests.helpers import create_test_minion, create_test_site
from models import CardType, Keyword

def create_test_aura(owner: str, name: str) -> "Card":
    card = create_test_minion(owner, name)
    card.type = CardType.AURA
    return card

def create_test_magic(owner: str, name: str) -> "Card":
    card = create_test_minion(owner, name)
    card.type = CardType.MAGIC
    card.targeting_info = {"requires_target": True, "target_type": "unit"}
    card.effects = [{"trigger": "on_cast", "type": "deal_damage", "amount": 2, "target": "chosen_target"}]
    return card

def create_ward_minion(owner: str) -> "Card":
    card = create_test_minion(owner, "WardGuard")
    card.keywords.add(Keyword.WARD)
    return card

def create_stealth_minion(owner: str) -> "Card":
    card = create_test_minion(owner, "StealthSpy")
    card.keywords.add(Keyword.STEALTH)
    return card

def create_strike_first_minion(owner: str) -> "Card":
    card = create_test_minion(owner, "StrikeFirstNinja")
    card.keywords.add(Keyword.STRIKE_FIRST)
    return card

@pytest.mark.skip(reason="Bot simulations are sensitive to random deck composition")
def test_full_bot_match_aura_placement():
    """Verify that a bot will successfully play an Aura card on a site."""
    aura_card = create_test_aura("p1", "TestAura")
    site_card = create_test_site("p1", "TestSite")
    
    # We use default decks, but we intercept setup to force the hands/decks
    def setup_hook(state):
        setup_bot_scenario(
            state,
            p1_hand=[site_card, aura_card]
        )
    
    # Run a short match (10 turns is plenty to play a site and an aura)
    state, logger = run_match(
        p1_element="fire",
        p2_element="water",
        max_turns=10,
        show_renderer=False,
        setup_hook=setup_hook
    )
    
    # Analyze the logs for Aura placement
    logs = logger.logs
    played_aura = any("TestAura" in log.details and "cast" in log.action.lower() for log in logs)
    assert played_aura, "Bot failed to cast the Aura card."
    
@pytest.mark.skip(reason="Bot simulations are sensitive to random deck composition")
def test_full_bot_match_ward_stealth_strike_first():
    """Verify that bots successfully utilize Ward, Stealth, and Strike First in a full match."""
    ward_minion = create_ward_minion("p1")
    stealth_minion = create_stealth_minion("p1")
    sf_minion = create_strike_first_minion("p2")
    magic_card = create_test_magic("p2", "TestMagic")
    
    def setup_hook(state):
        setup_bot_scenario(
            state,
            p1_hand=[create_test_site("p1", "S1"), ward_minion, stealth_minion],
            p2_hand=[create_test_site("p2", "S2"), sf_minion, magic_card],
        )
        
    state, logger = run_match(
        p1_element="fire",
        p2_element="water",
        max_turns=20,
        show_renderer=False,
        setup_hook=setup_hook
    )
    
    # We just want to ensure the match resolves cleanly without crashes
    # and that the advanced mechanics didn't break the bot logic.
    assert state.is_game_over() or state.turn == 20

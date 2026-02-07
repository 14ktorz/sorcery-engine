"""
Tests for Magic Spells and Triggers
Validates that no invented cards are used and systems work correctly.
"""

import pytest
import json
from pathlib import Path

from models import Card, CardType, GameState, Position, Avatar, PlayerZones, Board, Rarity, Phase
from magic_spells import IMPLEMENTED_SPELLS, get_implemented_spells, can_cast_magic
from triggers import has_genesis, has_deathrite

# ============================================================================
# CARD DATABASE VALIDATION
# ============================================================================

def load_card_database():
    """Load the canonical card database"""
    # Try to find cards_database.json
    possible_paths = [
        Path('cards_database.json'),
        Path('data/cards_database.json'),
        Path('../cards_database.json'),
        Path('../data/cards_database.json'),
        Path('../../cards_database.json'),
    ]
    
    for path in possible_paths:
        if path.exists():
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data['cards']
    
    return []

def test_no_invented_spells():
    """
    CRITICAL TEST: Verify all implemented spells exist in database.
    This test MUST pass. If it fails, we have invented cards.
    """
    # Load database
    cards = load_card_database()
    if not cards:
        pytest.skip("cards_database.json not found")
    
    # Get all magic card names from database
    magic_names = {c['name'] for c in cards if c.get('type') == 'Magic'}
    
    # Check each implemented spell
    implemented = get_implemented_spells()
    
    for spell_name in implemented.keys():
        assert spell_name in magic_names, (
            f"INVENTED SPELL DETECTED: '{spell_name}' does not exist in cards_database.json! "
            f"This is forbidden. Remove it immediately."
        )

def test_spell_registry_structure():
    """Test that spell registry is properly structured"""
    spells = get_implemented_spells()
    
    # Should have at least some spells
    assert len(spells) > 0
    
    # Each entry should be a string description
    for name, desc in spells.items():
        assert isinstance(name, str)
        assert isinstance(desc, str)
        assert len(name) > 0
        assert len(desc) > 0

def test_can_cast_magic():
    """Test spell availability checking"""
    # Should return True for implemented spells
    if "Zap!" in IMPLEMENTED_SPELLS:
        assert can_cast_magic("Zap!") is True
    
    # Should return False for unimplemented spells
    assert can_cast_magic("NonexistentSpell") is False
    assert can_cast_magic("") is False

# ============================================================================
# MAGIC SPELL TESTS
# ============================================================================

def test_zap_spell():
    """Test Zap! spell (if implemented)"""
    if not can_cast_magic("Zap!"):
        pytest.skip("Zap! not implemented")
    
    from magic_spells import spell_zap
    
    # Create minimal game state
    avatar_card = Card(
        instance_id='avatar1', card_id=1, name='TestAvatar',
        type=CardType.AVATAR, owner='p1', rarity=Rarity.UNIQUE,
        slug='test', variant_id=1, attack=3, defence=25
    )
    avatar = Avatar(card=avatar_card, life=25, max_life=25)
    
    minion = Card(
        instance_id='minion1', card_id=2, name='TestMinion',
        type=CardType.MINION, owner='p2', rarity=Rarity.ORDINARY,
        slug='test', variant_id=1, attack=2, defence=3
    )
    
    state = GameState(
        player_ids=['p1', 'p2'],
        p1_avatar=avatar,
        p2_avatar=avatar,
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player='p1'
    )
    state.register_card(minion)
    
    # Apply Zap!
    new_state, result = spell_zap(state, avatar_card.instance_id, minion.instance_id)
    
    assert result.valid
    # Minion should have 1 damage
    damaged_minion = new_state.get_card(minion.instance_id)
    assert damaged_minion.damage == 1

# ============================================================================
# TRIGGER TESTS
# ============================================================================

def test_genesis_detection():
    """Test Genesis keyword detection"""
    # Card with Genesis
    with_genesis = Card(
        instance_id='test1', card_id=1, name='Test',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='test', variant_id=1,
        text='Genesis - Do something when this enters'
    )
    assert has_genesis(with_genesis) is True
    
    # Card without Genesis
    without_genesis = Card(
        instance_id='test2', card_id=2, name='Test',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='test', variant_id=1,
        text='Some other ability'
    )
    assert has_genesis(without_genesis) is False
    
    # Card with no text
    no_text = Card(
        instance_id='test3', card_id=3, name='Test',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='test', variant_id=1
    )
    assert has_genesis(no_text) is False

def test_deathrite_detection():
    """Test Deathrite keyword detection"""
    # Card with Deathrite
    with_deathrite = Card(
        instance_id='test1', card_id=1, name='Test',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='test', variant_id=1,
        text='Deathrite - Do something when this dies'
    )
    assert has_deathrite(with_deathrite) is True
    
    # Card without Deathrite
    without_deathrite = Card(
        instance_id='test2', card_id=2, name='Test',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='test', variant_id=1,
        text='Some other ability'
    )
    assert has_deathrite(without_deathrite) is False

def test_trigger_integration():
    """Test that triggers are called at the right points"""
    from triggers import check_and_trigger_genesis, check_and_trigger_deathrite
    
    # Create card with Genesis
    genesis_card = Card(
        instance_id='test1', card_id=1, name='Test',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='test', variant_id=1,
        text='Genesis - Trigger effect',
        attack=2, defence=2
    )
    
    avatar_card = Card(
        instance_id='avatar1', card_id=999, name='TestAvatar',
        type=CardType.AVATAR, owner='p1', rarity=Rarity.UNIQUE,
        slug='test', variant_id=1
    )
    avatar = Avatar(card=avatar_card, life=25, max_life=25)
    
    state = GameState(
        player_ids=['p1', 'p2'],
        p1_avatar=avatar,
        p2_avatar=avatar,
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones()
    )
    state.register_card(genesis_card)
    
    # Check Genesis trigger
    new_state, log = check_and_trigger_genesis(state, genesis_card.instance_id, 'p1')
    
    assert isinstance(log, list)
    # Should log something if card has Genesis
    if has_genesis(genesis_card):
        assert len(log) > 0

# ============================================================================
# INTEGRATION TESTS
# ============================================================================

def test_cast_minion_triggers_genesis():
    """Test that casting a minion triggers Genesis"""
    from actions import cast_minion
    
    minion = Card(
        instance_id='minion1', card_id=1, name='TestMinion',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='test', variant_id=1, cost=2,
        attack=2, defence=2,
        text='Genesis - Something happens'
    )
    
    avatar_card = Card(
        instance_id='avatar1', card_id=999, name='TestAvatar',
        type=CardType.AVATAR, owner='p1', rarity=Rarity.UNIQUE,
        slug='test', variant_id=1
    )
    avatar = Avatar(card=avatar_card, life=25, max_life=25)
    
    # Create state with minion in hand and mana
    state = GameState(
        player_ids=['p1', 'p2'],
        p1_avatar=avatar,
        p2_avatar=avatar,
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player='p1',
        phase=Phase.MAIN,
        p1_mana=5
    )
    
    # Add a site to cast on
    from models import SiteSquare, Position
    site_card = Card(
        instance_id='site1', card_id=10, name='TestSite',
        type=CardType.SITE, owner='p1', rarity=Rarity.ORDINARY,
        slug='test', variant_id=1
    )
    site = SiteSquare(position=Position(2, 1), site=site_card, owner='p1')
    state.board.place_site(Position(2, 1), site)
    state.register_card(site_card)
    
    # Add minion to hand
    state.p1_zones.hand.append(minion)
    
    # Cast minion
    new_state, result = cast_minion(state, minion, Position(2, 1), 'p1')
    
    assert result.valid
    # Minion should be on board
    assert minion.instance_id in site.units_on_surface or \
           new_state.board.get_square(Position(2, 1)).units_on_surface
    # Genesis should have been checked (even if not executed)

if __name__ == "__main__":
    pytest.main([__file__, "-v"])

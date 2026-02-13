"""
Tests for Abilities System
Tests keyword parsing, movement modifiers, and combat modifiers.
"""

import pytest
from models import Card, CardType, Position, Region, Location, Rarity
from abilities import (
    Keywords, parse_keywords_from_text, get_card_keywords,
    can_take_diagonal_step, get_available_regions_for_step,
    get_max_steps, should_strike_first, is_lethal_damage,
    can_be_targeted_by_attack, ignores_summoning_sickness
)

# ============================================================================
# KEYWORD PARSING TESTS
# ============================================================================

def test_parse_airborne():
    """Test parsing Airborne keyword"""
    text = "This unit has Airborne."
    keywords = parse_keywords_from_text(text)
    assert keywords.airborne is True
    assert keywords.burrowing is False

def test_parse_flying_alias():
    """Test parsing Flying as Airborne alias"""
    text = "Flying"
    keywords = parse_keywords_from_text(text)
    assert keywords.airborne is True

def test_parse_burrowing():
    """Test parsing Burrowing keyword"""
    text = "Burrowing - This unit can move underground."
    keywords = parse_keywords_from_text(text)
    assert keywords.burrowing is True
    assert keywords.submerge is False

def test_parse_submerge():
    """Test parsing Submerge keyword"""
    text = "Submerge (This unit can move underwater)"
    keywords = parse_keywords_from_text(text)
    assert keywords.submerge is True

def test_parse_voidwalk():
    """Test parsing Voidwalk keyword"""
    text = "Voidwalk - Can exist in the void"
    keywords = parse_keywords_from_text(text)
    assert keywords.voidwalk is True

def test_parse_movement_plus():
    """Test parsing Movement +X"""
    keywords = parse_keywords_from_text("Movement +2")
    assert keywords.movement_plus == 2
    
    keywords = parse_keywords_from_text("Movement +1")
    assert keywords.movement_plus == 1

def test_parse_strike_first():
    """Test parsing Strike First"""
    keywords = parse_keywords_from_text("This unit strikes first in combat")
    assert keywords.strike_first is True

def test_parse_lethal():
    """Test parsing Lethal"""
    keywords = parse_keywords_from_text("Lethal (Any damage kills)")
    assert keywords.lethal is True

def test_parse_ranged():
    """Test parsing Ranged"""
    keywords = parse_keywords_from_text("Ranged 2")
    assert keywords.ranged == 2
    
    keywords = parse_keywords_from_text("Ranged")
    assert keywords.ranged == 1  # Default

def test_parse_charge():
    """Test parsing Charge"""
    keywords = parse_keywords_from_text("Charge - Can tap when summoned")
    assert keywords.charge is True

def test_parse_defender_guard():
    """Test parsing Defender / Guard keyword aliases"""
    assert parse_keywords_from_text("Defender").defender is True
    assert parse_keywords_from_text("Guard").defender is True

def test_parse_stealth():
    """Test parsing Stealth"""
    keywords = parse_keywords_from_text("Stealth (Can't be targeted)")
    assert keywords.stealth is True

def test_parse_immobile():
    """Test parsing Immobile"""
    keywords = parse_keywords_from_text("Immobile - This unit can't move")
    assert keywords.immobile is True

def test_parse_multiple_keywords():
    """Test parsing multiple keywords"""
    text = "Airborne, Movement +1, Strike First"
    keywords = parse_keywords_from_text(text)
    assert keywords.airborne is True
    assert keywords.movement_plus == 1
    assert keywords.strike_first is True

# ============================================================================
# REGION VALIDATION TESTS
# ============================================================================

def test_can_exist_in_region():
    """Test region existence checking"""
    keywords = Keywords()
    
    # Everyone can be on surface
    assert keywords.can_exist_in_region(Region.SURFACE) is True
    
    # Need Burrowing for underground
    assert keywords.can_exist_in_region(Region.UNDERGROUND) is False
    keywords.burrowing = True
    assert keywords.can_exist_in_region(Region.UNDERGROUND) is True
    
    # Need Submerge for underwater
    keywords = Keywords(submerge=True)
    assert keywords.can_exist_in_region(Region.UNDERWATER) is True
    
    # Need Voidwalk for void
    keywords = Keywords(voidwalk=True)
    assert keywords.can_exist_in_region(Region.VOID) is True

def test_can_move_to_region():
    """Test region transition checking"""
    keywords = Keywords()
    
    # Can always stay on surface
    assert keywords.can_move_to_region(Region.SURFACE, Region.SURFACE) is True
    
    # Can't go underground without Burrowing
    assert keywords.can_move_to_region(Region.SURFACE, Region.UNDERGROUND) is False
    
    keywords.burrowing = True
    assert keywords.can_move_to_region(Region.SURFACE, Region.UNDERGROUND) is True
    assert keywords.can_move_to_region(Region.UNDERGROUND, Region.SURFACE) is True
    
    # Can't go between underground and underwater
    keywords = Keywords(burrowing=True, submerge=True)
    assert keywords.can_move_to_region(Region.UNDERGROUND, Region.UNDERWATER) is False

# ============================================================================
# MOVEMENT MODIFIER TESTS
# ============================================================================

def test_diagonal_movement():
    """Test diagonal movement with Airborne"""
    card = Card(
        instance_id='test1', card_id=1, name='Flyer',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='flyer', variant_id=1,
        text='Airborne'
    )
    
    from_pos = Position(1, 1)
    to_pos = Position(2, 2)  # Diagonal
    
    # Should be able to move diagonally
    assert can_take_diagonal_step(card, from_pos, to_pos) is True
    
    # Non-airborne can't
    card.text = None
    assert can_take_diagonal_step(card, from_pos, to_pos) is False

def test_max_steps():
    """Test step counting with Movement +X"""
    card = Card(
        instance_id='test1', card_id=1, name='Fast',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='fast', variant_id=1,
        text='Movement +2'
    )
    
    assert get_max_steps(card) == 3  # 1 base + 2 bonus
    
    # Immobile can't move
    card.text = 'Immobile'
    assert get_max_steps(card) == 0

# ============================================================================
# COMBAT MODIFIER TESTS
# ============================================================================

def test_strike_first_order():
    """Test strike order determination"""
    striker = Card(
        instance_id='test1', card_id=1, name='Quick',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='quick', variant_id=1,
        text='Strike First'
    )
    
    normal = Card(
        instance_id='test2', card_id=2, name='Normal',
        type=CardType.MINION, owner='p2', rarity=Rarity.ORDINARY,
        slug='normal', variant_id=1
    )
    
    # Striker goes first
    striker_first, normal_first = should_strike_first(striker, normal)
    assert striker_first is True
    assert normal_first is False
    
    # Both strike first = simultaneous
    normal.text = 'Strike First'
    striker_first, normal_first = should_strike_first(striker, normal)
    assert striker_first is True
    assert normal_first is True

def test_lethal_damage():
    """Test Lethal keyword"""
    lethal_card = Card(
        instance_id='test1', card_id=1, name='Assassin',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='assassin', variant_id=1,
        text='Lethal'
    )
    
    normal_card = Card(
        instance_id='test2', card_id=2, name='Normal',
        type=CardType.MINION, owner='p2', rarity=Rarity.ORDINARY,
        slug='normal', variant_id=1
    )
    
    # Any positive damage is lethal
    assert is_lethal_damage(lethal_card, 1) is True
    assert is_lethal_damage(lethal_card, 100) is True
    assert is_lethal_damage(lethal_card, 0) is False
    
    # Normal damage is not lethal
    assert is_lethal_damage(normal_card, 1) is False

def test_airborne_targeting():
    """Test Airborne targeting restrictions"""
    airborne = Card(
        instance_id='test1', card_id=1, name='Flyer',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='flyer', variant_id=1,
        text='Airborne'
    )
    
    ground = Card(
        instance_id='test2', card_id=2, name='Walker',
        type=CardType.MINION, owner='p2', rarity=Rarity.ORDINARY,
        slug='walker', variant_id=1
    )
    
    # Ground unit can't target airborne
    assert can_be_targeted_by_attack(airborne, ground) is False
    
    # Airborne can target airborne
    assert can_be_targeted_by_attack(airborne, airborne) is True
    
    # Airborne can target ground
    assert can_be_targeted_by_attack(ground, airborne) is True

def test_ranged_can_target_airborne():
    """Ranged units can target Airborne units."""
    airborne = Card(
        instance_id='test1', card_id=1, name='Flyer',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='flyer', variant_id=1,
        text='Airborne'
    )

    ranged = Card(
        instance_id='test2', card_id=2, name='Archer',
        type=CardType.MINION, owner='p2', rarity=Rarity.ORDINARY,
        slug='archer', variant_id=1,
        text='Ranged'
    )

    assert can_be_targeted_by_attack(airborne, ranged) is True

def test_charge_summoning_sickness():
    """Test Charge keyword bypasses summoning sickness"""
    charge_card = Card(
        instance_id='test1', card_id=1, name='Charger',
        type=CardType.MINION, owner='p1', rarity=Rarity.ORDINARY,
        slug='charger', variant_id=1,
        text='Charge'
    )
    
    normal_card = Card(
        instance_id='test2', card_id=2, name='Normal',
        type=CardType.MINION, owner='p2', rarity=Rarity.ORDINARY,
        slug='normal', variant_id=1
    )
    
    assert ignores_summoning_sickness(charge_card) is True
    assert ignores_summoning_sickness(normal_card) is False

# ============================================================================
# INTEGRATION TEST
# ============================================================================

def test_complete_card_keywords():
    """Test getting all keywords from a complex card"""
    card = Card(
        instance_id='test1', card_id=1, name='Dragon',
        type=CardType.MINION, owner='p1', rarity=Rarity.ELITE,
        slug='dragon', variant_id=1,
        attack=5, defence=5,
        text='Airborne, Movement +1, Strike First'
    )
    
    keywords = get_card_keywords(card)
    
    assert keywords.airborne is True
    assert keywords.movement_plus == 1
    assert keywords.strike_first is True
    assert keywords.has_movement_ability() is True

if __name__ == "__main__":
    pytest.main([__file__, "-v"])

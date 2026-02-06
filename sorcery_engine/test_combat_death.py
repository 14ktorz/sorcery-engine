#!/usr/bin/env python3
"""
Test: Minions die immediately after combat
Tests two critical rules:
1. Both minions die if both deal lethal damage (simultaneous strikes)
2. Death happens IMMEDIATELY after combat, not in end phase
"""

import sys
sys.path.insert(0, 'src')

from models import GameState, Card, CardType, Position, PlayerZones, Board, Avatar
from actions import attack_unit, check_minion_deaths
from state_consistency import validate_state_consistency, print_card_location_report


def create_test_minion(name: str, attack: int, defence: int, owner: str) -> Card:
    """Helper to create a test minion"""
    from models import Rarity
    return Card(
        instance_id=f"test_{name.lower().replace(' ', '_')}",
        card_id=999,  # Test card ID
        name=name,
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=f"test-{name.lower().replace(' ', '_')}",
        variant_id=999,
        attack=attack,
        defence=defence,
        damage=0,
        tapped=False,
        summoning_sick=False,
        cost=3,
        thresholds={}
    )


def test_both_die_in_combat():
    """Test that both minions die when both deal lethal damage"""
    print("=" * 60)
    print("TEST 1: Both minions die in simultaneous combat")
    print("=" * 60)
    
    # Use setup to create proper game state
    from setup import create_initial_game_state
    
    # Create minimal card lists
    p1_cards = {"spellbook": [], "atlas": []}
    p2_cards = {"spellbook": [], "atlas": []}
    
    # Create avatars (will be replaced)
    p1_avatar = create_test_minion("P1 Avatar", 10, 10, "p1")
    p2_avatar = create_test_minion("P2 Avatar", 10, 10, "p2")
    
    state = create_initial_game_state(p1_cards, p2_cards, p1_avatar, p2_avatar)
    
    # Create two 2/2 minions that will kill each other
    minion_a = create_test_minion("Warrior A", 2, 2, "p1")
    minion_b = create_test_minion("Warrior B", 2, 2, "p2")
    
    # Place them on board at same location
    pos = Position(2, 1)
    
    # Ensure square exists
    if pos not in state.board.squares or state.board.squares[pos] is None:
        from models import Square
        state.board.squares[pos] = Square()
    
    state.board.squares[pos].units_on_surface.append(minion_a.instance_id)
    state.board.squares[pos].units_on_surface.append(minion_b.instance_id)
    
    # Register cards
    state.register_card(minion_a)
    state.register_card(minion_b)
    
    print(f"\nBEFORE COMBAT:")
    print(f"  {minion_a.name}: {minion_a.damage}/{minion_a.defence} damage")
    print(f"  {minion_b.name}: {minion_b.damage}/{minion_b.defence} damage")
    print(f"  Board: {len(state.board.squares[pos].units_on_surface)} units")
    print(f"  P1 Graveyard: {len(state.p1_zones.graveyard)} cards")
    print(f"  P2 Graveyard: {len(state.p2_zones.graveyard)} cards")
    
    # Execute attack
    print(f"\n>>> {minion_a.name} attacks {minion_b.name}")
    new_state, result = attack_unit(state, minion_a.instance_id, minion_b.instance_id, "p1")
    
    if not result.valid:
        print(f"❌ Attack failed: {result.error}")
        return False
    
    print(f"\nAFTER COMBAT:")
    
    # Check if minions still exist
    minion_a_after = new_state.get_card(minion_a.instance_id)
    minion_b_after = new_state.get_card(minion_b.instance_id)
    
    if minion_a_after:
        print(f"  {minion_a.name}: {minion_a_after.damage}/{minion_a_after.defence} damage")
    else:
        print(f"  {minion_a.name}: CARD NOT FOUND")
    
    if minion_b_after:
        print(f"  {minion_b.name}: {minion_b_after.damage}/{minion_b_after.defence} damage")
    else:
        print(f"  {minion_b.name}: CARD NOT FOUND")
    
    # Check board
    units_on_board = len(new_state.board.squares[pos].units_on_surface)
    print(f"  Board: {units_on_board} units")
    
    # Check graveyards
    p1_graveyard = len(new_state.p1_zones.graveyard)
    p2_graveyard = len(new_state.p2_zones.graveyard)
    print(f"  P1 Graveyard: {p1_graveyard} cards")
    print(f"  P2 Graveyard: {p2_graveyard} cards")
    
    # Validate state consistency
    print("\nVALIDATING STATE CONSISTENCY:")
    is_valid, errors = validate_state_consistency(new_state)
    if is_valid:
        print("  ✅ State is consistent")
    else:
        print("  ❌ State has errors:")
        for error in errors:
            print(f"     - {error}")
    
    # Test assertions
    print("\nASSERTIONS:")
    
    success = True
    
    # Both should have taken 2 damage (2/2 minions)
    if minion_a_after and minion_a_after.damage >= minion_a_after.defence:
        print(f"  ✅ {minion_a.name} took lethal damage")
    else:
        print(f"  ❌ {minion_a.name} should have taken lethal damage")
        success = False
    
    if minion_b_after and minion_b_after.damage >= minion_b_after.defence:
        print(f"  ✅ {minion_b.name} took lethal damage")
    else:
        print(f"  ❌ {minion_b.name} should have taken lethal damage")
        success = False
    
    # Both should be removed from board
    if units_on_board == 0:
        print(f"  ✅ Board is clear (0 units)")
    else:
        print(f"  ❌ Board should be clear but has {units_on_board} units")
        success = False
    
    # Both should be in graveyards
    if p1_graveyard == 1:
        print(f"  ✅ P1 graveyard has 1 card")
    else:
        print(f"  ❌ P1 graveyard should have 1 card but has {p1_graveyard}")
        success = False
    
    if p2_graveyard == 1:
        print(f"  ✅ P2 graveyard has 1 card")
    else:
        print(f"  ❌ P2 graveyard should have 1 card but has {p2_graveyard}")
        success = False
    
    # State should be consistent
    if is_valid:
        print(f"  ✅ State is consistent")
    else:
        print(f"  ❌ State has consistency errors")
        success = False
    
    print("\n" + "=" * 60)
    if success:
        print("✅ TEST PASSED: Both minions died and were removed properly")
    else:
        print("❌ TEST FAILED: See errors above")
    print("=" * 60)
    
    return success


if __name__ == "__main__":
    success = test_both_die_in_combat()
    sys.exit(0 if success else 1)

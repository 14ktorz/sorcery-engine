"""
Test state_consistency module

Verifies that:
1. Cards in different zones are detected as violations
2. Cards in multiple regions on board are ALLOWED (oversized minions)
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from models import GameState, Card, CardType, Rarity, Board, PlayerZones, Position
from state_consistency import validate_state_consistency, find_card_location


def create_test_card(instance_id, owner="p1"):
    """Create a simple test card"""
    return Card(
        instance_id=instance_id,
        card_id=1,
        name=f"Test Card {instance_id}",
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="test",
        variant_id=1,
        attack=1,
        defence=1
    )


def test_card_in_multiple_zones_is_invalid():
    """Test: Card in hand AND board should be INVALID"""
    print("Test 1: Card in hand AND board (INVALID)...")
    
    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=None,
        p2_avatar=None,
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        turn=1
    )
    
    card = create_test_card("test_card_1", "p1")
    
    # Add to hand
    state.p1_zones.hand.append(card)
    
    # Also add to board (INVALID!)
    pos = Position(1, 1)
    
    # Create square if needed
    from models import SiteSquare
    if pos not in state.board.squares or state.board.squares[pos] is None:
        state.board.squares[pos] = SiteSquare(position=pos, site=None, owner="p1")
    
    state.board.squares[pos].units_on_surface.append(card.instance_id)
    
    # Validate
    is_valid, errors = validate_state_consistency(state)
    
    assert not is_valid, "Should detect card in multiple zones"
    assert len(errors) > 0, "Should have error messages"
    assert "multiple zones" in errors[0].lower(), "Error should mention multiple zones"
    
    print(f"  ✓ Correctly detected violation: {errors[0]}")


def test_card_in_multiple_regions_is_valid():
    """Test: Card in surface AND underground should be VALID (oversized)"""
    print("\nTest 2: Card in surface AND underground (VALID - oversized)...")
    
    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=None,
        p2_avatar=None,
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        turn=1
    )
    
    card = create_test_card("oversized_minion", "p1")
    
    # Add to multiple regions on board (VALID for oversized!)
    pos = Position(1, 1)
    
    # Create square if needed
    from models import SiteSquare
    if pos not in state.board.squares or state.board.squares[pos] is None:
        state.board.squares[pos] = SiteSquare(position=pos, site=None, owner="p1")
    
    state.board.squares[pos].units_on_surface.append(card.instance_id)
    state.board.squares[pos].units_underground.append(card.instance_id)
    
    # Validate
    is_valid, errors = validate_state_consistency(state)
    
    assert is_valid, f"Oversized minion in multiple regions should be valid. Errors: {errors}"
    assert len(errors) == 0, "Should have no errors for oversized minion"
    
    print("  ✓ Correctly allowed oversized minion in multiple regions")


def test_find_location_returns_board_for_any_region():
    """Test: find_card_location returns 'board' regardless of region"""
    print("\nTest 3: find_card_location returns 'board' for any region...")
    
    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=None,
        p2_avatar=None,
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        turn=1
    )
    
    card = create_test_card("test_card_2", "p1")
    
    # Add to surface
    pos = Position(2, 2)
    
    # Create square if needed
    from models import SiteSquare
    if pos not in state.board.squares or state.board.squares[pos] is None:
        state.board.squares[pos] = SiteSquare(position=pos, site=None, owner="p1")
    
    state.board.squares[pos].units_on_surface.append(card.instance_id)
    
    location = find_card_location(state, card.instance_id)
    
    assert location == "board", f"Expected 'board', got '{location}'"
    
    print("  ✓ Correctly returned 'board' for surface unit")
    
    # Now also add to underground (oversized)
    state.board.squares[pos].units_underground.append(card.instance_id)
    
    location2 = find_card_location(state, card.instance_id)
    
    assert location2 == "board", f"Expected 'board' for oversized, got '{location2}'"
    
    print("  ✓ Correctly returned 'board' for oversized unit")


def test_card_in_hand_only_is_valid():
    """Test: Card only in hand is valid"""
    print("\nTest 4: Card only in hand (VALID)...")
    
    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=None,
        p2_avatar=None,
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        turn=1
    )
    
    card = create_test_card("test_card_3", "p1")
    state.p1_zones.hand.append(card)
    
    is_valid, errors = validate_state_consistency(state)
    
    assert is_valid, f"Card in hand only should be valid. Errors: {errors}"
    
    print("  ✓ Card in hand only is valid")


def main():
    print("="*60)
    print("STATE CONSISTENCY TESTS")
    print("="*60)
    
    try:
        test_card_in_multiple_zones_is_invalid()
        test_card_in_multiple_regions_is_valid()
        test_find_location_returns_board_for_any_region()
        test_card_in_hand_only_is_valid()
        
        print("\n" + "="*60)
        print("✅ ALL TESTS PASSED!")
        print("="*60)
        print("\nState consistency module working correctly:")
        print("  ✓ Detects cards in multiple zones (INVALID)")
        print("  ✓ Allows cards in multiple regions on board (VALID)")
        print("  ✓ find_card_location returns zone, not region")
        print()
        
        return 0
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())

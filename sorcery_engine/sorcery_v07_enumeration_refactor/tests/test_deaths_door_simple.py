"""
Simple test for Death's Door System (no pytest needed)
Run: python3 test_deaths_door_simple.py
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from models import GameState, Avatar, Card, CardType, Rarity, Position, Board, PlayerZones
from actions import apply_damage_to_avatar, apply_life_loss_to_avatar, can_avatar_gain_life


def create_test_avatar(owner="p1", life=25):
    """Create a test avatar"""
    avatar_card = Card(
        instance_id=f"avatar_{owner}",
        card_id=1,
        name="Test Avatar",
        type=CardType.AVATAR,
        owner=owner,
        rarity=Rarity.UNIQUE,
        slug="test",
        variant_id=1,
        attack=3
    )
    return Avatar(card=avatar_card, life=life, max_life=25)


def create_test_state():
    """Create minimal game state"""
    p1_avatar = create_test_avatar("p1")
    p2_avatar = create_test_avatar("p2")
    
    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=p1_avatar,
        p2_avatar=p2_avatar,
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        turn=1  # FIXED: use 'turn' not 'turn'
    )
    
    return state


def test_normal_damage():
    """Test 1: Normal damage reduces life"""
    print("Test 1: Normal damage reduces life...")
    state = create_test_state()
    assert state.p1_avatar.life == 25, "Starting life should be 25"
    
    new_state = apply_damage_to_avatar(state, "p1", 10)
    
    assert new_state.p1_avatar.life == 15, f"Life should be 15, got {new_state.p1_avatar.life}"
    assert not new_state.p1_avatar.at_deaths_door, "Should not be at death's door"
    assert not new_state.game_over, "Game should not be over"
    print("✓ PASS")


def test_enters_deaths_door():
    """Test 2: Avatar enters death's door when life reaches 0"""
    print("\nTest 2: Avatar enters death's door...")
    state = create_test_state()
    state.p1_avatar.life = 5
    
    new_state = apply_damage_to_avatar(state, "p1", 10)
    
    assert new_state.p1_avatar.life == 0, f"Life should be 0, got {new_state.p1_avatar.life}"
    assert new_state.p1_avatar.at_deaths_door, "Should be at death's door"
    assert new_state.p1_avatar.deaths_door_immunity_turn == 1, "Immunity turn should be set"
    assert not new_state.game_over, "Game not over yet (immune this turn)"
    print("✓ PASS")


def test_immune_same_turn():
    """Test 3: Avatar immune to damage on turn they enter death's door"""
    print("\nTest 3: Immune to damage same turn...")
    state = create_test_state()
    state.p1_avatar.life = 1
    state.turn = 5
    
    # First damage - enters death's door
    new_state = apply_damage_to_avatar(state, "p1", 1)
    assert new_state.p1_avatar.at_deaths_door, "Should be at death's door"
    assert new_state.p1_avatar.deaths_door_immunity_turn == 5, "Immunity turn should be 5"
    assert not new_state.game_over, "Not game over yet"
    
    # Second damage same turn - immune!
    new_state2 = apply_damage_to_avatar(new_state, "p1", 100)
    assert not new_state2.game_over, "Still immune - game not over"
    assert new_state2.p1_avatar.life == 0, "Life stays at 0"
    print("✓ PASS")


def test_death_blow():
    """Test 4: Death blow after immunity ends"""
    print("\nTest 4: Death blow after immunity...")
    state = create_test_state()
    state.p1_avatar.at_deaths_door = True
    state.p1_avatar.life = 0
    state.p1_avatar.deaths_door_immunity_turn = 5
    state.turn = 6  # Next turn
    
    # Any damage = death blow
    new_state = apply_damage_to_avatar(state, "p1", 1)
    
    assert new_state.game_over, "Game should be over"
    assert new_state.winner == "p2", f"P2 should win, got {new_state.winner}"
    print("✓ PASS")


def test_life_loss_enters_deaths_door():
    """Test 5: Life loss can enter death's door"""
    print("\nTest 5: Life loss enters death's door...")
    state = create_test_state()
    state.p1_avatar.life = 3
    
    new_state = apply_life_loss_to_avatar(state, "p1", 5)
    
    assert new_state.p1_avatar.life == 0, "Life should be 0"
    assert new_state.p1_avatar.at_deaths_door, "Should be at death's door"
    assert not new_state.game_over, "Life loss never causes death blow"
    print("✓ PASS")


def test_life_loss_cannot_death_blow():
    """Test 6: Life loss cannot cause death blow"""
    print("\nTest 6: Life loss cannot cause death blow...")
    state = create_test_state()
    state.p1_avatar.at_deaths_door = True
    state.p1_avatar.life = 0
    state.p1_avatar.deaths_door_immunity_turn = 5
    state.turn = 6  # Immunity ended
    
    # Life loss - still no death blow
    new_state = apply_life_loss_to_avatar(state, "p1", 10)
    
    assert not new_state.game_over, "Life loss never causes death blow (pg 23)"
    assert new_state.p1_avatar.life == 0, "Life stays at 0"
    print("✓ PASS")


def test_cannot_gain_life():
    """Test 7: Cannot gain life at death's door"""
    print("\nTest 7: Cannot gain life at death's door...")
    avatar = create_test_avatar("p1")
    assert can_avatar_gain_life(avatar), "Normal avatar can gain life"
    
    avatar.at_deaths_door = True
    assert not can_avatar_gain_life(avatar), "Avatar at death's door cannot gain life"
    print("✓ PASS")


def test_scenario_typical():
    """Test 8: Typical death sequence scenario"""
    print("\nTest 8: Typical death sequence...")
    state = create_test_state()
    state.p1_avatar.life = 3
    state.turn = 10
    
    # Turn 10: Goes to death's door
    state1 = apply_damage_to_avatar(state, "p1", 5)
    assert state1.p1_avatar.at_deaths_door
    assert not state1.game_over, "Still turn 10 - immune"
    
    # Still turn 10: Another attack - still immune
    state2 = apply_damage_to_avatar(state1, "p1", 100)
    assert not state2.game_over, "Still immune"
    
    # Turn 11: Immunity ended
    state2.turn = 11
    state3 = apply_damage_to_avatar(state2, "p1", 1)
    assert state3.game_over, "Death blow!"
    assert state3.winner == "p2"
    print("✓ PASS")


def main():
    print("="*70)
    print("DEATH'S DOOR SYSTEM - TEST SUITE")
    print("="*70)
    
    try:
        test_normal_damage()
        test_enters_deaths_door()
        test_immune_same_turn()
        test_death_blow()
        test_life_loss_enters_deaths_door()
        test_life_loss_cannot_death_blow()
        test_cannot_gain_life()
        test_scenario_typical()
        
        print("\n" + "="*70)
        print("✅ ALL TESTS PASSED!")
        print("="*70)
        print("\nDeath's Door system is working correctly:")
        print("  ✓ Damage reduces life normally")
        print("  ✓ Avatar enters death's door at 0 life")
        print("  ✓ Immune to damage for rest of turn")
        print("  ✓ Death blow after immunity ends")
        print("  ✓ Life loss can enter death's door")
        print("  ✓ Life loss CANNOT cause death blow")
        print("  ✓ Cannot gain life at death's door")
        print()
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())

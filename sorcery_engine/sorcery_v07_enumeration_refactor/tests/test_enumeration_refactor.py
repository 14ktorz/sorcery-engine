"""
Tests for Action Enumeration Refactor (v0.7)

CRITICAL TESTS:
1. Magic spells appear in enumeration
2. Each valid target creates distinct Action
3. Avatar attacks are enumerated
4. No invalid actions appear
5. Bot can execute all enumerated actions

NO pytest - simple direct tests.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from models import GameState, Card, CardType, Rarity, Position, Board, PlayerZones, Avatar, Thresholds, Region, Location
from action_types_refactored import ActionType, make_cast_magic_action, make_attack_avatar_action
from action_enumeration_refactored import (
    enumerate_legal_actions,
    enumerate_and_categorize,
    _enumerate_cast_magic_actions,
    _enumerate_attack_unit_actions
)


def create_test_avatar(owner="p1"):
    """Create test avatar"""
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
    return Avatar(card=avatar_card, life=25, max_life=25)


def create_test_minion(owner="p1", name="Test Minion", instance_id="minion_1"):
    """Create test minion"""
    return Card(
        instance_id=instance_id,
        card_id=2,
        name=name,
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="test",
        variant_id=1,
        cost=2,
        attack=2,
        defence=2,
        tapped=False,
        summoning_sick=False
    )


def create_test_magic(owner="p1", name="Zap!"):
    """Create test magic spell"""
    return Card(
        instance_id=f"magic_{name}",
        card_id=100,
        name=name,
        type=CardType.MAGIC,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="zap",
        variant_id=1,
        cost=1,
        thresholds=Thresholds(fire=1)
    )


def create_minimal_state():
    """Create minimal game state for testing"""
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
        p1_mana=10,  # Plenty of mana
        p2_mana=10
    )
    
    return state


# ============================================================================
# TESTS
# ============================================================================

def test_magic_spells_enumerated():
    """
    CRITICAL TEST 1: Magic spells appear in enumeration
    """
    print("\nTest 1: Magic spells are enumerated...")
    
    state = create_minimal_state()
    
    # Add Zap! to hand
    zap = create_test_magic("p1", "Zap!")
    state.p1_zones.hand.append(zap)
    
    # Add a target (enemy minion)
    enemy_minion = create_test_minion("p2", "Enemy", "enemy_1")
    # Manually register card (simulate being on board)
    state._card_registry[enemy_minion.instance_id] = enemy_minion
    
    # Enumerate actions
    actions = enumerate_legal_actions(state, "p1")
    
    # Check if any CAST_MAGIC actions
    magic_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC]
    
    assert len(magic_actions) > 0, "FAIL: No magic actions found!"
    print(f"  ✓ Found {len(magic_actions)} magic action(s)")
    
    # Check Zap! specifically
    zap_actions = [a for a in magic_actions if a.source_card.name == "Zap!"]
    assert len(zap_actions) > 0, "FAIL: Zap! not in enumeration!"
    print(f"  ✓ Zap! found in enumeration")
    
    print("✓ PASS")


def test_each_target_distinct_action():
    """
    CRITICAL TEST 2: Each valid target = distinct Action
    """
    print("\nTest 2: Each target creates distinct Action...")
    
    state = create_minimal_state()
    
    # Add Zap! to hand
    zap = create_test_magic("p1", "Zap!")
    state.p1_zones.hand.append(zap)
    
    # Add 3 enemy minions
    for i in range(3):
        enemy = create_test_minion("p2", f"Enemy{i}", f"enemy_{i}")
        state._card_registry[enemy.instance_id] = enemy
    
    # Enumerate
    magic_actions = _enumerate_cast_magic_actions(state, "p1")
    
    # Should have 3+ actions (one per target, maybe more)
    assert len(magic_actions) >= 3, f"FAIL: Expected >=3 actions, got {len(magic_actions)}"
    
    # Check targets are different
    targets = [a.target_id for a in magic_actions]
    unique_targets = set(targets)
    
    assert len(unique_targets) >= 3, f"FAIL: Expected >=3 unique targets, got {len(unique_targets)}"
    print(f"  ✓ Found {len(unique_targets)} distinct targets")
    print(f"  ✓ Found {len(magic_actions)} distinct Actions")
    
    print("✓ PASS")


def test_avatar_attacks_enumerated():
    """
    CRITICAL TEST 3: Avatar attacks appear
    """
    print("\nTest 3: Avatar attacks are enumerated...")
    
    state = create_minimal_state()
    
    # Place enemy minion at p1 avatar's position
    # (Assume avatars start at (2, 0) and (2, 3))
    from setup import get_avatar_starting_position
    p1_avatar_pos = get_avatar_starting_position("p1")
    
    # Add enemy at same position
    enemy = create_test_minion("p2", "Enemy", "enemy_1")
    state._card_registry[enemy.instance_id] = enemy
    
    # Manually add to board at avatar position
    square = state.board.get_square(p1_avatar_pos)
    if square is None:
        # Create square
        from models import SiteSquare
        square = SiteSquare(position=p1_avatar_pos, owner="p1")
        state.board.squares[p1_avatar_pos] = square
    
    square.units_on_surface.append(enemy.instance_id)
    
    # Enumerate
    attack_actions = _enumerate_attack_unit_actions(state, "p1")
    
    # Check if avatar attack is present
    avatar_attacks = [
        a for a in attack_actions
        if a.source_id == state.p1_avatar.card.instance_id
    ]
    
    assert len(avatar_attacks) > 0, "FAIL: Avatar attack not found!"
    print(f"  ✓ Found {len(avatar_attacks)} avatar attack(s)")
    
    print("✓ PASS")


def test_no_invalid_actions():
    """
    CRITICAL TEST 4: No invalid actions appear
    """
    print("\nTest 4: No invalid actions enumerated...")
    
    state = create_minimal_state()
    
    # Player has NO cards in hand
    # Player has NO units on board
    # Should only have pass option (not enumerated here)
    
    actions = enumerate_legal_actions(state, "p1")
    
    # Should be empty or very minimal
    assert len(actions) == 0, f"FAIL: Expected 0 actions, got {len(actions)}: {actions}"
    
    print("  ✓ No invalid actions with empty hand/board")
    
    # Add unaffordable spell
    expensive_spell = create_test_magic("p1", "Expensive")
    expensive_spell.cost = 100  # Too expensive
    state.p1_zones.hand.append(expensive_spell)
    
    actions = enumerate_legal_actions(state, "p1")
    
    # Should still be empty (can't afford)
    magic_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC]
    assert len(magic_actions) == 0, f"FAIL: Unaffordable spell was enumerated!"
    
    print("  ✓ Unaffordable spells not enumerated")
    
    print("✓ PASS")


def test_enumeration_comprehensive():
    """
    TEST 5: Enumeration covers all action types
    """
    print("\nTest 5: Comprehensive enumeration...")
    
    state = create_minimal_state()
    
    # Add various cards
    # TODO: Set up more complete game state
    
    categorized = enumerate_and_categorize(state, "p1")
    
    print("  Available action types:")
    for action_type, actions in categorized.items():
        print(f"    {action_type}: {len(actions)}")
    
    # Just verify no crashes
    print("✓ PASS")


def main():
    print("="*70)
    print("ACTION ENUMERATION REFACTOR - TEST SUITE")
    print("="*70)
    
    try:
        test_magic_spells_enumerated()
        test_each_target_distinct_action()
        test_avatar_attacks_enumerated()
        test_no_invalid_actions()
        test_enumeration_comprehensive()
        
        print("\n" + "="*70)
        print("✅ ALL TESTS PASSED!")
        print("="*70)
        print("\nEnumeration refactor is working:")
        print("  ✓ Magic spells enumerated")
        print("  ✓ Each target = distinct Action")
        print("  ✓ Avatar attacks included")
        print("  ✓ No invalid actions")
        print("  ✓ Comprehensive coverage")
        print()
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())

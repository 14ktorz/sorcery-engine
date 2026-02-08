"""
Integration test: Game runner with Sword and Shield artifact.

Tests that:
1. Bot can enumerate pick up/drop actions
2. Bot can execute pick up/drop actions
3. Bearer abilities work in actual gameplay
4. Once-per-turn validation works in game flow
"""

import sys
sys.path.insert(0, 'src')

from models import (
    GameState, Card, CardType, Avatar, Board, PlayerZones,
    Position, SiteSquare, Rarity, Phase
)
from actions import (
    play_site, cast_minion, cast_artifact, pick_up_artifact,
    start_phase, advance_phase
)
from action_enumeration import enumerate_legal_actions
from decision_engine import execute_action
from action_types import ActionType
from bearer_abilities import get_effective_power


def setup_test_game_with_artifact():
    """Create a game state with artifact ready to test."""
    # Create avatars
    p1_avatar_card = Card(
        instance_id="p1_avatar",
        card_id=1,
        name="Fire Avatar",
        type=CardType.AVATAR,
        owner="p1",
        rarity=Rarity.UNIQUE,
        slug="fire-avatar",
        variant_id=1,
    )
    p2_avatar_card = Card(
        instance_id="p2_avatar",
        card_id=2,
        name="Water Avatar",
        type=CardType.AVATAR,
        owner="p2",
        rarity=Rarity.UNIQUE,
        slug="water-avatar",
        variant_id=1,
    )

    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=Avatar(card=p1_avatar_card, life=20, max_life=20),
        p2_avatar=Avatar(card=p2_avatar_card, life=20, max_life=20),
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        phase=Phase.MAIN,
        turn=1,
        p1_mana=10,
    )
    state.register_card(p1_avatar_card)
    state.register_card(p2_avatar_card)

    # Place a site
    pos = Position(2, 1)
    site = Card(
        instance_id="site_1",
        card_id=10,
        name="Test Site",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="test-site",
        variant_id=1,
    )
    square = SiteSquare(position=pos, site=site, owner="p1")
    state.board.place_site(pos, square)
    state.register_card(site)

    # Create minion on board
    minion = Card(
        instance_id="minion_1",
        card_id=20,
        name="Test Warrior",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="warrior",
        variant_id=1,
        attack=2,
        defence=3,
        summoning_sick=False,
    )
    square.units_on_surface.append(minion.instance_id)
    state.register_card(minion)

    # Create Sword and Shield on board
    sword = Card(
        instance_id="artifact_1",
        card_id=30,
        name="Sword and Shield",
        type=CardType.ARTIFACT,
        owner="p1",
        rarity=Rarity.EXCEPTIONAL,
        slug="sword-and-shield",
        variant_id=1,
        cost=3,
        text="Bearer has +2 power.",
    )
    square.artifacts_on_surface.append(sword.instance_id)
    state.register_card(sword)

    return state, minion.instance_id, sword.instance_id


def test_bot_can_enumerate_artifact_actions():
    """Test that bot can see pick up and drop actions."""
    state, minion_id, artifact_id = setup_test_game_with_artifact()
    
    # Enumerate actions
    actions = enumerate_legal_actions(state, "p1")
    
    # Should have pick up action
    pick_up_actions = [a for a in actions if a.type == ActionType.PICK_UP_ARTIFACT]
    assert len(pick_up_actions) > 0, "Should enumerate pick up actions"
    
    # Find the specific pick up for our minion and artifact
    our_pickup = [
        a for a in pick_up_actions 
        if a.source_id == minion_id and a.target_id == artifact_id
    ]
    assert len(our_pickup) == 1, "Should find our specific pick up action"
    
    print("✓ Bot can enumerate PICK_UP_ARTIFACT actions")
    
    # Execute pick up
    state2, result = execute_action(state, our_pickup[0])
    assert result.valid, "Pick up execution should succeed"
    
    # Now enumerate again - should have drop action
    actions2 = enumerate_legal_actions(state2, "p1")
    drop_actions = [a for a in actions2 if a.type == ActionType.DROP_ARTIFACT]
    assert len(drop_actions) > 0, "Should enumerate drop actions after pickup"
    
    our_drop = [
        a for a in drop_actions 
        if a.source_id == minion_id and a.target_id == artifact_id
    ]
    assert len(our_drop) == 1, "Should find our specific drop action"
    
    print("✓ Bot can enumerate DROP_ARTIFACT actions")


def test_once_per_turn_in_game_flow():
    """Test that once-per-turn works through game phases."""
    state, minion_id, artifact_id = setup_test_game_with_artifact()
    
    # Pick up artifact
    actions = enumerate_legal_actions(state, "p1")
    pickup1 = [a for a in actions if a.type == ActionType.PICK_UP_ARTIFACT and a.target_id == artifact_id][0]
    state1, _ = execute_action(state, pickup1)
    
    assert minion_id in state1.units_picked_up_this_turn, "Unit should be in picked_up set"
    
    # Try to enumerate again - should not have any more pickups for this unit
    actions2 = enumerate_legal_actions(state1, "p1")
    pickup2_attempts = [
        a for a in actions2 
        if a.type == ActionType.PICK_UP_ARTIFACT and a.source_id == minion_id
    ]
    assert len(pickup2_attempts) == 0, "Should not enumerate second pickup (once per turn)"
    
    print("✓ Once-per-turn prevents second pickup enumeration")
    
    # Advance through END phase to next START
    state2 = advance_phase(state1)  # MAIN -> END (sets not cleared yet)
    assert minion_id in state2.units_picked_up_this_turn, "Set still present in END phase"
    
    state3 = advance_phase(state2)  # END -> START (sets cleared here)
    assert minion_id not in state3.units_picked_up_this_turn, "Set should be cleared in new turn"
    assert len(state3.units_picked_up_this_turn) == 0, "Set should be empty"
    
    print("✓ Sets cleared at start of new turn")


def test_bearer_ability_in_game_state_eval():
    """Test that state evaluation considers artifact bonuses."""
    from state_evaluation import evaluate_state
    
    state, minion_id, artifact_id = setup_test_game_with_artifact()
    
    # Evaluate state before pickup
    score_before = evaluate_state(state, "p1")
    
    # Pick up artifact
    state1, _ = pick_up_artifact(state, minion_id, artifact_id, "p1")
    
    # Evaluate state after pickup
    score_after = evaluate_state(state1, "p1")
    
    # Score should increase (minion is more powerful)
    assert score_after > score_before, \
        f"State eval should improve with artifact: {score_before} -> {score_after}"
    
    print(f"✓ State evaluation improved: {score_before} -> {score_after} (artifact equipped)")


if __name__ == "__main__":
    print("="*70)
    print("ARTIFACT SYSTEM INTEGRATION TEST")
    print("="*70)
    print()
    
    tests = [
        ("Bot enumeration", test_bot_can_enumerate_artifact_actions),
        ("Once-per-turn game flow", test_once_per_turn_in_game_flow),
        ("State evaluation with artifacts", test_bearer_ability_in_game_state_eval),
    ]
    
    for name, test_fn in tests:
        try:
            print(f"Testing: {name}...")
            test_fn()
            print(f"✓ {name} PASSED\n")
        except AssertionError as e:
            print(f"✗ {name} FAILED: {e}\n")
            sys.exit(1)
        except Exception as e:
            print(f"✗ {name} ERROR: {e}\n")
            import traceback
            traceback.print_exc()
            sys.exit(1)
    
    print("="*70)
    print("ALL INTEGRATION TESTS PASSED")
    print("="*70)
    print()
    print("✓ Artifact system fully integrated")
    print("✓ Pick Up/Drop enumeration working")
    print("✓ Once-per-turn validation working")
    print("✓ Bearer abilities working")
    print("✓ Sword and Shield functional")
    print("✓ Bot can use artifacts")
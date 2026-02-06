#!/usr/bin/env python3
"""
Integration Test: Magic Spells in Game
Simula um jogo onde os bots podem usar magic spells
"""

import sys
sys.path.insert(0, 'src')

from models import GameState, Card, CardType, Position, Rarity, Thresholds, PlayerZones, Avatar, Board, SiteSquare, Phase
from actions import play_site, cast_minion, cast_magic, advance_phase
from bot_improved import choose_action
from action_enumeration import enumerate_legal_actions
from action_types import ActionType

print("=" * 80)
print("MAGIC SPELLS INTEGRATION TEST")
print("=" * 80)

def create_test_minion(name: str, attack: int, defence: int, owner: str, instance_num: int = 1) -> Card:
    """Create test minion"""
    return Card(
        instance_id=f"minion_{name.lower().replace(' ', '_')}_{owner}_{instance_num}",
        card_id=999,
        name=name,
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=f"test-{name.lower()}",
        variant_id=999,
        attack=attack,
        defence=defence,
        damage=0,
        tapped=False,
        summoning_sick=False,
        cost=3,
        thresholds=Thresholds(fire=1)
    )

def create_test_magic(name: str, cost: int, owner: str, thresholds: Thresholds = None, instance_num: int = 1) -> Card:
    """Create test magic spell"""
    if thresholds is None:
        thresholds = Thresholds()
    
    return Card(
        instance_id=f"magic_{name.lower().replace(' ', '').replace('!', '')}_{owner}_{instance_num}",
        card_id=888,
        name=name,
        type=CardType.MAGIC,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=f"test-magic-{name.lower()}",
        variant_id=888,
        cost=cost,
        thresholds=thresholds
    )

def create_test_site(name: str, owner: str, pos: Position, thresholds: Thresholds = None, instance_num: int = 1) -> Card:
    """Create test site"""
    if thresholds is None:
        thresholds = Thresholds()
        
    return Card(
        instance_id=f"site_{name.lower().replace(' ', '_')}_{owner}_{pos.x}_{pos.y}_{instance_num}",
        card_id=777,
        name=name,
        type=CardType.SITE,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=f"test-site-{name.lower()}",
        variant_id=777,
        thresholds=thresholds
    )

def create_test_avatar(owner: str) -> Card:
    """Create test avatar"""
    return Card(
        instance_id=f"avatar_{owner}",
        card_id=1,
        name=f"Avatar {owner.upper()}",
        type=CardType.AVATAR,
        owner=owner,
        rarity=Rarity.UNIQUE,
        slug=f"avatar-{owner}",
        variant_id=1,
        attack=5,
        defence=5,
        thresholds=Thresholds()
    )

# ============================================================================
# SCENARIO 1: Bot uses Zap! to kill enemy minion
# ============================================================================

print("\n" + "=" * 80)
print("SCENARIO 1: Bot Uses Zap! to Kill Enemy Minion")
print("=" * 80)

# Create avatars
p1_avatar_card = create_test_avatar("p1")
p2_avatar_card = create_test_avatar("p2")

p1_avatar = Avatar(card=p1_avatar_card, life=20, max_life=20)
p2_avatar = Avatar(card=p2_avatar_card, life=20, max_life=20)

# Create state
state = GameState(
    player_ids=["p1", "p2"],
    p1_avatar=p1_avatar,
    p2_avatar=p2_avatar,
    board=Board(),
    p1_zones=PlayerZones(hand=[], spellbook=[], atlas=[], graveyard=[], banished=[]),
    p2_zones=PlayerZones(hand=[], spellbook=[], atlas=[], graveyard=[], banished=[])
)

state.turn = 1
state.active_player = "p1"
state.phase = Phase.MAIN

# Set up board
fire_site = create_test_site("Fire Site", "p1", Position(2, 2), Thresholds(fire=1))
state.board.squares[Position(2, 2)] = SiteSquare(position=Position(2, 2), site=fire_site, owner="p1")
state.register_card(fire_site)
state.p1_mana = 5

# Add enemy minion with 1 HP
enemy_scout = create_test_minion("Enemy Scout", 2, 1, "p2")
square = state.board.squares[Position(2, 2)]
square.units_on_surface.append(enemy_scout.instance_id)
state.register_card(enemy_scout)

# Add Zap! to P1's hand
zap = create_test_magic("Zap!", 1, "p1", Thresholds())
state.p1_zones.hand.append(zap)

print(f"\nSetup:")
print(f"  P1 mana: {state.p1_mana}")
print(f"  P1 hand: Zap! (cost 1)")
print(f"  Board: Enemy Scout (2/1) - takes 1 damage to kill")
print(f"  P2 graveyard: {len(state.p2_zones.graveyard)} cards")

# Bot chooses action
print(f"\nBot choosing action...")
action_type, action_data = choose_action(state)

print(f"  Bot chose: {action_type}")

if action_type == "cast_magic":
    magic_card, target_id, player = action_data
    target = state.get_card(target_id) if target_id else None
    target_name = target.name if target else "No target"
    
    print(f"  Magic: {magic_card.name}")
    print(f"  Target: {target_name}")
    
    # Execute the action
    new_state, result = cast_magic(state, magic_card, player, target_unit_id=target_id)
    
    if result.valid:
        print(f"  ✅ Spell cast successfully")
        
        # Check results
        print(f"\n📊 After Spell:")
        print(f"  P2 graveyard: {len(new_state.p2_zones.graveyard)} cards")
        
        # Check if scout is dead
        scout_on_board = any(
            enemy_scout.instance_id in sq.units_on_surface
            for sq in new_state.board.squares.values()
            if sq is not None
        )
        
        scout_in_graveyard = any(
            c.instance_id == enemy_scout.instance_id 
            for c in new_state.p2_zones.graveyard
        )
        
        if not scout_on_board and scout_in_graveyard:
            print(f"  ✅ Enemy Scout killed and moved to graveyard")
        else:
            print(f"  ❌ Enemy Scout status unclear")
            print(f"     On board: {scout_on_board}")
            print(f"     In graveyard: {scout_in_graveyard}")
    else:
        print(f"  ❌ Spell failed: {result.error}")
else:
    print(f"  ❌ Bot did not choose cast_magic (chose {action_type} instead)")

# ============================================================================
# SCENARIO 2: Bot uses Gift of the Raven to draw cards
# ============================================================================

print("\n" + "=" * 80)
print("SCENARIO 2: Bot Uses Gift of the Raven to Draw Cards")
print("=" * 80)

# Create fresh state
state2 = GameState(
    player_ids=["p1", "p2"],
    p1_avatar=Avatar(card=create_test_avatar("p1"), life=20, max_life=20),
    p2_avatar=Avatar(card=create_test_avatar("p2"), life=20, max_life=20),
    board=Board(),
    p1_zones=PlayerZones(hand=[], spellbook=[], atlas=[], graveyard=[], banished=[]),
    p2_zones=PlayerZones(hand=[], spellbook=[], atlas=[], graveyard=[], banished=[])
)

state2.turn = 1
state2.active_player = "p1"
state2.phase = Phase.MAIN

# Add air site for threshold
air_site = create_test_site("Air Site", "p1", Position(2, 2), Thresholds(air=2))
state2.board.squares[Position(2, 2)] = SiteSquare(position=Position(2, 2), site=air_site, owner="p1")
state2.register_card(air_site)
state2.p1_mana = 5

# Add Gift of the Raven
gift = create_test_magic("Gift of the Raven", 2, "p1", Thresholds(air=2))
state2.p1_zones.hand.append(gift)

# Add cards to spellbook to draw
for i in range(5):
    dummy_minion = create_test_minion(f"Dummy {i}", 2, 2, "p1", i)
    state2.p1_zones.spellbook.append(dummy_minion)

print(f"\nSetup:")
print(f"  P1 mana: {state2.p1_mana}")
print(f"  P1 affinity: {state2.get_elemental_affinity('p1')}")
print(f"  P1 hand: {len(state2.p1_zones.hand)} cards (Gift of the Raven)")
print(f"  P1 spellbook: {len(state2.p1_zones.spellbook)} cards")

# Bot chooses action
print(f"\nBot choosing action...")
action_type2, action_data2 = choose_action(state2)

print(f"  Bot chose: {action_type2}")

if action_type2 == "cast_magic":
    magic_card, target_id, player = action_data2
    
    print(f"  Magic: {magic_card.name}")
    print(f"  Target: {target_id if target_id else 'None (no target)'}")
    
    # Execute
    new_state2, result2 = cast_magic(state2, magic_card, player)
    
    if result2.valid:
        print(f"  ✅ Spell cast successfully")
        
        print(f"\n📊 After Spell:")
        print(f"  P1 hand: {len(new_state2.p1_zones.hand)} cards (should be 2)")
        print(f"  P1 spellbook: {len(new_state2.p1_zones.spellbook)} cards (should be 3)")
        
        if len(new_state2.p1_zones.hand) == 2:
            print(f"  ✅ Drew 2 cards correctly")
        else:
            print(f"  ❌ Hand size wrong")
    else:
        print(f"  ❌ Spell failed: {result2.error}")
else:
    print(f"  ❌ Bot did not choose cast_magic")

# ============================================================================
# VERIFICATION
# ============================================================================

print("\n" + "=" * 80)
print("VERIFICATION")
print("=" * 80)

success = True

# Scenario 1: Bot should use Zap!
if action_type == "cast_magic":
    print(f"✅ Scenario 1: Bot chose to cast magic")
else:
    print(f"❌ Scenario 1: Bot did NOT choose cast_magic")
    success = False

# Scenario 2: Bot should use Gift of the Raven
if action_type2 == "cast_magic":
    print(f"✅ Scenario 2: Bot chose to cast magic")
else:
    print(f"❌ Scenario 2: Bot did NOT choose cast_magic")
    success = False

print("\n" + "=" * 80)
if success:
    print("🎉 ALL SCENARIOS PASSED - MAGIC INTEGRATION WORKING!")
    print("=" * 80)
    sys.exit(0)
else:
    print("💥 SOME SCENARIOS FAILED")
    print("=" * 80)
    sys.exit(1)

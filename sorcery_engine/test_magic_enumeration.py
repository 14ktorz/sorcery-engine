#!/usr/bin/env python3
"""
Test: Magic Spell Enumeration
Verifica se os bots conseguem ver e enumerar magic spells como ações legais
"""

import sys
sys.path.insert(0, 'src')

from models import GameState, Card, CardType, Position, Rarity, Thresholds, PlayerZones, Avatar, Board, SiteSquare, Phase
from action_enumeration import enumerate_legal_actions
from action_types import ActionType
from magic_spells import can_cast_magic_spell

print("=" * 80)
print("MAGIC SPELL ENUMERATION TEST")
print("=" * 80)

def create_test_minion(name: str, attack: int, defence: int, owner: str) -> Card:
    """Create test minion"""
    return Card(
        instance_id=f"minion_{name.lower().replace(' ', '_')}_{owner}",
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
        thresholds=Thresholds()
    )

def create_test_magic(name: str, cost: int, owner: str, thresholds: Thresholds = None) -> Card:
    """Create test magic spell"""
    if thresholds is None:
        thresholds = Thresholds()
    
    return Card(
        instance_id=f"magic_{name.lower().replace(' ', '').replace('!', '')}_{owner}",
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

def create_test_site(name: str, owner: str, pos: Position, thresholds: Thresholds = None) -> Card:
    """Create test site"""
    if thresholds is None:
        thresholds = Thresholds()
        
    return Card(
        instance_id=f"site_{name.lower().replace(' ', '_')}_{owner}_{pos.x}_{pos.y}",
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
# TEST SETUP
# ============================================================================

print("\n1. Creating game state...")
print("-" * 80)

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

# Add sites with thresholds for P1
fire_site = create_test_site("Fire Site", "p1", Position(2, 2), Thresholds(fire=1))
water_site = create_test_site("Water Site", "p1", Position(2, 3), Thresholds(water=1))

state.board.squares[Position(2, 2)] = SiteSquare(position=Position(2, 2), site=fire_site, owner="p1")
state.board.squares[Position(2, 3)] = SiteSquare(position=Position(2, 3), site=water_site, owner="p1")
state.register_card(fire_site)
state.register_card(water_site)

# Give P1 mana
state.p1_mana = 10

print(f"✅ Game state created")
print(f"  P1 mana: {state.p1_mana}")
print(f"  P1 affinity: {state.get_elemental_affinity('p1')}")

# ============================================================================
# TEST 1: Implemented Spells Check
# ============================================================================

print("\n2. Checking which spells are implemented...")
print("-" * 80)

test_spells = [
    "Zap!",
    "Trial by Fire",
    "Immolation",
    "Disintegrate",
    "Gift of the Raven",
    "Begone!",
    "Riptide",
    "Fireball",  # Not implemented
    "Lightning Bolt"  # Not implemented
]

implemented = []
not_implemented = []

for spell_name in test_spells:
    if can_cast_magic_spell(spell_name):
        implemented.append(spell_name)
        print(f"  ✅ {spell_name}")
    else:
        not_implemented.append(spell_name)
        print(f"  ❌ {spell_name} (not implemented)")

print(f"\nImplemented: {len(implemented)}/{len(test_spells)}")

# ============================================================================
# TEST 2: Enumeration with Target Spells
# ============================================================================

print("\n3. Testing enumeration with target spells...")
print("-" * 80)

# Add some minions to board as targets
enemy_warrior = create_test_minion("Enemy Warrior", 3, 3, "p2")
enemy_scout = create_test_minion("Enemy Scout", 2, 2, "p2")

# Place them on board
square_22 = state.board.squares[Position(2, 2)]
square_22.units_on_surface.append(enemy_warrior.instance_id)
square_22.units_on_surface.append(enemy_scout.instance_id)
state.register_card(enemy_warrior)
state.register_card(enemy_scout)

# Add magic spells to P1's hand
zap = create_test_magic("Zap!", 1, "p1", Thresholds())
disintegrate = create_test_magic("Disintegrate", 3, "p1", Thresholds(fire=2))

state.p1_zones.hand.append(zap)
state.p1_zones.hand.append(disintegrate)

print(f"  P1 hand: {len(state.p1_zones.hand)} magic spells")
print(f"  - Zap! (cost {zap.cost}, threshold {zap.thresholds})")
print(f"  - Disintegrate (cost {disintegrate.cost}, threshold {disintegrate.thresholds})")
print(f"  Board targets: 2 enemy minions")

# Enumerate actions
actions = enumerate_legal_actions(state, "p1")

# Filter magic actions
magic_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC]

print(f"\n📊 Enumeration Results:")
print(f"  Total actions: {len(actions)}")
print(f"  Magic actions: {len(magic_actions)}")

if magic_actions:
    print(f"\n  Magic actions enumerated:")
    for action in magic_actions:
        spell_name = action.source_card.name
        target_id = action.target_id if action.target_id else None
        if target_id:
            target = state.get_card(target_id)
            target_name = target.name if target else "Unknown"
            print(f"    - Cast {spell_name} → {target_name}")
        else:
            print(f"    - Cast {spell_name} (no target)")
else:
    print(f"  ⚠️  No magic actions enumerated!")

# ============================================================================
# TEST 3: Enumeration with Non-Target Spells
# ============================================================================

print("\n4. Testing enumeration with non-target spells...")
print("-" * 80)

# Add Gift of the Raven (no target needed)
gift = create_test_magic("Gift of the Raven", 2, "p1", Thresholds(air=2))

# Add air site to meet threshold
air_site = create_test_site("Air Site", "p1", Position(3, 2), Thresholds(air=2))
state.board.squares[Position(3, 2)] = SiteSquare(position=Position(3, 2), site=air_site, owner="p1")
state.register_card(air_site)

state.p1_zones.hand.append(gift)

print(f"  Added Gift of the Raven to hand")
print(f"  P1 affinity now: {state.get_elemental_affinity('p1')}")

# Enumerate again
actions = enumerate_legal_actions(state, "p1")
magic_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC]

gift_actions = [a for a in magic_actions if a.source_card.name == "Gift of the Raven"]

print(f"\n📊 Enumeration Results:")
print(f"  Total magic actions: {len(magic_actions)}")
print(f"  Gift of the Raven actions: {len(gift_actions)}")

if gift_actions:
    print(f"  ✅ Non-target spell enumerated correctly")
else:
    print(f"  ❌ Non-target spell NOT enumerated")

# ============================================================================
# TEST 4: Affordability Check
# ============================================================================

print("\n5. Testing affordability filtering...")
print("-" * 80)

# Add expensive spell that can't be afforded
expensive = create_test_magic("Expensive Spell", 20, "p1", Thresholds())
state.p1_zones.hand.append(expensive)

# Enumerate
actions = enumerate_legal_actions(state, "p1")
magic_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC]

expensive_actions = [a for a in magic_actions if a.source_card.cost == 20]

print(f"  P1 mana: {state.p1_mana}")
print(f"  Expensive spell cost: 20")
print(f"  Expensive spell enumerated: {len(expensive_actions)}")

if len(expensive_actions) == 0:
    print(f"  ✅ Correctly filtered out unaffordable spell")
else:
    print(f"  ❌ Should NOT enumerate unaffordable spell")

# ============================================================================
# VERIFICATION
# ============================================================================

print("\n" + "=" * 80)
print("VERIFICATION")
print("=" * 80)

success = True

# Test 1: At least some spells implemented
if len(implemented) >= 3:
    print(f"✅ {len(implemented)} spells implemented")
else:
    print(f"❌ Only {len(implemented)} spells implemented (expected >= 3)")
    success = False

# Test 2: Magic actions enumerated for target spells
if len([a for a in magic_actions if a.source_card.name in ["Zap!", "Disintegrate"]]) > 0:
    print(f"✅ Target spells enumerated")
else:
    print(f"❌ Target spells NOT enumerated")
    success = False

# Test 3: Non-target spells enumerated
if len(gift_actions) > 0:
    print(f"✅ Non-target spells enumerated")
else:
    print(f"❌ Non-target spells NOT enumerated")
    success = False

# Test 4: Unaffordable spells filtered
if len(expensive_actions) == 0:
    print(f"✅ Unaffordable spells filtered correctly")
else:
    print(f"❌ Unaffordable spells NOT filtered")
    success = False

print("\n" + "=" * 80)
if success:
    print("🎉 ALL TESTS PASSED - MAGIC ENUMERATION WORKING!")
    print("=" * 80)
    sys.exit(0)
else:
    print("💥 SOME TESTS FAILED - MAGIC ENUMERATION NEEDS WORK")
    print("=" * 80)
    sys.exit(1)

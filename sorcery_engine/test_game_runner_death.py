#!/usr/bin/env python3
"""
CRITICAL TEST: Verify minions are ACTUALLY removed from board when they die
Uses game_runner to simulate real gameplay
"""

import sys
sys.path.insert(0, 'src')

from models import GameState, Card, CardType, Position, Rarity, Thresholds
from setup import create_initial_game_state
from actions import attack_unit, cast_minion
from state_consistency import validate_state_consistency, print_card_location_report

print("=" * 80)
print("GAME RUNNER MINION DEATH TEST")
print("=" * 80)

def create_simple_minion(name: str, attack: int, defence: int, owner: str) -> Card:
    """Create test minion"""
    return Card(
        instance_id=f"test_{name.lower().replace(' ', '_')}_{owner}",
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

def create_simple_site(name: str, owner: str, pos: Position) -> Card:
    """Create test site"""
    return Card(
        instance_id=f"site_{name.lower().replace(' ', '_')}_{owner}_{pos.x}_{pos.y}",
        card_id=888,
        name=name,
        type=CardType.SITE,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=f"test-site-{name.lower()}",
        variant_id=888,
        thresholds=Thresholds()
    )

def create_simple_avatar(owner: str) -> Card:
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

# Create minimal game state MANUALLY (bypass deck validation for test)
print("\n1. Creating game state manually...")
print("-" * 80)

from models import GameState, Board, PlayerZones, Avatar, Phase

p1_avatar_card = create_simple_avatar("p1")
p2_avatar_card = create_simple_avatar("p2")

p1_zones = PlayerZones(
    hand=[],
    spellbook=[],
    atlas=[],
    graveyard=[],
    banished=[]
)
p2_zones = PlayerZones(
    hand=[],
    spellbook=[],
    atlas=[],
    graveyard=[],
    banished=[]
)

p1_avatar = Avatar(
    card=p1_avatar_card,
    life=20,
    max_life=20
)
p2_avatar = Avatar(
    card=p2_avatar_card,
    life=20,
    max_life=20
)

# Create state with all required fields
state = GameState(
    player_ids=["p1", "p2"],
    p1_avatar=p1_avatar,
    p2_avatar=p2_avatar,
    board=Board(),
    p1_zones=p1_zones,
    p2_zones=p2_zones
)

# Set turn state
state.turn = 1
state.active_player = "p1"
state.phase = Phase.MAIN
state.p1_mana = 10
state.p2_mana = 10

print(f"✅ Game state created")
print(f"  P1 Avatar: {state.p1_avatar.life}/{state.p1_avatar.max_life} HP")
print(f"  P2 Avatar: {state.p2_avatar.life}/{state.p2_avatar.max_life} HP")

# Manually place sites on board
from models import SiteSquare

# Create sites
p1_site = create_simple_site("P1 Base", "p1", Position(2, 3))
p2_site = create_simple_site("P2 Base", "p2", Position(2, 0))
battlefield_site = create_simple_site("Battlefield", "p1", Position(2, 2))  # Where combat will happen

state.board.squares[Position(2, 3)] = SiteSquare(
    position=Position(2, 3),
    site=p1_site,
    owner="p1"
)
state.board.squares[Position(2, 0)] = SiteSquare(
    position=Position(2, 0),
    site=p2_site,
    owner="p2"
)
state.board.squares[Position(2, 2)] = SiteSquare(
    position=Position(2, 2),
    site=battlefield_site,
    owner="p1"
)
state.register_card(p1_site)
state.register_card(p2_site)
state.register_card(battlefield_site)

print(f"  Sites placed: 3")

# Create minions for P1 (both owned by P1 to avoid turn issues in test)
warrior_a = create_simple_minion("Warrior A", 2, 2, "p1")
warrior_b = create_simple_minion("Warrior B", 2, 2, "p1")  # Also P1, will fight each other

# Add to hand
state.p1_zones.hand.append(warrior_a)
state.p1_zones.hand.append(warrior_b)

print(f"  P1 hand: {len(state.p1_zones.hand)} cards")
print(f"  P2 hand: {len(state.p2_zones.hand)} cards")

# Give mana
state.p1_mana = 10
state.p2_mana = 10

print("\n2. Casting minions...")
print("-" * 80)

# P1 casts both minions
pos_minion_a = Position(2, 2)
state, result = cast_minion(state, warrior_a, pos_minion_a, "p1")
if result.valid:
    print(f"✅ P1 cast {warrior_a.name} at ({pos_minion_a.x},{pos_minion_a.y})")
else:
    print(f"❌ P1 cast Warrior A failed: {result.error}")
    sys.exit(1)

pos_minion_b = Position(2, 2)  # Same location
state, result = cast_minion(state, warrior_b, pos_minion_b, "p1")
if result.valid:
    print(f"✅ P1 cast {warrior_b.name} at ({pos_minion_b.x},{pos_minion_b.y})")
else:
    print(f"❌ P1 cast Warrior B failed: {result.error}")
    sys.exit(1)

# Check board state
square = state.board.squares.get(Position(2, 2))
units_before = len(square.units_on_surface) if square else 0
print(f"\n📊 BEFORE COMBAT:")
print(f"  Units on board at (2,2): {units_before}")
print(f"  P1 graveyard: {len(state.p1_zones.graveyard)} cards")
print(f"  P2 graveyard: {len(state.p2_zones.graveyard)} cards")

# Validate state
is_valid, errors = validate_state_consistency(state)
if not is_valid:
    print(f"\n⚠️  WARNING: State inconsistent BEFORE combat:")
    for error in errors:
        print(f"    - {error}")

# Get warriors from state (after they were cast)
warrior_a_current = state.get_card(warrior_a.instance_id)
warrior_b_current = state.get_card(warrior_b.instance_id)

# Remove summoning sickness so they can fight
if warrior_a_current:
    warrior_a_current.summoning_sick = False
if warrior_b_current:
    warrior_b_current.summoning_sick = False

print("\n3. COMBAT: Warrior A attacks Warrior B")
print("-" * 80)

# Execute attack using game_runner's imported function
state, result = attack_unit(state, warrior_a.instance_id, warrior_b.instance_id, "p1")

if result.valid:
    print(f"✅ Attack executed successfully")
else:
    print(f"❌ Attack failed: {result.error}")
    sys.exit(1)

# Check warriors
warrior_a_after = state.get_card(warrior_a.instance_id)
warrior_b_after = state.get_card(warrior_b.instance_id)

print(f"\n📊 AFTER COMBAT:")
if warrior_a_after:
    print(f"  Warrior A: {warrior_a_after.damage}/{warrior_a_after.defence} HP")
    if warrior_a_after.damage >= warrior_a_after.defence:
        print(f"    ⚰️  Should be DEAD")
else:
    print(f"  Warrior A: NOT FOUND IN STATE")

if warrior_b_after:
    print(f"  Warrior B: {warrior_b_after.damage}/{warrior_b_after.defence} HP")
    if warrior_b_after.damage >= warrior_b_after.defence:
        print(f"    ⚰️  Should be DEAD")
else:
    print(f"  Warrior B: NOT FOUND IN STATE")

# Check board
square_after = state.board.squares.get(Position(2, 2))
units_after = len(square_after.units_on_surface) if square_after else 0
print(f"\n  Units on board at (2,2): {units_after}")
print(f"  P1 graveyard: {len(state.p1_zones.graveyard)} cards (both warriors were P1's)")
print(f"  P2 graveyard: {len(state.p2_zones.graveyard)} cards")

# List units on board
if square_after and units_after > 0:
    print(f"\n  ⚠️  Units still on board:")
    for unit_id in square_after.units_on_surface:
        unit = state.get_card(unit_id)
        if unit:
            print(f"    - {unit.name} ({unit.damage}/{unit.defence} HP)")
        else:
            print(f"    - {unit_id} (NOT FOUND)")

# Validate state
is_valid, errors = validate_state_consistency(state)
if not is_valid:
    print(f"\n❌ CRITICAL: State inconsistent AFTER combat:")
    for error in errors:
        print(f"    - {error}")

print("\n" + "=" * 80)
print("VERIFICATION")
print("=" * 80)

success = True

# Test 1: Both warriors should have taken lethal damage
if warrior_a_after and warrior_a_after.damage >= warrior_a_after.defence:
    print(f"✅ Warrior A took lethal damage ({warrior_a_after.damage}/{warrior_a_after.defence})")
else:
    print(f"❌ Warrior A should have taken lethal damage")
    success = False

if warrior_b_after and warrior_b_after.damage >= warrior_b_after.defence:
    print(f"✅ Warrior B took lethal damage ({warrior_b_after.damage}/{warrior_b_after.defence})")
else:
    print(f"❌ Warrior B should have taken lethal damage")
    success = False

# Test 2: Board should be CLEAR (both dead)
if units_after == 0:
    print(f"✅ Board is clear (0 units)")
else:
    print(f"❌ CRITICAL: Board has {units_after} units (should be 0)")
    success = False

# Test 3: Both should be in P1 graveyard (both were P1's minions)
if len(state.p1_zones.graveyard) >= 2:
    print(f"✅ P1 graveyard has {len(state.p1_zones.graveyard)} cards (both warriors)")
else:
    print(f"❌ P1 graveyard should have at least 2 cards, has {len(state.p1_zones.graveyard)}")
    success = False

# Test 4: State should be consistent
if is_valid:
    print(f"✅ State is consistent")
else:
    print(f"❌ State has consistency errors")
    success = False

print("\n" + "=" * 80)
if success:
    print("🎉 ALL TESTS PASSED - MINIONS ARE BEING REMOVED CORRECTLY!")
    print("=" * 80)
    sys.exit(0)
else:
    print("💥 TEST FAILED - MINIONS NOT BEING REMOVED!")
    print("=" * 80)
    print("\nDumping full state for debugging:")
    print_card_location_report(state)
    sys.exit(1)

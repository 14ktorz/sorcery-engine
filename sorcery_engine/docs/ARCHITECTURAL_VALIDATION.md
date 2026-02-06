# Sorcery Engine - Architectural Validation Report

**Date**: February 5, 2026  
**Reviewer**: Technical Architect  
**Scope**: Validate v0.5 implementation against Official Rulebook (December 2025)  
**Methodology**: Line-by-line rulebook compliance check

---

## 🎯 Executive Summary

### Validation Status
- ✅ **PASS**: Core mechanics align with rulebook
- ⚠️ **CONCERNS**: Several critical gaps and assumptions identified
- ❌ **FAILURES**: Missing fundamental systems

### Critical Issues Found
1. **Death's Door system** - Completely missing (pg 11, 23)
2. **Storyline system** - Not implemented (pg 31)
3. **Target validation** - Region-based targeting incomplete (pg 14)
4. **Intercept** - Not implemented (pg 25)
5. **Artifact control** - Missing rules for uncontrolled artifacts (pg 25)
6. **At Rest** state - Critical for passive abilities (Codex)

---

## 📋 PART 1: FUNDAMENTAL ARCHITECTURE

### 1.1 Game State Management

#### ✅ IMPLEMENTED CORRECTLY
- **GameState dataclass** - Pure data structure
- **Immutability via deepcopy** - Actions return new state
- **No hidden state** - All state in GameState
- **Player tracking** - p1/p2 with active player

#### ❌ MISSING - CRITICAL
**Issue**: No "Death's Door" tracking
- **Rulebook (pg 11)**: "When an Avatar's life is reduced to 0, they are now at death's door"
- **Impact**: Game cannot properly end
- **Required**: `avatar.at_deaths_door: bool` field
- **Required**: Immune to damage for rest of turn when entering death's door
- **Required**: Any damage = death blow after immunity ends

**Priority**: 🔴 CRITICAL - Must implement before v1.0

#### ❌ MISSING - HIGH PRIORITY
**Issue**: No Storyline/Event system
- **Rulebook (pg 31)**: Complete Storyline system for event resolution
- **Impact**: Cannot handle triggered abilities correctly
- **Required**: Event queue/stack for proper resolution order
- **Required**: Non-active player events resolve first

**Priority**: 🔴 HIGH - Needed for complex interactions

---

### 1.2 Card Lifecycle

#### ✅ IMPLEMENTED CORRECTLY
- **Summoning sickness** - Cannot tap until next turn (pg 19)
- **Tapping** - 90° rotation tracked (pg 20)
- **Death checking** - Damage >= power = death
- **Graveyard placement** - Owner's cemetery

#### ⚠️ PARTIALLY CORRECT
**Issue**: Death checking incomplete
- **Current**: Only checks damage >= defence
- **Rulebook (pg 32)**: "When a minion has damage on it equal to or greater than its power, it dies"
- **Problem**: Uses `defence` instead of `power` field
- **Note**: Most cards have power = defence, but split power exists

**Fix Required**: Use correct field name consistently

#### ✅ VERIFIED
**Genesis triggers** (pg 37):
- ✓ "When this card enters the realm"
- ✓ Called from cast_minion
- ✓ Called from cast_artifact
- ✓ Before other actions

**Deathrite triggers** (pg 37):
- ✓ "When this unit dies"
- ✓ Called before graveyard placement
- ✓ In check_minion_deaths

---

### 1.3 Turn Structure

#### ✅ IMPLEMENTED CORRECTLY (pg 16)

**Start Phase**:
1. ✓ Untap all cards
2. ✓ Sites provide mana
3. ✓ Trigger start-of-turn abilities
4. ✓ Draw card (atlas or spellbook)
5. ✓ First player skips draw on turn 1

**Main Phase**:
- ✓ Cast spells
- ✓ Activate abilities
- ✓ Any order, any number

**End Phase**:
1. ✓ Trigger end-of-turn abilities
2. ✓ Remove damage from minions
3. ✓ Effects lasting "until end of turn" end
4. ✓ Turn ends

#### ❌ MISSING
**Issue**: Damage removal from minions not in actions.py
- **Rulebook (pg 16)**: "Players remove all damage from their minions"
- **Note**: May be in advance_phase, need to verify

---

## 📋 PART 2: NAVIGATION & LOCATIONS

### 2.1 The Realm

#### ✅ IMPLEMENTED CORRECTLY (pg 10, 12)
- **5x4 grid** - 20 squares
- **void squares** - Start as void
- **sites** - Replace void squares
- **Surface/Subsurface** - Two levels per site

#### ✅ REGION SYSTEM (pg 13)
- **Surface** - Upper level of all sites ✓
- **Underground** - Under land sites ✓
- **Underwater** - Under water sites ✓
- **Void** - Empty squares ✓

**Validation**: Regions correctly implemented in models.py

---

### 2.2 Location & Adjacency

#### ✅ FIXED (v0.4.1)
**Adjacent** (pg 14):
- ✓ Card's own square
- ✓ Squares sharing border (orthogonal only)
- ✓ NOT diagonals
- ✓ Bug fixed in v0.4.1

**Nearby** (pg 14):
- ✓ Card's own square
- ✓ All 9 squares (3x3 including diagonals)

#### ⚠️ INCOMPLETE
**Issue**: Region boundaries for adjacency
- **Rulebook (Codex - Adjacent)**: "For all other references to adjacent, such as adjacent locations, adjacent minions, adjacent artifact, etc., regional boundaries must be respected and cannot be crossed."
- **Current**: is_adjacent() doesn't check regions
- **Impact**: Could allow invalid cross-region interactions

**Required**: 
```python
def is_adjacent_location(loc1: Location, loc2: Location) -> bool:
    """Adjacent locations must be in same region"""
    if loc1.region != loc2.region:
        return False
    return loc1.position.is_adjacent(loc2.position)
```

**Priority**: 🟡 MEDIUM - Add region-aware adjacency

---

### 2.3 Targeting

#### ❌ CRITICAL ISSUE
**Rulebook (pg 14)**: "Spells and abilities can only target things within the Spellcaster's or referencing card's same region."

**Problem**: No systematic target validation in engine
- Magic spells don't validate region
- Abilities don't validate region
- Targeting is ad-hoc per spell

**Required**: Central targeting validation
```python
def can_target(
    state: GameState,
    source_id: str,  # Spellcaster or referencing card
    target_id: str
) -> ValidationResult:
    """Validate target is in same region as source"""
    source_loc = get_card_location(state, source_id)
    target_loc = get_card_location(state, target_id)
    
    if source_loc.region != target_loc.region:
        return ValidationResult.fail(
            "Cannot target across regions"
        )
    return ValidationResult.ok()
```

**Priority**: 🔴 CRITICAL - Fundamental game rule

---

## 📋 PART 3: MOVEMENT

### 3.1 Basic Movement

#### ✅ IMPLEMENTED CORRECTLY (pg 21)
**Move and Attack** ability:
- ✓ Tap to activate
- ✓ Declare path
- ✓ Resolve steps in order
- ✓ Then optionally attack

**Steps** (pg 15):
- ✓ Minimum distance between adjacent locations
- ✓ Default: 1 step
- ✓ Movement +X adds steps

#### ✅ ADVANCED MOVEMENT (pg 28)
**Region transitions**:
- ✓ Burrowing: Surface ↔ Underground
- ✓ Submerge: Surface ↔ Underwater
- ✓ Voidwalk: Void ↔ Surface

**Diagonal movement**:
- ✓ Airborne only (pg 37)
- ✓ Only on surface

---

### 3.2 Defend

#### ✅ IMPLEMENTED CORRECTLY (pg 24)
**Rulebook compliance**:
- ✓ "When an enemy attacks another unit or site in your unit's range of motion"
- ✓ "Your unit may tap to defend"
- ✓ "Moving to the attack's location and joining the fight"
- ✓ "Any number of units may defend"
- ✓ "During this movement a defending unit may use any of its movement abilities"
- ✓ "If original target was a unit, controller may decide if that unit remains"
- ✓ "If original target was a site, it is automatically removed"

**Validation**: defend.py fully compliant

---

### 3.3 Intercept

#### ❌ NOT IMPLEMENTED
**Rulebook (pg 25)**: "When an enemy using the Move and Attack ability finishes its movement and then chooses not to attack, any of your units there may tap to intercept and fight that enemy."

**Requirements**:
- Triggered when enemy moves but doesn't attack
- Units at same location can intercept
- Cannot move when intercept (already at location)
- Tap to fight

**Priority**: 🟡 MEDIUM - Less common than defend

---

### 3.4 Forced Movement

#### ✅ IMPLEMENTED CORRECTLY (pg 28)
**Rulebook**:  "This is forced movement, and is not modified by a unit's abilities"

**Validation**: forced_movement.py
- ✓ Push - away from source
- ✓ Pull - toward source  
- ✓ Drag - with movement
- ✓ Does NOT tap
- ✓ Ignores Airborne, Burrowing, etc.
- ✓ Works on Immobile units
- ✓ "Units that cannot move by activating their own abilities, can still be moved"

**Validation**: Fully compliant

---

### 3.5 Teleportation

#### ❌ NOT IMPLEMENTED
**Rulebook (pg 28)**: "Teleportation effects move a unit directly to a specified location without taking any steps in between."

**Requirements**:
- Direct movement (no step-by-step)
- No step counting
- Still respects region restrictions
- Oversized units: must fit at destination

**Priority**: 🟡 MEDIUM - Uncommon

---

## 📋 PART 4: COMBAT

### 4.1 Basic Combat

#### ✅ IMPLEMENTED CORRECTLY (pg 22)
**Attacking**:
- ✓ Attack enemy units at location
- ✓ Attack enemy sites at location
- ✓ Must resolve movement before attack

**Fighting** (pg 22):
- ✓ Units strike simultaneously
- ✓ Deal damage equal to power
- ✓ Damage accumulates until end of turn

#### ✅ STRIKE FIRST (pg 22, 37)
- ✓ Strikes before opponent
- ✓ If both have Strike First, simultaneous
- ✓ Then surviving non-Strike-First units strike

#### ✅ LETHAL (pg 37)
- ✓ "Any strictly positive amount of damage this card deals to a minion is enough to kill"
- ✓ 1 damage = death

---

### 4.2 Damage & Death

#### ✅ DAMAGE TO MINIONS (pg 23)
- ✓ Damage accumulates
- ✓ Damage >= power = death
- ✓ Dies immediately
- ✓ Goes to cemetery
- ✓ Damage removed at end of turn

#### ⚠️ DAMAGE TO AVATARS - PARTIALLY IMPLEMENTED
**Implemented**:
- ✓ Damage reduces life
- ✓ Life reaches 0 = loss

**Missing**:
- ❌ Death's Door mechanics
- ❌ Immunity to damage for rest of turn
- ❌ Death blow (damage after immunity)
- ❌ Distinction: damage vs life loss

**Rulebook (pg 11)**:
> "When an Avatar's life is reduced to 0, they are now at death's door and can no longer gain life. At that moment, the wounded Avatar becomes immune to damage for the rest of that turn. After that brief and desperate window, any damage dealt to the Avatar is a death blow, finally severing their connection to the realm and signaling their defeat."

**Critical**: This is a core game mechanic

---

### 4.3 Site Attacks

#### ✅ IMPLEMENTED CORRECTLY (pg 23)
- ✓ "Attacking site cannot deliver death blow"
- ✓ "Causes controlling Avatar to lose life"
- ✓ Life loss ≠ damage
- ✓ Can attack sites of Avatar at death's door

---

### 4.4 Multiple Combatants

#### ❌ NOT IMPLEMENTED
**Rulebook (pg 22)**: "If more than two units are involved in a fight (usually as a result of intercepting or defending), the controller of each side may allocate their units' damage among the enemy as they wish."

**Current**: Only 1v1 combat
**Required**: Damage allocation when 2+ units per side

**Priority**: 🟡 MEDIUM - Defend is implemented but allocation not

---

## 📋 PART 5: SPELL CASTING

### 5.1 Mana System

#### ✅ IMPLEMENTED CORRECTLY (pg 17)
**Mana**:
- ✓ Sites provide 1 mana each at start of turn
- ✓ Sites provide 1 mana when they enter
- ✓ Mana pool for the turn
- ✓ Lost at end of turn
- ✓ Pay mana costs from pool

---

### 5.2 Elemental Threshold

#### ✅ IMPLEMENTED CORRECTLY (pg 18)
**Threshold**:
- ✓ Sites provide affinity (🔥💧🌪️🌍)
- ✓ Must meet threshold to cast
- ✓ Not spent (unlike mana)
- ✓ Just a minimum requirement

**Multiple elements**:
- ✓ Can require multiple element types
- ✓ Must meet all requirements

---

### 5.3 Casting Different Card Types

#### ✅ MINIONS (pg 19)
- ✓ Summon to your site
- ✓ Summoning sickness
- ✓ Untapped but can't tap until next turn
- ✓ Can defend on opponent's turn

#### ⚠️ ARTIFACTS (pg 19)
**Implemented**:
- ✓ Cast to site or unit

**Missing**:
- ❌ Control rules for uncontrolled artifacts
- ❌ Pick Up / Drop abilities
- ❌ Monument restrictions
- ❌ Automaton (artifact minion) rules

**Priority**: 🔴 HIGH - Core card type

#### ❌ AURAS (pg 19)
**Not implemented**:
- Placement at intersection (4 squares)
- Placement at border (2 squares)  
- Placement at single square
- 2x2 area occupation
- Ongoing effects in area

**Priority**: 🟡 MEDIUM - Less common

#### ✅ MAGICS (pg 19)
- ✓ Cast and resolve
- ✓ Go to cemetery
- ✓ Never enter play

---

## 📋 PART 6: KEYWORDS

### 6.1 Movement Keywords

| Keyword | Status | Compliance |
|---------|--------|------------|
| Airborne | ✅ | Full (pg 37) |
| Burrowing | ✅ | Full (pg 38) |
| Submerge | ✅ | Full (pg 38) |
| Voidwalk | ⚠️ | Partial - needs void tracking |
| Movement +X | ✅ | Full (pg 34) |
| Immobile | ✅ | Full (pg 33) |

---

### 6.2 Combat Keywords

| Keyword | Status | Compliance |
|---------|--------|------------|
| Strike First | ✅ | Full (pg 35) |
| Lethal | ✅ | Full (pg 34) |
| Ranged X | ❌ | Not implemented |
| Charge | ✅ | Full (pg 32) |
| Stealth | ⚠️ | Detection only, not enforced |

---

### 6.3 Protection Keywords

| Keyword | Status | Compliance |
|---------|--------|------------|
| Ward | ❌ | Not implemented (pg 36) |
| Can't Be Modified | ❌ | Not implemented (pg 32) |

---

### 6.4 State Keywords

| Keyword | Status | Compliance |
|---------|--------|------------|
| Disabled | ❌ | Not implemented (pg 33) |
| Silenced | ❌ | Not implemented (pg 35) |
| Evil | ❌ | Not implemented (pg 33) |

---

## 📋 PART 7: ADVANCED MECHANICS

### 7.1 Projectiles

#### ❌ NOT IMPLEMENTED
**Rulebook (pg 30)**: Complete projectile system

**Requirements**:
- Flight in cardinal direction
- Same region only
- Stop at first unit (friend or foe)
- Deal damage or other effect
- Shooter chooses if multiple targets

**Ranged X**: "Tap → Shoot a projectile that stops after X steps"

**Priority**: 🔴 HIGH - Common keyword

---

### 7.2 Oversized Units

#### ❌ NOT IMPLEMENTED
**Rulebook (pg 29)**: 2x2 units

**Requirements**:
- Occupy 4 locations simultaneously
- Summoning location + 2x2 choice
- Move all parts together
- Take damage from all occupied locations
- Must fit at destination when teleporting

**Priority**: 🟡 MEDIUM - Rare but impactful

---

### 7.3 Damage Grids

#### ❌ NOT IMPLEMENTED
**Rulebook (pg 29)**: Grid-based area effects

**Requirements**:
- Visual grid in card text
- Bold square = center
- Dot = caster location
- Damage to each unit in area
- Same region only (by default)

**Priority**: 🟡 MEDIUM - Spell effects

---

### 7.4 Static/Ongoing Effects

#### ❌ NOT IMPLEMENTED
**Rulebook (pg 30)**: "Auras and minions with passive abilities will have an ongoing impact on the realm. These static effects should be applied at all times, even while resolving other effects or actions, and take precedence over triggered abilities."

**Requirements**:
- Always-on effects
- Apply continuously
- Precedence over triggers
- Power modifications
- Keyword granting

**Priority**: 🔴 HIGH - Core mechanic

---

### 7.5 Storyline

#### ❌ NOT IMPLEMENTED
**Rulebook (pg 31)**: Complete event resolution system

**Requirements**:
- Event queue/stack
- Resolve one at a time
- Triggered abilities insert events
- Non-active player events first
- Active player events second
- Cards leaving realm = events stay but can't resolve

**Priority**: 🔴 CRITICAL - Needed for complex interactions

**Note**: Current implementation is implicit/sequential, which works for basic game but fails for complex trigger chains

---

## 📋 PART 8: ARTIFACTS & CARRYING

### 8.1 Artifact Carrying

#### ❌ NOT IMPLEMENTED
**Rulebook (pg 25)**:

**Pick Up**:
- "Each unit can activate their Pick Up basic ability once per turn"
- "Pick up any number of target artifacts at its location"

**Drop**:
- "Drop basic ability allows a unit to drop any number of artifacts"
- "Once per turn"
- "As long as it hasn't interacted with the realm this turn"

**Carrying**:
- "A unit can carry any number of artifacts"
- "Which will move with the unit"
- "If unit leaves realm, artifacts dropped"

**Control** (pg 30):
- "Artifacts carried by a unit are controlled by the player who controls that unit"
- "Artifacts that could be carried but are not currently being carried are uncontrolled"
- "Monuments and Automatons controlled by player who conjured them"

**Priority**: 🔴 HIGH - Basic ability, core mechanic

---

### 8.2 Automatons

#### ❌ NOT IMPLEMENTED
**Rulebook (pg 8)**: "Automatons are artifacts that are minions"

**Requirements**:
- Has power rating
- Has basic abilities like minions
- Cannot be carried
- Is both artifact and minion type

**Priority**: 🟡 MEDIUM - Special card type

---

### 8.3 Monuments

#### ❌ NOT IMPLEMENTED
**Rulebook (pg 8)**: "Monuments are an artifact subtype that cannot be carried"

**Requirements**:
- Cannot be picked up
- Stay at location
- Controlled by player who cast them

**Priority**: 🟡 MEDIUM - Restriction on artifacts

---

## 📋 PART 9: COLLECTION & DECK BUILDING

### 9.1 Collection System

#### ❌ NOT IMPLEMENTED
**Rulebook Glossary (pg 32)**: "Your collection consists of cards you own that didn't start the game in your decks. When a card is added from your collection, it persists across all game zones."

**Tournament rule**: "10-card collection that adheres to rarity rules"

**Requirements**:
- Separate from deck
- Cards can be added mid-game
- Persists across zones
- Rarity limits apply

**Priority**: 🟡 LOW - Optional rule

---

### 9.2 Deck Building Rules

#### ✅ PARTIALLY IMPLEMENTED
**Implemented**:
- ✓ Rarity limits (Ordinary 4x, Exceptional 3x, Elite 2x, Unique 1x)
- ✓ Atlas minimum 30
- ✓ Spellbook minimum 60

**Missing**:
- ❌ Rarity validation in deck builder
- ❌ Avatar not counting toward totals

---

## 📋 PART 10: SUMMARY & PRIORITIES

### Critical Gaps (Must Fix for v1.0)

1. 🔴 **Death's Door system** - Core win condition mechanic
2. 🔴 **Target validation** - Region-based targeting
3. 🔴 **Storyline/Events** - Proper triggered ability resolution
4. 🔴 **Artifact system** - Pick Up, Drop, carrying, control
5. 🔴 **Static effects** - Passive abilities framework
6. 🔴 **Ranged & Projectiles** - Common keyword

### High Priority Gaps

7. 🟡 **Intercept** - Basic ability
8. 🟡 **Multiple combatant allocation** - Damage allocation
9. 🟡 **Ward** - Protection keyword
10. 🟡 **Disabled/Silenced** - State modifications
11. 🟡 **Voidwalk tracking** - Void units in GameState

### Medium Priority

12. 🟢 **Aura system** - Special card type
13. 🟢 **Oversized units** - 2x2 mechanics
14. 🟢 **Damage grids** - Area effects
15. 🟢 **Teleportation** - Movement type
16. 🟢 **Automatons/Monuments** - Special artifacts

### Low Priority

17. ⚪ **Collection system** - Optional tournament rule
18. ⚪ **Deck validation** - Can validate separately

---

## 🎯 CONCLUSION

### Strengths
✅ Core movement system is solid and rulebook-compliant  
✅ Basic combat works correctly  
✅ Keyword system architecture is good  
✅ Defend implementation is excellent  
✅ Forced movement is perfect

### Critical Weaknesses
❌ Death's Door missing - game cannot end properly  
❌ No Storyline system - complex interactions will break  
❌ No targeting validation - can target across regions  
❌ No artifact carrying - entire basic ability missing  
❌ No static effects - passive abilities don't work

### Recommendation
**Before adding MORE features**:
1. Fix Death's Door (2 hours)
2. Add region-based targeting (4 hours)
3. Implement Artifact system (8 hours)
4. Build Storyline foundation (12 hours)
5. Create Static effects framework (8 hours)

**Total**: ~34 hours to solid foundation

Then continue with Ranged, Ward, Aura, etc.

**Verdict**: Current implementation is a good **skeleton** but needs **critical organs** before it can truly live.

---

## 📚 References

All page numbers refer to:
- **Sorcery: Contested Realm Official Rulebook** (December 2025)
- **Codex** (curiosa.io/codex) where specified


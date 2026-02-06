# Sorcery: Contested Realm - Implementation Status

**Last Updated**: February 5, 2026  
**Current Version**: v0.4 - Integrated Keywords, Triggers & Spells

---

## ✅ COMPLETED - v0.5 (CURRENT)

### Defend System (NEW - February 5, 2026) ✅
- [x] **Defend triggered ability** - Tap to defend when enemy attacks
- [x] **Move to attack location** - Uses movement abilities
- [x] **Multiple defenders** - Any number can defend
- [x] **Target removal** - Defender's controller decides
- [x] **Range of motion** - Validates reachability
- [x] **Integration with combat** - Combat window for defend
- [x] **Airborne/Movement +X** - Works with all movement abilities

### Forced Movement System (NEW - February 5, 2026) ✅
- [x] **Push** - Move unit away from source
- [x] **Pull** - Move unit toward source
- [x] **Drag** - Move unit with your movement
- [x] **Does NOT tap** - Forced movement doesn't tap unit
- [x] **Ignores abilities** - Airborne, Movement +X don't modify
- [x] **Works on Immobile** - Can force-move Immobile units
- [x] **Boundary respect** - Void/board edge handling
- [x] **Direction calculation** - Push/pull direction logic
- [x] **Collision detection** - Stop before units (optional)

### Bug Fixes (February 5, 2026)
- [x] **CRITICAL FIX**: `is_adjacent()` now correctly only includes orthogonal neighbors + self (no diagonals)
- [x] **CRITICAL FIX**: `is_nearby()` correctly includes diagonals + self  
- [x] **CRITICAL FIX**: Dead minions now properly removed from board (was staying forever)
- [x] **CRITICAL FIX**: `check_minion_deaths` now uses deepcopy and checks all regions

### Integration Complete
- [x] **Triggers integrated** - Genesis & Deathrite called from actions
- [x] **Spells integrated** - Magic spells have actual effects
- [x] **Movement integrated** - Uses movement.py exclusively
- [x] **Combat integrated** - Uses combat.py exclusively
- [x] **Keywords active** - Airborne, Strike First, Lethal, etc. work in gameplay

### Trigger System
- [x] **Genesis** - Triggers when card enters play
- [x] **Deathrite** - Triggers when card dies
- [x] Resolution order (active player first)
- [x] Batch trigger resolution
- [x] Called from correct points in engine

### Magic Spell System
- [x] **Damage spells** - Firebolts, Lightning Bolt, Shock
- [x] **Healing spells** - Healing Touch, Restore
- [x] **Draw spells** - Inspiration, Divination
- [x] **Token creation** - Basic framework
- [x] Target validation
- [x] Effect resolution
- [x] Graceful handling of unknown spells

### Keyword System (11 implemented)
- [x] **Movement**: Airborne, Burrowing, Submerge, Voidwalk, Movement +X
- [x] **Combat**: Strike First, Lethal, Ranged X
- [x] **Status**: Charge, Stealth, Immobile
- [x] Keyword parsing from card text
- [x] Region validation
- [x] Movement modifiers
- [x] Combat modifiers

### Advanced Movement
- [x] Region tracking (Surface, Underground, Underwater, Void)
- [x] Multi-step movement (Movement +X)
- [x] Vertical movement (surface ↔ subsurface)
- [x] Horizontal movement with region changes
- [x] Diagonal movement (Airborne only)
- [x] Step validation with keywords
- [x] Path validation
- [x] Location system (Position + Region)

### Enhanced Combat
- [x] Strike First mechanics (ordered combat)
- [x] Lethal damage (instant kill)
- [x] Airborne targeting restrictions
- [x] Combat validation with keywords
- [x] Combat resolution with strike order
- [x] Damage application with lethal check
- [x] Deathrite triggers on death

### Core Vanilla Game (v0.2)
- [x] Movement System (basic + advanced)
- [x] Combat System (basic + keywords)
- [x] Death & Win Conditions
- [x] Tapping System
- [x] Summoning Sickness
- [x] Draw Choice (atlas or spellbook)
- [x] Closest to Avatar site placement
- [x] Game Runner (bot vs bot)
- [x] 0 life = immediate loss
- [x] Empty deck = loss

### Architecture
- [x] models.py - Pure data structures
- [x] abilities.py - Keyword system
- [x] movement.py - Movement logic
- [x] combat.py - Combat logic
- [x] triggers.py - Genesis & Deathrite
- [x] magic_spells.py - Spell effects
- [x] actions.py - Orchestration
- [x] Modular, testable design

---

## ✅ COMPLETED - v0.5 Features

### 1. Defend with Movement ✅ DONE
- [x] **Defend triggered ability** - Tap to defend when enemy attacks
- [x] Move to attack location (can use movement abilities)
- [x] Defender's controller decides if original target stays
- [x] Multiple defenders support
- [x] Airborne/Ranged defend restrictions

### 2. Forced Movement ✅ DONE
- [x] **Push** - Move unit away from source  
- [x] **Pull** - Move unit toward source
- [x] **Drag** - Move unit with your movement
- [x] Forced movement doesn't tap unit
- [x] Cannot be modified by unit's abilities
- [x] Collision/boundary handling

---

## 🚧 IN PROGRESS - v0.6 (NEXT PRIORITIES)

### 3. Teleportation (HIGH PRIORITY) ⚡
- [ ] **Teleport** - Move directly to location (no steps)
- [ ] Validation (region restrictions, size restrictions)
- [ ] Oversized unit support
- [ ] Integration with existing movement

### 4. Voidwalk Implementation (HIGH PRIORITY) ⚡
- [ ] **Void units tracking** in GameState
- [ ] Void → Surface transitions  
- [ ] Surface → Void transitions
- [ ] Banishment rules
- [ ] Voidwalk keyword fully functional

### 5. Ranged & Projectiles (HIGH PRIORITY) ⚡
- [ ] **Projectile flight system** - Cardinal direction  
- [ ] Stop at first unit (friend or foe)
- [ ] Ranged X ability implementation
- [ ] Damage application on hit
- [ ] Can intercept Airborne units
- [ ] Projectile visualization/logging

### 6. Artifacts (HIGH PRIORITY) ⚡
- [ ] **Pick Up** - Basic ability
- [ ] **Drop** - Basic ability
- [ ] **Carrying** - Multiple artifacts per unit
- [ ] **Bearer effects** - Artifacts modify carrier
- [ ] Control rules (who controls carried artifacts)
- [ ] Monuments (cannot be carried)
- [ ] Automatons (artifacts that are minions)

### 7. Passive Abilities (HIGH PRIORITY) ⚡
- [ ] **Always-on effects** framework
- [ ] Power/defence modification
- [ ] Keyword granting
- [ ] Ability stacking
- [ ] Static effects (ongoing modifications)
- [ ] Ability removal

---

## 🔜 PLANNED - v0.6+ (FUTURE)

### Additional Triggers & Keywords
- [ ] **Ward** - Protection from damage/targeting
- [ ] **Lance** - Strike first once with extra damage
- [ ] **Evil** - Type tag for demons/undead/monsters
- [ ] **Disabled** - Loses all abilities
- [ ] **Silenced** - Loses printed abilities
- [ ] **Can't Be Modified** - Immunity
- [ ] **Flooded** - Water threshold on land
- [ ] **Moves Freely** - No step cost

### Advanced Combat
- [ ] **Multiple attackers** - Gang up  
- [ ] **Multiple defenders** - Damage allocation
- [ ] **Damage grids** - Area effects
- [ ] **Oversized units (2x2)** - Combat mechanics
- [ ] **Combat tricks** - Instant spells

### Aura System  
- [ ] **2x2 area effects**
- [ ] **Placement** (intersection, border, single square)
- [ ] **Ongoing effects** in area
- [ ] Aura movement

### Site Mechanics
- [ ] **Rubble** - Destroyed site replacement
- [ ] **Site destruction** effects
- [ ] **Site movement**
- [ ] **Bodies of water** mechanics
- [ ] **Spans of land** mechanics

### Death's Door
- [ ] Avatar at 0 life = death's door
- [ ] Immunity to damage rest of turn
- [ ] Death blow separate from life loss
- [ ] Cannot gain life

### Storyline/Stack
- [ ] Event queue with ordering
- [ ] Trigger resolution order
- [ ] Complex interaction handling

### More Spells
- [ ] Bounce (return to hand)
- [ ] Destroy (removal)
- [ ] Sacrifice effects
- [ ] Transform effects
- [ ] Steal/control effects
- [ ] More damage/heal variations

### Bot Improvements
- [ ] Keyword-aware tactics
- [ ] Spell targeting intelligence
- [ ] Artifact management
- [ ] Long-term strategy

---

## 📊 PROGRESS SUMMARY

### Overall Completion
- **Core Engine**: 85% ✅
- **Keywords**: 60% (11/18+) 🔄
- **Combat**: 75% ✅  
- **Movement**: 80% ✅
- **Triggers**: 40% (Genesis & Deathrite only) 🔄
- **Spells**: 30% (7 basic) 🔄
- **Artifacts**: 0% ❌
- **Auras**: 0% ❌

### Milestone Targets

**v0.5** (Next 2-3 weeks):
- Defend & Intercept ✓
- Forced movement ✓
- Teleportation ✓
- Voidwalk functional ✓  
- Ranged & Projectiles ✓
- Artifacts (pick/drop/bearer) ✓
- Passive abilities ✓

**v0.6** (1-2 months):
- Ward & more triggers
- Advanced combat
- Auras
- Death's door
- Enhanced bot

**v1.0** (Long-term):
- All keywords
- Full rulebook compliance
- Production-ready

---

## 🎯 IMMEDIATE NEXT STEPS

1. **Implement Defend** - Core defensive mechanic
2. **Implement Push/Pull** - Common forced movement
3. **Implement Teleport** - Frequent ability
4. **Complete Voidwalk** - Already partially done
5. **Implement Projectiles** - Ranged combat
6. **Implement Artifacts** - Pick up/drop/bearer
7. **Implement Passive abilities** - Foundation for many cards

---

**Status**: Engine functional with keywords, triggers, and spells. Critical bugs fixed. Ready for v0.5 features.

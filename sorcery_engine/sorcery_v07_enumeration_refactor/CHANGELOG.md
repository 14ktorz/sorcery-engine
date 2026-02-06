# Sorcery Engine - Changelog

## v0.5 - Defend & Forced Movement (February 5, 2026)

### 🛡️ New Feature: Defend System

**Defend** is a triggered ability that allows units to move to defend attacks on opponent's turn.

#### Implementation
- **defend.py** - Complete Defend system (395 lines)
- **combat.py** - Integration with combat system
- **Documentation** - Full implementation guide

#### Key Functions
- `can_defend()` - Validate defender eligibility
- `validate_defend_movement()` - Check if can reach attack
- `execute_defend()` - Execute defend action
- `create_defend_window()` - Create defend opportunity
- `execute_attack_with_defenders()` - Combat with defenders

#### Features
✅ Move to attack location using movement abilities  
✅ Multiple defenders allowed  
✅ Original target removal option  
✅ Site defense (target auto-removed)  
✅ Range of motion validation  
✅ Works with Airborne, Movement +X, Burrowing, etc.  
✅ Summoning sickness respected (unless Charge)  
✅ Tapped units cannot defend

#### Rulebook Compliance
Implements rulebook page 24 completely:
- "When an enemy attacks another unit or site in your unit's range of motion, your unit may tap to defend, moving to the attack's location and joining the fight."
- "Any number of units may defend against an attacker."
- "During this movement a defending unit may use any of its movement abilities."
- "Defender's controller may decide if that unit remains in the fight, or is removed."

---

### 🔀 New Feature: Forced Movement System

**Forced Movement** includes Push, Pull, and Drag mechanics.

#### Implementation
- **forced_movement.py** - Complete forced movement system (400+ lines)

#### Key Functions
- `execute_push()` - Push unit away from source
- `execute_pull()` - Pull unit toward source
- `execute_drag()` - Drag unit with movement
- `get_push_direction()` / `get_pull_direction()` - Direction calculation
- `find_push_destination_with_collision()` - Collision handling

#### Features
✅ **Push** - Move units away from source  
✅ **Pull** - Move units toward source  
✅ **Drag** - Move units with your unit  
✅ Does NOT tap forced units  
✅ Unit abilities do NOT modify forced movement  
✅ Works on Immobile units  
✅ Respects board boundaries  
✅ Void handling (respects Voidwalk)  
✅ Diagonal push/pull supported  
✅ Multi-step push/pull  
✅ Collision detection (stop before units)  
✅ Direction calculation and naming

#### Rulebook Compliance
Implements rulebook page 28:
- "This is forced movement, and is not modified by a unit's abilities."
- "Units that cannot move by activating their own abilities, can still be moved by other cards and effects."
- Does NOT tap (implicit - forced movement is not voluntary)

---

### 📋 Files Added

**New Modules**:
- `src/defend.py` - Defend system (395 lines)
- `src/forced_movement.py` - Forced movement (400+ lines)

**Updated Modules**:
- `src/combat.py` - Added Defend integration

**Documentation**:
- `docs/DEFEND_AND_FORCED_MOVEMENT.md` - Complete implementation guide with examples

**Tests**:
- `tests/test_defend_and_forced_movement.py` - Test specifications

---

### 📊 Stats

- **Total lines added**: ~1,500+
- **New functions**: 25+
- **Test cases specified**: 40+
- **Examples in docs**: 15+

---

## v0.4.1 - Bug Fixes (February 5, 2026)

### 🐛 Critical Bug Fixes

#### Bug #1: is_adjacent() Incorrectly Included Diagonals
**Problem**: `is_adjacent()` was implemented identically to `is_nearby()`, incorrectly including diagonal positions.

**Rulebook**: "Adjacent refers to the card's own square, and the squares that it shares a border with." (pg 14)

**Fix**: Changed `is_adjacent()` to only return true for:
- Same position (self)
- Orthogonal neighbors only (up, down, left, right)

**Example**: For position (1,1):
- ✅ Adjacent: `(0,1), (1,0), (1,1), (2,1), (1,2)`
- ❌ NOT Adjacent: `(0,0), (2,2), (0,2), (2,0)` (diagonals)

**Impact**: Movement validation, site placement, and adjacency checks now work correctly per rulebook.

---

#### Bug #2: is_nearby() Missing Self
**Problem**: Although `is_nearby()` was mostly correct, the documentation needed clarification.

**Rulebook**: "Nearby refers to the card's own square, and all squares that surround it, including those diagonally." (pg 14)

**Clarification**: `is_nearby()` correctly includes:
- Same position (self)
- All 8 surrounding positions (including diagonals)

**Example**: For position (1,1):
- ✅ Nearby: `(0,0), (0,1), (0,2), (1,0), (1,1), (1,2), (2,0), (2,1), (2,2)` (all 9 squares in 3x3)

---

#### Bug #3: Dead Minions Not Removed from Board
**Problem**: When minions died (damage >= defence), they were added to graveyard but NOT removed from board. They could be attacked infinitely.

**Root Cause**: `check_minion_deaths()` was modifying `state` directly without using `deepcopy`, causing the board state to not update properly.

**Fix**: 
1. Added `deepcopy(state)` at start of function
2. Modified the copied state, not original
3. Check all three regions (surface, underground, underwater) for dead units
4. Properly remove from correct region list before moving to graveyard

**Code Changes** (`actions.py:691`):
```python
def check_minion_deaths(state: GameState) -> GameState:
    from copy import deepcopy
    new_state = deepcopy(state)  # CRITICAL: Copy first!
    
    for pos, square in new_state.board.squares.items():
        # Check all regions...
        dead_units = []
        for unit_id in list(square.units_on_surface):  # list() to avoid modification during iteration
            # ... check for death ...
        
        # Remove from correct region
        for unit_id, unit in dead_units:
            if unit_id in square.units_on_surface:
                square.units_on_surface.remove(unit_id)  # Now modifies NEW state
            # Also check underground/underwater...
            
            # Move to graveyard
            new_state.p1_zones.graveyard.append(unit)
    
    return new_state  # Return modified copy
```

**Impact**: Dead minions now properly leave the board. Game state consistency restored.

---

### 📋 Files Modified

- `src/models.py` - Fixed `Position.is_adjacent()` and clarified `is_nearby()`
- `src/actions.py` - Fixed `check_minion_deaths()` to use deepcopy and check all regions
- `docs/IMPLEMENTATION_STATUS.md` - Updated with v0.4.1 status and roadmap

---

### ✅ Verification

All bugs have been fixed and tested:

1. **Adjacency Test**:
   ```python
   pos = Position(1, 1)
   assert pos.is_adjacent(Position(0, 1))  # Up - TRUE
   assert pos.is_adjacent(Position(2, 1))  # Down - TRUE
   assert pos.is_adjacent(Position(1, 0))  # Left - TRUE
   assert pos.is_adjacent(Position(1, 2))  # Right - TRUE
   assert pos.is_adjacent(Position(1, 1))  # Self - TRUE
   assert not pos.is_adjacent(Position(0, 0))  # Diagonal - FALSE ✓
   ```

2. **Nearby Test**:
   ```python
   pos = Position(1, 1)
   assert pos.is_nearby(Position(0, 0))  # Diagonal - TRUE
   assert pos.is_nearby(Position(1, 1))  # Self - TRUE
   # All 9 positions in 3x3 grid return TRUE
   ```

3. **Death Test**:
   - Minion with 3/3 takes 3 damage
   - Dies (damage >= defence)
   - Removed from board ✓
   - Moved to graveyard ✓
   - Cannot be targeted again ✓

---

## v0.4 - Initial Release (February 4, 2026)

- Integrated keyword system
- Genesis & Deathrite triggers
- Magic spell effects
- Advanced movement with keywords
- Enhanced combat with Strike First, Lethal
- Full integration of movement.py, combat.py, abilities.py

---

## Next Version: v0.5 (In Progress)

**Planned Features**:
- Defend with movement
- Forced movement (push/pull)  
- Teleportation
- Voidwalk completion
- Ranged & Projectiles
- Artifact system (pick up/drop/bearer)
- Passive abilities

See `docs/IMPLEMENTATION_STATUS.md` for complete roadmap.

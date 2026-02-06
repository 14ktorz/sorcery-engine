# Defend and Forced Movement - Implementation Guide

**Version**: 0.5  
**Status**: Implemented  
**Date**: February 5, 2026

---

## Overview

This document describes the implementation of two major v0.5 features:
1. **Defend** - Triggered ability to move to defend attacks
2. **Forced Movement** - Push, Pull, and Drag mechanics

Both systems are fully implemented and ready for integration into the game engine.

---

## 🛡️ Defend System

### Rulebook Reference
**Page 24**: "When an enemy attacks another unit or site in your unit's range of motion, your unit may tap to defend, moving to the attack's location and joining the fight."

### Key Rules
- **Triggered ability** - Happens on opponent's turn
- **Range of motion** - Attack must be reachable
- **Movement abilities work** - Can use Airborne, Movement +X, etc.
- **Multiple defenders allowed** - Any number can defend same attack
- **Target removal** - Defender's controller can remove original target
- **Site attacks** - Original target (site) automatically removed
- **Only attacks** - Must be from Move & Attack or explicit "attack" text

### Implementation Files
- `src/defend.py` - Complete Defend system
- `src/combat.py` - Integration with combat

### Core Functions

#### Validation
```python
from defend import can_defend

result = can_defend(
    state,
    defender_id="minion_1",
    attack_location=Location(Position(3, 1), Region.SURFACE),
    player="p1"
)

if result.valid:
    # Can defend!
```

#### Execution
```python
from defend import execute_defend

new_state, result, logs = execute_defend(
    state,
    defender_id="minion_1",
    attack_location=Location(Position(3, 1), Region.SURFACE),
    player="p1",
    remove_original_target=False  # Keep original target in fight
)
```

#### Integration with Combat
```python
from combat import create_defend_window, execute_attack_with_defenders

# 1. Create defend window when attack happens
defend_window = create_defend_window(
    state,
    attacker_id="enemy_minion",
    target_id="my_weak_unit",
    attack_location=attack_loc,
    defending_player="p1"
)

# 2. Check if defenders available
if defend_window["has_defenders"]:
    defenders = defend_window["opportunity"]["available_defenders"]
    # Prompt player to choose defenders...
    chosen_defenders = ["strong_defender_1", "strong_defender_2"]
    
    # 3. Execute attack with defenders
    new_state, result, logs = execute_attack_with_defenders(
        state,
        attacker_id="enemy_minion",
        original_target_id="my_weak_unit",
        defender_ids=chosen_defenders,
        remove_original_target=True,  # Save the weak unit!
        player="p2"  # Attacking player
    )
```

### Examples

#### Example 1: Basic Defend
```python
# Setup: 
# - Enemy attacks my weak unit at (3, 1)
# - I have a strong defender at (2, 1)

# Step 1: Validate defender can reach
result = can_defend(state, "strong_defender", attack_loc, "p1")
# result.valid = True (adjacent, in range)

# Step 2: Execute defend
new_state, result, logs = execute_defend(
    state, "strong_defender", attack_loc, "p1",
    remove_original_target=True  # Remove weak unit from fight
)

# Result:
# - Strong defender moved to (3, 1)
# - Strong defender tapped
# - Weak unit removed from combat
# - Only attacker vs strong defender fight
```

#### Example 2: Defend with Movement +2
```python
# Setup:
# - Enemy attacks at (4, 1)
# - Defender has Movement +2, currently at (1, 1)
# - Defender can reach in 3 steps

# Validate (uses movement.py internally)
result = can_defend(state, "defender_with_movement", attack_loc, "p1")
# result.valid = True (can reach with Movement +2)

# Execute
new_state, result, logs = execute_defend(
    state, "defender_with_movement", attack_loc, "p1"
)

# Result:
# - Defender moved from (1,1) to (4,1) using 3 steps
# - Defender tapped
# - Joins the fight
```

#### Example 3: Airborne Diagonal Defend
```python
# Setup:
# - Enemy attacks at (3, 3)
# - Airborne defender at (1, 1)
# - Can move diagonally

# Validate
result = can_defend(state, "airborne_defender", attack_loc, "p1")
# result.valid = True (Airborne can move diagonally)

# Execute
new_state, result, logs = execute_defend(
    state, "airborne_defender", attack_loc, "p1"
)

# Result:
# - Moved diagonally (1,1) -> (2,2) -> (3,3)
# - Tapped and joins fight
```

#### Example 4: Multiple Defenders
```python
# Setup:
# - Enemy strong unit attacks weak unit
# - 3 defenders available

# Get all available defenders
from defend import get_defenders_in_range

defenders = get_defenders_in_range(state, attack_loc, "p1")
# Returns: ["defender_1", "defender_2", "defender_3"]

# Execute all defenders
from defend import apply_defenders_to_combat

new_state, logs = apply_defenders_to_combat(
    state,
    attacker_id="enemy_strong",
    defender_ids=["defender_1", "defender_2", "defender_3"],
    attack_location=attack_loc,
    remove_original_target=True  # Remove weak unit
)

# Result:
# - All 3 defenders moved and tapped
# - Weak unit safe
# - 3v1 combat (attacker vs 3 defenders)
```

---

## 🔀 Forced Movement System

### Rulebook Reference
**Page 28**: "Some effects will push, pull, or drag things, or simply cause them to be moved. This is forced movement, and is not modified by a unit's abilities."

### Key Rules
- **Does NOT tap** - Forced movement doesn't tap the unit
- **Abilities don't modify** - Airborne, Movement +X don't affect it
- **Works on Immobile** - Even Immobile units can be force-moved
- **Respects regions** - Can't push into void (unless Voidwalk)
- **Three types**: Push (away), Pull (toward), Drag (with)

### Implementation Files
- `src/forced_movement.py` - Complete forced movement system

### Core Functions

#### Push
```python
from forced_movement import execute_push

# Push unit away from source
new_state, result, logs = execute_push(
    state,
    target_id="enemy_unit",
    source_pos=Position(1, 1),  # Push from here
    steps=2,  # Push 2 steps away
    respect_boundaries=True  # Don't push off board/into void
)

# Result:
# - Unit moved 2 steps away from (1,1)
# - Unit NOT tapped
# - Movement abilities ignored
```

#### Pull
```python
from forced_movement import execute_pull

# Pull unit toward source
new_state, result, logs = execute_pull(
    state,
    target_id="enemy_unit",
    source_pos=Position(1, 1),  # Pull toward here
    steps=2,  # Pull 2 steps closer
    respect_boundaries=True
)

# Result:
# - Unit moved 2 steps toward (1,1)
# - Unit NOT tapped
```

#### Drag
```python
from forced_movement import execute_drag

# Drag unit with you when you move
new_state, result, logs = execute_drag(
    state,
    dragger_id="my_unit",
    dragged_id="enemy_unit",
    dest_location=Location(Position(3, 3), Region.SURFACE)
)

# Result:
# - Dragged unit moved to (3,3) with dragger
# - Dragged unit NOT tapped
```

### Examples

#### Example 1: Basic Push
```python
# Setup:
# - Unit at (2, 2)
# - Push source at (1, 2)
# - Push 1 step

from forced_movement import execute_push, get_push_direction

# Calculate direction
direction = get_push_direction(
    from_pos=Position(1, 2),
    target_pos=Position(2, 2)
)
# direction = (1, 0) [east]

# Execute push
new_state, result, logs = execute_push(
    state,
    target_id="unit_1",
    source_pos=Position(1, 2),
    steps=1
)

# Result:
# - Unit pushed from (2,2) to (3,2) [one step east]
# - Unit remains untapped
```

#### Example 2: Diagonal Push
```python
# Setup:
# - Unit at (2, 2)
# - Push source at (1, 1)

direction = get_push_direction(
    Position(1, 1),  # Source
    Position(2, 2)   # Target
)
# direction = (1, 1) [southeast]

new_state, result, logs = execute_push(
    state, "unit_1", Position(1, 1), steps=2
)

# Result:
# - Unit pushed from (2,2) to (4,4) [2 steps southeast]
```

#### Example 3: Push Immobile Unit
```python
# Setup:
# - Unit has Immobile keyword (can't move voluntarily)
# - Push it anyway (forced movement works!)

from abilities import get_card_keywords

unit = state.get_card("immobile_unit")
keywords = get_card_keywords(unit)
assert keywords.immobile  # True

# Push still works!
new_state, result, logs = execute_push(
    state, "immobile_unit", Position(1, 1), steps=1
)

# Result:
# - Immobile unit was pushed
# - Forced movement ignores Immobile
```

#### Example 4: Push into Void (fails)
```python
# Setup:
# - Unit at (1, 1)
# - Trying to push to (0, 1) which is void
# - Unit does NOT have Voidwalk

result = validate_push(
    state, "unit_1", Position(2, 1), steps=1
)

# result.valid = False
# result.error = "Cannot push into void (target lacks Voidwalk)"
```

#### Example 5: Pull into Combat Range
```python
# Setup:
# - Enemy at (4, 1)
# - Pull toward my unit at (1, 1)
# - Then attack on same turn

# Pull enemy closer
new_state, result, logs = execute_pull(
    state,
    target_id="enemy_unit",
    source_pos=Position(1, 1),
    steps=2
)

# Enemy now at (2, 1) instead of (4, 1)

# Now my unit can reach and attack!
from combat import execute_attack_with_keywords

new_state, result, logs = execute_attack_with_keywords(
    new_state, "my_unit", "enemy_unit", "p1"
)
```

#### Example 6: Collision Detection
```python
# Setup:
# - Unit A at (2, 2)
# - Unit B at (4, 2)
# - Try to push A 3 steps east

from forced_movement import find_push_destination_with_collision

dest = find_push_destination_with_collision(
    state,
    target_id="unit_a",
    source_pos=Position(1, 2),
    steps=3,
    stop_on_collision=True
)

# dest = Position(3, 2)
# Stops before hitting Unit B at (4, 2)
```

---

## Integration Checklist

### For Game Engine
- [ ] Add Defend window to attack flow
- [ ] Prompt defending player for defenders
- [ ] Execute defend before combat
- [ ] Handle multiple defenders
- [ ] Handle target removal

### For Bot AI
- [ ] Decide when to defend
- [ ] Choose which defenders to use
- [ ] Decide whether to remove target
- [ ] Use forced movement strategically

### For UI/Logging
- [ ] Show defend opportunities
- [ ] Display defender movement
- [ ] Log target removal
- [ ] Show forced movement direction
- [ ] Indicate "does not tap" for forced movement

---

## Testing

### Defend Tests
```python
# Run defend tests
pytest tests/test_defend_and_forced_movement.py::TestDefend -v
```

### Forced Movement Tests
```python
# Run forced movement tests
pytest tests/test_defend_and_forced_movement.py::TestPush -v
pytest tests/test_defend_and_forced_movement.py::TestPull -v
pytest tests/test_defend_and_forced_movement.py::TestDrag -v
```

---

## Known Limitations

### Defend
- Multi-combat (3+ units) not fully implemented
- Damage allocation choices not implemented
- Intercept not yet implemented (similar to Defend)

### Forced Movement
- Collision handling is basic (stops before unit)
- No "push through" mechanics yet
- Oversized unit (2x2) forced movement not implemented

---

## Future Enhancements

### Defend
1. Intercept ability (defend when no attack)
2. Full multi-combat with damage allocation
3. Defend triggers (abilities that trigger on defend)
4. Chain defending (defend a defender)

### Forced Movement
5. Push through (push multiple units)
6. Bounce (push to specific location)
7. Swap positions
8. Oversized unit support

---

**Status**: Ready for integration and testing!

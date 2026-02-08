# Sorcery Engine - Development Roadmap

## Current Sprint: Artifact System Completion

### Task 1.1: Once-Per-Turn Tracking ⏳
- [ ] Add `units_picked_up_this_turn: set[str]` to GameState  
- [ ] Add `units_dropped_this_turn: set[str]` to GameState  
- [ ] Update `validate_pick_up_artifact` to check set  
- [ ] Update `validate_drop_artifact` to check set  
- [ ] Update `pick_up_artifact` to add unit_id to set  
- [ ] Update `drop_artifact` to add unit_id to set  
- [ ] Clear sets in game_runner End Phase  
- [ ] Test: unit cannot pick up twice in same turn  
- [ ] Test: unit cannot drop twice in same turn  

### Task 1.2: Interacted With Realm Validation ⏳
- [ ] Add `units_that_moved_this_turn: set[str]` to GameState  
- [ ] Update movement actions to add unit to set  
- [ ] Update `validate_drop_artifact` to check "not in units_that_moved"  
- [ ] Clear set in End Phase  
- [ ] Test: cannot drop after moving  
- [ ] Test: cannot drop after attacking  
- [ ] Test: CAN drop before interacting  

### Task 1.3: Bearer Ability System ⏳
- [ ] Design: How to apply stat modifications from artifacts  
- [ ] Add `get_effective_power(card, state)` helper  
- [ ] Check bearer_id in artifact, find modifications  
- [ ] Update combat.py to use effective power  
- [ ] Update state_evaluation.py to use effective power  
- [ ] Test: power modification applies  
- [ ] Test: power reverts when dropped  

### Task 1.4: Implement Sword and Shield ⏳
- [ ] Add to card_loader.py canonical card data  
- [ ] Create `get_bearer_power_bonus(artifact)` helper  
- [ ] Integrate with effective power system  
- [ ] Test: +2 power when carried  
- [ ] Test: normal power when dropped  
- [ ] Test: combat damage uses modified power  

### Task 1.5: Integration ⏳
- [ ] Update action_enumeration.py to enumerate pick/drop  
- [ ] Update decision_engine.py to execute pick/drop  
- [ ] Bot can pick up artifacts  
- [ ] Bot can drop artifacts  
- [ ] Bot evaluates artifact value  
- [ ] game_runner test with Sword and Shield  

---

## Next Sprint: Projectiles & Ranged

### Task 2.1: Projectile System
- [ ] Design: Projectile dataclass with direction, damage  
- [ ] `shoot_projectile(state, source, direction, damage)`  
- [ ] Cardinal direction calculation  
- [ ] Ray-casting to find first unit in path  
- [ ] Same region requirement  
- [ ] Ignore allies at start position  
- [ ] Damage application  
- [ ] Test: hits first enemy  
- [ ] Test: ignores allies at start  
- [ ] Test: respects region boundaries  

### Task 2.2: Ranged Keyword
- [ ] Update abilities.py Keywords.ranged logic  
- [ ] Ranged attack validation (can attack from range)  
- [ ] Ranged defend interaction  
- [ ] Ranged intercept (can intercept Airborne)  
- [ ] Test: all ranged interactions  

### Task 2.3: Sherwood Huntress
- [ ] Add to card_loader.py (Minion, 2/2, Ranged, A1)  
- [ ] Test: can be summoned  
- [ ] Test: has Ranged keyword  
- [ ] Test: can intercept Airborne  
- [ ] game_runner validation  

### Task 2.4: Firebolts
- [ ] Add to card_loader.py (Magic, cost 2, F1)  
- [ ] Implement effect: 3 projectiles, same direction  
- [ ] User chooses direction  
- [ ] Each deals 1 damage  
- [ ] Test: 3 hits on same target  
- [ ] Test: hits 3 different targets in line  
- [ ] Integration with action_enumeration  
- [ ] game_runner validation  

---

## Future Sprint: Healing & Body of Water

### Task 3.1: Body of Water
- [ ] Track connected water sites  
- [ ] `is_body_of_water(state, positions)` helper  
- [ ] Count water sites in body  
- [ ] Test: body detection  

### Task 3.2: Healing
- [ ] Already implemented in effects.py (GAIN_LIFE)  
- [ ] Test: healing works  
- [ ] Test: Death's Door prevents healing  
- [ ] Test: cannot exceed max_life  

### Task 3.3: Alternative to Fountain of Life
- [ ] ⚠️ Find card with healing + body of water requirement  
- [ ] Or implement different healing card  
- [ ] Database search needed  

---

## Deprioritized Features

The following are explicitly DEPRIORITIZED per current goals:
- Auras (no system, no cards)  
- Tokens (no system)  
- Ward keyword  
- Oversized units  
- Moves Freely keyword  
- [X]bound keywords  
- Deathrite keyword  

---

## Testing Requirements

Every feature MUST include:
1. Unit tests for core logic  
2. Integration tests  
3. game_runner validation  
4. Bot can use the feature  

---

**Last Updated:** February 7, 2026
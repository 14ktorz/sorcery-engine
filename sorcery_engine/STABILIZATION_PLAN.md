# Sorcery v0.7 → v0.8 Stabilization Plan

**Goal**: Stable, consistent, fully integrated engine ready for gameplay

---

## Phase 1: Cleanup & Unification ✅

### 1.1 Remove Duplicate Files
- [x] Remove `action_types_refactored.py` (already merged)
- [x] Remove `action_enumeration_refactored.py` (already merged)
- [ ] Remove `*_OLD_BACKUP.py` files
- [ ] Remove outdated documentation

### 1.2 Clean Documentation
- [ ] Remove outdated docs
- [ ] Keep only: IMPLEMENTATION_STATUS, CHANGELOG, API guides
- [ ] Update README with current state

---

## Phase 2: Critical Bug Fixes 🐛

### 2.1 Minion Death Bug (CRITICAL)
**Problem**: Dead minions stay on board even with deepcopy
**Root Cause**: TBD - need to investigate check_minion_deaths
**Fix**: Ensure proper state transition board → graveyard

### 2.2 Card Instance Uniqueness (CRITICAL)
**Problem**: Cards can exist in multiple zones simultaneously
**Rule**: One card instance = one zone at a time

**Checklist**:
- [ ] Draw: deck → hand (remove from deck)
- [ ] Cast minion: hand → board (remove from hand)
- [ ] Cast magic: hand → graveyard (remove from hand)
- [ ] Minion death: board → graveyard (remove from board)
- [ ] Discard: hand → graveyard

**Solution**: Create `state_consistency.move_card()` function

### 2.3 State Consistency
- [ ] Validate no card in 2+ zones
- [ ] Add assertions after every move
- [ ] Create `validate_game_state()` function

---

## Phase 3: Magic Spell Integration 🎯

### 3.1 Targeting System
**Current**: Incomplete, not in enumeration
**Required**:
- [ ] Enumerate all valid targets for each spell
- [ ] Target validation BEFORE execution
- [ ] No target selection inside execute()

**Implementation**:
```python
@dataclass
class CastMagicAction:
    source_id: str        # Who casts
    spell_card: Card      # Which spell
    target_id: str        # Who/what is targeted
    target_location: Optional[Location]  # For area spells
```

### 3.2 Spell Enumeration
- [ ] Add magic spells to `enumerate_actions()`
- [ ] For each spell in hand:
  - Get valid targets
  - Create Action for each valid target
- [ ] Validate mana + threshold

### 3.3 Spell Resolution
- [ ] Execute spell effect
- [ ] Move spell to graveyard
- [ ] Trigger any spell-cast triggers

---

## Phase 4: Action Enumeration Completeness ✅

### 4.1 All Actions Enumerable
- [x] PLAY_SITE
- [x] CAST_MINION  
- [ ] CAST_MAGIC ← **MISSING**
- [ ] CAST_ARTIFACT ← **MISSING**
- [x] MOVE
- [x] ATTACK_UNIT
- [x] ATTACK_SITE
- [ ] DEFEND ← **PARTIALLY DONE**

### 4.2 No Implicit Choices
**Rule**: If execute() needs a choice, enumeration is wrong

**Violations to fix**:
- [ ] Magic target chosen in execute() → enumerate each target
- [ ] Defend target chosen later → enumerate each defend option
- [ ] Artifact drop location → enumerate each location

### 4.3 Action Metadata Complete
Every Action must carry:
- [ ] source_id (who does it)
- [ ] target (if applicable)
- [ ] position (if applicable)
- [ ] all parameters needed

---

## Phase 5: Trigger Integration 🔥

### 5.1 Genesis Triggers
- [ ] Fire EXACTLY when card enters realm
- [ ] Never fire twice
- [ ] Fire before player gets priority

### 5.2 Deathrite Triggers
- [ ] Fire EXACTLY when creature dies
- [ ] Before going to graveyard
- [ ] Never fire twice

### 5.3 Trigger Resolution
**Current**: Triggers auto-resolve
**Required for v0.8**: Keep auto-resolve, but ensure:
- [ ] Deterministic order (active player first)
- [ ] Can't trigger recursively
- [ ] Logged properly

---

## Phase 6: Game Runner Stabilization 🎮

### 6.1 Runner Responsibilities
**ONLY**:
1. Request actions from bot
2. Choose one action
3. Execute action
4. Apply state-based effects (check deaths, win conditions)
5. Advance turn

**NOT ALLOWED**:
- ❌ Apply game rules
- ❌ Fix broken state
- ❌ Choose fallbacks
- ❌ Resolve deaths manually

### 6.2 State-Based Effects
Create `apply_state_based_effects()`:
- [ ] Check minion deaths (damage >= power)
- [ ] Check avatar life (0 = death's door)
- [ ] Check win condition
- [ ] Remove auras/effects that expired

### 6.3 Seed Management
- [ ] Accept seed as parameter
- [ ] If no seed, generate random one
- [ ] Log seed for reproducibility

---

## Phase 7: Bot Integration 🤖

### 7.1 Bot Can See All Actions
- [ ] enumerate_actions() returns EVERYTHING
- [ ] Includes magic spells
- [ ] Includes defend opportunities
- [ ] Includes all valid moves/attacks

### 7.2 Bot Makes Valid Choices
- [ ] Never tries invalid action
- [ ] Chooses from enumerated list only
- [ ] Can handle all action types

---

## Phase 8: Integration Testing 🧪

### 8.1 Full Game Simulation
Create `test_full_game.py`:
- [ ] Sites positioned correctly
- [ ] Minions cast and positioned
- [ ] Spells cast with targets
- [ ] Combat with attacks and defense
- [ ] Damage to avatars
- [ ] Minions die and go to graveyard
- [ ] Win condition reached

### 8.2 Consistency Tests
- [ ] No card in 2 zones
- [ ] Dead minions removed
- [ ] State transitions correct
- [ ] No None references

---

## Phase 9: Documentation 📚

### 9.1 Updated Status
- [ ] IMPLEMENTATION_STATUS.md
  - What's stable
  - What's incomplete
  - What needs work

### 9.2 API Documentation
- [ ] How to enumerate actions
- [ ] How to execute actions
- [ ] How to add new actions
- [ ] State consistency rules

---

## Success Criteria ✅

### Must Have:
1. ✅ No duplicate files
2. ✅ Dead minions removed from board
3. ✅ Cards exist in ONE zone only
4. ✅ Magic spells enumerated and executable
5. ✅ Defend integrated
6. ✅ Full game runs to completion
7. ✅ Seed controllable
8. ✅ Bots see all actions
9. ✅ No crashes, no None errors
10. ✅ State always consistent

### Nice to Have:
- Intercept implemented
- Artifacts pick up/drop
- Auras
- More spells

---

## Timeline

- **Phase 1-2**: 2-3 hours (cleanup + critical bugs)
- **Phase 3-4**: 3-4 hours (magic + enumeration)
- **Phase 5-6**: 2-3 hours (triggers + runner)
- **Phase 7-8**: 2-3 hours (bot + testing)
- **Phase 9**: 1 hour (docs)

**Total**: ~10-15 hours for rock-solid v0.8

---

## Current Status

- Version: 0.7
- Started: Feb 5, 2026
- Target: v0.8 Stable

Let's go! 🚀

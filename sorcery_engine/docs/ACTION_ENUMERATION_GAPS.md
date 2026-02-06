# Action Enumeration - Gap Analysis

## 🔍 PROBLEMA IDENTIFICADO

A engine suporta MUITO mais ações do que a enumeração expõe.

### ❌ Ações SUPORTADAS pela engine mas NÃO ENUMERADAS:

1. **Cast Magic** ❌ MISSING
   - Engine: `cast_magic()` em actions.py
   - Enumeration: Não existe
   - Impact: Spells nunca são jogados pelo bot

2. **Cast Artifact** ❌ MISSING
   - Engine: Provavelmente existe (CardType.ARTIFACT)
   - Enumeration: Não existe
   - Impact: Artifacts invisíveis

3. **Defend** ❌ MISSING
   - Engine: `execute_defend()` em defend.py (v0.5)
   - Enumeration: Não existe
   - Impact: Bot nunca defende

4. **Magic Spell Targeting** ❌ MISSING
   - Engine: Spells têm targets
   - Enumeration: Mesmo se adicionasse magic, não enumera targets
   - Impact: Cada target deveria ser uma Action distinta

5. **Avatar attacks** ⚠️ TODO COMMENT
   - Engine: Avatar pode atacar
   - Enumeration: Comentário "TODO" na linha 205
   - Impact: Avatar nunca ataca

6. **Movement com keywords** ⚠️ INCOMPLETO
   - Engine: Airborne (diagonal), Movement +X (multi-step), Burrowing, etc.
   - Enumeration: Só tenta adjacent (8 directions)
   - Impact: Units com Movement +2 só movem 1 step

7. **Vertical movement** ❌ MISSING
   - Engine: Surface ↔ Underground/Underwater
   - Enumeration: Não enumera region changes
   - Impact: Burrowing/Submerge inúteis

8. **Draw choice (atlas vs spellbook)** ❌ MISSING
   - Engine: Start phase escolhe de qual deck draw
   - Enumeration: Não enumera escolhas de fase
   - Impact: Sempre default, sem escolha

---

## ✅ Ações CORRETAMENTE enumeradas:

1. **Play Site** ✅
   - Valida corretamente
   - Enumera todas posições válidas
   - Usa validation da engine

2. **Cast Minion** ✅
   - Valida mana/threshold
   - Enumera todos sites controlados
   - Correto

3. **Move (básico)** ✅
   - Enumera 8 direções adjacentes
   - Valida summoning sickness
   - MAS: não cobre keywords

4. **Attack Unit** ✅
   - Enumera units no mesmo square
   - Valida tapped/summoning sickness
   - Correto (mas falta avatar)

5. **Attack Site** ✅
   - Enumera sites inimigos
   - Correto

6. **Pass** ✅
   - Sempre disponível
   - Correto

---

## 📊 SCORECARD

| Action Type | Engine Support | Enumeration | Gap |
|-------------|----------------|-------------|-----|
| Play Site | ✅ | ✅ | None |
| Cast Minion | ✅ | ✅ | None |
| Cast Magic | ✅ | ❌ | **CRITICAL** |
| Cast Artifact | ✅ | ❌ | **HIGH** |
| Move (basic) | ✅ | ✅ | None |
| Move (keywords) | ✅ | ⚠️ | **MEDIUM** |
| Move (vertical) | ✅ | ❌ | **MEDIUM** |
| Attack Unit | ✅ | ⚠️ | Avatar missing |
| Attack Site | ✅ | ✅ | None |
| Attack Avatar | ✅ | ❌ | **HIGH** |
| Defend | ✅ | ❌ | **HIGH** |
| Intercept | ❓ | ❌ | Unknown |
| Pass | ✅ | ✅ | None |
| Draw Choice | ✅ | ❌ | **LOW** |

**CRITICAL**: 1 (Magic)  
**HIGH**: 3 (Artifact, Avatar Attack, Defend)  
**MEDIUM**: 2 (Keywords, Vertical)  
**LOW**: 1 (Draw)

---

## 🎯 PRIORITY ORDER FOR FIX

### P0: CRITICAL - Blocks gameplay
1. **Cast Magic with explicit targets**
   - Each spell + target combination = distinct Action
   - Validate targets exist and are legal
   - No "pick target later" - enumerate NOW

### P1: HIGH - Major features missing
2. **Defend enumeration**
   - When attack happens, enumerate all legal defenders
   - Each defender = distinct Action
   - Bot chooses or passes

3. **Avatar attacks**
   - Enumerate avatar as attacker
   - Target: enemy units, enemy sites, enemy avatar

4. **Cast Artifact**
   - Similar to cast minion
   - Enumerate target positions OR target units (if equipping)

### P2: MEDIUM - Limits strategy
5. **Movement with keywords**
   - Airborne: diagonal moves
   - Movement +X: multi-step paths
   - Enumerate ALL reachable locations (not just adjacent)

6. **Vertical movement**
   - Burrowing: enumerate surface ↔ underground
   - Submerge: enumerate surface ↔ underwater
   - Each region transition = distinct Action

### P3: LOW - Edge cases
7. **Draw choice**
   - In START phase, enumerate: draw_atlas, draw_spellbook
   - Separate from MAIN phase actions

---

## 🔧 IMPLEMENTATION PLAN

### Phase 1: Fix Critical (Magic)
**Estimated**: 3 hours

File: `action_enumeration.py`

```python
def _enumerate_cast_magic_actions(state, player):
    """
    Enumerate all legal cast_magic actions with EXPLICIT targets.
    
    For each magic spell in hand:
    - For each valid target (unit/site/avatar):
      - Create distinct Action(CAST_MAGIC, source=spell, target=target_id)
    
    NO implicit targeting. NO "pick later".
    """
    actions = []
    
    zones = state.p1_zones if player == "p1" else state.p2_zones
    magics_in_hand = [c for c in zones.hand if c.type == CardType.MAGIC]
    
    for magic_card in magics_in_hand:
        # Check mana/threshold
        if not can_afford_spell(state, magic_card, player):
            continue
        
        # Get spell requirements from magic_spells.py
        spell_info = get_spell_info(magic_card.name)
        if not spell_info:
            continue  # Unknown spell - skip
        
        if spell_info.requires_target:
            # Enumerate ALL valid targets
            valid_targets = get_valid_targets(state, magic_card, player)
            for target_id in valid_targets:
                actions.append(make_cast_magic_action(
                    player, magic_card, target_id
                ))
        else:
            # No target needed
            actions.append(make_cast_magic_action(
                player, magic_card, None
            ))
    
    return actions
```

**Requirements**:
- Update `action_types.py` to add CAST_MAGIC action
- Create `get_spell_info()` in magic_spells.py
- Create `get_valid_targets()` helper
- Update `enumerate_legal_actions()` to call this

---

### Phase 2: Fix High Priority
**Estimated**: 4 hours

#### 2.1 Defend enumeration
**Trigger**: When opponent attacks
**Problem**: Enumeration happens on YOUR turn, not opponent's
**Solution**: 
- Defend is REACTIVE - needs different enumeration
- OR: Make defend a "response" action type
- OR: Enumerate during opponent's attack resolution
- **DECISION NEEDED**: How to handle reactive actions?

**For now**: Mark as TODO with clear documentation

#### 2.2 Avatar attacks
```python
def _enumerate_avatar_attack_actions(state, player):
    """Enumerate avatar attacks"""
    actions = []
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    
    if avatar.card.tapped:
        return actions
    
    # Avatar position
    avatar_pos = get_avatar_position(state, player)
    if not avatar_pos:
        return actions
    
    # Get square
    square = state.board.get_square(avatar_pos)
    if not square:
        return actions
    
    # Attack enemy units at position
    for unit_id in square.units_on_surface:
        unit = state.get_card(unit_id)
        if unit and unit.owner != player:
            if validate_attack(state, avatar.card.instance_id, unit_id, None, player).valid:
                actions.append(make_attack_unit_action(
                    player, avatar.card.instance_id, unit_id
                ))
    
    # Attack site if enemy controlled
    if square.owner and square.owner != player:
        if validate_attack(state, avatar.card.instance_id, None, avatar_pos, player).valid:
            actions.append(make_attack_site_action(
                player, avatar.card.instance_id, avatar_pos
            ))
    
    return actions
```

#### 2.3 Cast Artifact
Similar to cast minion, enumerate positions.

---

### Phase 3: Medium Priority
**Estimated**: 6 hours

Movement with keywords - this is COMPLEX.

**Problem**: 
- Current: Only enumerates 8 adjacent positions
- With Movement +2: Could reach 24+ positions
- With Airborne: Even more (diagonals at each step)

**Solution**:
Use `movement.py` functions that ALREADY compute reachable locations:
```python
from movement import get_reachable_locations

def _enumerate_move_actions(state, player):
    """
    Enumerate ALL reachable moves using movement.py
    """
    actions = []
    
    for unit_id in get_all_units(state, player):
        if not can_unit_move(state, unit_id, player):
            continue
        
        # Get ALL reachable locations (uses keywords automatically)
        reachable = get_reachable_locations(state, unit_id)
        
        for location in reachable:
            # Validate move
            if validate_move(state, unit_id, location.position, player).valid:
                actions.append(make_move_action(
                    player, unit_id, location
                ))
    
    return actions
```

**Key**: Use existing movement.py infrastructure, don't reimplement.

---

## 🚨 CRITICAL NOTES

### Reactive Actions (Defend, Intercept)

**PROBLEM**: These happen on OPPONENT'S turn.

**Current enumeration**: Only active player, MAIN phase.

**Options**:

A) **Keep enumeration for active player only**
   - Mark Defend/Intercept as "can't enumerate - reactive"
   - Handle separately in game loop
   - Document clearly

B) **Add reactive enumeration**
   - `enumerate_reactive_actions(state, player, trigger_event)`
   - Called when opponent attacks
   - Returns defend options
   - Bot chooses or passes

C) **Storyline/Event system**
   - Add events to queue
   - Enumerate responses to events
   - Full rulebook compliance

**RECOMMENDATION**: Start with Option A (document), plan for B.

### Targeting Validation

**RULE (Rulebook pg 14)**: "Spells and abilities can only target things within the Spellcaster's or referencing card's same region."

**CURRENT**: No region validation in enumeration.

**FIX**: 
```python
def get_valid_targets(state, spell_card, player):
    """Get all valid targets for spell"""
    caster_location = get_caster_location(state, player)
    
    valid_targets = []
    
    # Check all units
    for unit_id in get_all_units_in_realm(state):
        unit_loc = get_card_location(state, unit_id)
        
        # Region check (pg 14)
        if unit_loc.region != caster_location.region:
            continue
        
        # Other validations...
        valid_targets.append(unit_id)
    
    return valid_targets
```

---

## 📝 ACTION STRUCTURE UPDATE

Current:
```python
@dataclass
class Action:
    type: str
    player: str
    params: dict
```

**PROBLEM**: `params` is too loose.

**BETTER**:
```python
@dataclass
class Action:
    type: ActionType  # Enum
    player: str
    source_id: Optional[str]  # Card doing the action
    target_id: Optional[str]  # Target card/avatar
    position: Optional[Position]  # Target position
    location: Optional[Location]  # Target location (pos + region)
    metadata: dict  # Extra data
```

**PRINCIPLE**: Everything explicit, nothing implicit.

---

## ✅ SUCCESS CRITERIA

After refactor, these MUST be true:

1. **Magic spells appear** in enumeration
2. **Each valid target** creates distinct Action
3. **Avatar can attack** (enumerated)
4. **Movement with keywords** works (diagonal, multi-step)
5. **No invented rules** in enumeration
6. **All validations** use engine functions
7. **Defend** is documented as reactive (TODO or implemented)
8. **100% coverage** - if engine can execute it, it's enumerated

---

## 📚 FILES TO MODIFY

1. `action_enumeration.py` - Main refactor
2. `action_types.py` - Add new action types
3. `magic_spells.py` - Add `get_spell_info()`, `get_valid_targets()`
4. `movement.py` - Ensure `get_reachable_locations()` exists
5. `tests/test_action_enumeration.py` - NEW - Comprehensive tests

---

## 🎯 DELIVERABLES

1. **Refactored action_enumeration.py**
   - Magic enumeration
   - Avatar attacks
   - Better movement
   - Artifact casting

2. **Updated action_types.py**
   - CAST_MAGIC action type
   - CAST_ARTIFACT action type
   - Better Action structure

3. **Helper functions**
   - `get_spell_info()`
   - `get_valid_targets()`
   - Use existing `get_reachable_locations()`

4. **Comprehensive tests**
   - Magic appears when castable
   - Each target = distinct action
   - Keywords work in movement
   - No invalid actions

5. **Documentation**
   - Reactive actions (Defend) - how to handle
   - Known limitations
   - Technical debt

---

## ⏱️ TIME ESTIMATE

- **Phase 1 (Magic)**: 3 hours
- **Phase 2 (Avatar, Artifact)**: 4 hours
- **Phase 3 (Movement keywords)**: 6 hours
- **Testing**: 3 hours
- **Documentation**: 1 hour

**TOTAL**: ~17 hours for complete refactor

**Minimum Viable** (Magic + Avatar): ~7 hours


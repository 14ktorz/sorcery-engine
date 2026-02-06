# Sorcery: Contested Realm - Implementation Status & Roadmap

**Last Updated**: February 5, 2026  
**Current Version**: v0.5 - Defend & Forced Movement  
**Validated Against**: Official Rulebook (December 2025) + Codex

**Validation**: See `ARCHITECTURAL_VALIDATION.md` for complete analysis

---

## 📊 IMPLEMENTATION MATRIX

### Legend
- ✅ **COMPLETE** - Fully implemented and rulebook-compliant
- ⚠️ **PARTIAL** - Implemented but missing features or has issues
- ❌ **MISSING** - Not implemented
- 🔴 **CRITICAL** - Blocks core gameplay
- 🟡 **HIGH** - Important for correct gameplay
- 🟢 **MEDIUM** - Enhances gameplay
- ⚪ **LOW** - Nice to have

---

## ✅ IMPLEMENTED & VALIDATED

### Core Architecture
| Component | Status | Compliance | Notes |
|-----------|--------|------------|-------|
| GameState | ✅ | Full | Pure data structure, immutable via deepcopy |
| Turn Structure | ✅ | Full | Start/Main/End phases (pg 16) |
| Mana System | ✅ | Full | Sites provide mana (pg 17) |
| Threshold System | ✅ | Full | Elemental affinity (pg 18) |
| Card Lifecycle | ✅ | Full | Summon, tap, death, graveyard |
| Region System | ✅ | Full | Surface, Underground, Underwater, Void (pg 13) |

### Movement & Navigation
| Feature | Status | Compliance | Notes |
|---------|--------|------------|-------|
| Basic Movement | ✅ | Full | Move & Attack (pg 21) |
| Adjacent | ✅ | Full | Orthogonal only, fixed in v0.4.1 (pg 14) |
| Nearby | ✅ | Full | 3x3 including diagonals (pg 14) |
| Steps | ✅ | Full | Minimum distance unit (pg 15) |
| Multi-step (Movement +X) | ✅ | Full | Additional steps (pg 34) |
| Diagonal (Airborne) | ✅ | Full | Only on surface (pg 37) |
| Burrowing | ✅ | Full | Surface ↔ Underground (pg 38) |
| Submerge | ✅ | Full | Surface ↔ Underwater (pg 38) |
| **Defend** | ✅ | Full | **v0.5 - Complete (pg 24)** |
| **Forced Movement** | ✅ | Full | **v0.5 - Push/Pull/Drag (pg 28)** |

### Combat
| Feature | Status | Compliance | Notes |
|---------|--------|------------|-------|
| Basic Combat | ✅ | Full | Attack units/sites (pg 22) |
| Fighting | ✅ | Full | Simultaneous strikes (pg 22) |
| Strike First | ✅ | Full | Ordered combat (pg 22, 37) |
| Lethal | ✅ | Full | Any damage kills (pg 34) |
| Damage to Minions | ✅ | Full | Accumulates, clears at end (pg 23) |
| Minion Death | ✅ | Full | Damage >= power = death |
| Site Attacks | ✅ | Full | Life loss, not damage (pg 23) |

### Keywords
| Keyword | Status | Compliance | Notes |
|---------|--------|------------|-------|
| Airborne | ✅ | Full | Fly, diagonal, targeting (pg 37) |
| Burrowing | ✅ | Full | Underground access (pg 38) |
| Submerge | ✅ | Full | Underwater access (pg 38) |
| Movement +X | ✅ | Full | Extra steps (pg 34) |
| Strike First | ✅ | Full | Combat order (pg 35) |
| Lethal | ✅ | Full | Instant kill (pg 34) |
| Charge | ✅ | Full | Bypass summoning sickness (pg 32) |
| Immobile | ✅ | Full | Cannot take steps (pg 33) |

### Triggers & Effects
| System | Status | Compliance | Notes |
|--------|--------|------------|-------|
| Genesis | ✅ | Full | Enters realm trigger (pg 37) |
| Deathrite | ✅ | Full | Dies trigger (pg 37) |
| Magic Spells | ⚠️ | Partial | 3 spells implemented, framework good |

---

## ⚠️ PARTIAL IMPLEMENTATIONS

### Issues Requiring Fixes

#### 1. Voidwalk (⚠️ PARTIAL)
**Implemented**: Keyword detection, region transitions  
**Missing**:
- Void units tracking in GameState
- Banishment when non-Voidwalk enters void
- Voidwalk-specific board state management

**Fix Required** (4 hours):
```python
# Add to GameState
void_units: Dict[Position, List[str]]  # Track units in void

# Add to check_minion_deaths or separate function
def check_void_banishment(state):
    """Banish non-Voidwalk units in void"""
    for pos, unit_ids in state.void_units.items():
        for unit_id in list(unit_ids):
            unit = state.get_card(unit_id)
            keywords = get_card_keywords(unit)
            if not keywords.voidwalk:
                # Banish (remove from game)
                state.void_units[pos].remove(unit_id)
```

**Priority**: 🟡 HIGH

---

#### 2. Stealth (⚠️ DETECTION ONLY)
**Implemented**: Keyword parsing  
**Missing**:
- Cannot be targeted by opponent spells/abilities
- Cannot be intercepted
- Attacks can't be defended
- Projectiles can't hit
- Lost after interacting with realm
- Stealth token tracking

**Fix Required** (6 hours):
- Add `stealth_tokens: Dict[str, bool]` to GameState
- Validate targeting against stealth
- Remove stealth after interact

**Priority**: 🟡 HIGH

---

#### 3. Target Validation (⚠️ INCOMPLETE)
**Implemented**: Ad-hoc per spell  
**Missing**: Systematic region validation

**Rulebook (pg 14)**: "Spells and abilities can only target things within the Spellcaster's or referencing card's same region"

**Fix Required** (3 hours):
```python
def validate_target(
    state: GameState,
    source_id: str,
    target_id: str,
    ability_name: str = ""
) -> ValidationResult:
    """
    Validate target is legal.
    
    Checks:
    - Target exists
    - Same region as source (unless specified otherwise)
    - Not protected by Stealth/Ward
    - Other ability-specific checks
    """
    source_loc = get_card_location(state, source_id)
    target_loc = get_card_location(state, target_id)
    
    # Region check
    if source_loc.region != target_loc.region:
        return ValidationResult.fail(
            f"Cannot target {target_id}: different region"
        )
    
    # Stealth check
    target = state.get_card(target_id)
    if has_stealth(state, target_id):
        if target.owner != state.get_card(source_id).owner:
            return ValidationResult.fail(
                f"Cannot target {target_id}: has Stealth"
            )
    
    return ValidationResult.ok()
```

**Priority**: 🔴 CRITICAL

---

#### 4. Region-Aware Adjacency (⚠️ INCOMPLETE)
**Implemented**: Position.is_adjacent() (squares only)  
**Missing**: Region boundaries for locations

**Codex**: "For all other references to adjacent, such as adjacent locations, adjacent minions, adjacent artifact, etc., regional boundaries must be respected and cannot be crossed."

**Fix Required** (2 hours):
```python
def are_adjacent_locations(loc1: Location, loc2: Location) -> bool:
    """
    Check if two locations are adjacent.
    
    For locations (not just squares), must be same region.
    """
    if loc1.region != loc2.region:
        return False
    return loc1.position.is_adjacent(loc2.position)
```

**Priority**: 🟡 HIGH

---

## ❌ CRITICAL MISSING FEATURES

### 🔴 PRIORITY 1: Death's Door System

**Status**: ❌ NOT IMPLEMENTED  
**Impact**: Game cannot end properly  
**Rulebook**: pg 11, 23

#### Requirements
1. Avatar enters death's door when life reaches 0
2. Cannot gain life while at death's door
3. **Immune to damage** for rest of current turn
4. After immunity ends, **any damage = death blow**
5. **Life loss ≠ death blow** (e.g., from site attacks)

#### Implementation Plan (2 hours)

**Step 1**: Add fields to Avatar (models.py)
```python
@dataclass
class Avatar:
    card: Card
    life: int
    max_life: int
    at_deaths_door: bool = False  # NEW
    deaths_door_immunity_turn: Optional[int] = None  # NEW
```

**Step 2**: Update damage handling (actions.py)
```python
def apply_damage_to_avatar(
    state: GameState,
    avatar_owner: str,
    damage: int
) -> GameState:
    """
    Apply damage to avatar with Death's Door logic.
    
    Pg 11: "When an Avatar's life is reduced to 0, they are now at 
    death's door and can no longer gain life. At that moment, the 
    wounded Avatar becomes immune to damage for the rest of that turn."
    """
    new_state = deepcopy(state)
    avatar = new_state.p1_avatar if avatar_owner == "p1" else new_state.p2_avatar
    
    # Check immunity
    if avatar.at_deaths_door:
        if avatar.deaths_door_immunity_turn == state.turn_number:
            # Still immune this turn
            return new_state
        else:
            # Immunity ended - death blow!
            new_state.game_over = True
            new_state.winner = "p1" if avatar_owner == "p2" else "p2"
            return new_state
    
    # Apply damage normally
    avatar.life -= damage
    
    # Check if entering death's door
    if avatar.life <= 0:
        avatar.life = 0
        avatar.at_deaths_door = True
        avatar.deaths_door_immunity_turn = state.turn_number
        # Don't end game yet - immune this turn
    
    return new_state
```

**Step 3**: Distinguish damage from life loss
```python
def apply_life_loss_to_avatar(
    state: GameState,
    avatar_owner: str,
    life_loss: int
) -> GameState:
    """
    Apply life loss to avatar (e.g., from site attacks).
    
    Pg 23: "Attacking site cannot deliver death blow because it 
    causes the controlling Avatar to lose life, not take damage 
    directly."
    """
    new_state = deepcopy(state)
    avatar = new_state.p1_avatar if avatar_owner == "p1" else new_state.p2_avatar
    
    # Life loss does NOT trigger death blow
    if not avatar.at_deaths_door:
        avatar.life -= life_loss
        
        # Can enter death's door from life loss
        if avatar.life <= 0:
            avatar.life = 0
            avatar.at_deaths_door = True
            avatar.deaths_door_immunity_turn = state.turn_number
    
    # At death's door: life loss has no effect
    return new_state
```

**Dependencies**: None  
**Testing**: Critical - test all scenarios  
**Estimated Time**: 2 hours

---

### 🔴 PRIORITY 2: Storyline / Event System

**Status**: ❌ NOT IMPLEMENTED  
**Impact**: Cannot handle complex triggered abilities  
**Rulebook**: pg 31

#### Requirements
1. Event queue/stack for resolution
2. Events resolve one at a time
3. Triggered abilities insert events into storyline
4. Non-active player events resolve first
5. Events from cards that left realm can't resolve

#### Implementation Plan (12 hours)

**Step 1**: Define Event structure
```python
@dataclass
class Event:
    """
    An event on the Storyline.
    
    Pg 31: "Each time a unit casts a spell or activates an ability, 
    one or more events are placed at the relevant points on the 
    Storyline and are then resolved in order."
    """
    event_type: str  # "spell", "ability", "trigger", "movement", etc.
    source_id: str  # Card that created the event
    description: str
    resolution_func: Callable[[GameState], GameState]
    targets: Dict[str, Any]  # Chosen when event added
    can_resolve: Callable[[GameState], bool]  # Check if source still exists
    
@dataclass
class Storyline:
    """
    Queue of events being resolved.
    
    Pg 31: "If multiple events are competing to be added at the same 
    point on the Storyline, the non-active player places their events 
    first, then the active player places their events on the Storyline 
    after them."
    """
    events: List[Event]
    resolving: bool = False
```

**Step 2**: Add to GameState
```python
storyline: Optional[Storyline] = None
```

**Step 3**: Resolution engine
```python
def resolve_storyline(state: GameState) -> GameState:
    """
    Resolve all events on the storyline in order.
    
    Pg 31: Events resolve one at a time. Triggered abilities can 
    insert new events, which are resolved before continuing.
    """
    if not state.storyline or not state.storyline.events:
        return state
    
    new_state = deepcopy(state)
    new_state.storyline.resolving = True
    
    while new_state.storyline.events:
        event = new_state.storyline.events.pop(0)
        
        # Check if event can still resolve
        if not event.can_resolve(new_state):
            # Pg 31: "If a card leaves the realm, any of its events 
            # stay on the Storyline but are unable to resolve."
            continue
        
        # Resolve event
        new_state = event.resolution_func(new_state)
        
        # Check for triggered abilities
        new_state = check_and_add_triggers(new_state)
    
    new_state.storyline.resolving = False
    return new_state
```

**Step 4**: Integrate into actions
All spell casts and ability activations must:
1. Create Event
2. Add to Storyline
3. Resolve Storyline

**Dependencies**: Refactor all actions to use events  
**Testing**: Extensive - core mechanic  
**Estimated Time**: 12 hours

**Priority**: 🔴 CRITICAL (but large undertaking)

**Note**: Can defer if we limit to "simple" triggered abilities that don't chain

---

### 🔴 PRIORITY 3: Artifact Carrying System

**Status**: ❌ NOT IMPLEMENTED  
**Impact**: Entire basic ability missing  
**Rulebook**: pg 25, 8

#### Requirements

**Pick Up** (Basic Ability):
- Once per turn
- Pick up any number of artifacts at location
- Artifacts that aren't being carried

**Drop** (Basic Ability):
- Once per turn
- Drop any number of artifacts
- Only if unit hasn't interacted with realm this turn

**Carrying**:
- Unit can carry unlimited artifacts
- Artifacts move with unit
- If unit leaves realm, artifacts dropped

**Control**:
- Carried artifacts controlled by bearer's controller
- Uncarried artifacts (non-Monument, non-Automaton) are uncontrolled
- Monuments and Automatons controlled by caster

#### Implementation Plan (8 hours)

**Step 1**: Add fields to GameState/models
```python
# In Card or separate tracking
carrying_artifacts: List[str] = field(default_factory=list)  # IDs of artifacts

# In GameState
uncontrolled_artifacts: Dict[Position, List[str]]  # Artifacts on ground

# Track "interacted this turn" for Drop restriction
unit_interactions: Dict[str, bool]  # unit_id -> interacted this turn
```

**Step 2**: Implement Pick Up
```python
def pick_up_artifacts(
    state: GameState,
    unit_id: str,
    artifact_ids: List[str],
    player: str
) -> Tuple[GameState, ValidationResult]:
    """
    Execute Pick Up basic ability.
    
    Pg 25: "Each unit can activate their Pick Up basic ability once 
    per turn, which allows it to pick up any number of target 
    artifacts at its location that are not currently being carried."
    """
    # Validation
    unit = state.get_card(unit_id)
    if not unit:
        return state, ValidationResult.fail("Unit not found")
    
    if unit.owner != player:
        return state, ValidationResult.fail("Not your unit")
    
    # Check once per turn (need to track this)
    # ...
    
    # Check all artifacts at location
    unit_loc = get_card_location(state, unit_id)
    for art_id in artifact_ids:
        art = state.get_card(art_id)
        
        # Check is artifact
        if art.type != CardType.ARTIFACT:
            return state, ValidationResult.fail(f"{art.name} is not an artifact")
        
        # Check at same location
        art_loc = get_card_location(state, art_id)
        if art_loc != unit_loc:
            return state, ValidationResult.fail(f"{art.name} not at location")
        
        # Check not Monument
        if "Monument" in (art.subtype or []):
            return state, ValidationResult.fail(f"{art.name} is a Monument (cannot be carried)")
        
        # Check not Automaton (they are minions, cannot be carried)
        if "Automaton" in (art.subtype or []):
            return state, ValidationResult.fail(f"{art.name} is an Automaton (cannot be carried)")
        
        # Check not already carried
        # ...
    
    # Execute
    new_state = deepcopy(state)
    new_unit = new_state.get_card(unit_id)
    
    for art_id in artifact_ids:
        new_unit.carrying_artifacts.append(art_id)
        # Remove from uncontrolled artifacts
        # ...
    
    return new_state, ValidationResult.ok()
```

**Step 3**: Implement Drop
```python
def drop_artifacts(
    state: GameState,
    unit_id: str,
    artifact_ids: List[str],
    player: str
) -> Tuple[GameState, ValidationResult]:
    """
    Execute Drop basic ability.
    
    Pg 25: "The Drop basic ability allows a unit to drop any number 
    of artifacts it's carrying. Each unit can activate the Drop basic 
    ability once per turn, as long as it hasn't interacted with the 
    realm this turn."
    """
    # Check hasn't interacted
    if state.unit_interactions.get(unit_id, False):
        return state, ValidationResult.fail(
            "Cannot drop after interacting with realm"
        )
    
    # Execute
    # ...
```

**Step 4**: Automatic drops when unit leaves
```python
def unit_leaves_realm(state: GameState, unit_id: str) -> GameState:
    """
    Handle unit leaving realm.
    
    Pg 25: "If a unit is carrying any artifacts when it leaves the 
    realm, the artifacts are dropped."
    """
    unit = state.get_card(unit_id)
    unit_loc = get_card_location(state, unit_id)
    
    # Drop all artifacts
    for art_id in unit.carrying_artifacts:
        # Add to uncontrolled at location
        state.uncontrolled_artifacts[unit_loc.position].append(art_id)
    
    unit.carrying_artifacts.clear()
    return state
```

**Step 5**: Control tracking
```python
def get_artifact_controller(
    state: GameState,
    artifact_id: str
) -> Optional[str]:
    """
    Get controller of artifact.
    
    Pg 30: "Artifacts carried by a unit are controlled by the player 
    who controls that unit. Artifacts that could be carried but are 
    not currently being carried are uncontrolled."
    """
    artifact = state.get_card(artifact_id)
    
    # Monument or Automaton: controlled by caster
    if "Monument" in (artifact.subtype or []) or \
       "Automaton" in (artifact.subtype or []):
        return artifact.owner
    
    # Check if being carried
    for card in state.get_all_cards():
        if artifact_id in card.carrying_artifacts:
            return card.owner
    
    # Uncontrolled
    return None
```

**Dependencies**: None  
**Testing**: Extensive - basic ability  
**Estimated Time**: 8 hours

---

### 🟡 PRIORITY 4: Ranged & Projectiles

**Status**: ❌ NOT IMPLEMENTED  
**Impact**: Common keyword unusable  
**Rulebook**: pg 30, 34

#### Requirements

**Ranged X** (pg 34): "This unit has 'Tap → Shoot a projectile that stops after 1 (or X) steps. Strike the impacted unit'. This unit may also intercept Airborne units."

**Projectiles** (pg 30):
- Flight begins at shooter location
- Travels in cardinal direction (up/down/left/right)
- Stays in same region
- Stops at first unit (enemy OR ally)
- Ignores allies at starting location
- Deals damage (or other effect)
- Shooter chooses which unit if multiple valid

#### Implementation Plan (10 hours)

**Step 1**: Projectile data structure
```python
@dataclass
class Projectile:
    """A projectile in flight"""
    shooter_id: str
    start_location: Location
    direction: Literal["up", "down", "left", "right"]
    max_steps: int
    damage: int  # Or other effect
    region: Region  # Stays in this region
```

**Step 2**: Flight path calculation
```python
def calculate_projectile_path(
    state: GameState,
    projectile: Projectile
) -> List[Location]:
    """
    Calculate projectile path until it hits something or max steps.
    
    Pg 30: "Its flight continues until it either reaches the edge of 
    its region or it reaches the first unit (enemy or ally) along its 
    path, ignoring any allies at the projectile's starting location."
    """
    path = []
    current_loc = projectile.start_location
    
    for step in range(projectile.max_steps):
        # Move in direction
        next_pos = get_next_position(current_loc.position, projectile.direction)
        
        # Check board boundary
        if not is_valid_position(next_pos):
            break
        
        next_loc = Location(next_pos, projectile.region)
        path.append(next_loc)
        
        # Check for unit at location
        unit_at_loc = get_unit_at_location(state, next_loc)
        if unit_at_loc:
            # Ignore allies at starting location
            if next_loc == projectile.start_location:
                shooter = state.get_card(projectile.shooter_id)
                if unit_at_loc.owner == shooter.owner:
                    continue
            
            # Hit! Stop here
            break
        
        current_loc = next_loc
    
    return path
```

**Step 3**: Ranged ability
```python
def activate_ranged(
    state: GameState,
    shooter_id: str,
    direction: Literal["up", "down", "left", "right"],
    player: str
) -> Tuple[GameState, ValidationResult]:
    """
    Activate Ranged X ability.
    
    Pg 34: "Tap → Shoot a projectile that stops after X steps. 
    Strike the impacted unit."
    """
    # Get shooter and keywords
    shooter = state.get_card(shooter_id)
    keywords = get_card_keywords(shooter)
    
    if not keywords.ranged:
        return state, ValidationResult.fail("Unit doesn't have Ranged")
    
    # Tap shooter
    if shooter.tapped:
        return state, ValidationResult.fail("Shooter is tapped")
    
    new_state = deepcopy(state)
    new_shooter = new_state.get_card(shooter_id)
    new_shooter.tapped = True
    
    # Create projectile
    shooter_loc = get_card_location(new_state, shooter_id)
    projectile = Projectile(
        shooter_id=shooter_id,
        start_location=shooter_loc,
        direction=direction,
        max_steps=keywords.ranged,
        damage=new_shooter.attack or 0,
        region=shooter_loc.region
    )
    
    # Calculate path
    path = calculate_projectile_path(new_state, projectile)
    
    if not path:
        return new_state, ValidationResult.fail("Projectile hit nothing")
    
    # Get impacted location
    impact_loc = path[-1]
    
    # Get units at impact location
    impacted_units = get_units_at_location(new_state, impact_loc)
    
    if not impacted_units:
        return new_state, ValidationResult.ok()  # Projectile fizzles
    
    # If multiple, shooter chooses (for now, pick first)
    target = impacted_units[0]
    
    # Strike the impacted unit
    target.damage += projectile.damage
    
    return new_state, ValidationResult.ok()
```

**Step 4**: Intercept Airborne
```python
# In Intercept validation:
# "This unit may also intercept Airborne units" (pg 34)
if target_is_airborne:
    interceptor_keywords = get_card_keywords(interceptor)
    if not (interceptor_keywords.airborne or interceptor_keywords.ranged):
        return ValidationResult.fail(
            "Cannot intercept Airborne without Airborne or Ranged"
        )
```

**Dependencies**: None  
**Testing**: Many edge cases  
**Estimated Time**: 10 hours

---

### 🟡 PRIORITY 5: Static/Passive Effects Framework

**Status**: ❌ NOT IMPLEMENTED  
**Impact**: Passive abilities don't work  
**Rulebook**: pg 30

#### Requirements

**Rulebook (pg 30)**: "Auras and minions with passive abilities will have an ongoing impact on the realm. These static effects should be applied at all times, even while resolving other effects or actions, and take precedence over triggered abilities."

**Examples**:
- Power modification: "+1/+1 to all your minions"
- Keyword granting: "All your minions have Airborne"
- Cost reduction: "Spells cost 1 less"
- Static conditions: "Opponent cannot cast spells"

#### Implementation Plan (8 hours)

**Step 1**: Effect detection
```python
def get_static_effects(state: GameState) -> List[StaticEffect]:
    """
    Get all active static effects in the game.
    
    Pg 30: "These static effects should be applied at all times"
    """
    effects = []
    
    # Check all cards in realm
    for card in state.get_all_cards_in_realm():
        # Parse text for static effects
        # This requires understanding card text patterns
        # For now, hardcode known effects
        
        if "give" in card.text.lower() or "grant" in card.text.lower():
            effect = parse_static_effect(card)
            if effect:
                effects.append(effect)
    
    return effects
```

**Step 2**: Effect application
```python
def apply_static_effects(state: GameState) -> GameState:
    """
    Apply all static effects to game state.
    
    Called after every state change to ensure effects are current.
    """
    effects = get_static_effects(state)
    
    for effect in effects:
        state = effect.apply(state)
    
    return state
```

**Step 3**: Power modification example
```python
@dataclass
class PowerModificationEffect:
    """Modify power of units"""
    source_id: str
    filter_func: Callable[[GameState, Card], bool]
    power_change: int
    defence_change: int
    
    def apply(self, state: GameState) -> GameState:
        """Apply power modification to matching units"""
        for card in state.get_all_cards_in_realm():
            if self.filter_func(state, card):
                # Modify power (temporary, recomputed each time)
                card.attack = (card.attack or 0) + self.power_change
                card.defence = (card.defence or 0) + self.defence_change
        
        return state
```

**Step 4**: Integration
```python
# After EVERY state change:
new_state = apply_static_effects(new_state)
```

**Dependencies**: Complex - needs careful design  
**Testing**: Extensive - affects everything  
**Estimated Time**: 8 hours

**Note**: This is complex and requires text parsing OR hardcoding effects per card

---

## 🟢 MEDIUM PRIORITY FEATURES

### 6. Intercept
**Status**: ❌ NOT IMPLEMENTED  
**Rulebook**: pg 25  
**Estimated Time**: 4 hours

Similar to Defend but simpler (no movement). Triggered when enemy moves but doesn't attack.

---

### 7. Ward
**Status**: ❌ NOT IMPLEMENTED  
**Rulebook**: pg 36  
**Estimated Time**: 6 hours

Protection keyword. If would be damaged/destroyed/targeted, Ward breaks instead.

---

### 8. Disabled / Silenced
**Status**: ❌ NOT IMPLEMENTED  
**Rulebook**: pg 33, 35  
**Estimated Time**: 4 hours

State modifications that remove abilities.

---

### 9. Aura System
**Status**: ❌ NOT IMPLEMENTED  
**Rulebook**: pg 9, 19  
**Estimated Time**: 12 hours

2x2 area effects. Complex placement and ongoing effects.

---

### 10. Oversized Units (2x2)
**Status**: ❌ NOT IMPLEMENTED  
**Rulebook**: pg 29  
**Estimated Time**: 10 hours

Units occupying 4 locations. Movement, combat, summoning all affected.

---

### 11. Damage Grids
**Status**: ❌ NOT IMPLEMENTED  
**Rulebook**: pg 29  
**Estimated Time**: 6 hours

Visual grids in card text for area damage effects.

---

### 12. Teleportation
**Status**: ❌ NOT IMPLEMENTED  
**Rulebook**: pg 28  
**Estimated Time**: 3 hours

Direct movement without steps.

---

## ⚪ LOW PRIORITY

### 13. Collection System
**Status**: ❌ NOT IMPLEMENTED  
**Rulebook**: pg 32  
**Estimated Time**: 4 hours

Optional tournament rule. 10-card sideboard.

---

### 14. Automatons / Monuments
**Status**: ❌ NOT IMPLEMENTED  
**Rulebook**: pg 8  
**Estimated Time**: 3 hours

Special artifact subtypes with unique rules.

---

### 15. More Keywords
Various keywords in glossary not yet implemented:
- Lance (pg 34)
- Evil (pg 33)
- Flooded (pg 33)
- Moves Freely (pg 34)
- Can't Be Modified (pg 32)
- etc.

**Estimated Time**: 1-3 hours each

---

## 📅 TECHNICAL ROADMAP

### Phase 1: Critical Foundation (26 hours)
**Must complete before adding more features**

1. ✅ Death's Door System (2h) - **START HERE**
2. ✅ Target Validation (3h)
3. ✅ Region-Aware Adjacency (2h)
4. ✅ Voidwalk Completion (4h)
5. ✅ Stealth Enforcement (6h)
6. ✅ Artifact Carrying (8h)

**Dependencies**: None for 1-3. Others independent.  
**Deliverable**: Solid core that all features build on  
**Timeline**: 1 week

---

### Phase 2: Common Features (34 hours)
**Popular mechanics used frequently**

7. ✅ Ranged & Projectiles (10h)
8. ✅ Static Effects Framework (8h)
9. ✅ Ward (6h)
10. ✅ Intercept (4h)
11. ✅ Disabled/Silenced (4h)
12. ✅ Teleportation (3h)

**Dependencies**: Phase 1 complete  
**Deliverable**: Most common mechanics work  
**Timeline**: 1.5 weeks

---

### Phase 3: Advanced Mechanics (38+ hours)
**Complex systems for complete gameplay**

13. ✅ Storyline/Event System (12h)
14. ✅ Aura System (12h)
15. ✅ Oversized Units (10h)
16. ✅ Damage Grids (6h)
17. ✅ Multiple Combatant Allocation (4h)

**Dependencies**: Phases 1-2 complete  
**Deliverable**: Full rulebook compliance  
**Timeline**: 2 weeks

---

### Phase 4: Polish & Completeness (20+ hours)
**Fill in remaining gaps**

18. Collection System (4h)
19. Automatons/Monuments (3h)
20. Additional keywords (varies)
21. Edge case handling (varies)
22. Comprehensive testing (8h+)

**Dependencies**: Phases 1-3 complete  
**Deliverable**: Production-ready engine  
**Timeline**: 1 week

---

## 🎯 DECISION TREE: WHAT TO BUILD NEXT?

```
START
│
├─ Want a PLAYABLE game? 
│  └─ YES → Do Phase 1 (Critical Foundation)
│           Then add Ranged, Ward, Intercept
│
├─ Want TOURNAMENT compliance?
│  └─ YES → Do Phases 1-3 (all fundamentals)
│           Then Phase 4 for completeness
│
├─ Want to TEST existing features?
│  └─ YES → Fix Death's Door first (breaks win conditions)
│           Then fix Target Validation (breaks rules)
│           Then test everything else
│
└─ Want to ADD COOL FEATURES?
   └─ NO! Fix foundation first.
      Cool features built on broken foundation = house of cards
```

---

## 🚨 ANTI-PATTERNS TO AVOID

### ❌ Don't Do This
1. **Adding more keywords before fixing target validation** - Will all be wrong
2. **Implementing Auras before Static Effects** - Will have no effect
3. **Building Storyline before testing** - Too complex to debug
4. **Adding features before Death's Door** - Can't test win conditions

### ✅ Do This Instead
1. **Fix critical bugs first** - Death's Door, targeting, adjacency
2. **Build layer by layer** - Foundation → Common → Advanced
3. **Test after each layer** - Catch bugs early
4. **Document limitations** - Know what's missing

---

## 📊 CURRENT STATUS SUMMARY

### What Works Well ✅
- Core movement system
- Basic combat
- Keyword system architecture
- Defend implementation
- Forced movement
- Trigger detection

### What Needs Fixing ⚠️
- Death's Door missing
- Target validation incomplete
- Voidwalk partial
- Stealth not enforced

### What's Missing ❌
- Storyline/Events
- Artifact carrying
- Ranged/Projectiles
- Static effects
- Intercept
- Ward
- Many keywords

### Recommendation
**Next 3 tasks** (in order):
1. Death's Door (2h) - Can't properly test without it
2. Target Validation (3h) - Fundamental rule
3. Artifact Carrying (8h) - Basic ability, widely used

Then continue with Phase 1 roadmap.

---

## 📚 References

- **Official Rulebook** (December 2025)
- **Codex** (curiosa.io/codex)
- **ARCHITECTURAL_VALIDATION.md** - Detailed compliance analysis


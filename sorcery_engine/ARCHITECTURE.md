# Architecture

## Sources Of Truth

- Rules/data: `data/cards_database.json`, `data/codex.csv`, `data/faq.csv`, `data/SorceryRulebook_compressed.pdf`
- State model: `src/models.py`
- Runtime orchestration: `game_runner.py`

## Canonical Execution Flow

Every interaction follows one flow:

1. **Action**: `src/action_enumeration.py` enumerates legal actions.
2. **Target**: `src/targeting.py` validates targets through `Target` + `TargetSpec`.
3. **Effect**: action/combat/trigger handlers construct `src/effects.py::Effect` values.
4. **Resolution**: effects mutate state only via `Effect.apply(...)`.
5. **State**: `src/decision_engine.py::resolve_state_based_effects` applies state-based cleanup (`check_minion_deaths`, win checks), then optional debug invariants.

Runner loop (`game_runner.execute_bot_action`) enforces enumerate -> choose -> execute -> resolve -> validate.

## Subsystem Boundaries

- `src/effects.py`: single mutation surface for gameplay state changes (damage, life change, movement, destruction, tap/untap, pickup/drop, card damage reset, draw effects).
- `src/targeting.py`: single reusable target validation layer for action/spell/ability targeting.
- `src/actions.py`: validation + effect orchestration for primary actions.
- Canonical combat actions:
  - `ATTACK_UNIT` -> `resolve_attack_unit(...)`
  - `ATTACK_SITE` -> `resolve_attack_site(...)`
  - `attack_avatar(...)` is a compatibility shim mapped to `resolve_attack_unit(...)`.
- `src/combat.py`: combat ordering/keyword handling; applies combat mutations through effects.
- `src/movement.py`, `src/defend.py`, `src/forced_movement.py`: route movement/tap changes through effects.
- `src/storyline.py`, `src/triggers.py`, `src/storyline_keywords.py`: deterministic FIFO trigger dispatch; trigger outcomes resolve through effects.
- `src/bot_strategy.py`: simulate-and-score policy over enumerated actions (deepcopy -> execute -> resolve -> delta score).

## Enumeration Discipline

- Legal play actions originate from `enumerate_legal_actions_with_pass(...)`.
- `enumerate_actions(state)` is the canonical active-player convenience wrapper.
- Reactive actions originate from `enumerate_reactive_actions(...)`.
- `game_runner.py` rejects bot choices not present in the corresponding enumerated action list.
- `decision_engine.execute_action(...)` rejects non-reactive, non-pass actions not present in canonical enumeration.

## Text vs Data: The Keyword Architecture

**CRITICAL ARCHITECTURAL PRINCIPLE**: Card text is for humans, keywords are for the engine.

### The Problem (Anti-Pattern)
```python
# ❌ WRONG: Runtime text parsing
def has_defender(card):
    return re.search(r'\b(defender|guard)\b', card.text)  # O(n) string ops in hot path
```

This creates cascading performance problems:
- Called thousands of times during action enumeration
- Regex compilation/execution in hot loops
- String searches scale poorly
- Bot simulation becomes O(n³) with nested enumerations

### The Solution (Structured Data)
```python
# ✅ CORRECT: Direct data access
def has_defender(card):
    return Keyword.DEFENDER in card.keywords  # O(1) set lookup
```

### Implementation Rules

**1. Card Loading (ONE TIME, OFFLINE)**
```python
# card_loader.py
keywords, ranged, movement = _parse_keywords_at_load_time(card_text)
card = Card(
    name="Fire Drake",
    text="Airborne. Ranged 2.",  # For humans/logs only
    keywords={Keyword.AIRBORNE, Keyword.RANGED},  # For engine
    ranged_value=2
)
```

**2. Runtime (NEVER PARSE)**
```python
# abilities.py
def has_airborne(card: Card) -> bool:
    return Keyword.AIRBORNE in card.keywords  # Direct data access

# actions.py, combat.py, etc
if has_defender_or_guard(unit):  # Uses card.keywords internally
    # ... guard validation logic
```

**3. Text Usage Allowed**
- Logging/debug output: `print(f"Playing {card.name}: {card.text}")`
- Human-facing UI/display
- Offline tools (card database editors, test harness)
- **NEVER** in: enumeration, validation, resolution, or bot simulation

### Data Model
```python
class Keyword(Enum):
    AIRBORNE = "airborne"
    DEFENDER = "defender"
    RANGED = "ranged"
    # ...

@dataclass
class Card:
    name: str
    text: Optional[str]  # Human reference ONLY
    keywords: set[Keyword]  # Engine data
    ranged_value: int  # Numeric values
    movement_plus_value: int
```

### Performance Impact
```
Before (text parsing):    After (structured data):
- Action enum: 10-100ms   - Action enum: 0.01ms
- Bot step: 100-500ms     - Bot step: 0.13ms
- Freezes common          - Never freezes
```

### Migration Path
1. ✅ Add `Card.keywords: set[Keyword]` to model
2. ✅ Populate keywords once during card load in `card_loader.py`
3. ✅ Replace all `parse_keywords_from_text()` calls with direct data access
4. ✅ Verify no runtime code accesses `card.text` for logic (only logs)
5. ✅ Document this architecture principle

## GameState Ownership and Mutation Policy

**CRITICAL ARCHITECTURAL RULE**: `deepcopy(state)` must ONLY occur at:
1. **Bot simulation layer** (`bot_strategy.py`): Before simulating each action
2. **Game runner initialization** (`game_runner.py`): Initial setup

**NEVER in resolvers or executors**: Functions like `resolve_*`, `execute_*`, `apply_*` 
MUST NOT call `deepcopy(state)`. They receive an already-isolated state and mutate it directly.

### Why This Matters
- GameState contains circular references (cards → state, state → cards)
- Nested deepcopy causes infinite recursion during simulation
- Resolvers are called during bot evaluation; internal deepcopy creates O(n²) copies

### Ownership Model
- **Real execution**: Runner passes mutable state; resolvers mutate in place
- **Bot simulation**: Bot deepcopies state once, then passes copy to resolvers
- Resolvers always assume they own the state passed to them

### Implementation Notes
All action/combat/movement functions follow this pattern:
```python
def resolve_action(state: GameState, ...) -> GameState:
    # NO deepcopy here - assume state is already isolated
    # Mutate state directly
    state.some_field = new_value
    return state  # Return same object, mutated
```

Bot handles copying:
```python
def evaluate_action(state: GameState, action: Action) -> float:
    sim_state = deepcopy(state)  # Copy ONCE per action
    sim_state = execute_action(sim_state, action)  # Executes chain of resolvers
    return score(sim_state)
```

## Text vs Data: Keyword Architecture

**CRITICAL RULE**: Card text is for HUMAN REFERENCE ONLY. Never parse at runtime.

### The Problem
Runtime text parsing (regex, string search) in tight loops causes:
- O(n³) complexity during action enumeration
- Unpredictable performance (regex compilation overhead)
- Brittle string matching (typos, formatting variations)
- Architectural anti-pattern (data inference instead of data storage)

### The Solution: Structured Keywords

Keywords are **data**, not inferred properties:

```python
# models.py
class Keyword(Enum):
    AIRBORNE = "airborne"
    DEFENDER = "defender"
    STRIKE_FIRST = "strike_first"
    # ...

@dataclass
class Card:
    keywords: set[Keyword] = field(default_factory=set)
    ranged_value: int = 0
    movement_plus_value: int = 0
    text: Optional[str] = None  # HUMAN REFERENCE ONLY
```

### Data Flow

1. **Card Loading (ONE TIME)**:
   ```python
   # card_loader.py
   def db_card_to_engine_card(db_card, ...):
       keywords, ranged, movement = _parse_keywords_at_load_time(card_text)
       return Card(..., keywords=keywords, ranged_value=ranged, ...)
   ```

2. **Runtime (NO PARSING)**:
   ```python
   # abilities.py - O(1) set operations
   def has_defender_or_guard(card: Card) -> bool:
       return Keyword.DEFENDER in card.keywords  # Instant lookup
   
   def get_ranged_value(card: Card) -> int:
       return card.ranged_value  # Direct field access
   ```

3. **Text Parsing Isolated**:
   - Only in `card_loader._parse_keywords_at_load_time()`
   - Uses regex/string search ONCE per card
   - Never called during gameplay

### Architecture Enforcement

- `card.text` exists but is never accessed by engine functions
- All game logic uses `card.keywords`, `card.ranged_value`, etc.
- Text parsing functions are private to `card_loader.py`
- Runtime functions import from `abilities.py`, never parse text

### Performance Impact

| Operation | Before (text parsing) | After (structured) |
|-----------|----------------------|-------------------|
| has_defender check | ~0.1ms (regex) | ~0.001ms (set lookup) |
| Action enumeration | 10-100ms | <0.01ms |
| Bot simulation | Froze/crashed | Instant |

This separation is **non-negotiable** for performance and correctness.

## State Invariants

`src/state_consistency.py` validates:

- no card in conflicting locations
- no destroyed permanents left on board
- consistent bearer/carried artifact links
- valid references into `state.all_cards`
- sane life/damage/defence values

## Explicit Exceptions

- Initial match setup/bootstrap (`setup.py`, deck initialization in `game_runner.py`) may assign state fields directly before gameplay starts.
- Turn/phase bookkeeping fields (`turn`, `phase`, `active_player`, mana reset, winner flags) remain explicit in phase-transition code.

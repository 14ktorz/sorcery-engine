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

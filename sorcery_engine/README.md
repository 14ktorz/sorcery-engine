# Sorcery Engine

Deterministic Sorcery: Contested Realm engine with a single canonical gameplay pipeline.

## Repository Layout

- `src/`: core engine modules
- `tests/`: canonical pytest suite
- `data/`: static data inputs (card database, codex/rules references)
- `game_runner.py`: canonical match runner/orchestrator

## Canonical Runtime Pipeline

1. Enumerate legal actions (`action_enumeration.enumerate_legal_actions_with_pass`)
2. Choose action (`bot_strategy.choose_action`)
3. Validate targets via canonical target specs (`targeting.Target` / `targeting.TargetSpec`)
4. Execute action and resolve `Effect.apply(...)` mutations (`decision_engine.execute_action`, `effects.py`)
5. Resolve state-based effects (`decision_engine.resolve_state_based_effects`)
6. Validate invariants in debug mode (`decision_engine.validate_state_debug`)

### Canonical Attack Actions

- `ATTACK_UNIT(attacker_id, target_unit_id)` -> `actions.resolve_attack_unit(...)`
- `ATTACK_SITE(attacker_id, target_site_position)` -> `actions.resolve_attack_site(...)`
- `attack_avatar(...)` is compatibility-only and maps to `ATTACK_UNIT`.

## Run Tests

From `sorcery_engine/`:

```powershell
$env:PYTHONPATH='src'
pytest -q
```

## Run a Bot Match

From `sorcery_engine/`:

```powershell
$env:PYTHONPATH='src'
python game_runner.py
```

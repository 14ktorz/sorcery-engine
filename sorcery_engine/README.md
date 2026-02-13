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
3. Execute action (`decision_engine.execute_action`)
4. Resolve state effects (`decision_engine.resolve_state_based_effects`)
5. Validate invariants in debug mode (`decision_engine.validate_state_debug`)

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

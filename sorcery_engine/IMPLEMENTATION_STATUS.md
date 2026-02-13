# Implementation Status

Last updated: 2026-02-13

## Current State

The engine is consolidated to one canonical implementation path per core subsystem.

### Canonical Subsystems

- Game runner: `game_runner.py`
- Action enumeration: `src/action_enumeration.py`
- Combat resolution: `src/combat.py`
- Effect system: `src/effects.py`
- Storyline/triggers: `src/storyline.py`, `src/triggers.py`, `src/storyline_keywords.py`, `src/storyline_genesis_effects.py`
- Bot decision logic: `src/bot_strategy.py` + `src/decision_engine.py`

## Test Status

Canonical suite run command:

```powershell
$env:PYTHONPATH='src'
pytest -q
```

Latest result:

- `126 passed`
- `5 warnings` (all from `tests/test_basic.py` returning non-`None` values)
- `0 failures`

## Notes

- Legacy duplicate implementations and compatibility variants were removed from the import path.
- Script-style and legacy duplicate tests were removed in favor of authoritative pytest tests.
- No game rules were changed in this consolidation pass.

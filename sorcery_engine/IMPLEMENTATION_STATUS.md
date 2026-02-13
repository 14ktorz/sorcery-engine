# Implementation Status

Last updated: 2026-02-13

## Current State

The engine now runs a unified gameplay flow:
`Action -> Target -> Effect -> Resolution -> State`.

### Consolidation Completed

- Targeting is centralized in `src/targeting.py` and reused by action/spell validation.
- Gameplay mutations for damage/life/movement/destruction/tap/artifact pickup-drop now resolve through `src/effects.py::Effect.apply`.
- Canonical separated attack resolvers are in place:
  - `resolve_attack_unit(...)` for combat/damage attacks
  - `resolve_attack_site(...)` for site-surface life-loss attacks
  - `attack_avatar(...)` kept as compatibility shim to `resolve_attack_unit(...)`
- Combat strike damage and ranged damage apply through effects.
- Movement/defend/forced movement location and tap updates apply through effects.
- Death processing (`check_minion_deaths`) now destroys permanents through effects.
- Attack flows and Genesis fallback handlers dispatch storyline events resolved through effects.
- Runner and decision execution enforce enumerated-action boundaries.
- Bot main-phase choice uses simulate-and-score over enumerated actions (with reactive-window simulation when available, uncertainty penalty otherwise).

## Test Status

Canonical suite run command:

```powershell
$env:PYTHONPATH='src'
pytest -q
```

Latest result:

- `141 passed`
- `5 warnings` (all from `tests/test_basic.py` returning non-`None` values)
- `0 failures`

## Notes

- No new cards, rules, or keywords were added.
- Existing keyword set integration remains: Charge, Ranged, Flying/Airborne, Guard/Defender.
- Remaining direct assignments are limited to setup/bootstrap and turn/phase bookkeeping.

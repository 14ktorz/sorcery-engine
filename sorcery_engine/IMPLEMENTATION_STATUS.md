# IMPLEMENTATION STATUS

Last updated: 2026-02-07

## Stabilization scope
This branch is focused on integration and deterministic correctness for `v1.0-alpha`.
No new rules/cards were added.

## Architecture compliance
- Runner policy was moved out of `game_runner.py`.
- Decision policy now lives in `src/bot_strategy.py`.
- START-phase draw source is now an explicit action (`choose_draw_source`) from enumeration.

## Action loop status
Integrated in normal loop:
- `choose_draw_source` (START)
- `play_site`
- `cast_minion`
- `cast_magic` (enabled canonical subset)
- `move`
- `attack_unit`
- `attack_site`
- `attack_avatar`
- `pass`

Reactive/incomplete:
- `defend` enumeration helper exists (context-based).
- `intercept` execution remains TODO.
- `cast_artifact` execution remains TODO (not enabled in standard legal-action list).

## Death's Door status
- Entering `0` life does not auto-end game.
- Death blow resolution is handled by damage application logic.
- Avatar damage in combat helper now uses the same Death's Door path.

## Logging status
- Attack logs include attacker and defender names when applicable.

## Validation and tests
- Debug invariant validation is used in runner debug mode.
- Full suite currently passing: `122 passed`.
- Known test warnings remain in `tests/test_basic.py` (`PytestReturnNotNoneWarning`).

# ROADMAP

## Primary goal
Close the loop and stabilize `v1.0-alpha` with:
- integration
- correctness
- determinism

No new rules or card systems in this step.

## Architecture rule
- `game_runner.py` must not contain decision policy.
- Runner responsibilities only:
  - enumerate actions
  - ask bot/strategy to choose
  - execute action
  - resolve state-based effects
  - validate state (debug)

## Current priorities
1. Action enumeration parity
- Ensure every implemented mechanic is represented as explicit `Action`.
- Keep unsupported mechanics as TODO (do not fake behavior).

2. Pipeline integrity
- Keep all actionable mechanics in:
  - enumerate -> choose -> execute -> resolve -> validate

3. Debug invariants
- Keep post-action invariant checks enabled in debug mode.
- Expand invariant tests when new mechanics are integrated.

4. Documentation consistency
- Keep only:
  - `ARCHITECTURE.md`
  - `IMPLEMENTATION_STATUS.md`
  - `ROADMAP.md`

## Explicit TODO (known incomplete)
1. `cast_artifact` execution path in `actions.py`.
2. `intercept` execution and integration.
3. Full reactive-window orchestration for defend/intercept.
4. Re-enable disabled magic only after exact canonical implementation.

## Forbidden in this phase
- New cards
- New rule invention
- Free-text effect interpretation
- Decision policy inside runner

Prefer correct but incomplete over complete but incorrect.

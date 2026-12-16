## Context

The engine currently implements various rules and systems for the game, including mechanics, effects, casting, combat, bot agents, and simulation configurations. With the recent update to the documentation, we have a clear source of truth. However, as the engine has grown, some non-rules-bound systems might have accrued technical debt, hardcoded parameters, or tight coupling. We need an architectural sprint to validate the engine against the rulebook and reorganize its non-rules components for better scalability.

## Goals / Non-Goals

**Goals:**
- Provide a systematic audit of the existing codebase to verify rules-compliance against the updated documentation.
- Decouple non-rules-bound systems (like bot heuristics, simulation runner, and logging) from core mechanics logic.
- Identify and document technical debt.
- Refactor hardcoded configuration into data-driven formats where possible.

**Non-Goals:**
- Adding new game mechanics or rule-bound features.
- Changing the intended outcome of any existing, correctly-implemented game rule.

## Decisions

- **Architectural Separation:** The simulation runner and logging modules will be reviewed to ensure they inject their dependencies into the game state rather than having the game state depend on them.
- **Bot Extensibility:** Bots will be audited to ensure their action heuristics use public APIs of the engine (e.g., simulating state branches or reading valid targets) instead of accessing private game state fields directly.
- **Debt Resolution Priority:** Hardcoded rules logic will be generalized. We will prioritize extracting hardcoded numeric thresholds or specific card behaviors into configuration data.

## Risks / Trade-offs

- **Risk:** Refactoring deeply ingrained technical debt might cause regressions in previously stable features.
  - **Mitigation:** Rely on existing tests (unit and integration tests) to catch regressions immediately. If test coverage is poor in an area, add basic validation tests before refactoring.
- **Risk:** The validation audit might take longer than anticipated.
  - **Mitigation:** Timebox the audit phase and create actionable task items. Anything too large to fix in this sprint will be documented as technical debt for future prioritization.

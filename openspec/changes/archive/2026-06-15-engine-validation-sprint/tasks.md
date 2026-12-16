## 1. Rulebook Adherence Audit

- [x] 1.1 Audit phase transitions: Verify turn structure, step progression, and phase-specific rules strictly match the documentation.
- [x] 1.2 Audit casting mechanics: Validate spell casting steps (announcement, costs, targeting, placing on the stack) and priority passing.
- [x] 1.3 Audit combat mechanics: Validate attackers/defenders declaration, combat damage steps, and death resolution sequences.
- [x] 1.4 Audit effects engine: Verify continuous effects, triggered abilities, and resolution order align with rulebook layers/timings.
- [x] 1.5 Audit state-based actions: Ensure state-based checks evaluate precisely at the timings specified in the documentation.

## 2. Automated Checks and Test Validations

- [x] 2.1 Run the full test suite and categorize any warnings or failing tests into debt or regressions.
- [x] 2.2 Identify any test coverage gaps in the mechanics audited in section 1.

## 3. Hardcoded Debt Cleanup

- [x] 3.1 Locate ad-hoc logic or hardcoded parameters inside `actions.py` and `combat.py` that should be data-driven.
- [x] 3.2 Refactor or document how these hardcoded elements can be integrated into the broader engine configuration. module or constants file.
- [x] 3.3 Refactor any card-specific logic that bypasses standard engine behavior to use formal effect systems.

## 4. Bot Extensibility Validation

- [x] 4.1 Audit the bot execution architecture (simulate, decision tree, heuristics).
- [x] 4.2 Document any limitations preventing custom bot profiles, adjustable difficulty levels, or deterministic replays.
- [x] 4.3 Prepare an architectural proposal in the sprint findings for decoupling bot simulation from core logic.

## 5. Simulation Config & Logging

- [x] 5.1 Audit simulation runner to guarantee clean dependency injection.
- [x] 5.2 Standardize logging across all engine modules to avoid inline `console.log` or ad-hoc logging mechanisms.
- [x] 5.3 Ensure the simulation configuration logic is not entangled with game state data.

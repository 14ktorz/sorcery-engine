# Engine Validation Audit Findings

## 1. Rulebook Adherence Audit

### 1.1 Phase Transitions
- **Status:** PASS
- **Findings:** The engine's implementation of phase transitions (`start_phase` and `end_phase` in `actions.py`) correctly adheres to the Sorcery rulebook. Start of turn triggers are processed after untap and before drawing. Sites generate mana correctly before other `on_start_of_turn` abilities. The End Phase sequence correctly heals minions and clears temporary effects.

### 1.2 Casting Mechanics
- **Status:** DEBT IDENTIFIED (Priority missing)
- **Findings:** Spells (magic, minions, auras, artifacts) properly validate requirements (costs, thresholds, targeting, spellcaster locations). However, they execute and resolve immediately rather than being placed onto the Storyline. This means there is currently no "priority passing" window for the non-active player to respond to a spell cast with their own fast effects or spells. `cast_magic` and `cast_minion` directly mutate state.

### 1.3 Combat Mechanics
- **Status:** DEBT IDENTIFIED (Immediate execution)
- **Findings:** Combat declarations (attackers/defenders) and damage steps are implemented accurately, including Strike First, lethal checks, and defense windows. However, similar to spells, `ATTACK_UNIT` is dispatched to the Storyline but combat resolves synchronously right after. The system lacks a true "pause" to allow the non-active player to intercept or respond to the attack declaration before damage is dealt.

### 1.4 Effects Engine
- **Status:** DEBT IDENTIFIED (Interrupts missing)
- **Findings:** The Storyline queue is purely FIFO right now. The rulebook strictly specifies that new triggered events should "interrupt" the Storyline (LIFO behavior for new triggers). Additionally, simultaneous triggers do not order inactive player first then active player as dictated by the rulebook.

### 1.5 State-Based Actions
- **Status:** DEBT IDENTIFIED (Ad-hoc checking)
- **Findings:** `check_minion_deaths` and `check_win_conditions` are state-based actions. Currently, they are called manually at the end of combat functions and damage helpers. They are not checked systematically within the Storyline resolution loop. State-based actions must evaluate continuously between event resolutions to fully comply with standard card game engine architectures.

## 2. Automated Checks and Test Validations

### 2.1 Full Test Suite Run
- **Status:** PASS (with minor warnings)
- **Findings:** The full test suite runs successfully with `607 passed, 3 skipped, 5 warnings in 29.07s`. The 5 warnings relate to test functions in `tests/test_basic.py` returning `GameState` objects instead of using assertions or returning `None`, which is minor test hygiene debt.

### 2.2 Test Coverage Gaps
- **Status:** DEBT IDENTIFIED
- **Findings:** Because the engine currently executes spells and attacks synchronously without priority passes or Storyline interrupts, the test suite completely lacks coverage for reactive sequences. There are no tests verifying that a player can respond to an opponent's spell or attack with a fast-acting ability before the event resolves, as the engine does not yet support this timing.

## 3. Hardcoded Debt Cleanup

### 3.1 Ad-Hoc Logic Identification
- **Status:** DEBT IDENTIFIED
- **Findings:** The bot simulation and state evaluation engines rely heavily on hardcoded configurations. In `state_evaluation.py`, there are several constants (`WEIGHT_LIFE`, `WEIGHT_SITE`, `WEIGHT_MINION`, etc.) that dictate bot priority scoring but are strictly hardcoded constants rather than configurations. In `decision_engine.py`, the lookahead depth is explicitly constrained to `1` step, with no ability for external scripts or scenarios to alter search depth for higher difficulty bots. In `combat.py`, there is a hardcoded `if False:` stub guarding the logic to handle Landbound and Waterbound disability logic.

### 3.2 Integration Refactoring Proposals
- **Status:** DEBT IDENTIFIED
- **Findings:** 
  1. **Configurable Bot Profiles:** `state_evaluation.py` should accept a `BotProfile` object during initialization or evaluation that dictates heuristic weights. This would allow building different bot archetypes (Aggro, Control, Expansionist) by simply injecting different JSON configurations.
  2. **Configurable Lookahead:** `decision_engine.py` should consume a similar configuration for `max_depth`, allowing it to scale for tournament-mode tests.
  3. **Terrain Disablement Hook:** The stub in `combat.py` for Landbound/Waterbound units needs a true `disabled` boolean flag on the `Card` model, updated continuously by a post-movement terrain hook, rather than a hardcoded bypass.

## 4. Bot Extensibility Validation

### 4.1 Bot Architecture Audit
- **Status:** COMPLETE
- **Findings:** The bot execution architecture cleanly separates action enumeration (`action_enumeration.py`), state evaluation (`state_evaluation.py`), and decision orchestration (`decision_engine.py`). However, its 1-step lookahead and state evaluation are highly coupled to single functions rather than pluggable interfaces.

### 4.2 Bot Limitations
- **Status:** COMPLETE
- **Findings:** The hardcoding of evaluation weights prevents assigning custom profiles. Furthermore, because evaluation returns floating point values without caching, deterministic replays may be sensitive to Python float sorting quirks depending on platform. The lack of configurable lookahead strictly restricts difficulty scaling.

### 4.3 Architectural Proposal
- **Status:** COMPLETE
- **Findings:** To decouple bot simulation from core logic, a `BotSimulationConfig` object should be passed from the runner layer into `decision_engine.py`. This config would dictate `max_depth` and supply a `BotProfile` mapping for weights. The decision engine would then use this config to execute minimax or alpha-beta pruning algorithms up to the depth allowed, instead of the current flat `choose_action_with_lookahead` logic.

## 5. Simulation Config & Logging

### 5.1 Runner Dependency Injection
- **Status:** DEBT IDENTIFIED
- **Findings:** The `game_runner.py` does not utilize Dependency Injection. It strictly binds to `choose_bot_action` from `bot_strategy.py`. To run custom bots, the runner needs to accept an Agent interface instead of statically importing a strategy.

### 5.2 Logging Standardization
- **Status:** DEBT IDENTIFIED
- **Findings:** The runner uses manual ad-hoc `print()` statements mixed with a custom `GameLogger` class. This needs to be replaced by the standard Python `logging` module with specific log levels (DEBUG, INFO, etc.) so that UI renderers and test scripts can capture logs cleanly without polluting stdout.

### 5.3 Config Logic Entanglement
- **Status:** DEBT IDENTIFIED
- **Findings:** Inside `run_match`, setup config logic modifies core game state inappropriately (e.g., manually resetting `state.p1_avatar.max_life = p1_start_life` after deck creation and using `_force_cards_into_hand` to forcibly extract cards from decks). This state mutation should be refactored into the `create_initial_game_state` config initialization so the runner doesn't act as a state-mutator.
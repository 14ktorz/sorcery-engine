# Architecture

## Sources of Truth

- Rules/data: `data/cards_database.json`, `data/codex.csv`, `data/faq.csv`, `data/SorceryRulebook_compressed.pdf`
- Engine state model: `src/models.py`
- Runner/orchestration: `game_runner.py`

## Canonical Subsystems

- Game runner: `game_runner.py`
- Action enumeration: `src/action_enumeration.py`
- Combat resolution: `src/combat.py`
- Effect system: `src/effects.py`
- Storyline/triggers: `src/storyline.py`, `src/triggers.py`, `src/storyline_keywords.py`, `src/storyline_genesis_effects.py`
- Bot decision logic: `src/bot_strategy.py` (policy), `src/decision_engine.py` (execution)

## Runtime Flow

`game_runner.execute_bot_action` is the canonical decision loop:

1. `enumerate_legal_actions_with_pass`
2. `choose_bot_action`
3. `execute_action`
4. `resolve_state_based_effects`
5. `validate_state_debug` (optional debug gate)

Reactive windows (defend/intercept) are resolved inside runner orchestration before/after applicable actions.

## State Invariants

`src/state_consistency.py` validates runtime integrity, including:

- no dead minion left on board
- no card in conflicting locations
- valid card references from zones/board into `state.all_cards`
- sane life/damage values

## Non-Goals for This Cleanup

- No game rule changes
- No feature expansion
- Consolidation only: single canonical implementation per subsystem

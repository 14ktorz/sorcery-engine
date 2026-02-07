# ARCHITECTURE

## Canonical sources
- `data/cards_database.json` is the card source of truth.
- `data/SorceryRulebook.pdf`, `data/codex.csv`, and `data/faq.csv` define rules.
- If behavior is unclear in canonical sources, keep TODO and do not assume.

## Core responsibility split
- `state.all_cards` is the canonical runtime registry.
- `src/action_enumeration.py` produces explicit `Action` objects.
- `src/bot_strategy.py` contains decision policy.
- `src/decision_engine.py` executes actions and resolves state-based effects.
- `src/actions.py` and specialized modules (`combat`, `movement`, `defend`, `magic_spells`) enforce mechanics.
- `game_runner.py` orchestrates only the pipeline and logging.

## Pipeline contract
Every chosen action goes through:
1. `enumerate_legal_actions_with_pass(...)`
2. `bot_strategy.choose_action(...)`
3. `decision_engine.execute_action(...)`
4. `decision_engine.resolve_state_based_effects(...)`
5. `decision_engine.validate_state_debug(...)` in debug mode

No mechanic should bypass this flow.

## Phase handling
- START phase uses explicit `choose_draw_source` actions.
- MAIN phase uses normal gameplay actions plus `pass`.
- END phase is automatic turn transition (no player choice).

## Debug invariants
`src/state_consistency.py::validate_runtime_invariants` checks:
- no dead minion remains on board
- no card in multiple locations
- no negative life/defence/damage
- every board/zone reference exists in `state.all_cards`

## Fidelity policy
- No invented cards/keywords/effects.
- No generic free-text parsing.
- Prefer correct and incomplete over complete and incorrect.

# Sorcery: Contested Realm — Engine Project Instructions

## Canonical sources (always consult first)
- **Rules**: `SorceryRulebook_compressed.pdf` — sole source of truth for all game rules.
- **Codex**: `codex.csv` — supplements and clarifies rules definitions.
- **Cards**: `cards_database.json` — sole source of truth for card data. Never implement a card not in this file.

## Hard constraints
- Never invent, assume, or interpret rules beyond what the rulebook explicitly states.
- Never invent or modify cards. Only implement cards that exist in `cards_database.json`.
- Do not draw on knowledge of other TCGs (Magic: The Gathering, Pokémon, etc.) to fill gaps — always verify against the rulebook or ask first.
- If a rule or card interaction is unclear, **ask before implementing**.

## Disabled / not-yet-implemented features
Spells or effects that cannot be faithfully implemented are listed in `DISABLED_SPELLS_TODO` in `src/magic_spells.py`. Do not enable them until their full mechanics can be correctly modeled.

## Code conventions
- **No backup files**: never create `_bak`, `_refactored`, `_new`, `_final`, `_v2`, etc.
- **No duplicate docs**: documentation is consolidated in `README.md`, `ROADMAP.md`, and `IMPLEMENTATION_STATUS.md`. Do not create new `.md` files per feature or version.
- **No unnecessary abstractions**: keep code minimal and direct. Three similar lines is better than a premature helper.
- **No invented error handling**: only validate at real system boundaries (user input, external APIs). Trust internal engine guarantees.

## Project structure
```
src/               Engine modules
  models.py        Core data structures (GameState, Card, Board, …)
  actions.py       Action validation and execution
  action_enumeration.py  Enumerates all legal actions for a state
  action_types.py  Action dataclasses
  decision_engine.py     Applies actions, resolves state effects
  bot_strategy.py  Bot heuristic (evaluate_action, choose_action)
  magic_spells.py  Implemented magic spell registry + execution
  combat.py        Combat resolution
  movement.py      Movement validation
  effects.py       Effect system (DEAL_DAMAGE, DESTROY_CARD, …)
  implemented_cards_loader.py  Builds decks from implemented_cards.json
game_runner.py     Main bot-vs-bot simulation entry point
data/
  implemented_cards.json  Subset of cards_database.json that are fully implemented
  cards_database.json     Complete canonical card list
tests/             pytest test suite
```

## Running a simulation
```
python game_runner.py
```
Default: Fire vs Air, seed=1 (demonstrates magic spell usage).

## Currently implemented magic spells
| Spell | Element | Effect |
|---|---|---|
| Zap! | Air | Deal 1 damage to any unit (any range) |
| Arc Lightning | Air | Deal 4 damage to nearby unit |
| Trial by Fire | Fire | Deal 3 damage to nearby minion |
| Immolation | Fire | Deal 7 damage to nearby minion |
| Divine Healing | Earth | Gain 7 life |
| Fatality | Air+Fire | Kill target wounded minion |

## Bot architecture invariant
The bot **never constructs actions**. It only selects from the canonical list produced by `enumerate_legal_actions` / `enumerate_legal_actions_with_pass`. Any action the bot picks must already exist in that list — this is enforced by `_ensure_action_in_legal_list`.

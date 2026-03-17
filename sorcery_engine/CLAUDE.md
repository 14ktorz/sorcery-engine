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
Current demo: Necromancer (air) vs Water, with forced cards (Novice Necromancer, Croaking Swamp, Sir Gaheris).

## Card analysis cache (`docs/card_analysis_cache.json`)

When new effects/triggers are added, run this workflow to find which previously-unimplemented cards can now be implemented:

### How to use the cache
1. **Read the cache first**: `docs/card_analysis_cache.json` has every unimplemented card pre-analyzed with:
   - `can_implement`: `true` if all abilities match currently supported effects/keywords
   - `unsupported_features`: list of blockers (e.g. `"tap"`, `"banish"`, `"ward"`)
   - `notes`: human-readable reason when `can_implement` is false
2. **Filter for ready cards**: look for entries where `can_implement: true` and verify their `text` against the rulebook before adding them.
3. **Regenerate after new features**: whenever a new effect type or keyword is added to the engine, regenerate the cache with:
   ```
   python docs/regenerate_card_cache.py
   ```
   (or re-run the inline script from memory—the logic lives in that file).

### Cache contents
- `summary.can_implement_now`: number of cards ready to add right now
- `summary.blockers`: ranked list of features blocking the most cards
- Per-card: `supported_keywords`, `supported_triggers`, `supported_effects`, `unsupported_features`

### Important: cache is a heuristic, not a guarantee
The cache uses regex pattern matching. Always cross-check candidate cards against the actual card text in `cards_database.json` and the rulebook before implementing. Cards flagged `can_implement: true` may still have subtle interactions not caught by pattern matching.

## Currently implemented magic spells
| Spell | Element | Effect |
|---|---|---|
| Zap! | Air | Deal 1 damage to any unit (any range) |
| Arc Lightning | Air | Deal 4 damage to nearby unit |
| Trial by Fire | Fire | Deal 3 damage to nearby minion |
| Immolation | Fire | Deal 7 damage to nearby minion |
| Divine Healing | Earth | Gain 7 life |
| Fatality | Air+Fire | Kill target wounded minion |
| Four Fat Frogs | Water | Summon 4 Frog tokens to an allied site |
| Charge | Fire | Remove summoning sickness from target allied minion |
| Power of Flight | Air | Give allied minion Airborne until next turn, draw a spell |
| Gift of the Serpent | Fire | Give allied minion Lethal this turn, draw a spell |
| Overpower | Earth | Give an ally +2 power this turn |
| Gift of the Wolf | Earth | Give an allied minion +2 power this turn, draw a spell |

## Bot architecture invariant
The bot **never constructs actions**. It only selects from the canonical list produced by `enumerate_legal_actions` / `enumerate_legal_actions_with_pass`. Any action the bot picks must already exist in that list — this is enforced by `_ensure_action_in_legal_list`.

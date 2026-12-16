## Task List

- [x] 1. Investigate Missing Core Concepts in Test Engine
  - [x] 1.1 Review `UNSUPPORTED_PATTERNS` in `regenerate_card_cache.py`.
  - [x] 1.2 Implement the mechanics natively in the game engine (e.g. Ward, Stealth, Banish, Aura) and write corresponding tests.
  - [x] 1.3 Move the mechanics to `SUPPORTED_KEYWORDS` and `SUPPORTED_EFFECTS`.
  - [x] 1.4 Regenerate the `card_analysis_cache.json` using `python docs/regenerate_card_cache.py`.
- [x] 2. Bulk Add Newly Unblocked Cards
  - [x] 2.1 Use an automated extraction script `auto_parse.py` to convert raw card text into engine schemas using heuristic rules.
  - [x] 2.2 Bulk add the newly unblocked cards to `data/implemented_cards.json`.
  - [x] 2.3 Run tests (`pytest tests/`) to ensure no regressions and fix schema validation bugs. or crashes.
- [x] 2.4 Run `game_runner.py` to simulate a match and verify overall engine stability.
- [x] 2.5 Run exhaustive testing on all implemented cards to ensure each is played at least once.

## 3. Update Documentation

- [x] 3.1 Update `docs/card_implementation_readiness_report.md` to reflect that the "Major Systems" are completed and update the total implemented card count.
- [x] 3.2 Update `README.md` to reflect the massive increase in the implemented cards count.

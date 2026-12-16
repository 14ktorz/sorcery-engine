## Why

The current engine documentation is severely out of sync with the implemented codebase. `README.md` lists conflicting numbers (e.g., claims 471 cards, lists 127, states Auras are not implemented) and `CARDS.md` only lists 43 cards. However, the actual database has 318 implemented cards, including 14 Auras and 38 Artifacts. This change will manually fix the documentation, crosscheck it with the rulebook and codex, and then implement an automated script to generate future documentation directly from `implemented_cards.json`.

## What Changes

- Update `README.md` Engine Mechanics section to reflect the actual state (Auras, Artifacts, Magics, etc.).
- Update `CARDS.md` to reflect the 318 implemented cards.
- Crosscheck documentation with the current rulebook and codex.
- Create an automated script (`generate_docs.py` or similar) to parse `implemented_cards.json` and generate `CARDS.md` and update `README.md` sections dynamically.
- Add the script to the CI/tests or document how to run it.

## Capabilities

### New Capabilities
- `documentation-automation`: Automate the generation of card and engine documentation based on `implemented_cards.json`.

### Modified Capabilities
- None

## Impact

- `README.md` and `CARDS.md` will be updated.
- `sorcery_engine/` will contain a new script to update the docs.
- No gameplay or engine features will be modified.

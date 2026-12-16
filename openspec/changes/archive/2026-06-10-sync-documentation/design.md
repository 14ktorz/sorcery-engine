## Context

The engine's `implemented_cards.json` holds the absolute truth for what is currently implemented (318 cards). The documentation files (`README.md` and `CARDS.md`) are manually maintained and have fallen behind significantly, claiming 471 or 43 cards and wrongly stating that `Auras` are unimplemented. To prevent future drift, documentation should either be automatically generated or easily updated via a script.

## Goals / Non-Goals

**Goals:**
- Fix the immediate inaccuracies in `README.md` and `CARDS.md`.
- Ensure all numbers and listings correctly reflect the 318 cards in `implemented_cards.json`.
- Create an automated script `auto_parse.py` or similar doc-generation script to keep `CARDS.md` up to date.

**Non-Goals:**
- Changing any game logic.
- Adding new mechanics.

## Decisions

- **Documentation Script**: We will write a Python script (e.g. `generate_docs.py`) that reads `data/implemented_cards.json`, aggregates the cards by type, and overwrites `CARDS.md` with the new correct list. 
- **README Updates**: We will manually update the `README.md` engine mechanics section to acknowledge the new mechanics and card numbers, and note that `CARDS.md` is auto-generated.

## Risks / Trade-offs

- [Risk] Manual changes might be overwritten → Mitigation: the new script will only overwrite `CARDS.md`, which will contain a warning comment saying it is auto-generated.

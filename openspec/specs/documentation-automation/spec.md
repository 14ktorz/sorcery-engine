# documentation-automation Specification

## Purpose
TBD - created by archiving change sync-documentation. Update Purpose after archive.

## Requirements

### Requirement: Generate CARDS.md automatically
A Python script SHALL be provided to parse `data/implemented_cards.json` and generate the `CARDS.md` file, organizing cards by their types.

#### Scenario: Running the script
- **WHEN** `python scripts/generate_docs.py` (or similar) is executed
- **THEN** `CARDS.md` is overwritten with the correct listing of all 318 (or current) implemented cards

### Requirement: Update README Engine Mechanics
The `README.md` file SHALL accurately reflect the features of the 318 implemented cards, such as correctly acknowledging the presence of Auras, Magics, and Artifacts.

#### Scenario: User reading the README
- **WHEN** a user views the `README.md`
- **THEN** the totals and lists correctly match `data/implemented_cards.json`

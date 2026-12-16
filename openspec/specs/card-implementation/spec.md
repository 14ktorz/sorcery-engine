## ADDED Requirements

### Requirement: Card Scripting Integration
All remaining 900+ unimplemented cards from `cards_database.json` SHALL be translated into the JSON-based `implemented_cards.json` format, utilizing the new engine primitives.

#### Scenario: Implementing a Stealth Card
- **WHEN** a card with Stealth is added
- **THEN** its `static_effects` block includes the Stealth keyword and it behaves correctly in the engine

### Requirement: Validation of Cards
All implemented cards SHALL be automatically validated by the engine's test suite to ensure they do not crash the engine during edge-case interactions.

#### Scenario: Automated testing
- **WHEN** a new batch of cards is added
- **THEN** `pytest tests/` successfully runs without parsing or execution errors

### Requirement: Bulk Add Cards
The system SHALL support all newly unblocked cards by adding their JSON definitions from the database into the implemented cards list.

#### Scenario: Playable Cards Increase
- **WHEN** the unblocked cards are ported to `implemented_cards.json`
- **THEN** the playable engine card count increases by the number of unblocked cards and tests remain passing


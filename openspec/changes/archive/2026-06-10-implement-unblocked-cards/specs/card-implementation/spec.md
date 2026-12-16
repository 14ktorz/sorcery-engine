## ADDED Requirements

### Requirement: Bulk Add Cards
The system SHALL support all newly unblocked cards by adding their JSON definitions from the database into the implemented cards list.

#### Scenario: Playable Cards Increase
- **WHEN** the unblocked cards are ported to `implemented_cards.json`
- **THEN** the playable engine card count increases by the number of unblocked cards and tests remain passing

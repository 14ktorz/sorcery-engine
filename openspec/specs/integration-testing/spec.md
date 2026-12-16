# integration-testing Specification

## Purpose
TBD - created by archiving change complete-engine-core. Update Purpose after archive.
## Requirements
### Requirement: Bot Simulation Integration Testing
Every new mechanic or card implementation SHALL be validated through an automated full-game bot simulation test.

#### Scenario: Validating a New Card
- **WHEN** a new card or mechanic is implemented
- **THEN** an integration test forces the card into a bot's hand/deck, runs a simulation game, and verifies via game logs that the card was correctly enumerated, cost-paid, targeted, and resolved in a real match flow.


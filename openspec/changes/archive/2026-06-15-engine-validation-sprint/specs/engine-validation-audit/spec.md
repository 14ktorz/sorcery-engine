## ADDED Requirements

### Requirement: Architecture Validation For Non-Rules-Bound Systems
The system SHALL establish guidelines and perform validation checks on non-rules-bound components (simulation runner, logging, configurations, bot agents) to ensure extensibility and correctness.

#### Scenario: Verify Simulation Configuration and Extensibility
- **WHEN** the engine is executed in validation mode
- **THEN** it validates that simulation configuration relies on standard structures without hardcoded magic numbers
- **THEN** bot logic is separated cleanly from core rules processing

### Requirement: Rulebook Compliance Audit
The system SHALL provide an audit of all currently implemented mechanics, states, and effects to ensure strict alignment with the game's official rulebook.

#### Scenario: Effect Processing Compliance
- **WHEN** validating combat and targeting mechanics
- **THEN** the system logs and verifies that all effect resolution sequences follow the exact priority and timing dictated by the rulebook

### Requirement: Technical Debt Identification and Refactor
The system SHALL catalog technical debt across core engines and enforce cleanup of deprecated patterns.

#### Scenario: Resolve Hardcoded Logic
- **WHEN** auditing core engine files
- **THEN** identified hardcoded paths and values are refactored into generic configuration-driven or data-driven systems

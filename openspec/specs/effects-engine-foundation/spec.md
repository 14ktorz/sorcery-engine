# effects-engine-foundation Specification

## Purpose
TBD - created by archiving change complete-engine-core. Update Purpose after archive.
## Requirements
### Requirement: Centralized Movement Effects
The system SHALL route all movement, including forced movement and teleports, through the effects engine rather than altering state directly.

#### Scenario: Forced Movement Validation
- **WHEN** a forced movement effect (e.g. push or pull) is applied
- **THEN** an `Event_Move` is generated and checked for legality before execution

### Requirement: Passive Abilities Modeling
The system SHALL maintain a state evaluation layer where passive abilities dynamically adjust game state.

#### Scenario: Continuous Application
- **WHEN** a passive ability modifying power enters the realm
- **THEN** the state evaluation instantly applies the modification to the relevant targets

### Requirement: Resource Generation Triggers
The system SHALL trigger resource generation via the effects engine at the start of a player's turn.

#### Scenario: Start Phase Resource Check
- **WHEN** the Start Phase begins
- **THEN** all controlled sites emit an `Event_ResourceGen` processed by the effects engine


## ADDED Requirements

### Requirement: Damage reduction
The system SHALL allow effects to reduce the amount of damage a unit takes by a fixed number.

#### Scenario: Flat damage reduction
- **WHEN** a unit with "Takes 1 less damage" would take 3 damage
- **THEN** the damage is reduced by 1, and the unit only takes 2 damage

#### Scenario: Damage reduced to zero
- **WHEN** a unit with "Takes 1 less damage" would take 1 damage
- **THEN** the damage is reduced to 0, and no damage effects or triggers are fired

### Requirement: Damage immunity
The system SHALL allow units to take no damage from specific sources.

#### Scenario: Immunity to specific source
- **WHEN** a unit with "Takes no damage from ranged strikes" is hit by a ranged strike
- **THEN** the damage is reduced to 0

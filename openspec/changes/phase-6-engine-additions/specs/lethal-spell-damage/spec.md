## ADDED Requirements

### Requirement: Lethal spell damage
The system SHALL instantly destroy any minion that takes damage from a spell that possesses the `Lethal` keyword.

#### Scenario: Lethal spell deals damage
- **WHEN** a spell with the Lethal keyword deals 1 or more damage to a minion
- **THEN** the minion is destroyed, regardless of its remaining health

#### Scenario: Lethal spell damage is prevented
- **WHEN** a spell with the Lethal keyword would deal damage, but the damage is reduced to 0 by immunity or reduction effects
- **THEN** the minion is not destroyed, as no damage was actually dealt

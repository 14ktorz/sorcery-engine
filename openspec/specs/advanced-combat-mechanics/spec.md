# advanced-combat-mechanics Specification

## Purpose
TBD - created by archiving change complete-engine-core. Update Purpose after archive.
## Requirements
### Requirement: Stealth Targeting Evasion
The system SHALL prevent units with Stealth from being targeted by opponent attacks, magics, or abilities, but allow allied targeting.

#### Scenario: Opponent Targeting Stealth
- **WHEN** an opponent attempts to target an enemy unit with Stealth
- **THEN** the targeting system flags the action as invalid

#### Scenario: Allied Targeting Stealth
- **WHEN** a player attempts to target their own unit with Stealth (e.g. a buff spell)
- **THEN** the targeting system allows the action

### Requirement: Ward Protection and Nullification
The system SHALL intercept and prevent the first instance of damage OR opponent targeting (from magic or abilities) dealt to a Warded unit or site, then remove the Ward.

#### Scenario: Striking a Warded Entity
- **WHEN** a Warded unit or site takes 1 or more damage
- **THEN** the damage is reduced to 0 and the Ward token is destroyed

#### Scenario: Targeting a Warded Entity
- **WHEN** a Warded unit or site is targeted by an opponent's magic or ability
- **THEN** the targeting effect is nullified and the Ward token is destroyed

### Requirement: Strike First Priority
The system SHALL resolve damage from units with Strike First before standard combat damage.

#### Scenario: Strike First Resolves First
- **WHEN** a unit with Strike First attacks a standard unit
- **THEN** the Strike First damage is applied immediately, potentially killing the defender before it can strike back


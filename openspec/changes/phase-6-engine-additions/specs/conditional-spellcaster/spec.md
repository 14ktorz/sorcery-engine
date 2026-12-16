## ADDED Requirements

### Requirement: Conditional spellcasters
The system SHALL support minions that are conditionally classified as spellcasters for specific elements or exclusions.

#### Scenario: Element-specific spellcaster
- **WHEN** a minion is a "Fire Spellcaster"
- **THEN** the minion can cast Fire spells, but cannot cast spells of other elements

#### Scenario: Exclusion spellcaster
- **WHEN** a minion is a "Non-fire Spellcaster"
- **THEN** the minion can cast any spell EXCEPT Fire spells

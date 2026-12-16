# bot-action-heuristics Specification

## Purpose
TBD - created by archiving change complete-engine-core. Update Purpose after archive.
## Requirements
### Requirement: Action Enumeration for New Mechanics
The decision engine SHALL enumerate all legal actions utilizing Stealth, Ward, Auras, and Magics.

#### Scenario: Bot Considers Casting a Magic
- **WHEN** a bot has a Magic spell in hand and enough mana/threshold
- **THEN** the action enumeration system returns a list of valid targets for the Magic

### Requirement: Heuristic Scoring for Complex Abilities
The system SHALL apply basic heuristic scoring to evaluate the relative value of new mechanics.

#### Scenario: Targeting Heuristics for Damage Spells
- **WHEN** the bot evaluates potential targets for a damage Magic
- **THEN** it scores enemy targets highly and allied targets negatively


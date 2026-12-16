## ADDED Requirements

### Requirement: Dynamic counting effects
The system SHALL allow spell and ability values to scale dynamically based on the current board state when they resolve.

#### Scenario: Mana gain based on board state
- **WHEN** a player resolves a spell that grants mana "for each allied Spellcaster here"
- **THEN** the system counts the current number of allied spellcasters at that location at the moment of resolution and grants that much mana

#### Scenario: Damage based on controlled sites
- **WHEN** an effect causes players to lose life "for each nearby site they control"
- **THEN** the system evaluates the nearby locations, counts the valid sites, and applies the corresponding life loss

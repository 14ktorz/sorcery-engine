## ADDED Requirements

### Requirement: Site occupant keyword grants
The system SHALL allow sites to continuously grant specific keywords to minions occupying them.

#### Scenario: Minion enters granting site
- **WHEN** a minion moves onto or is summoned on a site that grants a keyword (e.g., "Minions here are Spellcasters")
- **THEN** the minion gains the specified keyword while occupying that site

#### Scenario: Minion leaves granting site
- **WHEN** a minion moves away from a site that was granting it a keyword
- **THEN** the minion loses that keyword immediately

#### Scenario: Site is destroyed
- **WHEN** a keyword-granting site is destroyed
- **THEN** all occupants immediately lose the granted keyword

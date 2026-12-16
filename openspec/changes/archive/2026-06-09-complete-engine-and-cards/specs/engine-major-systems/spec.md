## ADDED Requirements

### Requirement: Ward Keyword
The engine SHALL support the Ward keyword, preventing a unit from taking damage or being affected by an opponent's spell or ability once.

#### Scenario: Breaking Ward
- **WHEN** a unit with Ward is targeted by an opponent's spell
- **THEN** the spell effect is canceled and the Ward is broken

### Requirement: Stealth Keyword
The engine SHALL support the Stealth keyword, preventing a unit from being targeted by attacks or spells until it breaks Stealth.

#### Scenario: Breaking Stealth
- **WHEN** a unit with Stealth attacks or uses an ability
- **THEN** it loses the Stealth keyword

### Requirement: Banish Mechanic
The engine SHALL allow cards to be banished to a removed-from-game zone.

#### Scenario: Banishing a unit
- **WHEN** an effect banishes a unit
- **THEN** it is removed from the board and placed in the banished zone

### Requirement: Peek and Reveal
The engine SHALL support peeking at the top cards of a deck or revealing a player's hand.

#### Scenario: Reveal hand
- **WHEN** an effect reveals a hand
- **THEN** the opponent gains access to the card information in that hand

### Requirement: Teleport
The engine SHALL support teleporting units to arbitrary valid locations without moving through intermediate steps.

#### Scenario: Teleport to void
- **WHEN** a unit teleports to a void location
- **THEN** it immediately occupies that location

### Requirement: Projectile System
The engine SHALL support spells or effects that shoot projectiles in a cardinal direction until they hit the first valid target.

#### Scenario: Fireball
- **WHEN** a fireball is shot East
- **THEN** it travels East and damages the first unit in its path

### Requirement: Cost Modification
The engine SHALL support modifying the mana or threshold cost of cards in hand.

#### Scenario: Next spell costs 1 less
- **WHEN** an effect reduces the cost of the next spell
- **THEN** casting that spell consumes 1 less mana

### Requirement: Cemetery Access
The engine SHALL allow effects to summon units from the cemetery or cast spells from it.

#### Scenario: Gravedigging
- **WHEN** an effect summons a minion from the cemetery
- **THEN** the minion is placed on the board and removed from the cemetery

### Requirement: Aura Cards
The engine SHALL support casting Aura cards that cover a 2x2 area and apply persistent effects.

#### Scenario: Placing an Aura
- **WHEN** an Aura card is cast
- **THEN** it is placed on the board occupying up to 4 sites

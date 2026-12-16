## ADDED Requirements

### Requirement: Forced Movement
The engine SHALL support forcing units to take a step closer or further from a source.

#### Scenario: Step closer
- **WHEN** an effect forces a unit to step closer
- **THEN** the unit is moved 1 grid step towards the source

### Requirement: Persistent Aura Effects
The engine SHALL track board state and dynamically apply static buffs/debuffs to units within range of an Aura source.

#### Scenario: Nearby allies gain a keyword
- **WHEN** a unit is within the nearby radius of an Aura source
- **THEN** the unit gains the keyword granted by the Aura

### Requirement: Lethal Spell Damage
The engine SHALL correctly interpret damage dealt by spells with the "Lethal" keyword as an automatic kill.

#### Scenario: Spell hits minion
- **WHEN** a spell with Lethal deals damage to a minion
- **THEN** the minion is destroyed regardless of its defense

### Requirement: Site-level Keyword Grants
Sites SHALL be able to provide keywords or modifiers to units occupying or nearby them.

#### Scenario: Granting Spellcaster
- **WHEN** a minion occupies the Standing Stones site
- **THEN** it gains the Spellcaster keyword

### Requirement: Damage Reduction and Immunity
The combat system SHALL support reducing incoming damage by a flat amount or providing complete immunity to specific sources.

#### Scenario: Takes 1 less damage
- **WHEN** a unit with "takes 1 less damage" takes a strike of 2 damage
- **THEN** only 1 damage is recorded

### Requirement: Counting-based Effects
Effects SHALL be able to derive their strength (damage, healing, mana) from board state counts (e.g. number of spellcasters).

#### Scenario: Gain mana per spellcaster
- **WHEN** a spell provides mana based on the number of allied spellcasters
- **THEN** the total mana gained equals that count

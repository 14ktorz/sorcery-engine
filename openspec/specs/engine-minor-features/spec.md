## ADDED Requirements

### Requirement: Submerge mechanic
The engine SHALL allow cards and sites to be submerged into the UNDERWATER layer, mirroring the Burrowing mechanic.

#### Scenario: Submerging a minion
- **WHEN** a submerge effect targets a minion
- **THEN** its location layer changes to UNDERWATER

### Requirement: Advanced Targeting Filters
The targeting system SHALL support filtering by subtype and rarity.

#### Scenario: Rarity targeting
- **WHEN** a spell targets only "Unique" or "Elite" minions
- **THEN** only minions with those rarities can be selected

### Requirement: Multi-position token creation
The token creation primitive SHALL support creating tokens on multiple sites simultaneously using scopes like `each_adjacent`.

#### Scenario: Mass token summon
- **WHEN** an effect summons tokens to "each adjacent location"
- **THEN** a token is placed in every legal adjacent site

### Requirement: Range-N targeting
The engine SHALL support targeting units up to an arbitrary Manhattan distance N away.

#### Scenario: Targeting 3 steps away
- **WHEN** an ability targets a location up to three steps away
- **THEN** any valid position at manhattan distance <= 3 is selectable

### Requirement: Random targeting
The effect resolution SHALL support picking a random unit matching criteria, instead of user-selected targeting.

#### Scenario: Random destruction
- **WHEN** an effect dictates "destroy a random artifact"
- **THEN** the engine randomly selects one artifact among all legal choices and destroys it

### Requirement: Destroy Each Scope
The engine SHALL provide a primitive to destroy multiple units sharing a scope.

#### Scenario: Kill all other minions
- **WHEN** an effect triggers "Kill all other minions"
- **THEN** every minion except the caster is destroyed

### Requirement: Untap Scopes
The untap primitive SHALL support scope targets instead of just single cards.

#### Scenario: Untap nearby allies
- **WHEN** an effect untaps "nearby allies"
- **THEN** all allied units in nearby sites are untapped

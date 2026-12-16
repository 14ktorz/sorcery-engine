## ADDED Requirements

### Requirement: Cache recognizes new features
The cache generator script (`docs/regenerate_card_cache.py`) SHALL recognize Ward, Stealth, Banish, Auras, Projectiles, and Submerge as fully supported features.

#### Scenario: Script regeneration
- **WHEN** the `regenerate_card_cache.py` script is executed
- **THEN** cards requiring these features are marked as `can_implement: true` and removed from the `cannot_implement` blockers list

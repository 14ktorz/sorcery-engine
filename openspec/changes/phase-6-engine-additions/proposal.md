## Why

As outlined in the `card_implementation_readiness_report.md`, we are systematically unblocking the implementation of remaining cards. This change addresses "Phase 6" of the roadmap, introducing several medium-sized engine additions (like damage reduction, site keyword grants, lethal spell damage, and counting effects) that unlock approximately 15 new cards.

## What Changes

- Add support for spells having the Lethal keyword, making any damage they deal lethal.
- Add support for sites granting keywords to occupants (e.g. "Minions here are Spellcasters").
- Add damage reduction and immunity mechanisms ("Takes X less damage" or "Takes no damage from Y").
- Add counting-based effects (gaining mana, dealing damage, or losing life based on the count of specific board entities).
- Add conditional spellcaster variants (e.g., "Fire Spellcaster" or "Non-fire Spellcaster").

## Capabilities

### New Capabilities
- `lethal-spell-damage`: Spells with the Lethal keyword deal lethal damage.
- `site-keyword-grants`: Sites can impart keywords to minions occupying them.
- `damage-reduction-immunity`: Units can take reduced damage or be immune to specific damage sources.
- `counting-effects`: Actions or triggers that scale by counting board entities (like sites controlled, or allied spellcasters).
- `conditional-spellcaster`: Support for element-specific or conditional spellcaster checks.

### Modified Capabilities

## Impact

- Modifies damage processing logic in `game_runner.py` to check for damage reduction/immunity and lethal sources.
- Modifies site continuous effects to push keywords to occupying minions.
- Affects effect resolution to support counting dynamic variables.

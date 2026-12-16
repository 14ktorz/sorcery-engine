## Why

The Sorcery: Contested Realm game engine currently supports 151 out of 1474 cards, implementing the core loop, combat, basic abilities, and major keywords like Airborne and Burrowing. However, to run complete simulations of the game and implement all remaining cards, the engine requires several major and minor systems (like Ward, Stealth, Banish, Auras, Forced Movement, and advanced targeting). This change introduces all missing mechanics and implements the remaining 900+ cards to achieve full rulebook compliance and enable complete bot simulations.

## What Changes

- Add missing minor engine features (Submerge, subtype/rarity targeting filters, multi-position token creation, range-N targeting, random targeting, destroy_each scope, untap scopes).
- Add medium-complexity engine features (Forced movement/step closer/away, Persistent Aura effects, Lethal spell damage, Site-level keyword grants, Damage reduction/immunity, Counting-based effects).
- Add major engine systems (Ward, Stealth, Banish, Peek/reveal, Conditional keywords, Sacrifice as cost, Carry mechanic, Discard, Return to hand, Teleport, Projectile system, Cost modification, Cemetery access, Casting location, Aura card type, Flooding, Deck manipulation).
- Implement the remaining 900+ unimplemented cards mapping them to these new primitives.
- Expand bot strategy and evaluation to handle the new mechanics properly.

## Capabilities

### New Capabilities
- `engine-minor-features`: Submerge effect, targeting filters (subtype/rarity), multi-position tokens, range-N targeting, random targeting, destroy_each scope, untap scopes.
- `engine-medium-features`: Forced movement, Persistent "Aura" effects on nearby units, Lethal on spell damage, Site-level keyword grants, Damage reduction/immunity, Counting-based effects.
- `engine-major-systems`: Ward, Stealth, Banish, Peek/reveal, Conditional keywords, Sacrifice as cost, Carry mechanic, Discard, Return to hand, Teleport, Projectile system, Cost modification, Cemetery access, Casting location, Aura card type, Flooding, Deck manipulation, Collection access (summoning from outside the game).
- `card-implementation`: Configuration and scripting of the remaining 900+ cards in `implemented_cards.json` leveraging the new systems.

### Modified Capabilities

## Impact

- **src/models.py & src/abilities.py**: Will be updated with new keywords (Ward, Stealth, etc.).
- **src/effects.py & src/actions.py**: Will receive dozens of new effect primitives (submerge, force_step, banish, teleport).
- **src/combat.py**: Must be updated for damage reduction, lethal spell damage, and Ward/Stealth interactions.
- **data/implemented_cards.json**: Will grow significantly to include the ~900 new cards.
- **Bot logic (`bot_strategy.py`, `state_evaluation.py`)**: Must handle new complex interactions like Auras and forced movement.

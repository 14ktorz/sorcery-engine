## Why

The engine core recently received massive updates that implemented several major systems (Ward, Stealth, Banish, Auras, Projectiles, Submerge, Force Step). However, the `regenerate_card_cache.py` script was not updated to reflect these new capabilities. As a result, hundreds of cards are still flagged as blocked. We need to update the cache script to accurately reflect the engine's power and immediately implement the huge wave of newly unblocked cards into `implemented_cards.json`.

## What Changes

- **Update Cache Script**: Move newly supported keywords and effect patterns (Ward, Stealth, Banish, Aura, Projectiles, Submerge, Force Step) from `UNSUPPORTED_PATTERNS` to the supported lists in `docs/regenerate_card_cache.py`.
- **Regenerate Cache**: Run the updated script to generate an accurate `card_analysis_cache.json`.
- **Implement Cards**: Add all newly unblocked cards (estimated 100+ cards) into `data/implemented_cards.json`.
- **Update Documentation**: Update the outdated `docs/card_implementation_readiness_report.md` to reflect the completion of the major systems.

## Capabilities

### New Capabilities
- `card-implementation`: Bulk add the newly supported cards to `implemented_cards.json`.
- `cache-update`: Update the heuristic pattern matcher to understand the new engine capabilities.

### Modified Capabilities
- None

## Impact

- `docs/regenerate_card_cache.py` will be modified.
- `docs/card_analysis_cache.json` will be massively updated.
- `data/implemented_cards.json` will grow significantly, increasing the pool of playable cards.
- `docs/card_implementation_readiness_report.md` will be brought up to date.

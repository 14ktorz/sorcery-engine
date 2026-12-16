## Context

The engine currently supports ~151 cards. Based on the `card_implementation_readiness_report.md`, ~900 cards remain. Expanding the engine requires the introduction of several major mechanics like Ward, Stealth, Banish, Peek/reveal, and a major system to handle persistent Area of Effect / Aura buffs. These must be integrated smoothly into the existing data-driven JSON capabilities and event-dispatching loops to prevent hardcoded special-case code.

## Goals / Non-Goals

**Goals:**
- Design a scalable Aura system that tracks buffs to "nearby allies" and updates properly on movement and enters/leaves.
- Integrate Ward, Stealth, and Damage reduction elegantly into the existing `combat.py` and `effects.py` modules.
- Add generic effects for submerge, force-move, and banish that mirror the existing paradigms (like burrow and destroy).
- Allow card configurations (`implemented_cards.json`) to express complex filters without modifying engine python code.

**Non-Goals:**
- Complete AI rewriting. The bot will receive heuristics updates for the new features, but a full ML rewrite is out of scope.
- We will stick to the existing generic text-based test runner, skipping UI implementations.

## Decisions

1. **Aura System vs Triggered Updates**: 
   - We will implement an `AuraManager` (or integrate it directly into `state_consistency.py` or `state_evaluation.py`) that recalculates static buffs at the end of each action or step, rather than trying to handle complicated incremental updates when units move or die. Since the board is only 5x4 and unit counts are small, full recalculation is perfectly fast and eliminates edge-case bugs.
2. **Combat Modifiers (Ward/Stealth/Damage Reduction)**:
   - We will expand `modify_strike_damage` and introduce a `pre_damage` hook for Ward and Damage Reduction to alter or cancel damage application cleanly before it touches the unit's damage counter.
3. **Data-Driven Targeting Filters**:
   - `targeting.py` will be enhanced with `subtype_filter`, `rarity_filter`, and `random_target` properties parsed directly from the card definitions.
4. **Collection Mechanics**:
   - For cards that fetch or summon from the "collection" (e.g. outside the game), we will expand action enumeration to query the `cards_database.json` for valid cards or rely on predefined extra cards loaded into the player's `collection` zone during match setup.

## Risks / Trade-offs

- **Performance of Aura Recalculation** → The board state is small enough that a full recalculation of persistent auras per state change should take <1ms, avoiding complicated delta-tracking bugs.
- **Deeply nested data schemas in JSON** → We will ensure schema validation is strict to avoid runtime errors when adding 900 new cards.

## Context

The engine requires completion to support all 1478 cards, but many foundational systems are incomplete or improperly utilized. To avoid chaotic, bespoke card logic, all game actions must be routed through a centralized `effects.py` and `triggers.py` architecture. The decision engine and bot logic also require precise targeting and enumeration based on these generalized effects. Currently, Auras, Stealth, Ward, and many Magics are absent.

## Goals / Non-Goals

**Goals:**
- Unify movement, resources, triggers, and passives under the effects engine.
- Introduce continuous 2x2 area tracking for Auras and Oversized units.
- Implement Stealth, Ward, Strike First, and Deathrite into the combat resolution pipeline.
- Expand the bot's action enumeration to include heuristic targeting for the new capabilities.
- Unblock the implementation of Magics and Auras.

**Non-Goals:**
- Implementing every single missing card (this change only builds the engine foundation and unblocks them).
- Modifying the UI or renderer logic extensively.

## Decisions

- **Event-Driven Combat and Modifiers**: We will resolve Stealth, Ward, and Strike First by intercepting combat and targeting events rather than hardcoding checks. The combat phase will emit "Pre-Strike" events, and the targeting system will explicitly verify opponent vs allied status for Stealth and Ward. Ward will be treated as an ablative shield against both damage AND spell/ability targeting (for units and sites).
  - *Alternative considered*: Hardcoding checks in `combat.py` and `targeting.py`. This would scale poorly for future keywords and break the effects engine paradigm.
- **Arbitrary Grid Presence**: Auras and Oversized units will occupy a variable set of locations (1x1, 1x2, 2x2, or irregular like contiguous water bodies). We will create a `GridPresence` class to handle dynamic multi-cell logic.
  - *Alternative considered*: Assuming everything is 1x1 or 2x2. This fails for Walls and irregular bodies.
- **Bot Heuristic Scoring**: We will add a simplistic weighted heuristic specifically for Magics (e.g., Target enemy = +10, Target self = -10 if damaging) to allow bots to play them without hardcoding behavior.
- **Mandatory Bot Simulation Testing**: We will build integration tests that force specific hands/decks on bots and run complete simulation games. The logs must explicitly show the card/mechanic being fully enumerated, paid for, targeted, and executed in a real match flow.

## Risks / Trade-offs

- [Risk] Emitting events for every combat phase could slow down the game and decision engine (lookahead).
  - *Mitigation*: We will cache passive modifiers and avoid emitting events if no relevant abilities (Stealth/Ward/Strike First) are present on the field.
- [Risk] Handling oversized movement logic and adjacency correctly across borders.
  - *Mitigation*: The `GridPresence` class will abstract adjacency to simply return the union of all adjacencies of its occupied cells, deduplicated.

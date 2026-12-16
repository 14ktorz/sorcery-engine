## Why

We need to complete the Sorcery: Contested Realm engine based strictly on the source rulebook, codex, and complete card database. The engine's architecture relies heavily on an effects and trigger system rather than hardcoding individual card behaviors. This ensures consistency and flexibility. Before we implement a massive amount of new cards, we must ensure all foundational systems (movement, resources, triggers, and passive abilities) are fully functional and modeled through the effects engine. Only then can we effectively scale content implementation, prioritizing the mechanics that unblock the largest portions of the card pool.

## What Changes

- **Effects Engine Validation & Expansion**: Ensure all game actions (movement, combat, ability triggers) are rigorously executed through the central effects engine to prevent inconsistent behavior.
- **Bot/AI Infrastructure Support**: Enhance the enumeration system and simple heuristics to allow the decision engine to natively evaluate the new effects and targeting options.
- **Systematic Implementation Prioritization**: Implement mechanics in an order that maximizes card unblocking.
- **Core System Stabilization**: Verify movement across regions, mana/resource generation, and the Storyline stack resolution before adding content.
- **Missing Game Systems Integration**: Introduce complete support for Auras (2x2 grid presence), Stealth, Ward, Strike First, and complex magics, which are currently entirely absent from the implemented codebase.

## Capabilities

### New Capabilities
- `effects-engine-foundation`: Validating and solidifying the core triggers, movement, and resource generation to act fully through the central effects system.
- `advanced-combat-mechanics`: Adding Stealth (opponent-only targeting evasion), Ward (damage AND target nullification for units/sites), Strike First, and Ranged to the combat resolution and targeting heuristics.
- `oversized-and-auras`: Establishing logic for cards that occupy arbitrary multi-cell grid shapes (1x1, 1x2, 2x2, or irregular contiguous bodies) and their continuous passive effects.
- `bot-action-heuristics`: Ensuring all new capabilities integrate seamlessly with the action enumeration and simplistic heuristics system for bot lookahead.
- `integration-testing`: Establishing a mandatory bot-driven simulation testing framework to verify card/mechanic functionality in real matches.

### Modified Capabilities

## Impact

- The core `effects.py`, `triggers.py`, and `abilities.py` modules will be expanded and audited.
- The combat resolution and targeting phases (`combat.py`, `targeting.py`) will require updates to evaluate Strike First, Stealth (opponent-only), and Ward (target & damage nullification) before damage or effects are assigned.
- The `bot_strategy.py` and `decision_engine.py` will have expanded enumerations and forced-deck testing hooks.
- Once these systems are robust, hundreds of unimplemented cards will be unblocked.

## Content Roadmap

After this foundational "Engine Core" change is complete, the implementation will scale rapidly across the remaining card pool. The roadmap is as follows:
1. **Engine Core (Current)**: Solidify effects engine, advanced combat keywords, multi-cell entities, and bot testing frameworks.
2. **Expansion 1 (Core Magics & Auras)**: Implement the majority of straightforward Magic spells (burn, draw, buff) and basic Auras (terrain modification).
3. **Expansion 2 (Keyword Minions)**: Bulk implement minions that rely heavily on Stealth, Ward, Strike First, and Ranged.
4. **Expansion 3 (Complex Interactions)**: Address highly irregular cards (Avatars with complex passives, unique artifacts, and highly conditional game-state manipulations).

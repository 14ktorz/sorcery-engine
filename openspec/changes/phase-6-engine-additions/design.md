## Context

The engine currently supports basic damage, vanilla keywords, and standard targeting. To support the "Phase 6" batch of cards (e.g. Poison Nova, Standing Stones, Shellycoat), we must augment the core engine logic to support conditional rules: damage reduction, keyword distribution from sites to occupants, and dynamic counts for spell/effect values.

## Goals / Non-Goals

**Goals:**
- Enable spells with Lethal to instantly kill damaged units.
- Enable sites to grant keywords like "Spellcaster" or "Burrowing" to occupying minions.
- Introduce an architecture for damage reduction and conditional immunity.
- Allow spell effects to count dynamically based on the current board state (e.g. number of sites controlled).

**Non-Goals:**
- Full implementation of complex Aura cards (this belongs to a later phase).
- Implementing Ward, Stealth, or Banish (also future phases).

## Decisions

**1. Lethal Spell Damage**
We will check if the source card `has_keyword("Lethal")` inside `game_runner.py`'s damage resolution step. If it does, and damage dealt is > 0, the target is marked for destruction.
*Rationale*: This is a natural extension of the existing Lethal minion keyword logic but applied to spells.

**2. Site Keyword Grants**
Sites will use continuous effects (`update_continuous_effects`) to dynamically grant keywords to minions at their location. We will add a `site_occupant_keyword` continuous effect type.
*Rationale*: This integrates cleanly with the existing continuous effect system that currently handles global buffs.

**3. Damage Reduction / Immunity**
We will introduce an `apply_damage_reduction(source, target, amount)` step before finalized damage is processed. Effects like "Takes 1 less damage" or "Takes no damage from X" will register hooks in the target's continuous effects list.
*Rationale*: A pre-damage hook is the standard pattern for mitigation rules.

**4. Counting Effects**
We will enhance effect parameters to allow dynamic values instead of hardcoded ints (e.g., `amount: { type: "count_allies", filter: "spellcaster" }`). The effect resolution logic will parse this and calculate the value at resolution time.
*Rationale*: Hardcoding the count into each card logic doesn't scale; dynamic evaluation is required.

## Risks / Trade-offs

- [Risk] Damage reduction steps could create infinite loops or unintended interactions if multiple overlapping rules apply.
  → Mitigation: Apply all reductions additively with a floor of 0. Immunity always takes precedence.
- [Risk] Site keyword grants must update correctly when minions move or sites are destroyed.
  → Mitigation: Relies on the robust `update_continuous_effects` loop which re-evaluates the board state continuously.

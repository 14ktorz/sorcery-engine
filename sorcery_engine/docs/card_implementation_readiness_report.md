# Card Implementation Readiness Report

> **Date:** June 2026
> **Engine state:** 473 cards implemented, 610+ tests passing
> **Scope:** Analysis of remaining 431 unimplemented cards from `cards_database.json`
> **Update:** Major systems (Ward, Stealth, Banish, Aura) have been successfully implemented!

---

## Executive Summary

The card analysis cache flagged 223 cards as implementable, but a thorough review of every card's `rulesText` reveals that **only 3 cards** are truly ready with zero engine changes. Almost every other card needs at least one small addition.

The good news: **targeted small features unlock clusters of cards**. Across 6 phases of incremental work, ~50-55 new cards become implementable. Beyond that, major systems (Ward, Stealth, Banish, Projectiles, Auras) are needed to reach the remaining 679+ blocked cards.

| Category | Cards | Status |
|----------|-------|--------|
| Truly ready now | **3** | Zero engine changes needed |
| Unlocked by small additions (10-30 lines each) | **~15** | 7 small features |
| Unlocked by medium additions (30-80 lines each) | **~35** | 7 medium features |
| Blocked by major systems | **~679+** | Ward, Stealth, Banish, Auras, etc. |

---

## Tier 1 — Cards Implementable with Zero Engine Changes

Only these 3 cards map **directly** to existing effects, triggers, targeting, and keywords:

### Invigorate
| Field | Value |
|-------|-------|
| Type | Magic |
| Element | Earth + Water |
| Cost | 3 |
| Thresholds | Earth 1, Water 1 |
| Rarity | Exceptional |
| Text | *"An ally gains +3 power this turn and you heal 3."* |
| Engine mapping | `modify_power` +3 (end_of_turn) + `gain_life` 3 — same pattern as Overpower + Gift of Wolf |

### Vril Revenant
| Field | Value |
|-------|-------|
| Type | Minion (Spirit) |
| Element | Air |
| Cost | 2 |
| Stats | 1/1 |
| Thresholds | Air 1 |
| Rarity | Elite |
| Text | *"Voidwalk. ① → Gain +1 power this turn."* |
| Engine mapping | Voidwalk keyword + activated ability (mana 1) → `modify_power` +1 (end_of_turn) — same as Field Laborers pattern |

### Sir Lamorak
| Field | Value |
|-------|-------|
| Type | Minion (Knight, Mortal) |
| Element | Air + Fire |
| Cost | 4 |
| Stats | 4/3 |
| Thresholds | Air 2, Fire 1 |
| Rarity | Unique |
| Text | *"Deathrite → Strike each nearby enemy."* |
| Engine mapping | `on_destroy` → `strike_each` scope nearby, target_filter enemy — identical to Wraetannis Titan but scope "nearby" (already supported) |

---

## Tier 2 — Small Engine Additions (10-30 lines each)

Each of these features is small and unlocks multiple cards.

### Feature 1: `submerge_card` effect type
**Effort:** ~15 lines — mirror of existing `burrow_card` but targets UNDERWATER region.

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Drown | Magic | Water | 3 | — | *"Submerge target minion or artifact, if able."* |
| Stormy Seas | Magic | Water | 4 | — | *"Submerge all minions and artifacts occupying target water site."* (also needs `submerge_site`) |
| Vatn Draconis | Minion (Dragon) | Water | 7 | 6/6 | *"Submerge. End of turn, may submerge all here."* |
| Trial by Water | Magic | Water | 3 | — | *"An ally submerges target minion it's nearby."* (also needs ally_cast targeting) |

### Feature 2: Subtype/rarity filtering on effect targets
**Effort:** ~25 lines — add `subtype_filter` and `rarity_filter` params to targeting functions.

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Monster Hunter | Minion (Mortal) | Earth | 3 | 2/2 | *"Genesis → Kill a nearby Monster."* |
| Gravedigger | Minion (Mortal) | Earth | 2 | 2/2 | *"Genesis → Burrow target adjacent Undead."* |
| Angry Mob | Minion (Mortal) | Fire | 4 | 3/3 | *"Genesis → Kill target adjacent Unique or Elite minion."* (rarity filter) |

### Feature 3: Multi-position token creation
**Effort:** ~20 lines — extend `create_token` to support `scope: "each_adjacent"`.

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Master Necromancer | Minion (Mortal) | Air | 5 | 2/2 | *"Spellcaster. Genesis → Summon a Skeleton token to each other adjacent site."* |
| Midland Army (deathrite) | Minion (Mortal) | Earth | 8 | 8/8 | *"Deathrite → Summon a Foot Soldier token to each adjacent location."* |

### Feature 4: Range-N targeting
**Effort:** ~15 lines — extend targeting beyond adjacent/nearby to arbitrary manhattan distance.

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Midland Army (tap) | Minion (Mortal) | Earth | 8 | 8/8 | *"Tap → Target a location up to three steps away. Deal 4 damage to each unit there."* |

### Feature 5: Random targeting
**Effort:** ~20 lines — add random unit/artifact selection in effect resolution.

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Vandal Imp | Minion (Demon) | Fire | 2 | 1/1 | *"Genesis → Destroy a random artifact."* |
| Ribble Boggart | Minion (Faerie) | Water | 3 | 3/3 | *"Start of turn → random mutation (Airborne/Ranged/Lethal/+3 power)."* |

### Feature 6: `destroy_each` / kill-all scope
**Effort:** ~15 lines — add bulk destruction at a given scope.

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Death Dealer | Minion (Mortal) | Fire | 7 | 4/4 | *"Genesis → Kill all other minions."* |

### Feature 7: Untap scope for end-of-turn triggers
**Effort:** ~20 lines — allow `untap_card` with scope "allies_here" or "allies_nearby".

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Silver Valkyries | Minion (Angel) | Earth | 6 | 4/4 | *"Airborne. End of turn, untap all allies here."* |
| Belfry | Artifact (Monument) | — | 3 | — | *"End of turn, untap all nearby allies."* |

---

## Tier 3 — Medium Engine Additions (30-80 lines each)

Bigger features, but each unlocks a significant batch of cards.

### Feature 8: Forced movement — step closer/away
**Effort:** ~50 lines — new `force_step` effect type.

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Mesmer Demon | Minion (Demon) | Water | 3 | 3/3 | *"Genesis → Tap target adjacent enemy minion and make it step closer."* |
| Screamer | Minion (Undead) | Air | 3 | 3/3 | *"Genesis → Tap target adjacent enemy minion and make it take a step away."* |
| Coy Nixie | Minion (Merfolk) | Water | 2 | 2/2 | *"Once/turn → force target nearby enemy to take a step towards her. Tap that enemy."* |
| Guile Sirens | Minion (Merfolk) | Water | 3 | 3/3 | *"Start of turn → force target nearby enemy minion to take a step toward."* |
| Nightmare | Minion (Undead) | Air | 7 | 6/6 | *"End of turn → for each enemy here, may push it to adjacent location or void."* |

### Feature 9: Persistent "aura" effects on nearby units
**Effort:** ~60 lines — board-state-aware recalculation system for passive bonuses.

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Horn of Caerleon | Artifact (Instruments) | — | 4 | — | *"Nearby minions have Charge."* |
| Fallen Angel | Minion (Angel) | Fire | 4 | 3/3 | *"Airborne. Nearby allied Demons have +1 power."* |
| Wicked Witch | Minion (Mortal) | Earth | 4 | 2/2 | *"Spellcaster. Other nearby minions have -2 power."* |
| Rebecks | Minion (Giant) | Fire | 5 | 4/4 | *"Nearby allied Giants have Charge."* |
| The Wild Hunt | Minion (Faerie, Spirit) | Air | 6 | 5/5 | *"Airborne. Other nearby Spirits and Faeries have Charge."* |
| Dwarven Digging Team | Minion (Dwarf) | Earth | 2 | 2/2 | *"Burrowing. Allied minions occupying nearby sites have Burrowing."* |
| Driftwood Marrows | Artifact (Automaton) | — | 3 | 3/3 | *"Nearby allies can't be submerged."* |
| Sir Priamus | Minion (Knight, Mortal) | Earth+Fire | 4 | 2/4 | *"Lance, Lethal. Nearby allies are immune to Lethal."* |
| Lord of Unland | Minion (Merfolk) | Water | 4 | 3/3 | *"Submerge. Other allies in Lord of Unland's body of water have +1 power."* |

### Feature 10: Lethal on spell damage
**Effort:** ~15 lines — when a spell has the Lethal keyword, any damage it deals is lethal.

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Poison Nova | Magic | Fire | 5 | — | *"Lethal. Deal 1 damage to each other nearby minion."* |

### Feature 11: Site-level keyword grant to occupants
**Effort:** ~40 lines — "Minions here/nearby have X" as a site passive effect.

| Card | Type | Element | Text |
|------|------|---------|------|
| Standing Stones | Site | (neutral) | *"Minions here are Spellcasters."* |
| Planar Gate | Site | (neutral) | *"Minions here can traverse the void, gaining Voidwalk."* |
| Hellmouth | Site | Fire | *"Evil minions nearby or being summoned nearby have Burrowing."* |

### Feature 12: Damage reduction/immunity
**Effort:** ~40 lines — "Takes X less damage" / "No damage from Y" patterns.

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Shellycoat | Minion (Faerie) | Water | 2 | 2/2 | *"Submerge. Takes 1 less damage."* |
| Yourke Crossbowmen | Minion (Mortal) | Earth | 3 | 3/3 | *"Ranged. Takes no damage from ranged strikes."* |
| Sling Pixies | Minion (Faerie) | Air | 1 | 1/1 | *"Airborne, Ranged. Takes no damage from units with 4 or more power."* |
| Rimland Nomads | Minion (Mortal) | Fire | 2 | 2/2 | *"Movement +1. Takes no damage from Deserts."* |

### Feature 13: Counting-based effects
**Effort:** ~30 lines — "Gain X per Y" patterns for mana, damage, life loss.

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Occult Ritual | Magic | Air | 2 | — | *"Gain ② this turn for each allied Spellcaster here."* |
| Beacon | Site | Air | — | — | *"Genesis → Gain ① for each nearby site with an enemy atop it."* |
| Bladderblimp | Minion (Monster) | Air | 5 | 3/3 | *"Airborne. Deathrite → Players lose 1 life for each nearby site they control."* |
| Poisoned Well | Site | Fire | — | — | *"Genesis → Enemy Avatars lose 1 life for each nearby site they control."* |

### Feature 14: Conditional spellcaster variants
**Effort:** ~15 lines — non-fire, element-specific spellcaster patterns.

| Card | Type | Element | Cost | Stats | Text |
|------|------|---------|------|-------|------|
| Wicker Manikin | Artifact (Automaton) | — | 1 | 1/1 | *"Non-fire Spellcaster"* |
| Lava Salamander | Minion (Beast) | Fire | 2 | 1/1 | *"Fire Spellcaster. Takes no damage from fire spells."* (also needs Feature 12) |

---

## Tier 4 — Major Systems Blocking 679+ Cards

These require significant new engine systems. Ordered by **sole-blocker count** (cards that would be unblocked if only this feature were added).

| System | Sole Blocker | Total Blocked | Difficulty | Key Cards |
|--------|-------------|---------------|------------|-----------|
| **Ward keyword** | 35 | 40 | Medium | Well-defined keyword + "break ward" mechanic |
| **Stealth keyword** | 31 | 35 | Medium | Keyword + "break stealth" triggers |
| **Banish effect** | 28 | 46 | Medium | Remove from game (not to cemetery). Partially exists for tokens. |
| **Peek / reveal** | 23 | 33 | Hard | Reveal hand, deck inspection |
| **Conditional keywords** | 18 | 26 | Medium | "Has X while Y" patterns |
| **Sacrifice as cost** | 16 | 27 | Medium | "Destroy own unit" as ability cost |
| **Carry mechanic** | 14 | 18 | Hard | Unit carries another unit |
| **Discard** | 14 | 16 | Medium | Remove card from hand |
| **Return to hand** | 13 | 19 | Small-Med | Bounce unit back to hand |
| **Teleport** | 13 | 17 | Medium | Move to any location |
| **Projectile system** | ~10 | ~15 | Hard | Shoot projectile in direction, hit first unit |
| **Cost modification** | ~8 | ~12 | Hard | "Next spell costs X less" patterns |
| **Cemetery access** | ~8 | ~12 | Hard | Summon/cast from graveyard |
| **Casting location** | ~6 | ~8 | Medium | "Cast minions to this site" |
| **Aura card type** | — | 37 | Hard | 2×2 placement, lasting area effects, dispel |
| **Flooding** | ~5 | ~8 | Medium | Permanently make site a water site |
| **Deck manipulation** | ~4 | ~10 | Hard | Search deck, put at bottom, reveal from top |

---

## Recommended Implementation Roadmap

### Phase 1 — Ready cards + submerge (~7 cards)
- Implement Invigorate, Vril Revenant, Sir Lamorak (zero changes)
- Add `submerge_card` / `submerge_site` effect types
- Implement Drown, Stormy Seas, Vatn Draconis

### Phase 2 — Small targeting additions (~10 more cards)
- Subtype/rarity filtering → Monster Hunter, Gravedigger, Angry Mob
- Multi-position token creation → Master Necromancer, Midland Army
- Range-N targeting → Midland Army (tap ability)
- Destroy_each scope → Death Dealer

### Phase 3 — Untap scopes + random targeting (~5 more cards)
- Untap scopes → Silver Valkyries, Belfry
- Random targeting → Vandal Imp, Ribble Boggart

### Phase 4 — Forced movement (~5 more cards)
- Step closer/away effects → Mesmer Demon, Screamer, Coy Nixie, Guile Sirens, Nightmare

### Phase 5 — Persistent aura effects (~8 more cards)
- "Nearby allies have X" system → Horn of Caerleon, Fallen Angel, Wicked Witch, Rebecks, The Wild Hunt, Dwarven Digging Team, Sir Priamus

### Phase 6 — Other medium additions (~15 more cards)
- Lethal spell damage → Poison Nova
- Site keyword grants → Standing Stones, Planar Gate, Hellmouth
- Damage reduction → Shellycoat, Yourke Crossbowmen, Sling Pixies
- Counting effects → Occult Ritual, Beacon, Bladderblimp, Poisoned Well

> **Total: ~50-55 new cards across 6 phases**, with each phase building on the previous.

### Future phases (larger systems)
- Ward keyword → 35 new cards
- Stealth keyword → 31 new cards
- Banish effect → 28 new cards
- Projectile system → ~10 cards
- Cemetery access → ~8 cards
- Aura card type → 37 cards

---

## Verification Plan

After each card batch:
1. `PYTHONPATH=src python -m pytest tests/ -q` — all tests pass
2. `PYTHONPATH=src python game_runner.py` — new cards used in bot games
3. `python docs/regenerate_card_cache.py` — update cache
4. Update `data/implemented_cards.json` with new card specs
5. Update `MEMORY.md` with new card counts and patterns

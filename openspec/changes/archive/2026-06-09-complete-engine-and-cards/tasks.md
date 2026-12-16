## 1. Phase 1: Engine Minor Features & Submerge

- [x] 1.1 Implement Submerge effect primitives (`submerge_card`, `submerge_all_in_site`)
- [x] 1.2 Implement advanced targeting filters (`subtype_filter`, `rarity_filter` in `targeting.py`)
- [x] 1.3 Add multi-position token creation (`scope: each_adjacent`)
- [x] 1.4 Add range-N targeting evaluation logic
- [x] 1.5 Add `random_target` support to effect specs
- [x] 1.6 Add `destroy_each` scope logic in effects resolution
- [x] 1.7 Add untap scope targets (e.g. `allies_here`, `allies_nearby`)
- [x] 1.8 Add tests for all Phase 1 minor features

## 2. Phase 2: Engine Combat Modifiers & Medium Features

- [x] 2.1 Implement Ward mechanic (cancel incoming hostile effect/damage, remove keyword)
- [x] 2.2 Implement Stealth mechanic (prevent targeting, remove on attack/ability use)
- [x] 2.3 Implement Forced Movement primitives (`force_step` closer/away)
- [x] 2.4 Add Lethal damage check hook for spells in `effects.py`
- [x] 2.5 Add Site-level keyword grant evaluation in `abilities.py`
- [x] 2.6 Implement Damage reduction/immunity checks in `combat.py`
- [x] 2.7 Implement Counting-based effect multipliers (gain X per Y)
- [x] 2.8 Add tests for all Phase 2 features

## 3. Phase 3: Major Systems & Auras

- [x] 3.1 Implement AuraManager/Recalculation logic for persistent board buffs
- [x] 3.2 Implement Banish mechanic (remove to separate zone)
- [x] 3.3 Implement Peek/reveal card logic
- [x] 3.4 Implement Sacrifice cost primitives in `action_enumeration.py`
- [x] 3.5 Implement Teleport primitive (move ignoring pathing)
- [x] 3.6 Implement Cemetery access (cast/summon from graveyard)
- [x] 3.7 Implement Collection access (fetching/summoning extra cards from outside the game)
- [x] 3.8 Add tests for Aura recalculation and major systems

## 4. Phase 4: Card Implementation Batch 1

- [x] 4.1 Implement Tier 1 zero-engine-change cards (Invigorate, Vril Revenant, Sir Lamorak) in JSON
- [x] 4.2 Implement Submerge cards (Drown, Stormy Seas, Vatn Draconis, Trial by Water)
- [x] 4.3 Implement Targeting filter cards (Monster Hunter, Gravedigger, Angry Mob)
- [x] 4.4 Implement Multi-position tokens (Master Necromancer, Midland Army)
- [x] 4.5 Implement Range-N and Random targeting cards (Vandal Imp, Ribble Boggart)
- [x] 4.6 Verify Phase 1 cards via tests and bot simulations

## 5. Phase 5: Card Implementation Batch 2 (Auras & Major mechanics)

- [x] 5.1 Implement Aura cards (Horn of Caerleon, Fallen Angel, Wicked Witch, etc.)
- [x] 5.2 Implement Ward and Stealth cards
- [x] 5.3 Implement Banish and Graveyard interaction cards
- [x] 5.4 Verify Phase 5 cards via tests and bot simulations
- [x] 5.5 Regenerate card cache and verify missing implemented card counts

# Burrowing and Subsurface TODO

## Implemented in V0

- Burrowing minions can be summoned to `underground` on allied land sites.
- Vertical movement (`surface` <-> `underground`) is exposed as `MOVE_VERTICAL`.
- Horizontal movement between adjacent underground land locations is supported.
- Burrowing attacks can take a one-step underground move into an adjacent underground location.
- Submerge minions can be summoned to `underwater` on allied water sites.
- Vertical movement (`surface` <-> `underwater`) is supported.
- Horizontal movement between adjacent underwater water locations is supported.
- Submerge attacks can take a one-step underwater move into an adjacent underwater location.
- Spells and attacks require same-region targeting.
- Underground unit-vs-unit combat at same square is legal.
- Region-aware location helpers are centralized and used engine-wide for board location lookups.
- Reactive windows support subsurface defend/intercept with region-correct locations.
- `nearby` / `adjacent` checks in movement/targeting are location-aware (position + region).
- State-based deaths destroy non-burrowing minions underground.
- State-based deaths destroy non-burrowing automaton artifacts underground.
- State-based deaths destroy non-submerge minions underwater.
- State-based deaths destroy non-submerge automaton artifacts underwater.
- Magic casting supports explicit caster choice (avatar + non-avatar spellcasters), with region-safe target checks from that caster.
- Spell targeting supports artifacts across regions (including carried artifacts via bearer location).
- Forced `burrow` / `unburrow` effect primitives are implemented for card-level and site-level resolution.
- Artifact burrowing semantics are implemented: artifacts can be buried and survive; non-burrowing automatons still die underground via state-based checks.
- Voidwalk movement/attack support is implemented for void-region adjacency and region-safe targeting rules.
- State-based deaths destroy non-voidwalk minions and non-voidwalk automatons in void.

## Deferred Work

1. Cards that explicitly allow attacks into subsurface of nearby sites.
2. Multi-location casting choice for cards that can occupy multiple regions simultaneously (future The Void site semantics).

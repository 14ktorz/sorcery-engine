## 1. Lethal Spell Logic

- [x] 1.1 Update `game_runner.py` damage resolution to check if the spell source has the `Lethal` keyword.
- [x] 1.2 Write tests to verify that Lethal spells instantly destroy minions but respect damage reduction to 0.

## 2. Damage Reduction and Immunity

- [x] 2.1 Add `apply_damage_reduction(source, target, amount)` hook before finalizing damage in the engine.
- [x] 2.2 Add logic to support total immunity to specific damage sources (e.g. ranged strikes).
- [x] 2.3 Write tests validating flat damage reduction and immunity scenarios.

## 3. Site Keyword Grants

- [ ] 3.1 Implement the `site_occupant_keyword` continuous effect pattern within `update_continuous_effects`.
- [ ] 3.2 Ensure minions dynamically gain/lose the keyword when entering/leaving the site.
- [ ] 3.3 Write tests simulating minion movement onto and off a granting site.

## 4. Counting Effects

- [ ] 4.1 Create a `count_entities(state, filters)` helper to dynamically evaluate board state.
- [ ] 4.2 Modify effect resolution (e.g. mana gain, life loss) to parse configuration for dynamic variables instead of static integers.
- [ ] 4.3 Write tests verifying that spell outcomes scale correctly with the current board state.

## 5. Conditional Spellcasters

- [ ] 5.1 Implement a structure for element-specific or exclusionary spellcaster statuses.
- [ ] 5.2 Update `can_cast` rule checks to evaluate conditional spellcaster constraints.
- [ ] 5.3 Write tests for casting allowed/forbidden elements.

## 6. Implementation & Verification

- [ ] 6.1 Update `add_phase6_cards.py` or equivalent to implement the Phase 6 cards (Poison Nova, Standing Stones, Shellycoat, etc.).
- [ ] 6.2 Run the full test suite and `game_runner.py` bot tests.
- [ ] 6.3 Update the `card_implementation_readiness_report.md` to reflect Phase 6 completion.

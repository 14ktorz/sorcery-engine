# Sorcery Engine Project Memory

## Running tests
Tests require `src/` in PYTHONPATH. Use:
```
python -c "import sys; sys.path.insert(0,'src'); import pytest; sys.exit(pytest.main(['tests/...', '-v']))"
```
Or set `PYTHONPATH="$PWD/src:$PWD"` before pytest. The conftest.py imports setup/actions directly without path setup.

## Card model field names
- `summoning_sick` (NOT `summoning_sickness`)
- `SiteSquare(position=pos, site=site_card, owner=owner)` — takes a Card object, not a card_id

## Card analysis cache
- `docs/card_analysis_cache.json` — pre-analyzed all unimplemented cards with `can_implement` flag
- `docs/regenerate_card_cache.py` — run after adding new engine capabilities to refresh cache
- Update `SUPPORTED_*` constants in the script when engine gains new features
- Cache is heuristic only — always verify against rulebook before implementing

## Implemented card IDs
- 1000-1106: original batch (sites, minions, spells)
- 1107-1113: batch 2 (Broomstick Witch, Flaming Skull, Sea Witch, Muddy Pigs, Kettletop Leprechaun, Ignited, Infernal Legion)
- Next available: 1114+

## Effect system key patterns
- `target="self"` → resolves to source_card_id (the triggering card)
- `target="controller"` → targets the owning player
- `scope="nearby"` vs `scope="here"` for DEAL_DAMAGE_EACH
- on_end_of_turn DESTROY_CARD with target=self → card destroys itself (Ignited pattern)
- Charge = on_enter + remove_summoning_sickness (no Keyword.CHARGE needed)

## Deck builder notes
- Kettletop Leprechaun (earth threshold) won't appear in water/fire/air decks
- When forcing hand cards for testing, match card element to deck element

## game_runner.py
- `p1_force_hand=[...]` and `p2_force_hand=[...]` move named cards from any zone to starting hand
- main() demo updated to show batch-2 cards: Fire vs Earth, seed=5

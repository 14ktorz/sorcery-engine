## 1. Foundation (Effects Engine Routing & Modeling)

- [x] 1.1 Update `effects.py` and `triggers.py` to strictly route all forced movement and teleports through the effects engine
- [x] 1.2 Implement the passive abilities modeling evaluation layer in `state_evaluation.py`
- [x] 1.3 Add `Event_ResourceGen` generation to the Start Phase in the core game loop

## 2. Advanced Combat (Stealth, Ward, Strike First)

- [x] 2.1 Refactor `combat.py` to emit `Pre-Strike` events allowing combat modifiers to intercept damage
- [x] 2.2 Implement Stealth logic in `targeting.py` preventing opponent targeting but allowing allied targeting
- [x] 2.3 Implement Ward logic via combat event interception (for damage) and targeting interception (for magics/abilities) on both units and sites
- [x] 2.4 Implement Strike First damage resolution loop prior to the simultaneous damage step

## 3. Variable Grid Presence (Oversized and Auras)

- [x] 3.1 Introduce `occupied_positions()` to `Card` models to abstract away single-tile vs multi-tile presence
- [x] 3.2 Update adjacency and pathfinding functions to properly handle dynamic entity borders
- [x] 3.3 Add the `Aura` card type to parsing and state tracking

## 4. Bot Action Heuristics & Integration Testing

- [x] 4.1 Expand action enumeration in `action_enumeration.py` to include Aura placements and Magic spell targeting
- [x] 4.2 Add simplistic targeting heuristic scoring to `bot_strategy.py` for evaluating Magic spells and Auras
- [x] 4.3 Create deck-forcing helper utilities for bot simulation tests
- [x] 4.4 Write full-game bot simulation integration tests for Ward, Stealth, Strike First, and Aura placement verifying full lifecycle in game logs

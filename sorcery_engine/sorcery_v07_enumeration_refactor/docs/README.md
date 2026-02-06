# Sorcery: Contested Realm - Game Engine

A deterministic state machine implementation for the Sorcery: Contested Realm trading card game.

## Version 0.1 - Basic Engine

This is the initial version with core game mechanics. See `IMPLEMENTATION_STATUS.md` for detailed tracking of what's implemented and what's pending.

## Features

### ✅ Implemented
- Complete data model for game state
- Deck validation and shuffling
- Mulligan system
- Turn structure (Start, Main, End phases)
- Basic site placement
- Basic spell casting (minions, artifacts)
- Mana system
- Elemental threshold/affinity
- Game setup and initialization
- Pure functions with validation
- Immutable state updates

### 🚧 Pending
- Combat system
- Movement mechanics
- Special abilities (keywords and card-specific)
- Auras and Magic spells
- Death and win conditions
- Storyline/stack system
- And more... (see IMPLEMENTATION_STATUS.md)

## Installation

```bash
# From repo root (sorcery engine)
# Optional dependency for tests: pytest
pip install pytest

# Run all tests
python -m pytest
```

## Quick Start

```python
from sorcery_engine import (
    create_initial_game_state,
    play_site,
    cast_minion,
    advance_phase,
    Position
)

# Create game with test decks
state = create_initial_game_state(
    p1_id="player1",
    p2_id="player2",
    p1_avatar_card=avatar1,
    p2_avatar_card=avatar2,
    p1_atlas=atlas1,
    p1_spellbook=spellbook1,
    p2_atlas=atlas2,
    p2_spellbook=spellbook2,
    first_player="p1"
)

# Advance to main phase
state = advance_phase(state)

# Play a site
site_card = state.p1_zones.hand[0]  # First card in hand
avatar_pos = Position(2, 0)  # P1 avatar starting position
new_state, result = play_site(state, site_card, avatar_pos, "p1")

if result.valid:
    state = new_state
    print("Site played successfully!")
else:
    print(f"Error: {result.error}")

# Cast a minion
minion_card = state.p1_zones.hand[0]
new_state, result = cast_minion(state, minion_card, avatar_pos, "p1")

if result.valid:
    state = new_state
    print("Minion cast successfully!")
```

## Architecture

### Pure Functional Design

All game actions are pure functions that:
1. Take current state as input
2. Validate the action
3. Return (new_state, validation_result) tuple
4. Never modify input state (uses deepcopy)

```python
def play_site(
    state: GameState,
    site_card: Card,
    target_position: Position,
    player: str
) -> Tuple[GameState, ValidationResult]:
    # Validate action
    validation = validate_avatar_play_site(state, site_card, target_position, player)
    if not validation:
        return state, validation  # Return original state if invalid
    
    # Create new state
    new_state = deepcopy(state)
    
    # Modify new state...
    
    return new_state, ValidationResult.ok()
```

### Data Models

Core structures in `models.py`:
- `GameState` - Complete game state
- `Card` - Card data and state
- `Avatar` - Avatar with life tracking
- `Board` - 5x4 grid of sites
- `Position` - Grid coordinates
- `Location` - Position + Region
- `SiteSquare` - Site with units/artifacts
- `PlayerZones` - Hand, deck, graveyard, etc.

### Validation System

Every action has a validation function:

```python
validation = validate_spell_cast(state, card, player)
if validation.valid:
    # Proceed with action
else:
    print(validation.error)
```

## Project Structure

```
sorcery_engine/
├── __init__.py              # Package exports
├── models.py                # Data structures
├── actions.py               # Game actions and validations
├── setup.py                 # Game initialization
├── bot_basic.py             # Basic bot (choose_action)
├── IMPLEMENTATION_STATUS.md # Detailed tracking
├── README.md                # This file
└── tests/
    ├── __init__.py
    ├── conftest.py          # Pytest fixtures (game_state_start, game_state_main)
    ├── helpers.py           # Test factories (avatar, site, minion, decks)
    ├── test_basic.py        # Engine tests
    └── test_bot_basic.py    # Bot tests
```

## Testing

From the repo root (where `pyproject.toml` lives):

```bash
# All tests
python -m pytest

# Engine tests only
python -m pytest sorcery_engine/tests/test_basic.py -v

# Bot tests only
python -m pytest sorcery_engine/tests/test_bot_basic.py -v
```

Tests cover:
- **test_basic.py**: game setup, deck validation, first turn, site placement, minion cast, turn transition, mana, threshold.
- **test_bot_basic.py**: bot returns pass outside MAIN, chooses play_site when possible, cast_minion or pass after playing site, return format.

## Rules Reference

All implementations follow the official Sorcery rulebook (December 2025). Page references are included in code comments.

Key concepts:
- **Mana** (pg 17): Sites provide 1 mana each turn
- **Threshold** (pg 18): Elemental affinity required to cast spells
- **Phases** (pg 16): Start → Main → End
- **Site Placement** (pg 20): Must be void/rubble, adjacent to controlled site
- **First Turn** (pg 16): First player doesn't draw

## Design Decisions

### Immutability
We use `deepcopy` to create new states, ensuring:
- Original state never modified
- Clear separation of concerns
- Easy to implement undo/replay
- Thread-safe (if needed)

### Validation Separation
Validation functions are separate from execution:
- Easier to test
- Can validate without executing
- Clear error messages
- Can be used for AI/UI

### Turn Counter
Turn increments when P1 starts their turn:
- Turn 1: P1 first turn, P2 first turn
- Turn 2: P1 second turn, P2 second turn
- Matches common TCG conventions

### Instance IDs
Every card has a unique `instance_id`:
- Tracks specific card instances
- O(1) lookup via `state.get_card(id)`
- Necessary for tokens and card effects

## Contributing

This is a work in progress! Priority areas:

1. **Combat System** - Move & Attack, Defend, Intercept
2. **Movement** - Steps, regions, abilities
3. **Special Abilities** - Keywords (Airborne, Burrowing, etc.)
4. **Win Conditions** - Death's door, death blow

See `IMPLEMENTATION_STATUS.md` for complete TODO list.

## FAQ

**Q: Why Python?**
A: Clean syntax for rules implementation, easy to read/verify against rulebook, good for prototyping.

**Q: Why not use a game engine?**
A: This is a *game logic* engine, not a visual/UI engine. It models the rules, not the presentation.

**Q: How do I add new cards?**
A: Cards are data - just create Card objects. Special abilities need to be coded separately (for now).

**Q: Can this run actual games?**
A: Yes for basic gameplay! But combat, movement, and most abilities are not yet implemented.

**Q: Is this official?**
A: No, this is a fan project for learning/development purposes.

## License

This is a fan project. Sorcery: Contested Realm is property of Erik's Curiosa.

## Authors

- Filipe (project lead)
- Claude (AI assistant, implementation)

Created: February 2026

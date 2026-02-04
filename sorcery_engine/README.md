# Sorcery: Contested Realm - Game Engine v0.4

Python implementation of the Sorcery: Contested Realm card game.

## 🎯 Quick Start

```bash
# Run a game
python game_runner.py

# Run tests
cd src
python -m pytest ../tests/ -v
```

## 📁 Structure

```
sorcery_final/
├── src/                   # All engine code
│   ├── models.py          # Game state, cards
│   ├── actions.py         # Game actions
│   ├── abilities.py       # Keywords (11 implemented)
│   ├── movement.py        # Advanced movement
│   ├── combat.py          # Combat system
│   ├── magic_spells.py    # 3 real spells
│   ├── triggers.py        # Genesis & Deathrite
│   ├── bot_*.py           # Bot AI
│   ├── card_loader.py     # Database loader
│   └── setup.py           # Game init
├── tests/                 # Test suite
├── data/                  # Game data
│   └── cards_database.json  # 1474 cards (cleaned)
├── docs/                  # Documentation
├── game_runner.py         # Run matches
└── README.md
```

## ✅ Features

- **Core Game**: Full turns, phases, win conditions
- **11 Keywords**: Airborne, Burrowing, Submerge, Voidwalk, Movement +X, Strike First, Lethal, Ranged, Charge, Stealth, Immobile
- **Advanced Movement**: Multi-step, 4 regions (Surface/Underground/Underwater/Void)
- **Enhanced Combat**: Strike order, lethal damage
- **3 Magic Spells**: Zap!, Trial by Fire, Immolation (all real cards)
- **Triggers**: Genesis & Deathrite detection
- **Bot AI**: 3 variants (basic, improved, decision engine)
- **Real Cards**: 1474 cards from official database

## 📊 Database

- **Location**: `data/cards_database.json`
- **Size**: 656 KB (cleaned from 1.3 MB)
- **Cards**: 1474 total
  - Avatars: 34
  - Sites: 265
  - Minions: 656
  - Magic: 284 (3 implemented)
  - Artifacts: 179
  - Auras: 56

### Cleaned Fields
Only engine-relevant:
- name, type, subType, elements
- cost, thresholds (fire/water/air/earth)
- attack, defense, life
- rulesText, rarity

## 🚫 No Invented Cards

**Critical Rule**: ALL cards must exist in `cards_database.json`

Test validates this:
```bash
cd tests
python test_v04_validation.py
```

If this test fails, an invented card was detected.

## 📝 Version 0.4

### ✅ Implemented
- Magic spells (3 real spells)
- Trigger system (Genesis/Deathrite)
- All integrated in actions.py

### ⏳ Partial
- Genesis effects (detect but don't execute)
- Deathrite effects (detect but don't execute)
- "nearby" checking (TODO)

### 📋 TODO
- More spells (as simple ones found)
- Genesis/Deathrite execution
- Location/distance checking
- Ward keyword
- Defend & Intercept

## 🎮 Example

```python
import sys
sys.path.insert(0, 'src')

from models import GameState
from card_loader import create_deck_for_element
from setup import create_initial_game_state

# Create decks
p1_avatar, p1_life, p1_atlas, p1_spellbook = create_deck_for_element(
    "fire", "p1", seed=42
)
p2_avatar, p2_life, p2_atlas, p2_spellbook = create_deck_for_element(
    "water", "p2", seed=43
)

# Create game
state = create_initial_game_state(
    p1_id="player1",
    p2_id="player2",
    p1_avatar_card=p1_avatar,
    p2_avatar_card=p2_avatar,
    p1_atlas=p1_atlas,
    p1_spellbook=p1_spellbook,
    p2_atlas=p2_atlas,
    p2_spellbook=p2_spellbook,
    first_player="p1",
    shuffle_seed=42
)

# Set life
state.p1_avatar.life = p1_life
state.p2_avatar.life = p2_life

# Play game...
```

## 📚 Documentation

See `docs/` for:
- V04_CLEAN_SUMMARY.md - v0.4 overview
- IMPLEMENTATION_STATUS.md - Current status
- KEYWORDS_IMPLEMENTATION.md - Keywords doc

## ⚖️ License

Fan implementation for educational purposes.
Sorcery: Contested Realm © Erik's Curiosa.

## 🙏 Credits

- Game design: Erik's Curiosa
- Card database: Official Sorcery TCG
- **No cards invented**: All verified against official database

---

**Fidelity > Completeness** ✨

# Sorcery: Contested Realm - Implementation Tracking

**Last Updated**: February 2026  
**Current Version**: 0.4 - Magic Spells & Triggers (CLEAN)

---

## ✅ IMPLEMENTED (v0.4 - MAGIC & TRIGGERS)

### Magic Spells System (NEW)
- [x] **Magic spell registry** (only real cards)
- [x] **Spell execution framework** 
- [x] **3 damage spells implemented**:
  - Zap! (1 damage to target unit)
  - Trial by Fire (3 damage to target minion nearby)
  - Immolation (7 damage to target minion nearby)
- [x] **Integration with cast_magic** in actions.py
- [x] **Spell verification tests** (no invented cards)

### Trigger System (NEW)
- [x] **Genesis detection** (keyword parsing)
- [x] **Deathrite detection** (keyword parsing)
- [x] **Trigger integration points**:
  - Genesis: triggers in cast_minion
  - Deathrite: triggers in check_minion_deaths
- [x] **Explicit trigger calling** (no automatic chaining)
- [x] **Trigger logging framework**

### Integration (NEW)
- [x] **cast_magic updated** to execute spell effects
- [x] **cast_minion updated** to trigger Genesis
- [x] **check_minion_deaths updated** to trigger Deathrite
- [x] **Validation tests** to prevent invented cards

### Critical Rules (NEW)
- 🚫 **NEVER invent cards or spells**
- ✅ **ALL spells must exist in cards_database.json**
- ✅ **Mark complex spells as TODO explicitly**
- ✅ **Keep effects simple and deterministic**
- ✅ **Test that no invented content exists**

---

##  v0.4 files created/modified:
- magic_spells.py (NEW) - Real magic spell implementations only
- triggers.py (NEW) - Genesis and Deathrite detection + calling
- actions.py (MODIFIED) - Integrated spells and triggers
- tests/test_v04_validation.py (NEW) - Validates no invented cards


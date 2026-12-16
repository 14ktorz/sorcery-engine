# oversized-and-auras Specification

## Purpose
TBD - created by archiving change complete-engine-core. Update Purpose after archive.
## Requirements
### Requirement: Variable Grid Presence
The system SHALL support entities that occupy an arbitrary contiguous set of grid locations (e.g., 1x1, 1x2, 2x2, or irregular irregular shapes like bodies of water).

#### Scenario: Wall Placement
- **WHEN** an Aura spell like a Wall (1x2) is cast
- **THEN** the Aura is placed in the realm occupying those specific adjacent cells

### Requirement: Adjacency for Oversized Units
The system SHALL correctly calculate adjacency for any entity occupying multiple cells.

#### Scenario: Melee Attack on Oversized Unit
- **WHEN** a standard minion checks if it is adjacent to an oversized unit
- **THEN** the system returns true if the minion is adjacent to ANY of the cells occupied by the oversized unit


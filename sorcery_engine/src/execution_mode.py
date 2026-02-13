"""
Execution mode for action resolution.

REAL:
- Full game behavior (reactive decisions handled by game runner orchestration).

SIMULATION:
- Finite, deterministic forward simulation for evaluation.
- Must not re-enter interactive/reactive decision loops.
"""

from __future__ import annotations

from enum import Enum


class ExecutionMode(Enum):
    REAL = "real"
    SIMULATION = "simulation"

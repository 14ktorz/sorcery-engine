"""
Deprecated compatibility shim.

Canonical action enumeration lives in `action_enumeration.py`.
This module re-exports canonical functions to keep legacy imports working.
"""

from action_enumeration import *  # noqa: F401,F403
import action_enumeration as _canonical

# Explicit compatibility exports for legacy tests/modules that import internals.
_enumerate_cast_magic_actions = _canonical._enumerate_cast_magic_actions
_enumerate_attack_unit_actions = _canonical._enumerate_attack_unit_actions

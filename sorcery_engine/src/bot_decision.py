"""
Decision-Based Bot for Sorcery: Contested Realm
Uses the new decision engine architecture instead of hardcoded logic.

This bot replaces bot_basic.py and bot_improved.py with a cleaner approach:
1. Enumerates all legal actions
2. Evaluates each action
3. Chooses the best one

No hardcoded priorities, no special cases.
The engine is the only source of truth.
"""

from typing import Tuple, Any

from models import GameState, Phase
from decision_engine import choose_action as engine_choose_action
from action_types import Action, ActionType

def choose_action_bot(state: GameState) -> Tuple[str, Any]:
    """
    Choose an action using the decision engine.
    
    This maintains compatibility with the existing bot interface
    (returns tuple of action_type and parameters) while using
    the new decision architecture internally.
    
    Args:
        state: Current game state
    
    Returns:
        (action_type, parameters) tuple compatible with game_runner.py
        
        Possible returns:
        - ("play_site", (site_card, target_position, player))
        - ("cast_minion", (minion_card, target_position, player))
        - ("move", (minion_id, target_position, player))
        - ("attack_unit", (attacker_id, defender_id, player))
        - ("attack_site", (attacker_id, site_position, player))
        - ("pass", None)
    """
    # Only act in MAIN phase
    if state.phase != Phase.MAIN:
        return ("pass", None)
    
    # Get current player
    player = state.active_player
    
    # Use decision engine to choose best action
    action = engine_choose_action(state, player)
    
    # Convert Action to old-style tuple format
    return _action_to_tuple(action)

def _action_to_tuple(action: Action) -> Tuple[str, Any]:
    """
    Convert an Action object to the old-style tuple format.
    
    This is a compatibility layer between the new Action representation
    and the existing game_runner interface.
    """
    action_type = action.type.value if hasattr(action.type, "value") else action.type
    source_card = getattr(action, "card", None) or getattr(action, "source_card", None)
    source_id = getattr(action, "minion_id", None) or getattr(action, "source_id", None)
    target_id = getattr(action, "defender_id", None) or getattr(action, "target_id", None)
    target_position = getattr(action, "target_position", None)
    target_location = getattr(action, "target_location", None)
    if target_location is not None and target_position is None:
        target_position = target_location.position

    if action_type == ActionType.PLAY_SITE.value:
        return (ActionType.PLAY_SITE.value, (source_card, target_position, action.player))
    
    elif action_type == ActionType.CAST_MINION.value:
        return (ActionType.CAST_MINION.value, (source_card, target_position, action.player))

    elif action_type == ActionType.CAST_MAGIC.value:
        return (ActionType.CAST_MAGIC.value, (source_card, target_id, action.player))
    
    elif action_type == ActionType.MOVE.value:
        return (ActionType.MOVE.value, (source_id, target_position, action.player))
    
    elif action_type == ActionType.ATTACK_UNIT.value:
        return (ActionType.ATTACK_UNIT.value, (source_id, target_id, action.player))
    
    elif action_type == ActionType.ATTACK_SITE.value:
        return (ActionType.ATTACK_SITE.value, (source_id, target_position, action.player))
    
    elif action_type == ActionType.PASS.value:
        return (ActionType.PASS.value, None)
    
    else:
        # Unknown action type - default to pass
        return (ActionType.PASS.value, None)

# ============================================================================
# BACKWARD COMPATIBILITY
# ============================================================================

# Export choose_action_bot as choose_action for drop-in replacement
choose_action = choose_action_bot

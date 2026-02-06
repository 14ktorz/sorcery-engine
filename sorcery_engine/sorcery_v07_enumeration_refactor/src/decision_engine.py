"""
Decision Engine - Choose actions by simulating and evaluating
Integrates action enumeration and state evaluation.

This module provides a simple 1-step lookahead decision maker:
1. Enumerate all legal actions
2. Simulate each action
3. Evaluate the resulting state
4. Choose the action with best evaluation

NO DEEP SEARCH - just 1-step lookahead
NO ADVANCED HEURISTICS - uses simple evaluation
"""

from typing import Literal, Tuple, Optional
from copy import deepcopy

from models import GameState
from action_types import Action
from action_enumeration import enumerate_legal_actions_with_pass
from state_evaluation import evaluate_state
from actions import (
    play_site,
    cast_minion,
    move_minion,
    attack_unit,
    attack_site,
    ValidationResult
)


# ============================================================================
# ACTION EXECUTION
# ============================================================================

def execute_action(state: GameState, action: Action) -> Tuple[GameState, ValidationResult]:
    """
    Execute an action and return the resulting state.
    
    This is a thin wrapper around the existing action functions in actions.py.
    It translates from our Action representation to the engine's function calls.
    
    Args:
        state: Current game state
        action: Action to execute
    
    Returns:
        (new_state, validation_result)
        - If action is invalid, returns (original_state, failed_validation)
        - If action is valid, returns (new_state, success_validation)
    """
    if action.type == "play_site":
        return play_site(
            state,
            action.card,
            action.target_position,
            action.player
        )
    
    elif action.type == "cast_minion":
        return cast_minion(
            state,
            action.card,
            action.target_position,
            action.player
        )
    
    elif action.type == "move":
        return move_minion(
            state,
            action.minion_id,
            action.target_position,
            action.player
        )
    
    elif action.type == "attack_unit":
        return attack_unit(
            state,
            action.minion_id,  # attacker_id
            action.defender_id,
            action.player
        )
    
    elif action.type == "attack_site":
        return attack_site(
            state,
            action.minion_id,  # attacker_id
            action.target_position,
            action.player
        )
    
    elif action.type == "pass":
        # Pass does nothing, just returns same state
        return state, ValidationResult.ok()
    
    else:
        # Unknown action type - should never happen
        return state, ValidationResult.fail(f"Unknown action type: {action.type}")


# ============================================================================
# DECISION MAKING
# ============================================================================

def choose_action_with_lookahead(
    state: GameState,
    player: Literal["p1", "p2"]
) -> Tuple[Action, float]:
    """
    Choose the best action using 1-step lookahead.
    
    Algorithm:
    1. Enumerate all legal actions (including pass)
    2. For each action:
       a. Simulate the action
       b. Evaluate the resulting state
    3. Return the action with highest evaluation
    
    Args:
        state: Current game state
        player: Player to choose action for
    
    Returns:
        (best_action, best_score)
        - best_action: The chosen Action
        - best_score: The evaluation score of that action's result
    """
    # Get all legal actions
    legal_actions = enumerate_legal_actions_with_pass(state, player)
    
    if not legal_actions:
        # Should never happen since we always add pass
        from action_types import make_pass_action
        return make_pass_action(player), 0.0
    
    # Evaluate each action
    best_action = None
    best_score = float('-inf')
    
    for action in legal_actions:
        # Simulate the action
        # Use deepcopy to avoid modifying the original state
        state_copy = deepcopy(state)
        new_state, validation = execute_action(state_copy, action)
        
        # Skip invalid actions (shouldn't happen if enumeration is correct)
        if not validation.valid:
            continue
        
        # Evaluate the resulting state
        score = evaluate_state(new_state, player)
        
        # Track best action
        if score > best_score:
            best_score = score
            best_action = action
    
    # Fallback to pass if no valid action found
    if best_action is None:
        from action_types import make_pass_action
        best_action = make_pass_action(player)
        best_score = evaluate_state(state, player)
    
    return best_action, best_score


def choose_action(state: GameState, player: Literal["p1", "p2"]) -> Action:
    """
    Choose the best action for the player.
    Simplified interface that returns just the action (not the score).
    
    Args:
        state: Current game state
        player: Player to choose action for
    
    Returns:
        The chosen Action
    """
    action, _ = choose_action_with_lookahead(state, player)
    return action


# ============================================================================
# DEBUGGING / ANALYSIS HELPERS
# ============================================================================

def evaluate_all_actions(
    state: GameState,
    player: Literal["p1", "p2"]
) -> list[Tuple[Action, float, GameState]]:
    """
    Evaluate all legal actions and return them sorted by score.
    
    Useful for debugging and understanding decision-making.
    
    Returns:
        List of (action, score, resulting_state) tuples, sorted by score (best first)
    """
    legal_actions = enumerate_legal_actions_with_pass(state, player)
    
    results = []
    for action in legal_actions:
        state_copy = deepcopy(state)
        new_state, validation = execute_action(state_copy, action)
        
        if not validation.valid:
            continue
        
        score = evaluate_state(new_state, player)
        results.append((action, score, new_state))
    
    # Sort by score (descending)
    results.sort(key=lambda x: x[1], reverse=True)
    
    return results


def explain_choice(
    state: GameState,
    player: Literal["p1", "p2"],
    verbose: bool = True
) -> str:
    """
    Generate an explanation of why a particular action was chosen.
    
    Useful for debugging and understanding bot behavior.
    
    Args:
        state: Current game state
        player: Player making the decision
        verbose: If True, show all actions and scores. If False, just show best.
    
    Returns:
        String explanation
    """
    evaluations = evaluate_all_actions(state, player)
    
    if not evaluations:
        return "No legal actions available (should not happen)"
    
    lines = []
    lines.append(f"Decision for {player}:")
    lines.append(f"Current state evaluation: {evaluate_state(state, player):.2f}")
    lines.append("")
    
    if verbose:
        lines.append("All actions evaluated:")
        for i, (action, score, _) in enumerate(evaluations):
            prefix = ">>> " if i == 0 else "    "
            lines.append(f"{prefix}{action} -> score: {score:.2f}")
    else:
        best_action, best_score, _ = evaluations[0]
        lines.append(f"Chosen action: {best_action}")
        lines.append(f"Expected score: {best_score:.2f}")
    
    return "\n".join(lines)


# ============================================================================
# NOTES
# ============================================================================

"""
Design Notes:

1. SEPARATION OF CONCERNS
   - action_types.py: Pure data, no logic
   - action_enumeration.py: Uses engine validation, no execution
   - state_evaluation.py: Pure evaluation, no decision-making
   - decision_engine.py: Orchestrates enumeration + evaluation

2. ENGINE IS SOURCE OF TRUTH
   - All validation uses existing validate_* functions
   - All execution uses existing action functions
   - We never duplicate rules or logic

3. EXTENSIBILITY
   - Easy to swap evaluation function
   - Easy to add new action types (just update enumeration)
   - Easy to add deeper search (just modify choose_action_with_lookahead)

4. LIMITATIONS (by design for v1)
   - No deep search (just 1-step)
   - No opponent modeling
   - No randomness/exploration
   - Simple evaluation

Future improvements should:
- Enhance state_evaluation.py with better heuristics
- Add multi-step lookahead (minimax, alpha-beta, MCTS)
- Add opponent modeling
- Add ability parsing and special case handling

But the architecture should remain stable.
"""

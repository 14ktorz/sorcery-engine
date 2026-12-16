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

from models import GameState, Phase, Position, Region
from action_types import Action, ActionType
from effects import execute_effect_specs
from action_enumeration import enumerate_legal_actions_with_pass
from execution_mode import ExecutionMode
from state_evaluation import evaluate_state
from actions import (
    play_site,
    cast_minion,
    cast_magic,
    cast_artifact,
    cast_aura,
    use_ranged,
    pick_up_artifact,
    drop_artifact,
    resolve_attack_unit,
    resolve_attack_site,
    execute_move_and_attack,
    attack_unit,
    attack_site,
    advance_phase,
    check_minion_deaths,
    ValidationResult
)
from state_consistency import validate_runtime_invariants

# ============================================================================
# ACTION EXECUTION
# ============================================================================

def execute_action(
    state: GameState,
    action: Action,
    mode: ExecutionMode = ExecutionMode.REAL,
    canonical_actions: Optional[list] = None,
) -> Tuple[GameState, ValidationResult]:
    """
    Execute an action and return the resulting state.
    
    This is a thin wrapper around the existing action functions in actions.py.
    It translates from our Action representation to the engine's function calls.

    Execution mode behavior:
    - REAL: full gameplay execution path.
    - SIMULATION: deterministic, finite execution for forward evaluation
      (no reactive/interactive loop entrypoints).

    GUARANTEE: When canonical_actions is provided, the executor NEVER re-enumerates.
    Validation is only against that list (object identity). The runner must pass
    the same list used to choose the action. Any action not in that list raises
    a clear failure.
    
    Args:
        state: Current game state
        action: Action to execute
        canonical_actions: Optional list from enumerate_legal_actions_with_pass
            that was used to choose this action; when set, membership is checked
            against this list instead of re-enumerating.
    
    Returns:
        (new_state, validation_result)
        - If action is invalid, returns (original_state, failed_validation)
        - If action is valid, returns (new_state, success_validation)
    """
    if (
        action.player == state.active_player
        and action.type not in {
            ActionType.DEFEND,
            ActionType.INTERCEPT,
            ActionType.PASS,
            ActionType.ATTACK_AVATAR,
            ActionType.ATTACK_SITE,
        }
    ):
        if canonical_actions is not None:
            if action not in canonical_actions:
                return state, ValidationResult.fail("Action not present in canonical enumeration")
        else:
            enumerated_actions = enumerate_legal_actions_with_pass(state, action.player)
            if action not in enumerated_actions:
                return state, ValidationResult.fail("Action not present in canonical enumeration")

    action_type = action.type.value if hasattr(action.type, "value") else action.type
    # Resolve source_card from the state, not the action, to avoid mutating
    # the original card during bot simulation (deepcopy copies state but not actions).
    _action_card = getattr(action, "card", None) or getattr(action, "source_card", None)
    source_card = None
    if _action_card is not None:
        cid = _action_card.instance_id
        # Check hand first (card hasn't been registered yet)
        hand = state.p1_zones.hand if _action_card.owner == "p1" else state.p2_zones.hand
        source_card = next((c for c in hand if c.instance_id == cid), None)
        # Fallback to all_cards (already on board) or original action card
        if source_card is None:
            source_card = state.get_card(cid) or _action_card
    source_id = getattr(action, "minion_id", None) or getattr(action, "source_id", None)
    target_id = getattr(action, "defender_id", None) or getattr(action, "target_id", None)
    target_position = getattr(action, "target_position", None)
    target_location = getattr(action, "target_location", None)
    move_target_position = target_position or (
        target_location.position if target_location is not None else None
    )

    if action_type == "play_site":
        optional_choices = None
        on_enter_target_position = None
        if isinstance(action.metadata, dict):
            parsed = action.metadata.get("on_enter_optional_choices")
            if isinstance(parsed, dict):
                optional_choices = {k: bool(v) for k, v in parsed.items()}
            tp = action.metadata.get("on_enter_target_position")
            if isinstance(tp, (list, tuple)) and len(tp) == 2:
                on_enter_target_position = Position(int(tp[0]), int(tp[1]))
        return play_site(
            state,
            source_card,
            target_position,
            action.player,
            on_enter_optional_choices=optional_choices,
            on_enter_target_position=on_enter_target_position,
        )
    
    elif action_type == "cast_minion":
        target_region_value = action.metadata.get("target_region", Region.SURFACE.value)
        try:
            target_region = Region(target_region_value)
        except ValueError:
            return state, ValidationResult.fail(f"Invalid target region: {target_region_value}")
        on_enter_target_card_id = None
        if isinstance(action.metadata, dict):
            on_enter_target_card_id = action.metadata.get("on_enter_target_card_id")
        return cast_minion(
            state,
            source_card,
            target_position,
            action.player,
            target_region=target_region,
            mode=mode,
            on_enter_target_card_id=on_enter_target_card_id,
        )
    
    elif action_type == "cast_magic":
        casting_region = action.metadata.get("casting_region")
        casting_region_enum = None
        if casting_region is not None:
            try:
                casting_region_enum = Region(casting_region)
            except ValueError:
                return state, ValidationResult.fail(f"Invalid casting region: {casting_region}")
        kwargs = {}
        if target_id is not None:
            kwargs["target_unit_id"] = target_id
        if target_position is not None:
            kwargs["target_position"] = target_position
        return cast_magic(
            state,
            source_card,
            action.player,
            caster_id=source_id,
            casting_region=casting_region_enum,
            **kwargs,
        )

    elif action_type == "cast_artifact":
        return cast_artifact(
            state,
            source_card,
            target_position,
            action.player,
        )

    elif action_type == "cast_aura":
        return cast_aura(
            state,
            source_card,
            target_position,
            action.player,
        )

    elif action_type == "use_ranged":
        direction = action.metadata.get("direction")
        return use_ranged(
            state,
            source_id,
            direction,
            action.player,
        )

    elif action_type == "pick_up_artifact":
        return pick_up_artifact(
            state,
            source_id,
            target_id,
            action.player,
        )

    elif action_type == "drop_artifact":
        return drop_artifact(
            state,
            source_id,
            target_id,
            action.player,
        )
    
    elif action_type == "move_and_attack":
        return execute_move_and_attack(
            state,
            action,
            action.player,
            mode=mode,
        )

    elif action_type == "attack_avatar":
        # Legacy: avatar attacks now go through MOVE_AND_ATTACK, but keep
        # the handler so old test fixtures that call execute_action with this
        # type still work.
        return resolve_attack_unit(
            state,
            source_id,
            target_id,
            action.player,
            mode=mode,
        )

    elif action_type == "attack_site":
        # Legacy handler kept for backward compat.
        return resolve_attack_site(
            state,
            source_id,
            target_position,
            action.player,
            mode=mode,
        )

    elif action_type == "defend":
        from defend import execute_defend
        remove_original_target = bool(
            action.metadata.get(
                "remove_original_target",
                action.metadata.get("keep_original_target", False),
            )
        )
        new_state, validation, _ = execute_defend(
            state=state,
            defender_id=source_id,
            attack_location=target_location,
            player=action.player,
            remove_original_target=remove_original_target,
            mode=mode,
        )
        return new_state, validation

    elif action_type == "intercept":
        from intercept import execute_intercept

        new_state, validation, _ = execute_intercept(
            state=state,
            interceptor_id=source_id,
            moving_unit_id=target_id,
            player=action.player,
        )
        return new_state, validation

    elif action_type == "choose_draw_source":
        if state.phase != Phase.START:
            return state, ValidationResult.fail("choose_draw_source is only valid in START phase")
        source = action.metadata.get("source", "spellbook")
        if source not in ("atlas", "spellbook", "none"):
            return state, ValidationResult.fail(f"Invalid draw source: {source}")
        return advance_phase(state, source), ValidationResult.ok()

    elif action_type == "activate_ability":
        ability_id = action.metadata.get("ability_id")
        source = state.get_card(action.source_id)
        if source is None:
            return state, ValidationResult.fail(f"Source card not found: {action.source_id}")
        ability = next((a for a in source.activated_abilities if a["id"] == ability_id), None)
        if ability is None:
            return state, ValidationResult.fail(f"Ability '{ability_id}' not found on {source.name}")

        # Apply costs
        cost = ability.get("cost", {})
        if cost.get("tap"):
            source.tapped = True
        if cost.get("mana", 0) > 0:
            if action.player == "p1":
                state.p1_mana -= cost["mana"]
            else:
                state.p2_mana -= cost["mana"]
        if cost.get("once_per_turn"):
            source.abilities_used_this_turn.add(ability_id)
        if cost.get("sacrifice_self"):
            from effects import _remove_card_from_board
            _remove_card_from_board(state, source.instance_id)
            if source.is_token:
                state.all_cards.pop(source.instance_id, None)
            else:
                zones = state.p1_zones if source.owner == "p1" else state.p2_zones
                zones.graveyard.append(source)

        # Resolve optional target_position from action metadata
        ability_target_position = None
        tp = action.metadata.get("target_position") if isinstance(action.metadata, dict) else None
        if isinstance(tp, (list, tuple)) and len(tp) == 2:
            ability_target_position = Position(int(tp[0]), int(tp[1]))

        # Resolve optional target_card_id from action metadata
        ability_target_card_id = None
        if isinstance(action.metadata, dict):
            ability_target_card_id = action.metadata.get("target_card_id")

        # Remove stealth on ability use
        from abilities import has_stealth
        from models import Keyword
        if has_stealth(source):
            source.keywords.discard(Keyword.STEALTH)

        # Fire effects through the existing effect engine — no ability logic here
        state, _ = execute_effect_specs(
            state, ability.get("effects", []), action.player,
            source_card_id=action.source_id,
            target_position=ability_target_position,
            target_card_id=ability_target_card_id,
        )
        return state, ValidationResult.ok()

    elif action_type == "pass":
        # Pass does nothing, just returns same state
        return state, ValidationResult.ok()

    else:
        # Unknown action type - should never happen
        return state, ValidationResult.fail(f"Unknown action type: {action_type}")


def resolve_state_based_effects(state: GameState) -> GameState:
    """
    Resolve generic state-based effects after action execution.
    """
    from state_consistency import apply_passive_abilities
    apply_passive_abilities(state)
    
    new_state = check_minion_deaths(state)
    new_state.check_win_conditions()
    return new_state


def validate_state_debug(state: GameState) -> Tuple[bool, list[str]]:
    """
    Validate runtime invariants for debug mode.
    """
    return validate_runtime_invariants(state)

# ============================================================================
# DECISION MAKING
# ============================================================================

def choose_action_with_lookahead(
    state: GameState,
    player: Literal["p1", "p2"],
    legal_actions: Optional[list[Action]] = None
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
    if legal_actions is None:
        legal_actions = enumerate_legal_actions_with_pass(state, player)
    
    if not legal_actions:
        # Should never happen since we always add pass
        from action_types import make_pass_action
        return make_pass_action(player), 0.0
    
    # Fast path: only one action available
    if len(legal_actions) == 1:
        only_action = legal_actions[0]
        new_state, validation = execute_action(
            state,
            only_action,
            mode=ExecutionMode.SIMULATION,
        )
        if validation.valid:
            return only_action, evaluate_state(new_state, player)
        from action_types import make_pass_action
        return make_pass_action(player), evaluate_state(state, player)

    # Evaluate each action
    best_action = None
    best_score = float('-inf')
    
    for action in legal_actions:
        # Simulate the action.
        # execute_action delegates to action functions that already return new state objects.
        new_state, validation = execute_action(
            state,
            action,
            mode=ExecutionMode.SIMULATION,
        )
        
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

def choose_action(
    state: GameState,
    player: Literal["p1", "p2"],
    legal_actions: Optional[list[Action]] = None
) -> Action:
    """
    Choose the best action for the player.
    Simplified interface that returns just the action (not the score).
    
    Args:
        state: Current game state
        player: Player to choose action for
    
    Returns:
        The chosen Action
    """
    action, _ = choose_action_with_lookahead(state, player, legal_actions=legal_actions)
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
        new_state, validation = execute_action(
            state,
            action,
            mode=ExecutionMode.SIMULATION,
        )
        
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

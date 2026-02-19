"""
Bot strategy/policy module.
All decision logic used by game_runner lives here.

INVARIANT: The bot NEVER creates, mutates, or synthesizes actions.
It ONLY selects an action from the canonical list (legal_actions) provided
by enumerate_legal_actions / enumerate_legal_actions_with_pass / enumerate_reactive_actions.
"""

from copy import deepcopy
from typing import List, Optional

from action_types import Action, ActionType
from abilities import has_defender_or_guard
from decision_engine import execute_action, resolve_state_based_effects
from execution_mode import ExecutionMode
from effect_preview import predict_effects
from effects import EffectType
from models import CardType, GameState, Phase, Position
from setup import get_avatar_starting_position


def _ensure_action_in_legal_list(action: Action, legal_actions: List[Action], context: str = "") -> None:
    """Hard safety check: chosen action must be in the canonical list."""
    if action not in legal_actions:
        raise RuntimeError(
            f"Bot invariant violated: chosen action is not in legal_actions. {context}"
        )


def _choose_draw_source_action(state: GameState, legal_actions: List[Action]) -> Action:
    """
    Choose among START-phase draw source actions.
    Returns one of legal_actions only (never constructs an action).
    """
    by_source = {
        action.metadata.get("source"): action
        for action in legal_actions
        if action.type == ActionType.CHOOSE_DRAW_SOURCE
    }

    if not by_source:
        return sorted(legal_actions, key=str)[0]

    zones = state.get_active_zones()
    player = state.active_player

    hand_sites = sum(1 for card in zones.hand if card.type == CardType.SITE)
    controlled_sites = sum(
        1
        for square in state.board.squares.values()
        if square is not None and square.owner == player
    )

    if (hand_sites == 0 or controlled_sites < 4) and "atlas" in by_source:
        return by_source["atlas"]
    if "spellbook" in by_source:
        return by_source["spellbook"]
    if "atlas" in by_source:
        return by_source["atlas"]
    if "none" in by_source:
        return by_source["none"]

    # Fallback deterministic pick
    return sorted(legal_actions, key=str)[0]


def _opponent_of(player: str) -> str:
    return "p2" if player == "p1" else "p1"


def _count_minions(state: GameState, player: str) -> int:
    count = 0
    for square in state.board.squares.values():
        if square is None:
            continue
        for unit_id in (
            square.units_on_surface
            + square.units_underground
            + square.units_underwater
        ):
            unit = state.get_card(unit_id)
            if unit is not None and unit.owner == player and unit.type == CardType.MINION:
                count += 1
    return count


def _is_attacker_alive_on_board(state: GameState, attacker_id: str) -> bool:
    for square in state.board.squares.values():
        if square is None:
            continue
        if attacker_id in square.units_on_surface:
            return True
        if attacker_id in square.units_underground:
            return True
        if attacker_id in square.units_underwater:
            return True
    return False


def _attacker_died_in_simulation(state: GameState, new_state: GameState, action: Action) -> bool:
    attacker_id = action.source_id
    if attacker_id is None:
        return False

    attacker_before = state.get_card(attacker_id)
    if attacker_before is None:
        return False
    if attacker_before.type not in {CardType.MINION, CardType.ARTIFACT}:
        return False
    if not _is_attacker_alive_on_board(state, attacker_id):
        return False

    owner_graveyard = new_state.p1_zones.graveyard if attacker_before.owner == "p1" else new_state.p2_zones.graveyard
    if any(card.instance_id == attacker_id for card in owner_graveyard):
        return True

    return not _is_attacker_alive_on_board(new_state, attacker_id)


def _manhattan_distance(pos1: Position, pos2: Position) -> int:
    """Calculate Manhattan distance between two positions."""
    return abs(pos1.x - pos2.x) + abs(pos1.y - pos2.y)


def _get_unit_position(state: GameState, unit_id: str) -> Optional[Position]:
    """Find position of a unit on the board."""
    for pos, square in state.board.squares.items():
        if square is None:
            continue
        if unit_id in square.units_on_surface:
            return pos
        if unit_id in square.units_underground:
            return pos
        if unit_id in square.units_underwater:
            return pos
    return None


def _is_death_blow_available(state: GameState, opponent: str) -> bool:
    """
    Check if opponent avatar is vulnerable to death blow.
    
    Death blow is available when:
    1. Avatar is at Death's Door (life = 0)
    2. Avatar is NOT immune (immunity only on turn they entered Death's Door)
    """
    opp_avatar = state.p1_avatar if opponent == "p1" else state.p2_avatar
    
    if not opp_avatar.at_deaths_door:
        return False
    
    # Check if still immune (immunity only lasts the turn they entered Death's Door)
    if opp_avatar.deaths_door_immunity_turn == state.turn:
        return False
    
    return True


def _is_adjacent_to_avatar(state: GameState, unit_id: str, avatar_player: str) -> bool:
    """Check if a unit is adjacent to the specified avatar."""
    unit_pos = _get_unit_position(state, unit_id)
    if unit_pos is None:
        return False
    
    avatar_pos = get_avatar_starting_position(avatar_player)
    return _manhattan_distance(unit_pos, avatar_pos) == 1


def _is_blocker(state: GameState, unit_id: str, protected_avatar: str) -> bool:
    """
    Check if a unit is a blocker (has defender/guard OR is adjacent to avatar).
    """
    unit = state.get_card(unit_id)
    if unit is None:
        return False
    
    # Has defender/guard keyword
    if has_defender_or_guard(unit):
        return True
    
    # Is adjacent to the avatar we're trying to reach
    if _is_adjacent_to_avatar(state, unit_id, protected_avatar):
        return True
    
    return False


def evaluate_action(state: GameState, action: Action) -> float:
    """
    Simulate one action and score the resulting delta.

    IMPROVED HEURISTIC:
    1. Detects death blow opportunities and prioritizes them massively
    2. Penalizes irrelevant actions (attack_site) when death blow is available
    3. Evaluates movement quality (approaching vs retreating from enemy avatar)
    4. Rewards removing blockers that protect enemy avatar

    IMPORTANT:
    - Simulation uses a deepcopy of state so the caller's state is NEVER mutated.
      (Action executors mutate state in place; without copy, evaluation would corrupt
      state and cause "Avatar is tapped" / "Minion is tapped" on real execution.)
    - Simulation mode does not open reactive windows (no recursion).
    """
    sim_state = deepcopy(state)
    new_state, validation = execute_action(
        sim_state,
        action,
        mode=ExecutionMode.SIMULATION,
    )
    if not validation.valid:
        return float("-inf")
    new_state = resolve_state_based_effects(new_state)

    player = state.active_player
    opponent = _opponent_of(player)
    our_avatar_before = state.p1_avatar if player == "p1" else state.p2_avatar
    our_avatar_after = new_state.p1_avatar if player == "p1" else new_state.p2_avatar
    opp_avatar_before = state.p1_avatar if opponent == "p1" else state.p2_avatar
    opp_avatar_after = new_state.p1_avatar if opponent == "p1" else new_state.p2_avatar

    opp_before = opp_avatar_before.life
    opp_after = opp_avatar_after.life
    me_before = our_avatar_before.life
    me_after = our_avatar_after.life

    opp_minions_before = _count_minions(state, opponent)
    opp_minions_after = _count_minions(new_state, opponent)
    my_minions_before = _count_minions(state, player)
    my_minions_after = _count_minions(new_state, player)

    # Base weights
    w_life = 10.0
    w_opp_minion_death = 4.0
    w_my_minion_death = 8.0
    w_my_avatar_loss = 12.0
    bonus_deaths_door = 30.0

    score = 0.0
    score += w_life * (opp_before - opp_after)
    score += w_opp_minion_death * (opp_minions_before - opp_minions_after)
    score -= w_my_minion_death * (my_minions_before - my_minions_after)
    score -= w_my_avatar_loss * (me_before - me_after)

    # Bonus for putting enemy at Death's Door
    if opp_avatar_after.at_deaths_door and not opp_avatar_before.at_deaths_door:
        score += bonus_deaths_door

    # === CRITICAL: DEATH BLOW DETECTION ===
    # If this action delivers a death blow, give MASSIVE bonus
    if new_state.is_game_over() and new_state.winner == player:
        score += 1_000_000.0
        return score  # Death blow dominates everything
    
    # === DEATH'S DOOR STRATEGIC ADJUSTMENTS ===
    death_blow_available_before = _is_death_blow_available(state, opponent)
    
    if death_blow_available_before:
        # Enemy is vulnerable to death blow - adjust strategy dramatically
        
        # HEAVILY penalize attacking sites (waste of action when we can win)
        if action.type == ActionType.ATTACK_SITE:
            score -= 100.0
        
        # Evaluate movement quality when death blow is available
        if action.type == ActionType.MOVE and action.source_id:
            unit_pos_before = _get_unit_position(state, action.source_id)
            unit_pos_after = _get_unit_position(new_state, action.source_id)
            
            if unit_pos_before and unit_pos_after:
                avatar_pos = get_avatar_starting_position(opponent)
                dist_before = _manhattan_distance(unit_pos_before, avatar_pos)
                dist_after = _manhattan_distance(unit_pos_after, avatar_pos)
                
                # Reward getting closer to enemy avatar
                if dist_after < dist_before:
                    score += 15.0 * (dist_before - dist_after)
                # Penalize moving away
                elif dist_after > dist_before:
                    score -= 10.0 * (dist_after - dist_before)
        
        # Reward attacking blockers (units protecting the avatar)
        if action.type == ActionType.ATTACK_UNIT and action.target_id:
            if _is_blocker(state, action.target_id, opponent):
                score += 25.0  # Removing blockers is valuable

    # === GENERAL MOVEMENT EVALUATION ===
    # Even when death blow isn't available, prefer moving towards enemy avatar
    if action.type == ActionType.MOVE and action.source_id:
        unit_pos_before = _get_unit_position(state, action.source_id)
        unit_pos_after = _get_unit_position(new_state, action.source_id)
        
        if unit_pos_before and unit_pos_after:
            avatar_pos = get_avatar_starting_position(opponent)
            dist_before = _manhattan_distance(unit_pos_before, avatar_pos)
            dist_after = _manhattan_distance(unit_pos_after, avatar_pos)
            
            # Small bonus/penalty for movement direction
            if dist_after < dist_before:
                score += 2.0 * (dist_before - dist_after)
            elif dist_after > dist_before:
                score -= 1.0 * (dist_after - dist_before)

    # === BLOCKER REMOVAL (GENERAL) ===
    # Even without death blow available, removing blockers is good
    if action.type == ActionType.ATTACK_UNIT and action.target_id:
        target_unit = state.get_card(action.target_id)
        if target_unit and target_unit.owner == opponent:
            if _is_blocker(state, action.target_id, opponent):
                score += 5.0  # Modest bonus for clearing path to avatar

    # Penalty for losing attacker
    if action.type in {ActionType.ATTACK_UNIT, ActionType.ATTACK_SITE}:
        if _attacker_died_in_simulation(state, new_state, action):
            score -= 6.0

    # Game over evaluation
    if new_state.is_game_over():
        if new_state.winner == player:
            score += 10000.0
        elif new_state.winner == opponent:
            score -= 10000.0

    # Small penalty for passing (prefer action)
    if action.type == ActionType.PASS:
        score -= 0.25

    return score


def _choose_main_action(state: GameState, legal_actions: List[Action], player: str) -> Action:
    if not legal_actions:
        raise RuntimeError("Bot received empty legal_actions; caller must provide non-empty list.")

    evaluated = [(action, evaluate_action(state, action)) for action in legal_actions]
    valid = [entry for entry in evaluated if entry[1] != float("-inf")]
    if not valid:
        return sorted(legal_actions, key=str)[0]

    best_action, _ = max(valid, key=lambda entry: (entry[1], str(entry[0])))
    return best_action


def choose_action(state: GameState, legal_actions: List[Action]) -> Action:
    """
    Choose one action for the current state from already-enumerated legal actions.
    Never creates or synthesizes actions; returns exactly one from legal_actions.
    """
    if not legal_actions:
        raise RuntimeError("Bot choose_action received empty legal_actions.")

    if state.phase == Phase.START:
        chosen = _choose_draw_source_action(state, legal_actions)
        _ensure_action_in_legal_list(chosen, legal_actions, "choose_action(START)")
        return chosen

    if state.phase == Phase.MAIN:
        chosen = _choose_main_action(state, legal_actions, state.active_player)
        _ensure_action_in_legal_list(chosen, legal_actions, "choose_action(MAIN)")
        return chosen

    chosen = sorted(legal_actions, key=str)[0]
    _ensure_action_in_legal_list(chosen, legal_actions, "choose_action(other phase)")
    return chosen


def choose_reactive_action(
    state: GameState,
    player: str,
    legal_actions: List[Action],
    context: dict | None = None,
) -> Action:
    """
    Choose one reactive action (defend/intercept) from the enumerated list.
    Never creates or synthesizes actions; returns exactly one from legal_actions.
    """
    if context is None:
        context = {}
    if not legal_actions:
        raise RuntimeError("Bot choose_reactive_action received empty legal_actions.")

    incoming_action = context.get("incoming_action")
    incoming_effects = predict_effects(incoming_action, state) if incoming_action else []

    our_avatar_id = state.p1_avatar.card.instance_id if player == "p1" else state.p2_avatar.card.instance_id

    lethal_to_avatar = False
    lethal_to_unit = False

    for effect in incoming_effects:
        if effect.effect_type == EffectType.DEAL_DAMAGE:
            if not effect.target_card_id:
                continue
            target = state.get_card(effect.target_card_id)
            amount = effect.amount or 0

            if effect.target_card_id == our_avatar_id:
                avatar = state.p1_avatar if player == "p1" else state.p2_avatar
                if avatar.at_deaths_door and amount > 0:
                    lethal_to_avatar = True
                elif avatar.life <= amount:
                    lethal_to_avatar = True
                continue

            if target is None or target.owner != player:
                continue
            if target.defence is None:
                continue
            if target.defence == 0:
                lethal_to_unit = lethal_to_unit or (target.damage + amount > 0)
            else:
                lethal_to_unit = lethal_to_unit or (target.damage + amount >= target.defence)

        if effect.effect_type in {EffectType.LOSE_LIFE, EffectType.LIFE_LOSS}:
            amount = effect.amount or 0
            target_player = effect.target_player
            if target_player == player:
                avatar = state.p1_avatar if player == "p1" else state.p2_avatar
                if avatar.life <= amount:
                    lethal_to_avatar = True

    def _score(action: Action) -> int:
        if action.type == ActionType.PASS:
            return 10

        score = 0
        if action.type in {ActionType.DEFEND, ActionType.INTERCEPT}:
            score = 1

        if lethal_to_avatar and action.type in {ActionType.DEFEND, ActionType.INTERCEPT}:
            score += 200
        elif lethal_to_unit and action.type in {ActionType.DEFEND, ActionType.INTERCEPT}:
            score += 120

        if action.type == ActionType.DEFEND and bool(
            action.metadata.get(
                "remove_original_target",
                action.metadata.get("keep_original_target", False),
            )
        ):
            score += 10

        if action.type in {ActionType.DEFEND, ActionType.INTERCEPT} and action.source_id:
            source_card = state.get_card(action.source_id)
            if source_card is not None and has_defender_or_guard(source_card):
                score += 15

        return score

    ranked = sorted(legal_actions, key=lambda action: (_score(action), str(action)), reverse=True)
    chosen = ranked[0]
    _ensure_action_in_legal_list(chosen, legal_actions, "choose_reactive_action")
    return chosen

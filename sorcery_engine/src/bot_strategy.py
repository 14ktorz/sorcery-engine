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
from decision_engine import execute_action, resolve_state_based_effects
from execution_mode import ExecutionMode
from effect_preview import predict_effects
from effects import EffectType
from models import CardType, GameState, Phase, Position
from setup import get_avatar_starting_position

def _ensure_action_in_legal_list(action: Action, legal_actions: List[Action], context: str = "") -> None:
    if action not in legal_actions:
        raise RuntimeError(
            f"Bot invariant violated: chosen action is not in legal_actions. {context}"
        )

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
            if unit and unit.owner == player and unit.type == CardType.MINION:
                count += 1
    return count

def _get_unit_position(state: GameState, unit_id: str) -> Optional[Position]:
    for pos, square in state.board.squares.items():
        if square is None:
            continue
        if (
            unit_id in square.units_on_surface
            or unit_id in square.units_underground
            or unit_id in square.units_underwater
        ):
            return pos
    return None

def _manhattan_distance(pos1: Position, pos2: Position) -> int:
    return abs(pos1.x - pos2.x) + abs(pos1.y - pos2.y)

def _is_attacker_alive_on_board(state: GameState, attacker_id: str) -> bool:
    return _get_unit_position(state, attacker_id) is not None

def _attacker_died_in_simulation(state: GameState, new_state: GameState, action: Action) -> bool:
    if not action.source_id:
        return False
    before = state.get_card(action.source_id)
    if not before or before.type not in {CardType.MINION, CardType.ARTIFACT}:
        return False
    if not _is_attacker_alive_on_board(state, action.source_id):
        return False
    return _get_unit_position(new_state, action.source_id) is None

def _is_enemy_site(state: GameState, pos: Position, player: str) -> bool:
    square = state.board.squares.get(pos)
    if square is None:
        return False
    return square.owner is not None and square.owner != player

def _site_is_defended(state: GameState, pos: Position, defender_player: str) -> bool:
    square = state.board.squares.get(pos)
    if square is None:
        return False
    for unit_id in (
        square.units_on_surface
        + square.units_underground
        + square.units_underwater
    ):
        unit = state.get_card(unit_id)
        if unit and unit.owner == defender_player and unit.type == CardType.MINION:
            return True
    return False

def _has_attack_site_action(state: GameState, unit_id: str) -> bool:
    from enumerate_actions import enumerate_legal_actions_with_pass
    for action in enumerate_legal_actions_with_pass(state):
        if action.type == ActionType.ATTACK_SITE and action.source_id == unit_id:
            return True
    return False

def evaluate_action(state: GameState, action: Action) -> float:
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

    if new_state.is_game_over():
        return 1_000_000.0 if new_state.winner == player else -1_000_000.0

    score = 0.0

    my_before = state.p1_avatar if player == "p1" else state.p2_avatar
    my_after = new_state.p1_avatar if player == "p1" else new_state.p2_avatar
    opp_before = state.p1_avatar if opponent == "p1" else state.p2_avatar
    opp_after = new_state.p1_avatar if opponent == "p1" else new_state.p2_avatar

    score += 400.0 * (opp_before.life - opp_after.life)
    score -= 250.0 * (my_before.life - my_after.life)

    if opp_after.at_deaths_door and not opp_before.at_deaths_door:
        score += 500.0

    score += 15.0 * (_count_minions(new_state, player) - _count_minions(state, player))
    score += 20.0 * (_count_minions(state, opponent) - _count_minions(new_state, opponent))

    if action.type == ActionType.PASS:
        score -= 50.0

    # Death blow is available when opponent is at death's door and their immunity turn has passed.
    opp_death_blow_available = (
        opp_before.at_deaths_door
        and opp_before.deaths_door_immunity_turn != state.turn
    )

    if action.type == ActionType.MOVE_AND_ATTACK and action.source_id:
        before = _get_unit_position(state, action.source_id)
        after = _get_unit_position(new_state, action.source_id)
        if before and after:
            avatar_pos = get_avatar_starting_position(opponent)
            d0 = _manhattan_distance(before, avatar_pos)
            d1 = _manhattan_distance(after, avatar_pos)

            if opp_death_blow_available:
                # When death blow is available, moving toward the avatar is top priority.
                # MOVE_AND_ATTACK reaching the avatar's square in one action delivers the
                # death blow directly (scores 1_000_000 via is_game_over check above).
                # This boost covers multi-step positioning when the avatar is further away.
                score += 5_000.0 * (d0 - d1)
                if after == avatar_pos:
                    score += 800_000.0  # Positioned on the avatar's square for death blow
            else:
                score += 10.0 * (d0 - d1)

            # Moving onto an undefended enemy site is risky (exposed to counterattack).
            # Only penalize when the unit actually moved there — not when attacking in place.
            if not opp_death_blow_available and before != after:
                if _is_enemy_site(new_state, after, player):
                    if not _site_is_defended(new_state, after, opponent):
                        score -= 120.0

        if _attacker_died_in_simulation(state, new_state, action):
            score -= 40.0

    if action.type == ActionType.CAST_MAGIC:
        score += 5.0
        if action.target_id:
            target = state.get_card(action.target_id)
            if target:
                if target.owner == opponent:
                    score += 15.0
                else:
                    score += 5.0

    if action.type == ActionType.CAST_AURA:
        score += 10.0

    return score

def _choose_main_action(state: GameState, legal_actions: List[Action], player: str) -> Action:
    evaluated = [(a, evaluate_action(state, a)) for a in legal_actions]
    valid = [e for e in evaluated if e[1] != float("-inf")]
    if not valid:
        return sorted(legal_actions, key=str)[0]
    return max(valid, key=lambda e: (e[1], str(e[0])))[0]

def _choose_draw_source(state: GameState, legal_actions: List[Action], player: str) -> Action:
    """Choose atlas vs spellbook: prefer spellbook when domain is developed."""
    zones = state.p1_zones if player == "p1" else state.p2_zones
    site_count = sum(
        1 for sq in state.board.squares.values()
        if sq is not None and sq.owner == player
    )
    has_site_in_hand = any(
        c.type.value == "Site" for c in zones.hand
    )
    prefer_spellbook = site_count >= 4 or has_site_in_hand
    preferred = "spellbook" if prefer_spellbook else "atlas"
    for action in legal_actions:
        if action.type == ActionType.CHOOSE_DRAW_SOURCE and action.metadata.get("source") == preferred:
            return action
    return sorted(legal_actions, key=str)[0]


def choose_action(state: GameState, legal_actions: List[Action]) -> Action:
    if state.phase == Phase.MAIN:
        chosen = _choose_main_action(state, legal_actions, state.active_player)
        _ensure_action_in_legal_list(chosen, legal_actions, "choose_action(MAIN)")
        return chosen
    if state.phase == Phase.START:
        chosen = _choose_draw_source(state, legal_actions, state.active_player)
        _ensure_action_in_legal_list(chosen, legal_actions, "choose_action(START)")
        return chosen
    chosen = sorted(legal_actions, key=str)[0]
    _ensure_action_in_legal_list(chosen, legal_actions, "choose_action(other)")
    return chosen

def choose_reactive_action(
    state: GameState,
    player: str,
    legal_actions: List[Action],
    context: dict | None = None,
) -> Action:
    if not legal_actions:
        raise RuntimeError("Bot choose_reactive_action received empty legal_actions.")
    incoming_action = context.get("incoming_action") if context else None
    incoming_effects = predict_effects(incoming_action, state) if incoming_action else []
    our_avatar_id = (
        state.p1_avatar.card.instance_id if player == "p1"
        else state.p2_avatar.card.instance_id
    )
    lethal = False
    for effect in incoming_effects:
        if effect.effect_type in {EffectType.DEAL_DAMAGE, EffectType.LOSE_LIFE, EffectType.LIFE_LOSS}:
            if effect.target_card_id == our_avatar_id:
                lethal = True

    def _score(action: Action) -> int:
        if action.type == ActionType.PASS:
            return 0
        if lethal and action.type in {ActionType.DEFEND, ActionType.INTERCEPT}:
            return 100
        return 1

    chosen = max(legal_actions, key=lambda a: (_score(a), str(a)))
    _ensure_action_in_legal_list(chosen, legal_actions, "choose_reactive_action")
    return chosen

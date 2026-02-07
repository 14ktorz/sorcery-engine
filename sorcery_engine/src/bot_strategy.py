"""
Bot strategy/policy module.
All decision logic used by game_runner lives here.
"""

from typing import List

from action_types import Action, ActionType, make_pass_action
from models import CardType, GameState, Phase
from setup import get_avatar_starting_position


def _choose_draw_source_action(state: GameState, legal_actions: List[Action]) -> Action:
    """
    Choose among START-phase draw source actions.
    """
    by_source = {
        action.metadata.get("source"): action
        for action in legal_actions
        if action.type == ActionType.CHOOSE_DRAW_SOURCE
    }

    if not by_source:
        return make_pass_action(state.active_player)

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


def _choose_main_action(state: GameState, legal_actions: List[Action], player: str) -> Action:
    if not legal_actions:
        return make_pass_action(player)

    priorities = {
        ActionType.ATTACK_UNIT: 70,
        ActionType.ATTACK_SITE: 65,
        ActionType.CAST_MAGIC: 60,
        ActionType.CAST_MINION: 50,
        ActionType.PLAY_SITE: 45,
        ActionType.MOVE: 40,
        ActionType.DEFEND: 35,
        ActionType.PASS: 0,
    }

    opponent = "p2" if player == "p1" else "p1"
    opponent_avatar_id = (
        state.p2_avatar.card.instance_id if player == "p1" else state.p1_avatar.card.instance_id
    )
    opponent_avatar_pos = get_avatar_starting_position(opponent)

    def _is_direct_avatar_attack(action: Action) -> bool:
        if action.target_id != opponent_avatar_id:
            return False
        return action.type == ActionType.ATTACK_UNIT

    def _move_closer_delta(action: Action) -> int:
        if action.type != ActionType.MOVE or not action.source_id:
            return 0
        if action.target_location is None:
            return 0

        current_pos = state.board.find_minion_position(action.source_id)
        if current_pos is None:
            return 0

        new_pos = action.target_location.position
        before = current_pos.manhattan_distance(opponent_avatar_pos)
        after = new_pos.manhattan_distance(opponent_avatar_pos)
        return before - after

    def _score(action: Action) -> int:
        score = priorities.get(action.type, 10)

        # Minimal explicit policy:
        # if opponent is at Death's Door, prioritize direct avatar attacks.
        if player == "p1":
            opponent_at_deaths_door = bool(state.p2_avatar.at_deaths_door)
        else:
            opponent_at_deaths_door = bool(state.p1_avatar.at_deaths_door)

        if opponent_at_deaths_door:
            if _is_direct_avatar_attack(action):
                score += 1000
            elif action.type == ActionType.ATTACK_SITE:
                score -= 100
            elif action.type == ActionType.ATTACK_UNIT:
                score -= 20
            elif action.type == ActionType.MOVE:
                closer_delta = _move_closer_delta(action)
                if closer_delta > 0:
                    score += 120 + (closer_delta * 10)
                elif closer_delta == 0:
                    score -= 10
                else:
                    score -= 40

        return score

    ranked = sorted(
        legal_actions,
        key=lambda action: (_score(action), str(action)),
        reverse=True,
    )
    return ranked[0]


def choose_action(state: GameState, legal_actions: List[Action]) -> Action:
    """
    Choose one action for the current state from already-enumerated legal actions.
    """
    player = state.active_player

    if state.phase == Phase.START:
        return _choose_draw_source_action(state, legal_actions)

    if state.phase == Phase.MAIN:
        return _choose_main_action(state, legal_actions, player)

    return make_pass_action(player)

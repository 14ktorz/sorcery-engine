"""
Bot strategy/policy module.
All decision logic used by game_runner lives here.
"""

from copy import deepcopy
from typing import List

from action_types import Action, ActionType, make_pass_action
from abilities import has_defender_or_guard
from decision_engine import execute_action, resolve_state_based_effects
from execution_mode import ExecutionMode
from effect_preview import predict_effects
from effects import EffectType
from models import Card, CardType, GameState, Phase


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


def _opponent_of(player: str) -> str:
    return "p2" if player == "p1" else "p1"


def _resolve_card_by_instance_id(state: GameState, instance_id: str) -> Card | None:
    card = state.get_card(instance_id)
    if card is not None:
        return card

    for zone_cards in (
        state.p1_zones.hand,
        state.p1_zones.atlas,
        state.p1_zones.spellbook,
        state.p1_zones.graveyard,
        state.p2_zones.hand,
        state.p2_zones.atlas,
        state.p2_zones.spellbook,
        state.p2_zones.graveyard,
    ):
        for zone_card in zone_cards:
            if zone_card.instance_id == instance_id:
                return zone_card
    return None


def _remap_action_for_state(action: Action, state: GameState) -> Action:
    remapped_source_card = None
    if action.source_card is not None:
        remapped_source_card = _resolve_card_by_instance_id(state, action.source_card.instance_id)

    return Action(
        type=action.type,
        player=action.player,
        source_id=action.source_id,
        source_card=remapped_source_card,
        target_id=action.target_id,
        target_position=action.target_position,
        target_location=action.target_location,
        metadata=dict(action.metadata or {}),
    )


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


def evaluate_action(state: GameState, action: Action) -> float:
    """
    Simulate one action on a deep-copied state and score the resulting delta.

    IMPORTANT:
    - Simulation mode intentionally does not open reactive windows.
    - This prevents simulation-inside-simulation recursion and keeps bot scoring finite.
    - Reactive/intercept/defend behavior stays in REAL execution (game_runner).
    """
    sim_state = deepcopy(state)
    sim_action = _remap_action_for_state(action, sim_state)

    new_state, validation = execute_action(
        sim_state,
        sim_action,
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

    if opp_avatar_after.at_deaths_door and not opp_avatar_before.at_deaths_door:
        score += bonus_deaths_door

    if action.type in {ActionType.ATTACK_UNIT, ActionType.ATTACK_SITE}:
        if _attacker_died_in_simulation(state, new_state, action):
            score -= 6.0

    if new_state.is_game_over():
        if new_state.winner == player:
            score += 10000.0
        elif new_state.winner == opponent:
            score -= 10000.0

    if action.type == ActionType.PASS:
        score -= 0.25

    return score


def _choose_main_action(state: GameState, legal_actions: List[Action], player: str) -> Action:
    if not legal_actions:
        return make_pass_action(player)

    evaluated = [(action, evaluate_action(state, action)) for action in legal_actions]
    valid = [entry for entry in evaluated if entry[1] != float("-inf")]
    if not valid:
        return make_pass_action(player)

    best_action, _ = max(valid, key=lambda entry: (entry[1], str(entry[0])))
    return best_action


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


def choose_reactive_action(
    state: GameState,
    player: str,
    legal_actions: List[Action],
    context: dict | None = None,
) -> Action:
    """
    Choose one reactive action (defend/intercept) or pass.
    """
    if context is None:
        context = {}
    if not legal_actions:
        return make_pass_action(player)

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

    actions_with_pass = list(legal_actions)
    actions_with_pass.append(make_pass_action(player))
    ranked = sorted(actions_with_pass, key=lambda action: (_score(action), str(action)), reverse=True)
    return ranked[0]

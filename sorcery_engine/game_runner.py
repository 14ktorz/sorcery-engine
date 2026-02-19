"""
Sorcery: Contested Realm - Game Runner
Pipeline-oriented orchestration only:
enumerate -> choose -> execute -> resolve state effects -> validate (debug)
"""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from action_enumeration import enumerate_legal_actions_with_pass, enumerate_reactive_actions
from action_types import Action, ActionType
from actions import advance_phase
from bot_strategy import choose_action as choose_bot_action, choose_reactive_action
from implemented_cards_loader import create_implemented_deck
from decision_engine import (
    execute_action,
    resolve_state_based_effects,
    validate_state_debug,
)
from execution_mode import ExecutionMode
from models import GameState, Location, Phase, Position, Region
from setup import create_initial_game_state, get_avatar_starting_position

# Map action type to enumerator name (for ENUMERATOR BUG debug logs)
ACTION_TYPE_TO_ENUMERATOR = {
    "play_site": "_enumerate_play_site_actions",
    "move": "_enumerate_move_actions",
    "attack_unit": "_enumerate_attack_unit_actions",
    "attack_site": "_enumerate_attack_site_actions",
    "cast_minion": "_enumerate_cast_minion_actions",
    "cast_magic": "_enumerate_cast_magic_actions",
    "cast_artifact": "_enumerate_cast_artifact_actions",
    "use_ranged": "_enumerate_use_ranged_actions",
    "defend": "enumerate_defend_actions",
    "intercept": "enumerate_intercept_actions",
    "choose_draw_source": "_enumerate_choose_draw_source_actions",
    "pass": "enumerate_legal_actions_with_pass (pass)",
}


@dataclass
class GameLog:
    turn: int
    player: str
    phase: str
    action: str
    details: str
    p1_life: int
    p2_life: int
    success: bool


class GameLogger:
    """Simple logger for game events."""

    def __init__(self):
        self.logs: list[GameLog] = []

    def log(self, state: GameState, action: str, details: str, success: bool = True):
        self.logs.append(
            GameLog(
                turn=state.turn,
                player=state.active_player,
                phase=state.phase.value,
                action=action,
                details=details,
                p1_life=state.p1_avatar.life,
                p2_life=state.p2_avatar.life,
                success=success,
            )
        )

    def print_logs(self):
        for log in self.logs:
            status = "OK" if log.success else "ERR"
            print(
                f"[T{log.turn:2d} {log.player} {log.phase:5s}] "
                f"{status:3s} {log.action:15s} - {log.details}"
                f" (P1 Life: {log.p1_life}, P2 Life: {log.p2_life})"
            )

    def print_summary(self):
        print("\n" + "=" * 80)
        print("GAME SUMMARY")
        print("=" * 80)
        total_turns = max((log.turn for log in self.logs), default=0)
        print(f"Total turns: {total_turns}")
        print(f"Total actions: {len(self.logs)}")
        p1_actions = sum(1 for log in self.logs if log.player == "p1")
        p2_actions = sum(1 for log in self.logs if log.player == "p2")
        print(f"P1 actions: {p1_actions}")
        print(f"P2 actions: {p2_actions}")
        action_types: dict[str, int] = {}
        for log in self.logs:
            action_types[log.action] = action_types.get(log.action, 0) + 1
        print("\nAction breakdown:")
        for action, count in sorted(action_types.items(), key=lambda x: -x[1]):
            print(f"  {action:15s}: {count:3d}")


def _validate_state_or_raise(state: GameState, logger: GameLogger):
    ok, errors = validate_state_debug(state)
    if ok:
        return
    for error in errors:
        logger.log(state, "STATE_INVALID", error, False)
    raise RuntimeError(f"State invariants failed: {errors[0] if errors else 'unknown error'}")


def _resolve_card_name(state: GameState, card_id: str | None) -> str:
    if not card_id:
        return "Unknown"
    if card_id == state.p1_avatar.card.instance_id:
        return state.p1_avatar.card.name
    if card_id == state.p2_avatar.card.instance_id:
        return state.p2_avatar.card.name
    card = state.get_card(card_id)
    if card is None:
        return card_id
    return card.name


def _format_action_details(state: GameState, action: Action) -> str:
    action_type = action.type.value

    if action_type in {"attack_unit", "attack_avatar"}:
        attacker = _resolve_card_name(state, action.source_id)
        defender = _resolve_card_name(state, action.target_id)
        return f"{attacker} -> {defender}"

    if action_type == "attack_site":
        attacker = _resolve_card_name(state, action.source_id)
        return f"{attacker} -> site at {action.target_position}"

    if action_type == "cast_minion" and action.source_card is not None:
        return f"{action.source_card.name} at {action.target_position}"

    if action_type == "cast_magic" and action.source_card is not None:
        if action.target_id:
            target = _resolve_card_name(state, action.target_id)
            return f"{action.source_card.name} -> {target}"
        return f"{action.source_card.name}"

    if action_type == "use_ranged":
        shooter = _resolve_card_name(state, action.source_id)
        direction = action.metadata.get("direction")
        hit_target_id = action.metadata.get("hit_target_id")
        if hit_target_id:
            target = _resolve_card_name(state, hit_target_id)
            return f"{shooter} shoots {direction} -> {target}"
        return f"{shooter} shoots {direction}"

    return str(action)


def _surface_position_for_unit(state: GameState, unit_id: str | None) -> Position | None:
    if unit_id is None:
        return None
    if unit_id == state.p1_avatar.card.instance_id:
        return get_avatar_starting_position("p1")
    if unit_id == state.p2_avatar.card.instance_id:
        return get_avatar_starting_position("p2")
    return state.board.find_minion_position(unit_id)


def _resolve_reactive_window(
    state: GameState,
    incoming_action: Action,
    logger: GameLogger,
    debug_validate: bool,
) -> tuple[GameState, Action]:
    opponent = "p2" if incoming_action.player == "p1" else "p1"

    context: dict = {"incoming_action": incoming_action}
    if incoming_action.type in {ActionType.ATTACK_UNIT, ActionType.ATTACK_SITE}:
        attack_pos = _surface_position_for_unit(state, incoming_action.source_id)
        if attack_pos is None:
            return state, incoming_action
        context["attack_location"] = Location(attack_pos, Region.SURFACE)
    elif incoming_action.type == ActionType.MOVE:
        if incoming_action.source_id is None:
            return state, incoming_action
        context["moving_unit_id"] = incoming_action.source_id
    else:
        return state, incoming_action

    reactive_actions = enumerate_reactive_actions(state, opponent, context=context)
    if not reactive_actions:
        return state, incoming_action

    reactive_choice = choose_reactive_action(state, opponent, reactive_actions, context=context)
    if reactive_choice.type != ActionType.PASS and reactive_choice not in reactive_actions:
        logger.log(state, "ERROR", "Reactive choice was not enumerated", False)
        return state, incoming_action
    if reactive_choice.type == ActionType.PASS:
        return state, incoming_action

    new_state, reactive_validation = execute_action(
        state,
        reactive_choice,
        mode=ExecutionMode.REAL,
        canonical_actions=reactive_actions,
    )
    logger.log(
        state,
        f"reactive_{reactive_choice.type.value}",
        _format_action_details(state, reactive_choice),
        reactive_validation.valid,
    )
    if not reactive_validation.valid:
        logger.log(
            state,
            "ERROR",
            f"Reactive {reactive_choice.type.value} failed: {reactive_validation.error}",
            False,
        )
        return state, incoming_action

    new_state = resolve_state_based_effects(new_state)
    if debug_validate:
        _validate_state_or_raise(new_state, logger)

    if incoming_action.type in {ActionType.ATTACK_UNIT, ActionType.ATTACK_SITE} and reactive_choice.type == ActionType.DEFEND:
        remove_original = bool(
            reactive_choice.metadata.get(
                "remove_original_target",
                reactive_choice.metadata.get("keep_original_target", False),
            )
        )
        if remove_original and reactive_choice.source_id:
            incoming_action = Action(
                type=ActionType.ATTACK_UNIT,
                player=incoming_action.player,
                source_id=incoming_action.source_id,
                target_id=reactive_choice.source_id,
            )

    return new_state, incoming_action


def execute_bot_action(
    state: GameState, logger: GameLogger, debug_validate: bool = True
) -> tuple[GameState, bool]:
    """
    Execute exactly one decision pipeline step.

    Returns:
        (new_state, should_end_main_phase)
    """
    player = state.active_player
    legal_actions = enumerate_legal_actions_with_pass(state, player)
    action = choose_bot_action(state, legal_actions)
    if action not in legal_actions:
        logger.log(state, "ERROR", "Bot selected a non-enumerated action", False)
        return state, True

    state_for_action = state
    action_to_execute = action
    if action.type in {ActionType.ATTACK_UNIT, ActionType.ATTACK_SITE}:
        state_for_action, action_to_execute = _resolve_reactive_window(
            state_for_action, action_to_execute, logger, debug_validate
        )

    canonical = legal_actions if action_to_execute is action else None
    new_state, validation = execute_action(
        state_for_action,
        action_to_execute,
        mode=ExecutionMode.REAL,
        canonical_actions=canonical,
    )
    logger.log(
        state_for_action,
        action_to_execute.type.value,
        _format_action_details(state_for_action, action_to_execute),
        validation.valid,
    )
    if not validation.valid:
        atype = getattr(action_to_execute.type, "value", str(action_to_execute.type))
        enum_name = ACTION_TYPE_TO_ENUMERATOR.get(atype, "unknown")
        logger.log(
            state_for_action,
            "ERROR",
            f"{action_to_execute.type.value} failed: {validation.error}",
            False,
        )
        logger.log(
            state_for_action,
            "ENUMERATOR_BUG",
            f"Action enumerated but failed validation | Reason: {validation.error} | "
            f"Source: validate_* (actions.py) | Enumerator: {enum_name}",
            False,
        )
        return state_for_action, True

    new_state = resolve_state_based_effects(new_state)
    if debug_validate:
        _validate_state_or_raise(new_state, logger)

    if action_to_execute.type == ActionType.MOVE:
        new_state, _ = _resolve_reactive_window(
            new_state, action_to_execute, logger, debug_validate
        )

    should_end_main = state.phase == Phase.MAIN and action.type == ActionType.PASS
    return new_state, should_end_main


def run_match(
    max_turns: int = 100,
    seed: int = 42,
    verbose: bool = True,
    p1_element: Literal["fire", "water", "air", "earth"] = "fire",
    p2_element: Literal["fire", "water", "air", "earth"] = "water",
    debug_validate: bool = True,
) -> tuple[GameState, GameLogger]:
    """
    Run a complete match between two bots using real cards.
    """
    p1_avatar_card, p1_life, p1_atlas, p1_spellbook = create_implemented_deck(
        p1_element, "p1", seed=seed
    )
    p2_avatar_card, p2_life, p2_atlas, p2_spellbook = create_implemented_deck(
        p2_element, "p2", seed=seed + 1
    )

    state = create_initial_game_state(
        p1_id="bot1",
        p2_id="bot2",
        p1_avatar_card=p1_avatar_card,
        p2_avatar_card=p2_avatar_card,
        p1_atlas=p1_atlas,
        p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas,
        p2_spellbook=p2_spellbook,
        first_player="p1",
        shuffle_seed=seed,
    )

    p1_start_life = p1_life if isinstance(p1_life, int) else state.p1_avatar.life
    p2_start_life = p2_life if isinstance(p2_life, int) else state.p2_avatar.life

    state.p1_avatar.life = p1_start_life
    state.p1_avatar.max_life = p1_start_life
    state.p2_avatar.life = p2_start_life
    state.p2_avatar.max_life = p2_start_life

    logger = GameLogger()
    logger.log(
        state,
        "GAME_START",
        f"P1: {p1_avatar_card.name} ({p1_element}) vs P2: {p2_avatar_card.name} ({p2_element})",
    )

    while not state.is_game_over() and state.turn <= max_turns:
        if state.phase == Phase.START:
            state, _ = execute_bot_action(state, logger, debug_validate=debug_validate)
            logger.log(state, "start_phase", "Resolved START action", True)
            if debug_validate:
                _validate_state_or_raise(state, logger)

        elif state.phase == Phase.MAIN:
            safety = 0
            while state.phase == Phase.MAIN and not state.is_game_over() and safety < 40:
                state, should_end_main = execute_bot_action(
                    state, logger, debug_validate=debug_validate
                )
                if should_end_main:
                    state = advance_phase(state)
                    logger.log(state, "end_main", "Advancing to end phase", True)
                    if debug_validate:
                        _validate_state_or_raise(state, logger)
                    break
                safety += 1

            if safety >= 40:
                logger.log(state, "ERROR", "Main-phase safety limit reached", False)
                break

        elif state.phase == Phase.END:
            state = advance_phase(state)
            logger.log(state, "end_phase", "Turn complete", True)
            if debug_validate:
                _validate_state_or_raise(state, logger)

    if state.is_game_over():
        logger.log(state, "GAME_OVER", f"Winner: {state.winner}", True)
        if verbose:
            print(f"\nGAME OVER! Winner: {state.winner}")
            print(f"Final scores - P1: {state.p1_avatar.life} HP, P2: {state.p2_avatar.life} HP")
    else:
        logger.log(state, "DRAW", f"Max turns ({max_turns}) reached", True)
        if verbose:
            print(f"\nDRAW! Max turns ({max_turns}) reached")

    return state, logger


def main():
    """Run a test match."""
    print("=" * 80)
    print("SORCERY: CONTESTED REALM - BOT VS BOT MATCH")
    print("=" * 80)
    print()

    # Air vs Air with seed=2: both decks include Apprentice Wizard (Genesis:
    # Draw a spell) and this seed causes multiple Genesis triggers in the first
    # few turns, demonstrating the generic trigger system in action.
    final_state, logger = run_match(
        max_turns=50, seed=2, verbose=True,
        p1_element="air", p2_element="air",
        debug_validate=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG")
    print("=" * 80)
    logger.print_logs()

    logger.print_summary()

    print("\n" + "=" * 80)
    print("FINAL BOARD STATE")
    print("=" * 80)
    print(f"Turn: {final_state.turn}")
    print(f"Winner: {final_state.winner}")
    print(f"\nP1 ({final_state.p1_avatar.card.name}):")
    print(f"  Life: {final_state.p1_avatar.life}/{final_state.p1_avatar.max_life}")
    print(f"  Hand: {len(final_state.p1_zones.hand)} cards")
    print(f"  Graveyard: {len(final_state.p1_zones.graveyard)} cards")
    print(f"\nP2 ({final_state.p2_avatar.card.name}):")
    print(f"  Life: {final_state.p2_avatar.life}/{final_state.p2_avatar.max_life}")
    print(f"  Hand: {len(final_state.p2_zones.hand)} cards")
    print(f"  Graveyard: {len(final_state.p2_zones.graveyard)} cards")

    print("\nBoard:")
    sites_p1 = sum(1 for sq in final_state.board.squares.values() if sq and sq.owner == "p1")
    sites_p2 = sum(1 for sq in final_state.board.squares.values() if sq and sq.owner == "p2")
    print(f"  P1 sites: {sites_p1}")
    print(f"  P2 sites: {sites_p2}")

    total_minions_p1 = 0
    total_minions_p2 = 0
    for sq in final_state.board.squares.values():
        if sq:
            for unit_id in sq.units_on_surface:
                unit = final_state.get_card(unit_id)
                if unit and unit.owner == "p1":
                    total_minions_p1 += 1
                elif unit and unit.owner == "p2":
                    total_minions_p2 += 1

    print(f"  P1 minions on board: {total_minions_p1}")
    print(f"  P2 minions on board: {total_minions_p2}")
    print("=" * 80)


if __name__ == "__main__":
    main()

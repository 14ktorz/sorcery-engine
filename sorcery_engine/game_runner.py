"""
Sorcery: Contested Realm - Game Runner
Pipeline-oriented orchestration only:
enumerate -> choose -> execute -> resolve state effects -> validate (debug)
"""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from action_enumeration import enumerate_legal_actions_with_pass, enumerate_reactive_actions
from action_types import Action, ActionType, make_move_and_attack_action
from actions import advance_phase
from bot_strategy import choose_action as choose_bot_action, choose_reactive_action
from implemented_cards_loader import create_implemented_deck
from decision_engine import (
    execute_action,
    resolve_state_based_effects,
    validate_state_debug,
)
from execution_mode import ExecutionMode
from location_helpers import get_card_location
from models import GameState, Location, Phase, Position, Region
from renderer import render_frame
from setup import create_initial_game_state

# Map action type to enumerator name (for ENUMERATOR BUG debug logs)
ACTION_TYPE_TO_ENUMERATOR = {
    "play_site": "_enumerate_play_site_actions",
    "move_and_attack": "_enumerate_move_and_attack_actions",
    "cast_minion": "_enumerate_cast_minion_actions",
    "cast_magic": "_enumerate_cast_magic_actions",
    "cast_artifact": "_enumerate_cast_artifact_actions",
    "use_ranged": "_enumerate_use_ranged_actions",
    "defend": "enumerate_defend_actions",
    "intercept": "enumerate_intercept_actions",
    "choose_draw_source": "_enumerate_choose_draw_source_actions",
    "activate_ability": "_enumerate_activate_ability_actions",
    "pass": "enumerate_legal_actions_with_pass (pass)",
    # Legacy (no longer enumerated, kept for backward compat)
    "attack_site": "_enumerate_attack_site_actions",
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


def print_board_snapshot(state: GameState) -> None:
    """Print a compact ASCII representation of the current board state."""
    CELL_W = 13  # content width per cell (not counting border)

    def abbrev(name: str, max_len: int) -> str:
        words = name.split()
        if len(words) == 1:
            return name[:max_len]
        short = "".join(w[0].upper() for w in words)
        return (short if len(short) <= max_len else short[:max_len])

    def cell_lines(sq) -> tuple[str, str]:
        if sq is None:
            return ("·" * CELL_W, " " * CELL_W)
        owner = "1" if sq.owner == "p1" else "2"
        site_label = f"[{owner}]{sq.site.name}"[:CELL_W].ljust(CELL_W)

        parts: list[str] = []
        for uid in sq.units_on_surface:
            c = state.get_card(uid)
            if c:
                tag = abbrev(c.name, 3)
                tag += "~" if c.summoning_sick else " "
                tag += "1" if c.owner == "p1" else "2"
                parts.append(tag)
        for uid in sq.units_underground:
            c = state.get_card(uid)
            if c:
                tag = abbrev(c.name, 3) + "v"
                tag += "1" if c.owner == "p1" else "2"
                parts.append(tag)
        for uid in sq.units_underwater:
            c = state.get_card(uid)
            if c:
                tag = abbrev(c.name, 3) + "w"
                tag += "1" if c.owner == "p1" else "2"
                parts.append(tag)
        for aid in sq.artifacts_on_surface:
            c = state.get_card(aid)
            if c:
                parts.append(f"({abbrev(c.name, 3)})")
        units_label = " ".join(parts)[:CELL_W].ljust(CELL_W)
        return site_label, units_label

    p1 = state.p1_avatar
    p2 = state.p2_avatar
    p1_door = " [DOOR]" if p1.at_deaths_door else ""
    p2_door = " [DOOR]" if p2.at_deaths_door else ""
    p1z = state.p1_zones
    p2z = state.p2_zones
    p1_mana = state.p1_mana
    p2_mana = state.p2_mana
    header = (
        f"Turn {state.turn:>2} | "
        f"P1: {p1.card.name} hp{p1.life}{p1_door}  vs  "
        f"P2: {p2.card.name} hp{p2.life}{p2_door}"
    )
    zone_info = (
        f"P1: hand={len(p1z.hand)} spells={len(p1z.spellbook)} atlas={len(p1z.atlas)} mana={p1_mana} | "
        f"P2: hand={len(p2z.hand)} spells={len(p2z.spellbook)} atlas={len(p2z.atlas)} mana={p2_mana}"
    )
    width = 5 * (CELL_W + 1) + 5
    sep = "-" * width
    print(f"\n{sep}")
    print(header)
    print(zone_info)
    print(sep)
    print("     " + "".join(f"  x={x:<2}       " for x in range(5)))
    for y in range(3, -1, -1):
        row1 = f"y={y} |"
        row2 = "    |"
        for x in range(5):
            l1, l2 = cell_lines(state.board.get_square(Position(x, y)))
            row1 += l1 + "|"
            row2 += l2 + "|"
        print(row1)
        print(row2)
    print(sep)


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

    if action_type == "move_and_attack":
        mover = _resolve_card_name(state, action.source_id)
        meta = action.metadata or {}
        move_to = meta.get("move_to")
        attack_type = meta.get("attack_type")
        parts = []
        if move_to is not None:
            parts.append(f"moves -> {move_to}")
        if attack_type == "unit":
            target = _resolve_card_name(state, meta.get("attack_target_id"))
            parts.append(f"attacks {target}")
        elif attack_type == "site":
            parts.append(f"attacks site at {meta.get('attack_target_position')}")
        return f"{mover} " + ", ".join(parts) if parts else f"{mover} (no-op)"

    if action_type in {"attack_unit", "attack_avatar"}:
        attacker = _resolve_card_name(state, action.source_id)
        defender = _resolve_card_name(state, action.target_id)
        return f"{attacker} -> {defender}"

    if action_type == "attack_site":
        attacker = _resolve_card_name(state, action.source_id)
        return f"{attacker} -> site at {action.target_position}"

    if action_type == "cast_minion" and action.source_card is not None:
        target_region = action.metadata.get("target_region", Region.SURFACE.value)
        return f"{action.source_card.name} at {action.target_position} ({target_region})"

    if action_type == "cast_magic" and action.source_card is not None:
        caster = _resolve_card_name(state, action.source_id)
        if action.target_id:
            target = _resolve_card_name(state, action.target_id)
            return f"{action.source_card.name} by {caster} -> {target}"
        return f"{action.source_card.name} by {caster}"

    if action_type == "use_ranged":
        shooter = _resolve_card_name(state, action.source_id)
        direction = action.metadata.get("direction")
        hit_target_id = action.metadata.get("hit_target_id")
        if hit_target_id:
            target = _resolve_card_name(state, hit_target_id)
            return f"{shooter} shoots {direction} -> {target}"
        return f"{shooter} shoots {direction}"

    if action_type == "activate_ability":
        source = _resolve_card_name(state, action.source_id)
        ability_id = (action.metadata or {}).get("ability_id", "?")
        return f"{source} activates '{ability_id}'"

    return str(action)


def _resolve_reactive_window(
    state: GameState,
    incoming_action: Action,
    logger: GameLogger,
    debug_validate: bool,
) -> tuple[GameState, Action]:
    opponent = "p2" if incoming_action.player == "p1" else "p1"

    context: dict = {"incoming_action": incoming_action}
    if incoming_action.type == ActionType.MOVE_AND_ATTACK:
        meta = incoming_action.metadata or {}
        attack_type = meta.get("attack_type")
        move_to = meta.get("move_to")
        attack_target_id = meta.get("attack_target_id")
        attack_target_position = meta.get("attack_target_position")
        if attack_type is not None:
            # Has an attack component — build attack_location context
            attack_location = None
            if attack_type == "unit" and attack_target_id is not None:
                attack_location = get_card_location(state, attack_target_id)
            elif attack_type == "site" and attack_target_position is not None:
                attack_location = Location(attack_target_position, Region.SURFACE)
            if attack_location is None and incoming_action.source_id is not None:
                attack_location = get_card_location(state, incoming_action.source_id)
            if attack_location is None:
                return state, incoming_action
            context["attack_location"] = attack_location
        elif move_to is not None:
            # Move-only — build moving_unit_id context for intercept
            if incoming_action.source_id is None:
                return state, incoming_action
            context["moving_unit_id"] = incoming_action.source_id
        else:
            return state, incoming_action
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

    if incoming_action.type == ActionType.MOVE_AND_ATTACK and reactive_choice.type == ActionType.DEFEND:
        meta = incoming_action.metadata or {}
        if meta.get("attack_type") is not None:
            remove_original = bool(
                reactive_choice.metadata.get(
                    "remove_original_target",
                    reactive_choice.metadata.get("keep_original_target", False),
                )
            )
            if remove_original and reactive_choice.source_id:
                incoming_action = make_move_and_attack_action(
                    player=incoming_action.player,
                    unit_id=incoming_action.source_id,
                    move_to=meta.get("move_to"),
                    attack_type="unit",
                    attack_target_id=reactive_choice.source_id,
                )

    return new_state, incoming_action


def execute_bot_action(
    state: GameState, logger: GameLogger, debug_validate: bool = True
) -> tuple[GameState, bool, Optional[Action]]:
    """
    Execute exactly one decision pipeline step.

    Returns:
        (new_state, should_end_main_phase, executed_action)
    """
    player = state.active_player
    legal_actions = enumerate_legal_actions_with_pass(state, player)
    action = choose_bot_action(state, legal_actions)
    if action not in legal_actions:
        logger.log(state, "ERROR", "Bot selected a non-enumerated action", False)
        return state, True, None

    state_for_action = state
    action_to_execute = action
    if action.type == ActionType.MOVE_AND_ATTACK and (action.metadata or {}).get("attack_type") is not None:
        state_for_action, action_to_execute = _resolve_reactive_window(
            state_for_action, action_to_execute, logger, debug_validate
        )

    # If the defend redirect created a new action object, the original legal_actions
    # list can't be used for canonical validation (post-defend state has changed).
    # Trust the redirect — it was produced by valid game-rule defend logic.
    canonical = legal_actions if action_to_execute is action else [action_to_execute]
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
        return state_for_action, True, None

    new_state = resolve_state_based_effects(new_state)
    if debug_validate:
        _validate_state_or_raise(new_state, logger)

    meta_executed = action_to_execute.metadata or {}
    if (
        action_to_execute.type == ActionType.MOVE_AND_ATTACK
        and meta_executed.get("move_to") is not None
        and meta_executed.get("attack_type") is None
    ):
        new_state, _ = _resolve_reactive_window(
            new_state, action_to_execute, logger, debug_validate
        )

    should_end_main = state.phase == Phase.MAIN and action.type == ActionType.PASS
    return new_state, should_end_main, action_to_execute


def _force_cards_into_hand(state: GameState, player: str, card_names: list[str]) -> GameState:
    """
    Move specific cards by name from a player's spellbook/atlas into their hand.
    If the card is already in the hand nothing changes.
    Missing names (not in any zone) are printed as warnings and skipped.
    """
    zones = state.p1_zones if player == "p1" else state.p2_zones
    for name in card_names:
        # Already in hand — nothing to do.
        if any(c.name == name for c in zones.hand):
            continue
        # Search spellbook first, then atlas.
        found = None
        for deck in (zones.spellbook, zones.atlas):
            for card in deck:
                if card.name == name:
                    found = (deck, card)
                    break
            if found:
                break
        if found is None:
            print(f"[force_hand] Warning: '{name}' not found in {player}'s deck — skipped.")
            continue
        deck, card = found
        deck.remove(card)
        zones.hand.append(card)
        print(f"[force_hand] Moved '{name}' to {player}'s starting hand.")
    return state


def run_match(
    max_turns: int = 100,
    seed: int = 42,
    verbose: bool = True,
    p1_element: Literal["fire", "water", "air", "earth"] = "fire",
    p2_element: Literal["fire", "water", "air", "earth"] = "water",
    debug_validate: bool = True,
    p1_force_hand: list[str] | None = None,
    p2_force_hand: list[str] | None = None,
    show_renderer: bool = False,
    p1_avatar: str | None = None,
    p2_avatar: str | None = None,
) -> tuple[GameState, GameLogger]:
    """
    Run a complete match between two bots using real cards.

    p1_force_hand / p2_force_hand: optional lists of card names that will be
    guaranteed to appear in the respective player's starting hand (pulled from
    their spellbook or atlas before the game starts).  Useful for testing
    specific cards without relying on draw luck.

    Example::
        run_match(p1_force_hand=["Vile Imp", "Arc Lightning"])
    """
    p1_avatar_card, p1_life, p1_atlas, p1_spellbook = create_implemented_deck(
        p1_element, "p1", seed=seed, avatar_name=p1_avatar
    )
    p2_avatar_card, p2_life, p2_atlas, p2_spellbook = create_implemented_deck(
        p2_element, "p2", seed=seed + 1, avatar_name=p2_avatar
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

    if p1_force_hand:
        state = _force_cards_into_hand(state, "p1", p1_force_hand)
    if p2_force_hand:
        state = _force_cards_into_hand(state, "p2", p2_force_hand)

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
    last_action: Optional[Action] = None

    while not state.is_game_over() and state.turn <= max_turns:
        if state.phase == Phase.START:
            state, _, last_action = execute_bot_action(state, logger, debug_validate=debug_validate)
            logger.log(state, "start_phase", "Resolved START action", True)
            if debug_validate:
                _validate_state_or_raise(state, logger)

        elif state.phase == Phase.MAIN:
            safety = 0
            while state.phase == Phase.MAIN and not state.is_game_over() and safety < 40:
                state, should_end_main, last_action = execute_bot_action(
                    state, logger, debug_validate=debug_validate
                )
                if show_renderer:
                    print(render_frame(state, last_action))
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
            if not show_renderer:
                print_board_snapshot(state)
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
    # Ensure Unicode box-drawing characters render correctly on Windows terminals
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("=" * 80)
    print("SORCERY: CONTESTED REALM - BOT VS BOT MATCH")
    print("=" * 80)
    print()

    # Match 1: Necromancer (air) vs Water: Novice Necromancer genesis, Croaking Swamp genesis.
    final_state, logger = run_match(
        max_turns=50, seed=1, verbose=True,
        p1_element="air", p2_element="water",
        p1_avatar="Necromancer",
        p1_force_hand=["Novice Necromancer", "Apprentice Wizard", "Arc Lightning", "Power of Flight"],
        p2_force_hand=["Croaking Swamp", "Sir Gaheris", "All-terrain Vestments"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG")
    print("=" * 80)
    logger.print_logs()

    logger.print_summary()

    # Match 2: Earth vs Fire: Thankless Squire (3 Lances, Immobile).
    print("\n" + "=" * 80)
    print("MATCH 2: Earth vs Fire — Thankless Squire")
    print("=" * 80 + "\n")

    final_state2, logger2 = run_match(
        max_turns=50, seed=2, verbose=True,
        p1_element="earth", p2_element="fire",
        p1_force_hand=["Thankless Squire"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG (Match 2)")
    print("=" * 80)
    logger2.print_logs()

    logger2.print_summary()

    # Match 3: Air vs Earth — All-terrain Vestments (Burrowing/Submerge/Voidwalk bearer).
    print("\n" + "=" * 80)
    print("MATCH 3: Air vs Earth — All-terrain Vestments")
    print("=" * 80 + "\n")

    final_state3, logger3 = run_match(
        max_turns=50, seed=3, verbose=True,
        p1_element="air", p2_element="earth",
        p1_force_hand=["All-terrain Vestments"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG (Match 3)")
    print("=" * 80)
    logger3.print_logs()

    logger3.print_summary()

    # Match 4: Earth vs Earth — Humble Village (Genesis -> Foot Soldier token).
    print("\n" + "=" * 80)
    print("MATCH 4: Earth vs Earth — Humble Village")
    print("=" * 80 + "\n")

    final_state4, logger4 = run_match(
        max_turns=50, seed=4, verbose=True,
        p1_element="earth", p2_element="earth",
        p1_force_hand=["Humble Village"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG (Match 4)")
    print("=" * 80)
    logger4.print_logs()

    logger4.print_summary()

    # Match 5: Fire vs Water — Gift of the Serpent (Lethal this turn + draw spell).
    print("\n" + "=" * 80)
    print("MATCH 5: Fire vs Water — Gift of the Serpent")
    print("=" * 80 + "\n")

    final_state5, logger5 = run_match(
        max_turns=50, seed=5, verbose=True,
        p1_element="fire", p2_element="water",
        p1_force_hand=["Gift of the Serpent"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG (Match 5)")
    print("=" * 80)
    logger5.print_logs()

    logger5.print_summary()

    # Match 6: Earth vs Fire — Overpower + Gift of the Wolf (+2 power this turn).
    print("\n" + "=" * 80)
    print("MATCH 6: Earth vs Fire — Overpower + Gift of the Wolf")
    print("=" * 80 + "\n")

    final_state6, logger6 = run_match(
        max_turns=50, seed=6, verbose=True,
        p1_element="earth", p2_element="fire",
        p1_force_hand=["Overpower", "Gift of the Wolf"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG (Match 6)")
    print("=" * 80)
    logger6.print_logs()

    logger6.print_summary()

    # Match 7: Air vs Earth — Vampire cards (lifelink: strike damage heals you).
    print("\n" + "=" * 80)
    print("MATCH 7: Air vs Earth — Vampire Lifelink")
    print("=" * 80 + "\n")

    final_state7, logger7 = run_match(
        max_turns=50, seed=1, verbose=True,
        p1_element="air", p2_element="earth",
        p1_force_hand=["Blood Ravens", "Daperyll Vampire"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG (Match 7)")
    print("=" * 80)
    logger7.print_logs()

    logger7.print_summary()

    # Match 8: Fire vs Earth — Vile Imp (Genesis → May deal 2 damage to target adjacent unit).
    print("\n" + "=" * 80)
    print("MATCH 8: Fire vs Earth — Vile Imp")
    print("=" * 80 + "\n")

    final_state8, logger8 = run_match(
        max_turns=50, seed=8, verbose=True,
        p1_element="fire", p2_element="earth",
        p1_force_hand=["Vile Imp"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG (Match 8)")
    print("=" * 80)
    logger8.print_logs()

    logger8.print_summary()

    # Match 9: Fire vs Earth — Bane Widow (Genesis → May kill target minion here).
    print("\n" + "=" * 80)
    print("MATCH 9: Fire vs Earth — Bane Widow")
    print("=" * 80 + "\n")

    final_state9, logger9 = run_match(
        max_turns=50, seed=9, verbose=True,
        p1_element="fire", p2_element="earth",
        p1_force_hand=["Bane Widow"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG (Match 9)")
    print("=" * 80)
    logger9.print_logs()

    logger9.print_summary()

    # Match 10: Earth vs Fire — Wraetannis Titan (Genesis → Strike each enemy here).
    print("\n" + "=" * 80)
    print("MATCH 10: Earth vs Fire — Wraetannis Titan")
    print("=" * 80 + "\n")

    final_state10, logger10 = run_match(
        max_turns=50, seed=44, verbose=True,
        p1_element="earth", p2_element="fire",
        p1_force_hand=["Wraetannis Titan"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG (Match 10)")
    print("=" * 80)
    logger10.print_logs()

    logger10.print_summary()

    # Match 11: Water vs Fire — Helpful Hob (Genesis → Untap an adjacent ally).
    print("\n" + "=" * 80)
    print("MATCH 11: Water vs Fire — Helpful Hob")
    print("=" * 80 + "\n")

    final_state11, logger11 = run_match(
        max_turns=50, seed=11, verbose=True,
        p1_element="water", p2_element="fire",
        p1_force_hand=["Helpful Hob"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG (Match 11)")
    print("=" * 80)
    logger11.print_logs()

    logger11.print_summary()

    # ── Match 12: Fail-not Bow (ranged artifact) ──
    final_state12, logger12 = run_match(
        max_turns=50, seed=12, verbose=True,
        p1_element="air", p2_element="earth",
        p1_force_hand=["Fail-not Bow"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG (Match 12)")
    print("=" * 80)
    logger12.print_logs()

    logger12.print_summary()

    # ── Match 13: Abaddon Succubus (lure adjacent enemy minion) ──
    print("\n" + "=" * 80)
    print("MATCH 13: Water vs Earth — Abaddon Succubus")
    print("=" * 80 + "\n")

    final_state13, logger13 = run_match(
        max_turns=50, seed=1, verbose=True,
        p1_element="water", p2_element="earth",
        p1_force_hand=["Abaddon Succubus"],
        debug_validate=True,
        show_renderer=True,
    )

    print("\n" + "=" * 80)
    print("GAME LOG (Match 13)")
    print("=" * 80)
    logger13.print_logs()

    logger13.print_summary()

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

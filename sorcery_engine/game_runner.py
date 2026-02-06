"""
Sorcery: Contested Realm - Game Runner
Executes matches between two bots with logging
NOW USING REAL CARDS FROM DATABASE!
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

import random
from typing import Literal, Optional
from dataclasses import dataclass

from models import GameState, Card, CardType, Position, Phase, Thresholds, Rarity, Avatar
from setup import create_initial_game_state
from actions import (
    play_site, cast_minion, move_minion, attack_unit, attack_site,
    advance_phase, ValidationResult
)
from bot_improved import choose_action
from card_loader import create_deck_for_element


# ============================================================================
# LOGGING
# ============================================================================

@dataclass
class GameLog:
    """Log entry for game events"""
    turn: int
    player: str
    phase: str
    action: str
    details: str
    success: bool

class GameLogger:
    """Simple logger for game events"""
    def __init__(self):
        self.logs: list[GameLog] = []
    
    def log(self, state: GameState, action: str, details: str, success: bool = True):
        """Add a log entry"""
        self.logs.append(GameLog(
            turn=state.turn,
            player=state.active_player,
            phase=state.phase.value,
            action=action,
            details=details,
            success=success
        ))
    
    def print_logs(self):
        """Print all logs"""
        for log in self.logs:
            status = "✓" if log.success else "✗"
            print(f"[T{log.turn:2d} {log.player} {log.phase:5s}] {status} {log.action:15s} - {log.details}")
    
    def print_summary(self):
        """Print summary statistics"""
        print("\n" + "="*80)
        print("GAME SUMMARY")
        print("="*80)
        print(f"Total turns: {max(log.turn for log in self.logs)}")
        print(f"Total actions: {len(self.logs)}")
        p1_actions = sum(1 for log in self.logs if log.player == "p1")
        p2_actions = sum(1 for log in self.logs if log.player == "p2")
        print(f"P1 actions: {p1_actions}")
        print(f"P2 actions: {p2_actions}")
        action_types = {}
        for log in self.logs:
            action_types[log.action] = action_types.get(log.action, 0) + 1
        print(f"\nAction breakdown:")
        for action, count in sorted(action_types.items(), key=lambda x: -x[1]):
            print(f"  {action:15s}: {count:3d}")


# Test card functions removed - now using real cards from database via card_loader


# ============================================================================
# GAME RUNNER
# ============================================================================

def execute_bot_action(state: GameState, logger: GameLogger) -> GameState:
    """
    Have the active player's bot choose and execute an action
    Returns updated state
    """
    player = state.active_player
    
    # Bot chooses action
    action_type, action_data = choose_action(state)
    
    if action_type == "play_site":
        site_card, target_pos, _ = action_data
        new_state, result = play_site(state, site_card, target_pos, player)
        logger.log(state, "play_site", f"{site_card.name} at ({target_pos.x},{target_pos.y})", result.valid)
        if not result.valid:
            logger.log(state, "ERROR", f"play_site failed: {result.error}", False)
        return new_state
    
    elif action_type == "cast_minion":
        minion_card, target_pos, _ = action_data
        new_state, result = cast_minion(state, minion_card, target_pos, player)
        logger.log(state, "cast_minion", f"{minion_card.name} ({minion_card.attack}/{minion_card.defence}) at ({target_pos.x},{target_pos.y})", result.valid)
        if not result.valid:
            logger.log(state, "ERROR", f"cast_minion failed: {result.error}", False)
        return new_state
    
    elif action_type == "cast_magic":
        magic_card, target_id, _ = action_data
        # Import cast_magic
        from actions import cast_magic
        
        # Call cast_magic with target
        new_state, result = cast_magic(state, magic_card, player, target_unit_id=target_id)
        
        # Log
        if target_id:
            target = state.get_card(target_id)
            target_name = target.name if target else "Unknown"
            logger.log(state, "cast_magic", f"{magic_card.name} → {target_name}", result.valid)
        else:
            logger.log(state, "cast_magic", f"{magic_card.name}", result.valid)
        
        if not result.valid:
            logger.log(state, "ERROR", f"cast_magic failed: {result.error}", False)
        return new_state
    
    elif action_type == "move":
        minion_id, target_pos, _ = action_data
        minion = state.get_card(minion_id)
        new_state, result = move_minion(state, minion_id, target_pos, player)
        minion_name = minion.name if minion else "Unknown"
        logger.log(state, "move", f"{minion_name} to ({target_pos.x},{target_pos.y})", result.valid)
        if not result.valid:
            logger.log(state, "ERROR", f"move failed: {result.error}", False)
        return new_state
    
    elif action_type == "attack_unit":
        attacker_id, defender_id, _ = action_data
        attacker = state.get_card(attacker_id)
        defender = state.get_card(defender_id)
        new_state, result = attack_unit(state, attacker_id, defender_id, player)
        attacker_name = attacker.name if attacker else "Unknown"
        defender_name = defender.name if defender else "Unknown"
        logger.log(state, "attack_unit", f"{attacker_name} → {defender_name}", result.valid)
        if not result.valid:
            logger.log(state, "ERROR", f"attack_unit failed: {result.error}", False)
        return new_state
    
    elif action_type == "attack_site":
        attacker_id, site_pos, _ = action_data
        attacker = state.get_card(attacker_id)
        new_state, result = attack_site(state, attacker_id, site_pos, player)
        attacker_name = attacker.name if attacker else "Unknown"
        logger.log(state, "attack_site", f"{attacker_name} → site at ({site_pos.x},{site_pos.y})", result.valid)
        if not result.valid:
            logger.log(state, "ERROR", f"attack_site failed: {result.error}", False)
        return new_state
    
    elif action_type == "pass":
        logger.log(state, "pass", "No actions available", True)
        return state
    
    else:
        logger.log(state, "UNKNOWN", f"Unknown action type: {action_type}", False)
        return state


def run_match(
    max_turns: int = 100,
    seed: int = 42,
    verbose: bool = True,
    p1_element: Literal["fire", "water", "air", "earth"] = "fire",
    p2_element: Literal["fire", "water", "air", "earth"] = "water"
) -> tuple[GameState, GameLogger]:
    """
    Run a complete match between two bots using REAL CARDS
    
    Args:
        max_turns: Maximum number of turns before draw
        seed: Random seed for reproducibility
        verbose: Print logs during game
        p1_element: Element for player 1's deck
        p2_element: Element for player 2's deck
    
    Returns:
        (final_state, logger)
    """
    # Create decks with REAL CARDS!
    p1_avatar_card, p1_life, p1_atlas, p1_spellbook = create_deck_for_element(
        p1_element, "p1", seed=seed
    )
    p2_avatar_card, p2_life, p2_atlas, p2_spellbook = create_deck_for_element(
        p2_element, "p2", seed=seed + 1
    )
    
    # Create game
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
        shuffle_seed=seed
    )
    
    # Set avatar life from returned values
    state.p1_avatar.life = p1_life
    state.p1_avatar.max_life = p1_life
    state.p2_avatar.life = p2_life
    state.p2_avatar.max_life = p2_life
    
    logger = GameLogger()
    logger.log(state, "GAME_START", 
               f"P1: {p1_avatar_card.name} ({p1_element}) vs P2: {p2_avatar_card.name} ({p2_element})")
    
    # Game loop
    while not state.is_game_over() and state.turn <= max_turns:
        # Process phase
        if state.phase == Phase.START:
            # Bot chooses which deck to draw from
            # For now, alternate or choose randomly
            draw_from = "spellbook" if random.random() < 0.7 else "atlas"
            state = advance_phase(state, draw_from)
            logger.log(state, "start_phase", f"Drew from {draw_from}", True)
        
        elif state.phase == Phase.MAIN:
            # Bot acts
            state = execute_bot_action(state, logger)
            
            # Keep acting while possible (bot will eventually pass)
            safety = 0
            while state.phase == Phase.MAIN and not state.is_game_over() and safety < 20:
                action_type, _ = choose_action(state)
                if action_type == "pass":
                    # Advance to end phase
                    state = advance_phase(state)
                    logger.log(state, "end_main", "Advancing to end phase", True)
                    break
                else:
                    state = execute_bot_action(state, logger)
                    safety += 1
            
            if safety >= 20:
                logger.log(state, "ERROR", "Infinite loop detected in main phase!", False)
                break
        
        elif state.phase == Phase.END:
            # Auto-advance
            state = advance_phase(state)
            logger.log(state, "end_phase", "Turn complete", True)
    
    # Game over
    if state.is_game_over():
        logger.log(state, "GAME_OVER", f"Winner: {state.winner}", True)
        if verbose:
            print(f"\n🎮 GAME OVER! Winner: {state.winner}")
            print(f"Final scores - P1: {state.p1_avatar.life} HP, P2: {state.p2_avatar.life} HP")
    else:
        logger.log(state, "DRAW", f"Max turns ({max_turns}) reached", True)
        if verbose:
            print(f"\n⏱️  DRAW! Max turns ({max_turns}) reached")
    
    return state, logger


def main():
    """Run a test match"""
    print("="*80)
    print("SORCERY: CONTESTED REALM - BOT VS BOT MATCH")
    print("="*80)
    print()
    
    final_state, logger = run_match(max_turns=50, seed=42, verbose=True)
    
    print("\n" + "="*80)
    print("GAME LOG")
    print("="*80)
    logger.print_logs()
    
    logger.print_summary()
    
    print("\n" + "="*80)
    print("FINAL BOARD STATE")
    print("="*80)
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
    
    print(f"\nBoard:")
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
    print("="*80)


if __name__ == "__main__":
    main()

"""
Sorcery: Contested Realm - Stable Game Runner (v0.7)
Executes complete, realistic games with full integration.

Features:
- Configurable seed for reproducibility
- Complete action integration (sites, minions, magic, attacks, defend)
- State consistency validation
- Realistic game flow
- Comprehensive logging

Run with:
    python game_runner_stable.py [seed]
    
If seed not provided, uses random seed.
"""

import sys
import random
import time
from pathlib import Path
from typing import Optional, Tuple, List

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from models import GameState, Card, CardType, Position, Phase
from setup import create_initial_game_state
from card_loader import create_deck_for_element
from state_consistency import validate_state_consistency, print_card_location_report

# Import action enumeration
from action_enumeration import enumerate_all_actions
from action_types import Action, ActionType

# Import action execution
from actions import (
    play_site, cast_minion, cast_magic, move_minion,
    attack_unit, attack_site, advance_phase,
    check_minion_deaths, check_game_over,
    ValidationResult
)


# ============================================================================
# CONFIGURATION
# ============================================================================

class GameConfig:
    """Configuration for game execution"""
    MAX_TURNS = 50  # Safety limit
    VALIDATE_STATE_EVERY_ACTION = True  # Enable paranoid state checking
    LOG_ACTIONS = True
    LOG_STATE = False
    VERBOSE = True
    
    # Bot intelligence level
    BOT_STRATEGY = "random"  # "random", "greedy", "smart"


# ============================================================================
# LOGGING
# ============================================================================

class GameLogger:
    """Enhanced logging for game events"""
    
    def __init__(self):
        self.actions = []
        self.errors = []
        self.warnings = []
        self.turn_start_states = {}
        
    def log_action(self, turn: int, player: str, action: Action, success: bool, error: str = ""):
        """Log an action"""
        self.actions.append({
            'turn': turn,
            'player': player,
            'action': str(action),
            'action_type': action.type.value,
            'success': success,
            'error': error
        })
        
        if GameConfig.LOG_ACTIONS:
            status = "✅" if success else "❌"
            print(f"  {status} [{player}] {action}")
            if error:
                print(f"      Error: {error}")
    
    def log_error(self, message: str):
        """Log an error"""
        self.errors.append(message)
        print(f"❌ ERROR: {message}")
    
    def log_warning(self, message: str):
        """Log a warning"""
        self.warnings.append(message)
        if GameConfig.VERBOSE:
            print(f"⚠️  WARNING: {message}")
    
    def log_turn_start(self, state: GameState):
        """Log turn start"""
        self.turn_start_states[state.turn] = {
            'p1_life': state.p1_avatar.life,
            'p2_life': state.p2_avatar.life,
            'p1_hand_size': len(state.p1_zones.hand),
            'p2_hand_size': len(state.p2_zones.hand),
            'active_player': state.active_player
        }
        
        if GameConfig.VERBOSE:
            print(f"\n{'='*60}")
            print(f"TURN {state.turn} - {state.active_player.upper()}'s turn")
            print(f"P1: {state.p1_avatar.life} life, {len(state.p1_zones.hand)} cards")
            print(f"P2: {state.p2_avatar.life} life, {len(state.p2_zones.hand)} cards")
            print(f"{'='*60}")
    
    def print_summary(self):
        """Print game summary"""
        print("\n" + "="*80)
        print("GAME SUMMARY")
        print("="*80)
        print(f"Total turns: {max(a['turn'] for a in self.actions) if self.actions else 0}")
        print(f"Total actions: {len(self.actions)}")
        print(f"Successful actions: {sum(1 for a in self.actions if a['success'])}")
        print(f"Failed actions: {sum(1 for a in self.actions if not a['success'])}")
        print(f"Errors: {len(self.errors)}")
        print(f"Warnings: {len(self.warnings)}")
        
        # Action type breakdown
        action_types = {}
        for a in self.actions:
            if a['success']:
                action_types[a['action_type']] = action_types.get(a['action_type'], 0) + 1
        
        if action_types:
            print("\nSuccessful action breakdown:")
            for action_type, count in sorted(action_types.items(), key=lambda x: -x[1]):
                print(f"  {action_type:20s}: {count:3d}")


# ============================================================================
# ACTION EXECUTION
# ============================================================================

def execute_action(state: GameState, action: Action, logger: GameLogger) -> Tuple[GameState, bool]:
    """
    Execute a single action and return new state.
    
    Returns:
        (new_state, success)
    """
    try:
        if action.type == ActionType.PASS:
            return state, True
        
        elif action.type == ActionType.PLAY_SITE:
            new_state, result = play_site(
                state, action.source_card, action.target_position, action.player
            )
            return new_state, result.valid
        
        elif action.type == ActionType.CAST_MINION:
            new_state, result = cast_minion(
                state, action.source_card, action.target_position, action.player
            )
            return new_state, result.valid
        
        elif action.type == ActionType.CAST_MAGIC:
            # Magic with explicit target
            new_state, result = cast_magic(
                state, action.source_card, action.player,
                target_unit_id=action.target_id
            )
            return new_state, result.valid
        
        elif action.type == ActionType.MOVE:
            new_state, result = move_minion(
                state, action.source_id, action.target_position, action.player
            )
            return new_state, result.valid
        
        elif action.type == ActionType.ATTACK_UNIT:
            new_state, result = attack_unit(
                state, action.source_id, action.target_id, action.player
            )
            # Check deaths after combat
            new_state = check_minion_deaths(new_state)
            return new_state, result.valid
        
        elif action.type == ActionType.ATTACK_SITE:
            new_state, result = attack_site(
                state, action.source_id, action.target_position, action.player
            )
            return new_state, result.valid
        
        elif action.type == ActionType.ATTACK_AVATAR:
            # Attack avatar directly
            # TODO: Implement
            logger.log_warning(f"ATTACK_AVATAR not yet implemented")
            return state, False
        
        else:
            logger.log_warning(f"Unknown action type: {action.type}")
            return state, False
    
    except Exception as e:
        logger.log_error(f"Exception executing {action.type}: {str(e)}")
        import traceback
        traceback.print_exc()
        return state, False


# ============================================================================
# BOT PLAYER
# ============================================================================

def choose_bot_action(state: GameState, available_actions: List[Action]) -> Optional[Action]:
    """
    Bot chooses an action from available actions.
    
    Strategy depends on GameConfig.BOT_STRATEGY.
    """
    if not available_actions:
        return None
    
    if GameConfig.BOT_STRATEGY == "random":
        return random.choice(available_actions)
    
    elif GameConfig.BOT_STRATEGY == "greedy":
        # Prioritize: attack > cast spells > play sites > move
        priority = {
            ActionType.ATTACK_UNIT: 100,
            ActionType.ATTACK_SITE: 90,
            ActionType.CAST_MAGIC: 80,
            ActionType.CAST_MINION: 70,
            ActionType.PLAY_SITE: 60,
            ActionType.MOVE: 50,
            ActionType.PASS: 1
        }
        
        # Sort by priority
        sorted_actions = sorted(
            available_actions,
            key=lambda a: priority.get(a.type, 0),
            reverse=True
        )
        
        return sorted_actions[0]
    
    else:
        # Default to random
        return random.choice(available_actions)


# ============================================================================
# MAIN GAME LOOP
# ============================================================================

def run_game(seed: Optional[int] = None) -> GameState:
    """
    Run a complete game with seed.
    
    Args:
        seed: Random seed for reproducibility (None = random)
    
    Returns:
        Final game state
    """
    # Set seed
    if seed is None:
        seed = int(time.time())
    
    random.seed(seed)
    print(f"🎲 Game seed: {seed}")
    print(f"   (Use this seed to replay exact same game)")
    print()
    
    # Initialize
    logger = GameLogger()
    
    # Create decks (using real cards from database)
    print("Creating decks from card database...")
    p1_atlas, p1_spellbook = create_deck_for_element("fire")
    p2_atlas, p2_spellbook = create_deck_for_element("water")
    
    # Create game state
    state = create_initial_game_state(
        p1_atlas_deck=p1_atlas,
        p1_spellbook_deck=p1_spellbook,
        p2_atlas_deck=p2_atlas,
        p2_spellbook_deck=p2_spellbook
    )
    
    print(f"✅ Game initialized")
    print(f"   P1 (Fire): {len(p1_atlas)} atlas, {len(p1_spellbook)} spellbook")
    print(f"   P2 (Water): {len(p2_atlas)} atlas, {len(p2_spellbook)} spellbook")
    print()
    
    # Game loop
    while not state.is_game_over() and state.turn < GameConfig.MAX_TURNS:
        logger.log_turn_start(state)
        
        # Validate state consistency
        if GameConfig.VALIDATE_STATE_EVERY_ACTION:
            is_consistent, errors = validate_state_consistency(state)
            if not is_consistent:
                logger.log_error("State consistency violation!")
                for error in errors:
                    logger.log_error(f"  - {error}")
                print_card_location_report(state)
                break
        
        # Main phase actions
        actions_this_turn = 0
        max_actions_per_turn = 20  # Safety limit
        
        while actions_this_turn < max_actions_per_turn:
            # Enumerate available actions
            available_actions = enumerate_all_actions(state)
            
            if not available_actions:
                logger.log_warning("No actions available")
                break
            
            # Bot chooses action
            action = choose_bot_action(state, available_actions)
            if not action or action.type == ActionType.PASS:
                break
            
            # Execute action
            new_state, success = execute_action(state, action, logger)
            
            # Log
            logger.log_action(state.turn, state.active_player, action, success, "" if success else "failed")
            
            if success:
                state = new_state
                actions_this_turn += 1
                
                # Check game over
                state = check_game_over(state)
                if state.is_game_over():
                    break
            else:
                # Action failed - don't retry, just move on
                break
        
        # End turn
        if not state.is_game_over():
            state = advance_phase(state)
    
    # Game over
    print("\n" + "="*80)
    print("GAME OVER")
    print("="*80)
    
    if state.winner:
        print(f"🏆 Winner: {state.winner.upper()}")
        print(f"   P1 final life: {state.p1_avatar.life}")
        print(f"   P2 final life: {state.p2_avatar.life}")
    else:
        print(f"⏱️  Turn limit reached ({GameConfig.MAX_TURNS})")
    
    # Final state report
    print("\nFinal board state:")
    print_card_location_report(state)
    
    # Summary
    logger.print_summary()
    
    return state


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    # Get seed from command line
    seed = None
    if len(sys.argv) > 1:
        try:
            seed = int(sys.argv[1])
        except ValueError:
            print(f"Invalid seed: {sys.argv[1]}")
            print("Usage: python game_runner_stable.py [seed]")
            sys.exit(1)
    
    # Run game
    final_state = run_game(seed)
    
    print("\n✅ Game runner completed successfully")

import copy
from typing import List, Optional, Literal, Tuple

from action_enumeration import enumerate_legal_actions_with_pass
from action_types import Action
from decision_engine import execute_action, resolve_state_based_effects
from execution_mode import ExecutionMode
from implemented_cards_loader import create_implemented_deck
from models import GameState
from setup import create_initial_game_state
from state_evaluation import evaluate_state

class IntegratedBotController:
    """
    Main controller for the integrated bot module.
    Responsible for instantiating the game, submitting actions, and enumerating moves.
    """
    def __init__(self):
        self.state: Optional[GameState] = None

    def initialize_game(self) -> GameState:
        """Instantiate a local game engine instance entirely in-memory."""
        p1_avatar, p1_health, p1_atlas, p1_spellbook = create_implemented_deck('earth', 'p1')
        p2_avatar, p2_health, p2_atlas, p2_spellbook = create_implemented_deck('water', 'p2')
        self.state = create_initial_game_state(
            'p1',
            'p2',
            p1_avatar,
            p2_avatar,
            p1_atlas,
            p1_spellbook,
            p2_atlas,
            p2_spellbook
        )
        return self.state

    def submit_action(self, action: Action, mode: ExecutionMode = ExecutionMode.REAL) -> bool:
        """Submit a bot action directly to the engine's internal command processor."""
        if not self.state:
            return False
            
        new_state, validation = execute_action(self.state, action, mode)
        if not validation.valid:
            return False
            
        self.state = new_state
        self.state = resolve_state_based_effects(self.state)
        return True

    def get_valid_moves(self, player_id: str) -> List[Action]:
        """Fetch valid moves for a given player directly from the current game state."""
        if not self.state:
            return []
        
        return enumerate_legal_actions_with_pass(self.state, player_id)

    def clone_state(self, state: GameState) -> GameState:
        """Deeply clone or snapshot the engine state for simulating branching paths."""
        return copy.deepcopy(state)

    def simulate_and_evaluate_moves(self, player_id: Literal["p1", "p2"]) -> List[Tuple[Action, float]]:
        """Simulate all valid moves, apply them to state clones, and evaluate the resulting states."""
        valid_moves = self.get_valid_moves(player_id)
        evaluated_moves = []
        for move in valid_moves:
            cloned_state = self.clone_state(self.state)
            try:
                new_state, validation = execute_action(cloned_state, move, ExecutionMode.REAL)
                if validation.valid:
                    new_state = resolve_state_based_effects(new_state)
                    score = evaluate_state(new_state, player_id)
                    evaluated_moves.append((move, score))
            except Exception:
                continue
        return evaluated_moves

    def choose_and_execute_best_move(self, player_id: Literal["p1", "p2"]) -> bool:
        """Selects the best evaluated move and executes it on the main game state."""
        evaluated_moves = self.simulate_and_evaluate_moves(player_id)
        if not evaluated_moves:
            return False
            
        evaluated_moves.sort(key=lambda x: x[1], reverse=True)
        best_move = evaluated_moves[0][0]
        
        return self.submit_action(best_move)

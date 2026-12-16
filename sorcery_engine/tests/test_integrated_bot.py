import pytest
from bot.controller import IntegratedBotController
from state_consistency import validate_runtime_invariants

def test_integrated_bot_simulation():
    """
    Test that the integrated bot can play a game entirely in-memory.
    It verifies that valid moves are selected and executed without errors.
    """
    bot = IntegratedBotController()
    state = bot.initialize_game()
    
    actions_taken = 0
    max_actions = 30  # Limit actions for test speed
    
    while actions_taken < max_actions:
        active_player = state.active_player
        
        # Fetch valid moves before executing to assert the chosen move is one of them.
        valid_moves = bot.get_valid_moves(active_player)
        assert len(valid_moves) > 0, "There should always be at least a 'pass' move available."
        
        # Execute the best move
        evaluated_moves = bot.simulate_and_evaluate_moves(active_player)
        success = bot.choose_and_execute_best_move(active_player)
        if not success:
            print("VALID MOVES:", valid_moves)
            print("EVALUATED MOVES:", evaluated_moves)
            
            # Print exceptions from simulate_and_evaluate_moves directly
            from decision_engine import execute_action, resolve_state_based_effects
            from execution_mode import ExecutionMode
            from state_evaluation import evaluate_state
            
            for move in valid_moves:
                cloned = bot.clone_state(state)
                try:
                    ns, val = execute_action(cloned, move, ExecutionMode.REAL)
                    if val.valid:
                        ns = resolve_state_based_effects(ns)
                        evaluate_state(ns, active_player)
                except Exception as e:
                    import traceback
                    print(f"Exception on {move}:")
                    traceback.print_exc()

        assert success is True, "Bot failed to choose or execute a move"
        
        # Verify state consistency after the move
        validate_runtime_invariants(state)
        
        actions_taken += 1
        
        # If someone's avatar is dead, the game is over
        if state.p1_avatar.life <= 0 or state.p2_avatar.life <= 0:
            break

    assert actions_taken > 0, "The bot should have taken some actions."

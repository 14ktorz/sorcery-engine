import time
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from bot.controller import IntegratedBotController
from state_consistency import validate_runtime_invariants

def run_benchmark():
    bot = IntegratedBotController()
    state = bot.initialize_game()
    
    actions_taken = 0
    max_actions = 100
    
    start_time = time.time()
    
    while actions_taken < max_actions:
        active_player = state.active_player
        
        success = bot.choose_and_execute_best_move(active_player)
        if not success:
            break
            
        actions_taken += 1
        
        if state.p1_avatar.life <= 0 or state.p2_avatar.life <= 0:
            break
            
    end_time = time.time()
    
    duration = end_time - start_time
    print(f"Executed {actions_taken} actions in {duration:.4f} seconds.")
    if actions_taken > 0:
        print(f"Average time per action: {(duration / actions_taken) * 1000:.2f} ms")
        
if __name__ == "__main__":
    run_benchmark()

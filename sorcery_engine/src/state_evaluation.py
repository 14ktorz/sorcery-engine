"""
State Evaluation - Simple heuristic evaluation of game states
Provides a basic scoring function for comparing states.

DELIBERATELY SIMPLE AND IMPERFECT:
This is a placeholder evaluation that does not aim to be "smart".
It provides a minimal baseline for decision-making.
Future improvements should enhance this separately from the decision architecture.
"""

from models import GameState, CardType, effective_attack
from typing import Literal

# ============================================================================
# EVALUATION WEIGHTS
# ============================================================================

# Simple weights for different game elements
# These are deliberately simple and can be tuned later
WEIGHT_LIFE = 10.0           # Avatar life points
WEIGHT_SITE = 5.0            # Controlled sites (provides mana)
WEIGHT_MINION = 3.0          # Minions on board
WEIGHT_MINION_POWER = 1.0    # Minion attack power
WEIGHT_MINION_DEFENSE = 0.5  # Minion defense
WEIGHT_CARDS_IN_HAND = 1.0   # Cards in hand (options)
WEIGHT_MANA = 0.5            # Current mana pool

# ============================================================================
# EVALUATION FUNCTION
# ============================================================================

def evaluate_state(state: GameState, perspective: Literal["p1", "p2"]) -> float:
    """
    Evaluate the game state from a player's perspective.
    
    Returns a score where:
    - Higher is better for the perspective player
    - Score is relative (no absolute meaning)
    - Winning states should have very high scores
    - Losing states should have very low scores
    
    This is a SIMPLE, DECLAREDLY IMPERFECT evaluation:
    - Counts basic resources (life, sites, minions)
    - No sophisticated strategy
    - No ability evaluation
    - No positional awareness beyond "do I control this site"
    
    CRITICAL: Death Blow opportunities are valued extremely high.
    
    Args:
        state: Game state to evaluate
        perspective: Which player's perspective to evaluate from
    
    Returns:
        Float score (higher = better for perspective player)
    """
    # Check for terminal states first
    if state.is_game_over():
        if state.winner == perspective:
            return 10000.0  # We won - very high score
        else:
            return -10000.0  # We lost - very low score
    
    # Check for Death's Door situations
    our_avatar = state.p1_avatar if perspective == "p1" else state.p2_avatar
    opponent = "p2" if perspective == "p1" else "p1"
    enemy_avatar = state.p2_avatar if perspective == "p1" else state.p1_avatar
    
    # CRITICAL: If enemy is at Death's Door and vulnerable (not immune this turn),
    # delivering a death blow is the highest priority
    if enemy_avatar.at_deaths_door:
        if enemy_avatar.deaths_door_immunity_turn != state.turn:
            # Enemy can be killed by any damage - extremely valuable position
            return 9000.0
        else:
            # Enemy is at Death's Door but still immune this turn - very strong position
            return 5000.0
    
    # If we're at Death's Door, this is very bad
    if our_avatar.at_deaths_door:
        if our_avatar.deaths_door_immunity_turn != state.turn:
            # We can be killed by any damage - extremely dangerous
            return -9000.0
        else:
            # We're at Death's Door but still immune - still very bad
            return -5000.0
    
    # Calculate scores for both players
    our_score = _evaluate_player(state, perspective)
    opponent_score = _evaluate_player(state, opponent)
    
    # Return difference (our advantage)
    return our_score - opponent_score

def _evaluate_player(state: GameState, player: Literal["p1", "p2"]) -> float:
    """
    Evaluate resources for a single player.
    Returns absolute score (not relative to opponent).
    """
    score = 0.0
    
    # Avatar life
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    score += avatar.life * WEIGHT_LIFE
    
    # Controlled sites
    controlled_sites = sum(
        1 for square in state.board.squares.values()
        if square is not None and square.owner == player
    )
    score += controlled_sites * WEIGHT_SITE
    
    # Minions on board
    minion_count = 0
    total_power = 0
    total_defense = 0
    
    for square in state.board.squares.values():
        if square is None:
            continue
        
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if unit and unit.owner == player and unit.type == CardType.MINION:
                minion_count += 1
                
                # Consider minion stats
                if unit.attack is not None:
                    total_power += effective_attack(unit, state)
                if unit.defence is not None:  # Note: typo in models.py uses 'defence'
                    total_defense += unit.defence
    
    score += minion_count * WEIGHT_MINION
    score += total_power * WEIGHT_MINION_POWER
    score += total_defense * WEIGHT_MINION_DEFENSE
    
    # Cards in hand (options/flexibility)
    zones = state.p1_zones if player == "p1" else state.p2_zones
    score += len(zones.hand) * WEIGHT_CARDS_IN_HAND
    
    # Current mana (immediate options)
    mana = state.p1_mana if player == "p1" else state.p2_mana
    score += mana * WEIGHT_MANA
    
    return score

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def evaluate_state_delta(
    old_state: GameState,
    new_state: GameState,
    perspective: Literal["p1", "p2"]
) -> float:
    """
    Calculate the change in evaluation between two states.
    
    Useful for evaluating the impact of a single action.
    
    Returns:
        Positive if new_state is better, negative if worse
    """
    old_eval = evaluate_state(old_state, perspective)
    new_eval = evaluate_state(new_state, perspective)
    return new_eval - old_eval

def is_winning_state(state: GameState, player: Literal["p1", "p2"]) -> bool:
    """Check if the state represents a win for the player"""
    return state.is_game_over() and state.winner == player

def is_losing_state(state: GameState, player: Literal["p1", "p2"]) -> bool:
    """Check if the state represents a loss for the player"""
    return state.is_game_over() and state.winner is not None and state.winner != player

# ============================================================================
# NOTES FOR FUTURE IMPROVEMENTS
# ============================================================================

"""
TODO - Areas for future enhancement:
1. Position-based evaluation
   - Proximity to enemy sites/avatar
   - Control of central positions
   - Distance between friendly units (support)

2. Card quality evaluation
   - Not all minions are equal
   - Consider rarity, special abilities
   - Evaluate based on card text (when parsed)

3. Tempo and momentum
   - Tapped vs untapped units
   - Summoning sickness
   - Turn advantage

4. Threat assessment
   - Immediate threats (lethal damage)
   - Long-term threats (strong units)
   - Defensive evaluation

5. Mana curve and efficiency
   - Spending mana optimally
   - Future mana availability
   - Card draw potential

6. Elemental affinity
   - Value of threshold diversity
   - Ability to cast cards in hand

7. Board control
   - Number of sites controlled
   - Geographic spread
   - Defensive positions

Note: These enhancements should be added incrementally and tested
against the baseline to ensure they improve decision quality.
"""



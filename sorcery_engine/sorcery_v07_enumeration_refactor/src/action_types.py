"""
Action Types - Formal representation of game actions
Pure data structures representing all possible actions in the game.
Actions contain only data (type, parameters), no logic.
"""

from dataclasses import dataclass
from typing import Literal, Optional
from models import Card, Position


# ============================================================================
# ACTION TYPE ENUM
# ============================================================================

ActionType = Literal[
    "play_site",      # Avatar ability: play a site from hand
    "cast_minion",    # Cast a minion spell
    "move",           # Move a minion
    "attack_unit",    # Attack an enemy unit
    "attack_site",    # Attack an enemy site
    "pass"            # Do nothing / end decision
]


# ============================================================================
# ACTION REPRESENTATION
# ============================================================================

@dataclass(frozen=True)
class Action:
    """
    Immutable representation of a game action.
    Contains only data, no logic.
    
    The action type determines which fields are relevant:
    - play_site: card, target_position
    - cast_minion: card, target_position
    - move: minion_id, target_position
    - attack_unit: attacker_id, defender_id
    - attack_site: attacker_id, target_position
    - pass: (no additional fields)
    """
    type: ActionType
    player: Literal["p1", "p2"]
    
    # For play_site and cast_minion
    card: Optional[Card] = None
    
    # For move, attack_site
    target_position: Optional[Position] = None
    
    # For move, attack_unit, attack_site
    minion_id: Optional[str] = None  # Used as attacker_id for attacks
    
    # For attack_unit
    defender_id: Optional[str] = None
    
    def __str__(self) -> str:
        """Human-readable representation"""
        if self.type == "play_site":
            return f"PlaySite({self.card.name} at {self.target_position})"
        elif self.type == "cast_minion":
            return f"CastMinion({self.card.name} at {self.target_position})"
        elif self.type == "move":
            return f"Move({self.minion_id} to {self.target_position})"
        elif self.type == "attack_unit":
            return f"AttackUnit({self.minion_id} -> {self.defender_id})"
        elif self.type == "attack_site":
            return f"AttackSite({self.minion_id} -> {self.target_position})"
        else:  # pass
            return "Pass"
    
    def __repr__(self) -> str:
        return self.__str__()


# ============================================================================
# FACTORY FUNCTIONS (optional convenience)
# ============================================================================

def make_play_site_action(
    player: Literal["p1", "p2"],
    site_card: Card,
    position: Position
) -> Action:
    """Create a play_site action"""
    return Action(
        type="play_site",
        player=player,
        card=site_card,
        target_position=position
    )


def make_cast_minion_action(
    player: Literal["p1", "p2"],
    minion_card: Card,
    position: Position
) -> Action:
    """Create a cast_minion action"""
    return Action(
        type="cast_minion",
        player=player,
        card=minion_card,
        target_position=position
    )


def make_move_action(
    player: Literal["p1", "p2"],
    minion_id: str,
    position: Position
) -> Action:
    """Create a move action"""
    return Action(
        type="move",
        player=player,
        minion_id=minion_id,
        target_position=position
    )


def make_attack_unit_action(
    player: Literal["p1", "p2"],
    attacker_id: str,
    defender_id: str
) -> Action:
    """Create an attack_unit action"""
    return Action(
        type="attack_unit",
        player=player,
        minion_id=attacker_id,
        defender_id=defender_id
    )


def make_attack_site_action(
    player: Literal["p1", "p2"],
    attacker_id: str,
    site_position: Position
) -> Action:
    """Create an attack_site action"""
    return Action(
        type="attack_site",
        player=player,
        minion_id=attacker_id,
        target_position=site_position
    )


def make_pass_action(player: Literal["p1", "p2"]) -> Action:
    """Create a pass action"""
    return Action(type="pass", player=player)

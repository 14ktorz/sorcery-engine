"""
Action Types - Complete representation of ALL game actions
Complete refactor for engine alignment

PRINCIPLE: Every action the engine can execute MUST be representable.
No implicit choices. No "pick target later". Everything explicit.

Design: 
- Action is immutable data
- Contains ALL information needed to execute
- No decisions left for later
- Each valid choice = distinct Action instance
"""

from dataclasses import dataclass
from typing import Literal, Optional
from enum import Enum

from models import Card, Position, Location, Region

# ============================================================================
# ACTION TYPE ENUM - COMPLETE
# ============================================================================

class ActionType(Enum):
    """All possible action types in the game"""
    # Structural actions
    PASS = "pass"
    
    # Site & Spell casting
    PLAY_SITE = "play_site"
    CAST_MINION = "cast_minion"
    CAST_MAGIC = "cast_magic"      # NEW
    CAST_ARTIFACT = "cast_artifact"  # NEW
    CAST_AURA = "cast_aura"        # NEW (for future)
    
    # Movement + Combat (combined action — one tap)
    MOVE_AND_ATTACK = "move_and_attack"

    # Combat
    ATTACK_SITE = "attack_site"
    ATTACK_AVATAR = "attack_avatar"  # Legacy alias kept for backward compat.
    
    # Reactive (defensive)
    DEFEND = "defend"          # NEW
    INTERCEPT = "intercept"    # NEW (future)
    
    # Activated abilities
    ACTIVATE_ABILITY = "activate_ability"  # NEW (generic)
    USE_RANGED = "use_ranged"  # NEW - Ranged X ability
    
    # Artifact interactions
    PICK_UP_ARTIFACT = "pick_up_artifact"  # NEW (future)
    DROP_ARTIFACT = "drop_artifact"        # NEW (future)
    
    # Phase-specific actions
    CHOOSE_DRAW_SOURCE = "choose_draw_source"  # NEW - atlas vs spellbook

# ============================================================================
# ACTION REPRESENTATION - REFACTORED
# ============================================================================

@dataclass(frozen=True)
class Action:
    """
    Immutable, complete representation of a game action.
    
    Design Principles:
    1. Everything explicit - no "choose later"
    2. Fully specified - engine can execute immediately
    3. Deterministic - same Action = same result
    4. Validated - only legal actions should be created
    
    Fields:
    - type: What kind of action
    - player: Who is taking the action
    - source_id: Card performing the action (if any)
    - target_id: Target card/avatar (if any)
    - position: Target board position (if any)
    - location: Target location with region (if any)
    - metadata: Extra action-specific data
    
    Examples:
    - Cast "Zap!" targeting enemy minion:
      Action(CAST_MAGIC, player, source_id=spell_card.id, target_id=minion.id)
    
    - Move minion and attack:
      Action(MOVE_AND_ATTACK, player, source_id=minion.id, metadata={move_to: Location(pos, SURFACE)})

    - Defend attack with unit:
      Action(DEFEND, player, source_id=defender.id, 
             metadata={'attack_location': loc})
    """
    type: ActionType
    player: Literal["p1", "p2"]
    
    # Source of action (unit/card performing it)
    source_id: Optional[str] = None
    source_card: Optional[Card] = None  # For playing from hand (has no ID yet)
    
    # Target of action
    target_id: Optional[str] = None      # Target card ID
    target_position: Optional[Position] = None  # Target position (board square)
    target_location: Optional[Location] = None  # Target location (pos + region)
    
    # Extra action-specific data
    metadata: dict = None
    
    def __post_init__(self):
        # Ensure metadata is dict
        if self.metadata is None:
            object.__setattr__(self, 'metadata', {})
    
    def __str__(self) -> str:
        """Human-readable representation"""
        action_str = f"{self.type.value}"
        
        # Add source
        if self.source_id:
            action_str += f"[{self.source_id[:8]}]"
        elif self.source_card:
            action_str += f"[{self.source_card.name}]"
        
        # Add target
        if self.target_id:
            action_str += f" -> {self.target_id[:8]}"
        elif self.target_position:
            action_str += f" -> {self.target_position}"
        elif self.target_location:
            action_str += f" -> {self.target_location}"
        
        # Add metadata if present
        if self.metadata:
            action_str += f" {self.metadata}"
        
        return action_str
    
    def __repr__(self) -> str:
        return self.__str__()

# ============================================================================
# FACTORY FUNCTIONS - Updated and Extended
# ============================================================================

def make_pass_action(player: Literal["p1", "p2"]) -> Action:
    """Create a pass action"""
    return Action(type=ActionType.PASS, player=player)

def make_play_site_action(
    player: Literal["p1", "p2"],
    site_card: Card,
    position: Position,
    metadata: Optional[dict] = None,
) -> Action:
    """Create a play_site action"""
    return Action(
        type=ActionType.PLAY_SITE,
        player=player,
        source_card=site_card,
        target_position=position,
        metadata=metadata or {},
    )

def make_cast_minion_action(
    player: Literal["p1", "p2"],
    minion_card: Card,
    position: Position,
    target_region: Region = Region.SURFACE,
    metadata: Optional[dict] = None,
) -> Action:
    """Create a cast_minion action"""
    meta = {"target_region": target_region.value}
    if metadata:
        meta.update(metadata)
    return Action(
        type=ActionType.CAST_MINION,
        player=player,
        source_card=minion_card,
        target_position=position,
        metadata=meta,
    )

def make_cast_magic_action(
    player: Literal["p1", "p2"],
    magic_card: Card,
    target_id: Optional[str] = None,
    caster_id: Optional[str] = None,
    casting_region: Optional[Region] = None,
    target_position: Optional[Position] = None,
) -> Action:
    """
    Create a cast_magic action with EXPLICIT target.

    Args:
        player: Casting player
        magic_card: Magic spell card from hand
        target_id: Target card/avatar ID (if spell targets a card)
        target_position: Target site position (if spell targets a site/location)

    Returns:
        Complete Action with all targeting info
    """
    metadata = {}
    if casting_region is not None:
        metadata["casting_region"] = casting_region.value

    return Action(
        type=ActionType.CAST_MAGIC,
        player=player,
        source_id=caster_id,
        source_card=magic_card,
        target_id=target_id,
        target_position=target_position,
        metadata=metadata,
    )

def make_cast_artifact_action(
    player: Literal["p1", "p2"],
    artifact_card: Card,
    target_position: Optional[Position] = None,
    target_unit_id: Optional[str] = None
) -> Action:
    """
    Create a cast_artifact action.
    
    Artifacts can be placed at position OR equipped to unit.
    Exactly one of target_position or target_unit_id must be set.
    """
    return Action(
        type=ActionType.CAST_ARTIFACT,
        player=player,
        source_card=artifact_card,
        target_position=target_position,
        target_id=target_unit_id
    )

def make_attack_site_action(
    player: Literal["p1", "p2"],
    attacker_id: str,
    site_position: Position
) -> Action:
    """Create an attack_site action"""
    return Action(
        type=ActionType.ATTACK_SITE,
        player=player,
        source_id=attacker_id,
        target_position=site_position
    )

def make_defend_action(
    player: Literal["p1", "p2"],
    defender_id: str,
    attack_location: Location,
    remove_original_target: bool = False,
    keep_original_target: Optional[bool] = None,
) -> Action:
    """
    Create a defend action.
    
    Args:
        player: Defending player
        defender_id: Unit that will defend
        attack_location: Location of the attack to defend
        remove_original_target: Whether original target is removed from fight
        keep_original_target: Deprecated alias for remove_original_target
    
    Returns:
        Action representing the defend decision
    """
    if keep_original_target is not None:
        remove_original_target = keep_original_target

    return Action(
        type=ActionType.DEFEND,
        player=player,
        source_id=defender_id,
        target_location=attack_location,
        metadata={
            'remove_original_target': remove_original_target,
            'keep_original_target': remove_original_target,
        }
    )

def make_intercept_action(
    player: Literal["p1", "p2"],
    interceptor_id: str,
    moving_unit_id: str,
) -> Action:
    """
    Create an intercept action.
    """
    return Action(
        type=ActionType.INTERCEPT,
        player=player,
        source_id=interceptor_id,
        target_id=moving_unit_id,
    )

def make_use_ranged_action(
    player: Literal["p1", "p2"],
    shooter_id: str,
    direction: Literal["up", "down", "left", "right"],
    hit_target_id: Optional[str] = None,
) -> Action:
    """
    Create a use_ranged action (Ranged X keyword).
    
    Args:
        player: Shooting player
        shooter_id: Unit with Ranged
        direction: Cardinal direction to shoot
    
    Returns:
        Action representing shooting projectile
    """
    metadata = {'direction': direction}
    if hit_target_id is not None:
        metadata['hit_target_id'] = hit_target_id

    return Action(
        type=ActionType.USE_RANGED,
        player=player,
        source_id=shooter_id,
        metadata=metadata
    )


def make_pick_up_artifact_action(
    player: Literal["p1", "p2"],
    unit_id: str,
    artifact_id: str,
) -> Action:
    """
    Create a pick_up_artifact action.
    """
    return Action(
        type=ActionType.PICK_UP_ARTIFACT,
        player=player,
        source_id=unit_id,
        target_id=artifact_id,
    )


def make_drop_artifact_action(
    player: Literal["p1", "p2"],
    unit_id: str,
    artifact_id: str,
) -> Action:
    """
    Create a drop_artifact action.
    """
    return Action(
        type=ActionType.DROP_ARTIFACT,
        player=player,
        source_id=unit_id,
        target_id=artifact_id,
    )

def make_move_and_attack_action(
    player: Literal["p1", "p2"],
    unit_id: str,
    move_to: Optional[Location] = None,
    attack_type: Optional[str] = None,
    attack_target_id: Optional[str] = None,
    attack_target_position: Optional[Position] = None,
) -> Action:
    """
    Create a MOVE_AND_ATTACK composite action (single tap).

    move_to: Location to move to before attacking (None = no move).
    attack_type: "unit" | "site" | None (None = move only).
    attack_target_id: target card ID (for "unit" attacks).
    attack_target_position: target Position (for "site" attacks).
    """
    return Action(
        type=ActionType.MOVE_AND_ATTACK,
        player=player,
        source_id=unit_id,
        metadata={
            "move_to": move_to,
            "attack_type": attack_type,
            "attack_target_id": attack_target_id,
            "attack_target_position": attack_target_position,
        },
    )


def make_activate_ability_action(
    player: Literal["p1", "p2"],
    source_id: str,
    ability_id: str,
    target_position: Optional[Position] = None,
    target_card_id: Optional[str] = None,
) -> Action:
    """Create an activate_ability action for any card with an activated_abilities entry."""
    meta: dict = {"ability_id": ability_id}
    if target_position is not None:
        meta["target_position"] = [target_position.x, target_position.y]
    if target_card_id is not None:
        meta["target_card_id"] = target_card_id
    return Action(
        type=ActionType.ACTIVATE_ABILITY,
        player=player,
        source_id=source_id,
        metadata=meta,
    )

def make_choose_draw_source_action(
    player: Literal["p1", "p2"],
    source: Literal["atlas", "spellbook"]
) -> Action:
    """
    Create a choose_draw_source action (START phase).
    
    Args:
        player: Drawing player
        source: Which deck to draw from
    
    Returns:
        Action representing draw choice
    """
    return Action(
        type=ActionType.CHOOSE_DRAW_SOURCE,
        player=player,
        metadata={'source': source}
    )

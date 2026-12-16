"""
Sorcery: Contested Realm - Core Data Models
Pure data structures representing the game state
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Literal, Tuple
from enum import Enum

# ============================================================================
# ENUMS & CONSTANTS
# ============================================================================

class Element(Enum):
    AIR = "air"
    EARTH = "earth"
    FIRE = "fire"
    WATER = "water"

class CardType(Enum):
    AVATAR = "Avatar"
    SITE = "Site"
    MINION = "Minion"
    ARTIFACT = "Artifact"
    AURA = "Aura"
    MAGIC = "Magic"

class Rarity(Enum):
    ORDINARY = "Ordinary"
    EXCEPTIONAL = "Exceptional"
    ELITE = "Elite"
    UNIQUE = "Unique"

class Region(Enum):
    """The four regions in the realm (pg 13)"""
    VOID = "void"
    SURFACE = "surface"
    UNDERGROUND = "underground"
    UNDERWATER = "underwater"

class Phase(Enum):
    """Turn phases (pg 16)"""
    START = "start"
    MAIN = "main"
    END = "end"

class Keyword(Enum):
    """
    Structured keyword abilities from the official Sorcery rulebook glossary.

    CRITICAL: Keywords are DATA, not inferred from text at runtime.
    They are populated once during card loading from the card's static_effects list,
    never parsed dynamically.

    RULEBOOK SOURCE: All keywords listed here are from the official rulebook
    glossary (pages 32-36). NO keywords are invented or assumed.

    NOTE: Triggered keywords (Genesis, Charge, Deathrite) are intentionally NOT
    represented here — they are expressed as triggered_effects entries on the Card
    with triggers "on_enter" / "on_destroy". Checking for them is done via
    card.has_trigger() / card.effects_for_trigger(), not via keyword membership.

    TODO: Unify this Keyword enum with the static_effects string system from card JSON
          so that has_airborne(card) == card.has_static_effect("airborne") without the
          intermediate enum conversion step in implemented_cards_loader.py.
    """
    # Movement Keywords (Rulebook pg 32-34)
    AIRBORNE = "airborne"
    BURROWING = "burrowing"
    SUBMERGE = "submerge"
    VOIDWALK = "voidwalk"
    MOVEMENT_PLUS = "movement_plus"  # "Movement +X" - has numeric value
    MOVES_FREELY = "moves_freely"

    # Combat Keywords (Rulebook pg 32-35)
    STRIKE_FIRST = "strike_first"
    LETHAL = "lethal"
    RANGED = "ranged"  # "Ranged X" - has numeric value
    LANCE = "lance"

    # Ability Keywords (Rulebook pg 32-36)
    SPELLCASTER = "spellcaster"          # Generic: can cast spells of any element
    AIR_SPELLCASTER = "air_spellcaster"
    EARTH_SPELLCASTER = "earth_spellcaster"
    FIRE_SPELLCASTER = "fire_spellcaster"
    WATER_SPELLCASTER = "water_spellcaster"
    WARD = "ward"

    # Terrain Keywords (Rulebook pg 32-34)
    LANDBOUND = "landbound"   # Can only occupy land (non-water) sites
    WATERBOUND = "waterbound" # Can only occupy water sites

    # Status Keywords (Rulebook pg 33-35)
    STEALTH = "stealth"
    IMMOBILE = "immobile"
    CANNOT_MOVE_TO_DEFEND = "cannot_move_to_defend"
    CAST_FROM_GRAVEYARD = "cast_from_graveyard"
    CAST_FROM_COLLECTION = "cast_from_collection"


# ============================================================================
# CORE CARD STRUCTURES
# ============================================================================

@dataclass
class Thresholds:
    """Elemental threshold requirements for casting (pg 18)"""
    air: int = 0
    earth: int = 0
    fire: int = 0
    water: int = 0

    def __le__(self, other: 'Thresholds') -> bool:
        """Check if this threshold can be met by the other (affinity)"""
        return (
            self.air <= other.air and
            self.earth <= other.earth and
            self.fire <= other.fire and
            self.water <= other.water
        )

@dataclass
class ActiveEffect:
    """A persistent stat modifier applied to a card or player at runtime.

    Created by the effects engine (e.g. PICK_UP_ARTIFACT → bearer_effects,
    GAIN_THRESHOLD → provides_threshold on a site).
    Removed explicitly (e.g. DROP_ARTIFACT) or skipped when expires_turn < state.turn.

    effect_type values:
      "power_bonus"        — adds `amount` to effective_attack()
      "keyword_grant"      — grants `keyword` to the unit (keyword added to card.keywords on apply)
      "provides_threshold" — threshold provided by this card while the effect is active;
                             amounts stored in `metadata` as {air, earth, fire, water}
    """
    effect_type: str          # "power_bonus", "keyword_grant", "provides_threshold", …
    amount: int = 0
    source_id: str = ""       # instance_id of source card (artifact, spell, …)
    expires_turn: int | None = None  # None = permanent until removed
    keyword: Optional['Keyword'] = None  # For keyword_grant effects
    metadata: dict = field(default_factory=dict)  # For provides_threshold: {air, earth, fire, water}
    is_passive: bool = False  # True if this is a dynamically applied passive effect


@dataclass
class Card:
    """Base card structure matching the JSON format from replay"""
    instance_id: str  # Unique identifier for this specific card instance
    card_id: int  # Database ID for the card type
    name: str
    type: CardType
    owner: Literal["p1", "p2"]
    rarity: Rarity
    slug: str
    variant_id: int
    
    # Optional fields depending on card type
    cost: Optional[int] = None
    thresholds: Thresholds = field(default_factory=Thresholds)
    attack: Optional[int] = None
    defence: Optional[int] = None
    sub_types: Optional[str] = None
    text: Optional[str] = None  # Card text - HUMAN REFERENCE ONLY, never parsed at runtime
    
    # Optional list of relative offsets for oversized cards/auras (e.g. [(0,0), (1,0)]).
    # If empty, defaults to a 1x1 footprint at (0,0).
    footprint: List[Tuple[int, int]] = field(default_factory=list)
    
    # Static abilities (e.g. auras, continuous effects, site-level grants)
    static_abilities: List[dict] = field(default_factory=list)
    
    # STRUCTURED KEYWORDS - Populated once during card load, never inferred dynamically
    keywords: set['Keyword'] = field(default_factory=set)
    ranged_value: int = 0  # 0 means no ranged, 1+ is ranged distance
    movement_plus_value: int = 0  # 0 means no movement bonus

    # DATA-DRIVEN EFFECTS - Populated from implemented_cards.json, never parsed from text
    # triggered_effects: list of {trigger, effects} dicts.  trigger values:
    #   "on_cast"    — fires when a Magic card is cast
    #   "on_enter"   — fires when a Minion enters the board (Genesis / Charge)
    #   "on_destroy" — fires when a card is destroyed (Deathrite)
    #   "on_strike_unit" — fires on source + carried artifacts when striking a unit
    triggered_effects: List[dict] = field(default_factory=list)
    targeting_info: dict = field(default_factory=dict)         # spell targeting metadata
    # activated_abilities: list of {id, cost, effects} dicts.
    #   cost: {tap: bool, mana: int, once_per_turn: bool}
    #   effects: list of effect spec dicts (same format as triggered_effects effects)
    activated_abilities: List[dict] = field(default_factory=list)

    # Runtime tracking for once_per_turn ability costs (cleared at start of owner's turn)
    abilities_used_this_turn: set = field(default_factory=set)

    # Token flag — tokens are banished (removed from game) instead of going to graveyard/hand/deck
    is_token: bool = False

    # State fields (not in card definition, but tracked during game)
    damage: int = 0  # For minions
    tapped: bool = False
    summoning_sick: bool = False  # Can't tap until next turn (pg 19)
    # Artifact carrying relationship.
    bearer_id: Optional[str] = None  # For artifacts: which unit bears this artifact.
    carried_artifact_ids: List[str] = field(default_factory=list)  # For units: carried artifacts.
    # Bearer abilities declared by the artifact (data; loaded from implemented_cards.json).
    bearer_effects: List[dict] = field(default_factory=list)
    # Persistent stat modifiers applied to this unit at runtime by the effects engine.
    active_effects: List['ActiveEffect'] = field(default_factory=list)

    def effects_for_trigger(self, trigger: str) -> List[dict]:
        """Collect all effect specs for the given trigger across triggered_effects entries."""
        result: List[dict] = []
        for entry in self.triggered_effects:
            if entry.get("trigger") == trigger:
                result.extend(entry.get("effects", []))
        return result

    def has_trigger(self, trigger: str) -> bool:
        """Return True if this card has any triggered_effects for the given trigger."""
        return any(entry.get("trigger") == trigger for entry in self.triggered_effects)

    def occupied_positions(self, base_pos: 'Position') -> List['Position']:
        """
        Return the absolute board positions occupied by this card given its base placement.
        Abstracts away single-tile vs multi-tile presence.
        """
        if not self.footprint:
            return [base_pos]
            
        positions = []
        for dx, dy in self.footprint:
            nx, ny = base_pos.x + dx, base_pos.y + dy
            # Ensure within 5x4 grid bounds
            if 0 <= nx < 5 and 0 <= ny < 4:
                from models import Position # Avoid circular dependency issues if any
                positions.append(Position(nx, ny))
        return positions if positions else [base_pos]

@dataclass
class Avatar:
    """
    Avatar card with game-specific state (pg 5)
    
    Death's Door (pg 11):
    - When life reaches 0, Avatar enters death's door
    - Cannot gain life while at death's door
    - Immune to damage for rest of current turn
    - After immunity ends, any damage = death blow
    """
    card: Card
    life: int  # Current life
    max_life: int  # Starting life (also max)
    at_deaths_door: bool = False  # Entered death's door (life = 0)
    deaths_door_immunity_turn: Optional[int] = None  # Turn when entered death's door (immune that turn)
    position: Optional['Position'] = None  # Current board position (set on game start, updated on move)

# ============================================================================
# BOARD & POSITION
# ============================================================================

@dataclass
class Position:
    """Position on the 5x4 grid (x: 0-4, y: 0-3)"""
    x: int
    y: int

    def __post_init__(self):
        if not (0 <= self.x < 5 and 0 <= self.y < 4):
            raise ValueError(f"Invalid position: ({self.x}, {self.y}). Must be 0-4 for x, 0-3 for y")

    def __hash__(self):
        return hash((self.x, self.y))

    def __eq__(self, other):
        return isinstance(other, Position) and self.x == other.x and self.y == other.y

    def is_adjacent(self, other: 'Position') -> bool:
        """
        Check if positions are adjacent (share a border/edge) OR same position.
        
        Adjacent includes:
        - Same position (self)
        - Orthogonal neighbors (up, down, left, right) - shares border/edge
        
        Does NOT include diagonals.
        
        Example for position (1,1):
        - Adjacent: (0,1), (1,0), (1,1), (2,1), (1,2)
        - NOT adjacent: (0,0), (2,2), (0,2), (2,0)
        
        Rulebook pg 14: "Adjacent refers to the card's own square, and the squares 
        that it shares a border with."
        """
        # Same position is considered adjacent to itself
        if self.x == other.x and self.y == other.y:
            return True
        
        # Orthogonal neighbors only (share a border/edge)
        dx = abs(self.x - other.x)
        dy = abs(self.y - other.y)
        
        # Adjacent if exactly one unit away in one direction, zero in the other
        return (dx == 1 and dy == 0) or (dx == 0 and dy == 1)

    def is_nearby(self, other: 'Position') -> bool:
        """
        Check if positions are nearby (within 3x3 grid including diagonals and self).
        
        Nearby includes:
        - Same position (self)
        - All 8 surrounding positions (including diagonals)
        
        Example for position (1,1):
        - Nearby: (0,0), (0,1), (0,2), (1,0), (1,1), (1,2), (2,0), (2,1), (2,2)
        
        Rulebook pg 14: "Nearby refers to the card's own square, and all squares 
        that surround it, including those diagonally."
        """
        return abs(self.x - other.x) <= 1 and abs(self.y - other.y) <= 1

    def manhattan_distance(self, other: 'Position') -> int:
        """Calculate Manhattan distance to another position"""
        return abs(self.x - other.x) + abs(self.y - other.y)

@dataclass
class Location:
    """A location is a region in a square (pg 14)"""
    position: Position
    region: Region

    def __hash__(self):
        return hash((self.position, self.region))

    def __eq__(self, other):
        return (isinstance(other, Location) and 
                self.position == other.position and 
                self.region == other.region)

@dataclass
class SiteSquare:
    """
    A square on the board containing a site (pg 12)
    Each site has surface and subsurface levels
    """
    position: Position
    site: Card
    owner: Literal["p1", "p2"]
    
    # Units/artifacts/auras on surface
    units_on_surface: List[str] = field(default_factory=list)  # instance_ids
    artifacts_on_surface: List[str] = field(default_factory=list)  # instance_ids
    auras_on_surface: List[str] = field(default_factory=list)  # instance_ids
    
    # Units in subsurface
    units_underground: List[str] = field(default_factory=list)  # for land sites
    units_underwater: List[str] = field(default_factory=list)  # for water sites

    def is_water_site(self) -> bool:
        """Water sites have water threshold icon (pg 12)"""
        return self.site.thresholds.water > 0

    def is_land_site(self) -> bool:
        """All non-water sites are land sites (pg 12)"""
        return not self.is_water_site()

@dataclass
class Board:
    """
    The realm - a 5x4 grid (pg 10, 12)
    Uses Position as key, value is either SiteSquare or None (void)
    """
    squares: Dict[Position, Optional[SiteSquare]] = field(default_factory=dict)

    def __post_init__(self):
        # Initialize all squares as void if not already set
        for x in range(5):
            for y in range(4):
                pos = Position(x, y)
                if pos not in self.squares:
                    self.squares[pos] = None

    def get_square(self, position: Position) -> Optional[SiteSquare]:
        """Get the site at a position, or None if void"""
        return self.squares.get(position)

    def is_void(self, position: Position) -> bool:
        """Check if a position is void (no site)"""
        return self.squares.get(position) is None

    def place_site(self, position: Position, site_square: SiteSquare):
        """Place a site at a position"""
        self.squares[position] = site_square

    def get_adjacent_sites(self, position: Position, owner: Optional[Literal["p1", "p2"]] = None) -> List[SiteSquare]:
        """Get all adjacent sites, optionally filtered by owner"""
        adjacent = []
        for pos, square in self.squares.items():
            if square is not None and position.is_adjacent(pos):
                if owner is None or square.owner == owner:
                    adjacent.append(square)
        return adjacent

    def find_minion_position(self, minion_id: str) -> Optional[Position]:
        """Find the position of a minion on the board. Returns None if not found."""
        for pos, square in self.squares.items():
            if square is not None and minion_id in square.units_on_surface:
                return pos
        return None

    def find_artifact_position(self, artifact_id: str) -> Optional[Position]:
        """Find the position of an artifact on the board surface. Returns None if not found."""
        for pos, square in self.squares.items():
            if square is not None and artifact_id in square.artifacts_on_surface:
                return pos
        return None

# ============================================================================
# ZONES
# ============================================================================

@dataclass
class PlayerZones:
    """All zones for a single player (pg 10)"""
    hand: List[Card] = field(default_factory=list)
    atlas: List[Card] = field(default_factory=list)  # Site deck
    spellbook: List[Card] = field(default_factory=list)  # Spell deck
    graveyard: List[Card] = field(default_factory=list)  # Cemetery
    banished: List[Card] = field(default_factory=list)  # Removed from game
    collection: List[Card] = field(default_factory=list)  # Extra cards (pg 32)

# ============================================================================
# GAME STATE
# ============================================================================

@dataclass
class GameState:
    """
    Complete game state for Sorcery: Contested Realm
    This is the single source of truth for the game
    """
    # Players
    player_ids: List[str]  # [p1_id, p2_id]
    
    # Avatars
    p1_avatar: Avatar
    p2_avatar: Avatar
    
    # Board
    board: Board
    
    # Zones
    p1_zones: PlayerZones
    p2_zones: PlayerZones
    
    # Turn state
    turn: int = 1
    active_player: Literal["p1", "p2"] = "p1"
    phase: Phase = Phase.START
    
    # Mana pool (refreshed each turn, pg 17)
    p1_mana: int = 0
    p2_mana: int = 0

    # First turn flag (first player doesn't draw on turn 1, pg 16)
    first_turn_no_draw: bool = True
    
    # Game over state
    winner: Optional[Literal["p1", "p2"]] = None
    game_over: bool = False
    
    # Card lookup by instance_id
    all_cards: Dict[str, Card] = field(default_factory=dict)

    # Units in the void region, keyed by board position.
    # Only cards that can exist as units are tracked here (minions/automatons/etc.).
    void_units: Dict[Position, List[str]] = field(default_factory=dict)

    # Per-turn interaction tracking for artifact and movement rules.
    units_picked_up_this_turn: set[str] = field(default_factory=set)
    units_dropped_this_turn: set[str] = field(default_factory=set)
    units_that_moved_this_turn: set[str] = field(default_factory=set)

    # Monotonically increasing counter for token instance IDs (never resets).
    _next_token_seq: int = 0

    def get_active_avatar(self) -> Avatar:
        """Get the avatar of the active player"""
        return self.p1_avatar if self.active_player == "p1" else self.p2_avatar

    def get_inactive_avatar(self) -> Avatar:
        """Get the avatar of the inactive player"""
        return self.p2_avatar if self.active_player == "p1" else self.p1_avatar

    def get_active_zones(self) -> PlayerZones:
        """Get zones for active player"""
        return self.p1_zones if self.active_player == "p1" else self.p2_zones

    def get_inactive_zones(self) -> PlayerZones:
        """Get zones for inactive player"""
        return self.p2_zones if self.active_player == "p1" else self.p1_zones

    def get_active_mana(self) -> int:
        """Get mana pool for active player"""
        return self.p1_mana if self.active_player == "p1" else self.p2_mana

    def set_active_mana(self, mana: int):
        """Set mana pool for active player"""
        if self.active_player == "p1":
            self.p1_mana = mana
        else:
            self.p2_mana = mana

    def compute_threshold(self, player: Literal["p1", "p2"]) -> Thresholds:
        """
        Compute elemental threshold available to player (pg 18).

        Threshold is NEVER stored directly on cards and is NEVER spent.
        It is derived exclusively from ACTIVE EFFECTS:

        - Sites create a permanent PROVIDE_THRESHOLD ActiveEffect when placed
          (expires_turn=None) via play_site() → the effect engine.
        - Temporary bonuses (e.g. Algae Bloom Genesis) create a GAIN_THRESHOLD
          ActiveEffect with expires_turn set to the current turn.

        Both are expressed as ActiveEffect(effect_type="provides_threshold")
        on the site card.  Expired effects (expires_turn < state.turn) are
        skipped automatically.
        """
        result = Thresholds()
        for square in self.board.squares.values():
            if square is None or square.owner != player:
                continue
            for eff in square.site.active_effects:
                if eff.effect_type != "provides_threshold":
                    continue
                if eff.expires_turn is not None and self.turn > eff.expires_turn:
                    continue
                result.air += eff.metadata.get("air", 0)
                result.earth += eff.metadata.get("earth", 0)
                result.fire += eff.metadata.get("fire", 0)
                result.water += eff.metadata.get("water", 0)
        return result

    def get_card(self, instance_id: str) -> Optional[Card]:
        """Get a card by instance ID"""
        return self.all_cards.get(instance_id)

    def register_card(self, card: Card):
        """Register a card in the lookup table"""
        self.all_cards[card.instance_id] = card

    def is_game_over(self) -> bool:
        """Check if game is over"""
        return self.game_over or self.winner is not None

    def check_win_conditions(self):
        """
        Check win conditions and update game_over/winner
        Death's Door-aware:
        - 0 life enters death's door (no immediate loss)
        - death blow resolution is handled by apply_damage_to_avatar()
        Also check for empty decks
        """
        if self.game_over or self.winner is not None:
            return

        # Normalize avatar life/death's door state without auto-ending the game.
        for avatar in (self.p1_avatar, self.p2_avatar):
            if avatar.life <= 0 and not avatar.at_deaths_door:
                avatar.life = 0
                avatar.at_deaths_door = True
                avatar.deaths_door_immunity_turn = self.turn
            elif avatar.life < 0:
                avatar.life = 0
        
        # Check empty decks (attempting to draw from empty deck = loss)
        # This is checked during draw phase, not here


def effective_attack(card: Card, state: 'GameState') -> int:
    """
    Return the card's effective attack value including all active power bonuses.

    Bonuses are stored in card.active_effects (applied by the effects engine,
    e.g. via PICK_UP_ARTIFACT).  The base card.attack is never mutated.
    Expired effects (expires_turn < state.turn) are skipped.
    """
    base = card.attack or 0
    for effect in card.active_effects:
        if effect.expires_turn is not None and state.turn > effect.expires_turn:
            continue
        if effect.effect_type == "power_bonus":
            base += effect.amount
    return base

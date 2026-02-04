"""
Sorcery: Contested Realm - Game Engine
A deterministic state machine for the Sorcery TCG

Version 0.1 - Basic Engine
"""

from .models import (
    GameState, Card, Avatar, Board, Position, Location,
    CardType, Rarity, Element, Region, Phase,
    Thresholds, SiteSquare, PlayerZones
)

from .setup import (
    create_initial_game_state,
    validate_deck,
    shuffle_deck,
    execute_mulligan,
    get_avatar_starting_position,
    must_establish_domain
)

from .actions import (
    ValidationResult,
    play_site,
    cast_minion,
    cast_artifact,
    advance_phase,
    start_phase,
    end_phase,
    validate_site_placement,
    validate_spell_cast,
    validate_minion_summon,
    validate_avatar_play_site
)

__version__ = "0.1.0"
__author__ = "Filipe & Claude"

__all__ = [
    # Core models
    'GameState', 'Card', 'Avatar', 'Board', 'Position', 'Location',
    'CardType', 'Rarity', 'Element', 'Region', 'Phase',
    'Thresholds', 'SiteSquare', 'PlayerZones',
    
    # Setup functions
    'create_initial_game_state', 'validate_deck', 'shuffle_deck',
    'execute_mulligan', 'get_avatar_starting_position', 
    'must_establish_domain',
    
    # Action functions
    'ValidationResult', 'play_site', 'cast_minion', 'cast_artifact',
    'advance_phase', 'start_phase', 'end_phase',
    
    # Validation functions
    'validate_site_placement', 'validate_spell_cast',
    'validate_minion_summon', 'validate_avatar_play_site',
]

"""
Tests for state_consistency module.

Aligned with current checker behavior:
- duplicate locations are invalid
- multiple board-region placements are also currently invalid
- find_card_location returns detailed board location strings
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from models import GameState, Card, CardType, Rarity, Board, PlayerZones, Position, SiteSquare
from state_consistency import (
    validate_state_consistency,
    validate_runtime_invariants,
    find_card_location,
)
from actions import check_minion_deaths

def create_test_card(instance_id: str, owner: str = "p1") -> Card:
    return Card(
        instance_id=instance_id,
        card_id=1,
        name=f"Test Card {instance_id}",
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="test",
        variant_id=1,
        attack=1,
        defence=1,
    )

def create_state() -> GameState:
    return GameState(
        player_ids=["p1", "p2"],
        p1_avatar=None,
        p2_avatar=None,
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        turn=1,
    )

def ensure_square(state: GameState, pos: Position):
    if pos not in state.board.squares or state.board.squares[pos] is None:
        state.board.squares[pos] = SiteSquare(position=pos, site=None, owner="p1")

def test_card_in_multiple_zones_is_invalid():
    state = create_state()
    card = create_test_card("test_card_1", "p1")

    state.p1_zones.hand.append(card)

    pos = Position(1, 1)
    ensure_square(state, pos)
    state.board.squares[pos].units_on_surface.append(card.instance_id)

    is_valid, errors = validate_state_consistency(state)

    assert not is_valid
    assert len(errors) > 0
    assert "multiple locations" in errors[0].lower()

def test_card_in_multiple_regions_is_invalid_current_checker():
    state = create_state()
    card = create_test_card("oversized_minion", "p1")

    pos = Position(1, 1)
    ensure_square(state, pos)
    state.board.squares[pos].units_on_surface.append(card.instance_id)
    state.board.squares[pos].units_underground.append(card.instance_id)

    is_valid, errors = validate_state_consistency(state)

    assert not is_valid
    assert len(errors) > 0

def test_find_location_returns_detailed_board_location():
    state = create_state()
    card = create_test_card("test_card_2", "p1")

    pos = Position(2, 2)
    ensure_square(state, pos)
    state.board.squares[pos].units_on_surface.append(card.instance_id)

    location = find_card_location(state, card.instance_id)
    assert location is not None
    assert location.startswith("board_")
    assert "surface" in location

    state.board.squares[pos].units_underground.append(card.instance_id)
    location2 = find_card_location(state, card.instance_id)
    assert location2 is not None
    assert location2.startswith("board_")

def test_card_in_hand_only_is_valid():
    state = create_state()
    card = create_test_card("test_card_3", "p1")
    state.p1_zones.hand.append(card)

    is_valid, errors = validate_state_consistency(state)

    assert is_valid
    assert len(errors) == 0


def test_runtime_invariants_detect_dead_minion_on_board():
    state = create_state()
    card = create_test_card("dead_minion_1", "p1")
    card.defence = 1
    card.damage = 1
    state.register_card(card)

    pos = Position(1, 1)
    ensure_square(state, pos)
    state.board.squares[pos].units_on_surface.append(card.instance_id)

    is_valid, errors = validate_runtime_invariants(state)
    assert not is_valid
    assert any("Destroyed unit still on board" in err for err in errors)


def test_runtime_invariants_detect_unknown_board_reference():
    state = create_state()
    pos = Position(2, 2)
    ensure_square(state, pos)
    state.board.squares[pos].units_on_surface.append("missing_instance")

    is_valid, errors = validate_runtime_invariants(state)
    assert not is_valid
    assert any("Unknown instance_id on board" in err for err in errors)


def test_check_minion_deaths_handles_zero_defence_minion():
    state = create_state()
    card = create_test_card("zero_def_minion", "p1")
    card.defence = 0
    card.damage = 0
    state.register_card(card)

    pos = Position(1, 1)
    ensure_square(state, pos)
    state.board.squares[pos].units_on_surface.append(card.instance_id)

    no_damage_state = check_minion_deaths(state)
    no_damage_square = no_damage_state.board.get_square(pos)
    assert card.instance_id in no_damage_square.units_on_surface
    assert not any(c.instance_id == card.instance_id for c in no_damage_state.p1_zones.graveyard)

    state_with_damage = create_state()
    damaged_card = create_test_card("zero_def_minion_dmg", "p1")
    damaged_card.defence = 0
    damaged_card.damage = 1
    state_with_damage.register_card(damaged_card)
    ensure_square(state_with_damage, pos)
    state_with_damage.board.squares[pos].units_on_surface.append(damaged_card.instance_id)

    damaged_state = check_minion_deaths(state_with_damage)
    damaged_square = damaged_state.board.get_square(pos)
    assert damaged_card.instance_id not in damaged_square.units_on_surface
    assert any(c.instance_id == damaged_card.instance_id for c in damaged_state.p1_zones.graveyard)

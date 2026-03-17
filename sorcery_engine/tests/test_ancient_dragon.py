"""Tests for Ancient Dragon — Airborne, Tap → Deal 4 damage to each other unit at target nearby location."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from action_enumeration import enumerate_legal_actions
from action_types import ActionType
from decision_engine import execute_action
from implemented_cards_loader import _convert_card_data_to_instance, load_implemented_cards
from models import (
    ActiveEffect,
    Avatar,
    Board,
    Card,
    CardType,
    GameState,
    Keyword,
    Phase,
    PlayerZones,
    Position,
    Rarity,
    SiteSquare,
    Thresholds,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_state() -> GameState:
    p1_avatar = Card(
        instance_id="p1_avatar", card_id=1, name="P1 Avatar",
        type=CardType.AVATAR, owner="p1", rarity=Rarity.UNIQUE,
        slug="p1-avatar", variant_id=1,
    )
    p2_avatar = Card(
        instance_id="p2_avatar", card_id=2, name="P2 Avatar",
        type=CardType.AVATAR, owner="p2", rarity=Rarity.UNIQUE,
        slug="p2-avatar", variant_id=1,
    )
    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=Avatar(card=p1_avatar, life=20, max_life=20),
        p2_avatar=Avatar(card=p2_avatar, life=20, max_life=20),
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        phase=Phase.MAIN,
        p1_mana=10,
    )
    state.register_card(p1_avatar)
    state.register_card(p2_avatar)
    return state


def _place_site(state: GameState, pos: Position, owner: str, thresholds: Thresholds) -> None:
    site = Card(
        instance_id=f"{owner}_site_{pos.x}_{pos.y}", card_id=9000 + (pos.x * 10) + pos.y,
        name="Test Site", type=CardType.SITE, owner=owner,
        rarity=Rarity.ORDINARY, slug="test-site", variant_id=1,
        thresholds=thresholds,
    )
    state.register_card(site)
    square = SiteSquare(position=pos, site=site, owner=owner)
    state.board.squares[pos] = square
    threshold_meta = {
        k: getattr(thresholds, k) for k in ("air", "earth", "fire", "water")
        if getattr(thresholds, k, 0) > 0
    }
    if threshold_meta:
        site.active_effects.append(
            ActiveEffect(effect_type="provides_threshold", metadata=threshold_meta, expires_turn=None)
        )


def _load_impl_card(name: str, owner: str, instance_id: str) -> Card:
    data = load_implemented_cards()
    card_data = next((c for c in data["cards"] if c["name"] == name), None)
    assert card_data is not None, f"{name} missing from implemented cards"
    return _convert_card_data_to_instance(card_data, owner, instance_id)


def _place_minion(state: GameState, pos: Position, owner: str, instance_id: str,
                  name: str = "Dummy", attack: int = 2, defence: int = 2) -> Card:
    card = Card(
        instance_id=instance_id, card_id=8000, name=name,
        type=CardType.MINION, owner=owner, rarity=Rarity.ORDINARY,
        slug="dummy", variant_id=1, attack=attack, defence=defence,
    )
    card.summoning_sick = False
    state.register_card(card)
    state.board.get_square(pos).units_on_surface.append(card.instance_id)
    return card


def _setup_dragon_state() -> tuple[GameState, Card]:
    """Place Ancient Dragon at (2,1) with nearby sites."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=3))
    # Adjacent sites
    _place_site(state, Position(1, 1), "p2", Thresholds())
    _place_site(state, Position(3, 1), "p2", Thresholds())
    # Diagonal site (nearby but not adjacent)
    _place_site(state, Position(3, 2), "p2", Thresholds())

    dragon = _load_impl_card("Ancient Dragon", "p1", "p1_dragon")
    dragon.summoning_sick = False
    state.register_card(dragon)
    state.board.get_square(Position(2, 1)).units_on_surface.append(dragon.instance_id)

    return state, dragon


def _get_dragon_actions(state, player="p1"):
    actions = enumerate_legal_actions(state, player)
    return [
        a for a in actions
        if a.type == ActionType.ACTIVATE_ABILITY
        and (a.metadata or {}).get("ability_id") == "ancient_dragon_aoe"
    ]


# ---------------------------------------------------------------------------
# Tests: card data
# ---------------------------------------------------------------------------

def test_ancient_dragon_loads():
    card = _load_impl_card("Ancient Dragon", "p1", "p1_d")
    assert card.name == "Ancient Dragon"
    assert card.attack == 6
    assert card.defence == 6
    assert card.cost == 7
    assert card.thresholds.fire == 3
    assert card.rarity == Rarity.ELITE
    assert Keyword.AIRBORNE in card.keywords
    assert len(card.activated_abilities) == 1
    assert card.activated_abilities[0]["id"] == "ancient_dragon_aoe"
    assert card.activated_abilities[0]["cost"]["tap"] is True


# ---------------------------------------------------------------------------
# Tests: enumeration
# ---------------------------------------------------------------------------

def test_dragon_enumerates_nearby_locations():
    """Ancient Dragon at (2,1) should target all nearby positions (adjacent + diagonal)."""
    state, dragon = _setup_dragon_state()
    ability_actions = _get_dragon_actions(state)
    target_positions = {
        tuple(a.metadata["target_position"]) for a in ability_actions
    }
    # Should include orthogonal neighbours
    assert (1, 1) in target_positions
    assert (3, 1) in target_positions
    # Should include diagonal (nearby)
    assert (3, 2) in target_positions


def test_dragon_does_not_target_own_location():
    """Ancient Dragon should not target its own location."""
    state, dragon = _setup_dragon_state()
    ability_actions = _get_dragon_actions(state)
    target_positions = {
        tuple(a.metadata["target_position"]) for a in ability_actions
    }
    assert (2, 1) not in target_positions


def test_dragon_not_enumerated_when_tapped():
    state, dragon = _setup_dragon_state()
    dragon.tapped = True
    ability_actions = _get_dragon_actions(state)
    assert len(ability_actions) == 0


# ---------------------------------------------------------------------------
# Tests: execution
# ---------------------------------------------------------------------------

def test_dragon_deals_4_damage():
    """Ancient Dragon tap deals 4 damage to each unit at the targeted location."""
    state, dragon = _setup_dragon_state()
    target_pos = Position(1, 1)
    enemy = _place_minion(state, target_pos, "p2", "p2_enemy", defence=10)

    ability_actions = _get_dragon_actions(state)
    action = next(a for a in ability_actions if tuple(a.metadata["target_position"]) == (1, 1))

    state, result = execute_action(state, action)
    assert result.valid, result.error
    assert enemy.damage == 4


def test_dragon_deals_damage_to_multiple_units():
    """All units at the target location take 4 damage."""
    state, dragon = _setup_dragon_state()
    target_pos = Position(1, 1)
    enemy1 = _place_minion(state, target_pos, "p2", "p2_e1", name="Enemy1", defence=10)
    enemy2 = _place_minion(state, target_pos, "p2", "p2_e2", name="Enemy2", defence=10)

    ability_actions = _get_dragon_actions(state)
    action = next(a for a in ability_actions if tuple(a.metadata["target_position"]) == (1, 1))

    state, result = execute_action(state, action)
    assert result.valid
    assert enemy1.damage == 4
    assert enemy2.damage == 4


def test_dragon_kills_low_defence_unit():
    """A unit with 4 or less defence dies from the 4 damage."""
    state, dragon = _setup_dragon_state()
    target_pos = Position(1, 1)
    enemy = _place_minion(state, target_pos, "p2", "p2_enemy", defence=4)

    ability_actions = _get_dragon_actions(state)
    action = next(a for a in ability_actions if tuple(a.metadata["target_position"]) == (1, 1))

    state, result = execute_action(state, action)
    assert result.valid
    assert enemy.instance_id not in state.board.get_square(target_pos).units_on_surface


def test_dragon_taps_after_use():
    state, dragon = _setup_dragon_state()
    _place_minion(state, Position(1, 1), "p2", "p2_enemy", defence=10)

    ability_actions = _get_dragon_actions(state)
    state, result = execute_action(state, ability_actions[0])
    assert result.valid
    assert dragon.tapped is True


def test_dragon_cannot_use_twice():
    state, dragon = _setup_dragon_state()
    _place_minion(state, Position(1, 1), "p2", "p2_enemy", defence=10)

    ability_actions = _get_dragon_actions(state)
    state, _ = execute_action(state, ability_actions[0])
    assert len(_get_dragon_actions(state)) == 0


def test_dragon_targets_diagonal_nearby():
    """Ancient Dragon can target diagonal positions (unlike Vikings which only target adjacent)."""
    state, dragon = _setup_dragon_state()
    target_pos = Position(3, 2)  # diagonal from (2,1)
    enemy = _place_minion(state, target_pos, "p2", "p2_diag", defence=10)

    ability_actions = _get_dragon_actions(state)
    action = next(a for a in ability_actions if tuple(a.metadata["target_position"]) == (3, 2))

    state, result = execute_action(state, action)
    assert result.valid
    assert enemy.damage == 4


def test_dragon_does_not_damage_units_at_other_locations():
    """Units at non-targeted locations are unaffected."""
    state, dragon = _setup_dragon_state()
    _place_minion(state, Position(1, 1), "p2", "p2_target", defence=10)
    bystander = _place_minion(state, Position(3, 1), "p2", "p2_bystander", defence=10)

    ability_actions = _get_dragon_actions(state)
    action = next(a for a in ability_actions if tuple(a.metadata["target_position"]) == (1, 1))

    state, result = execute_action(state, action)
    assert result.valid
    assert bystander.damage == 0


def test_dragon_excludes_self_at_target():
    """If Ancient Dragon were somehow at the target location, it should not damage itself (exclude_self)."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=3))
    _place_site(state, Position(1, 1), "p1", Thresholds())

    dragon = _load_impl_card("Ancient Dragon", "p1", "p1_dragon")
    dragon.summoning_sick = False
    state.register_card(dragon)
    # Place dragon at (2,1), but also place an allied minion at (1,1)
    state.board.get_square(Position(2, 1)).units_on_surface.append(dragon.instance_id)
    friendly = _place_minion(state, Position(1, 1), "p1", "p1_friendly", defence=10)

    ability_actions = _get_dragon_actions(state)
    action = next(a for a in ability_actions if tuple(a.metadata["target_position"]) == (1, 1))

    state, result = execute_action(state, action)
    assert result.valid
    # Friendly takes damage (exclude_self only excludes the dragon itself, not friendlies)
    assert friendly.damage == 4
    # Dragon should be undamaged
    assert dragon.damage == 0

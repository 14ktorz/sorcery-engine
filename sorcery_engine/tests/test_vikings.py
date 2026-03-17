"""Tests for Vikings — activated ability: Tap → Deal 2 damage to each unit at target adjacent location."""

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
        p1_mana=5,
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
    """Place a simple minion on the board at pos."""
    card = Card(
        instance_id=instance_id, card_id=8000, name=name,
        type=CardType.MINION, owner=owner, rarity=Rarity.ORDINARY,
        slug="dummy", variant_id=1, attack=attack, defence=defence,
    )
    card.summoning_sick = False
    state.register_card(card)
    state.board.get_square(pos).units_on_surface.append(card.instance_id)
    return card


def _setup_vikings_state() -> tuple[GameState, Card]:
    """Place Vikings at (2,1) with adjacent sites at (1,1) and (3,1)."""
    state = _make_state()
    # Vikings site
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))
    # Adjacent sites
    _place_site(state, Position(1, 1), "p2", Thresholds())
    _place_site(state, Position(3, 1), "p2", Thresholds())

    vikings = _load_impl_card("Vikings", "p1", "p1_vikings")
    vikings.summoning_sick = False
    state.register_card(vikings)
    state.board.get_square(Position(2, 1)).units_on_surface.append(vikings.instance_id)

    return state, vikings


def _get_vikings_actions(state, player="p1"):
    actions = enumerate_legal_actions(state, player)
    return [
        a for a in actions
        if a.type == ActionType.ACTIVATE_ABILITY
        and (a.metadata or {}).get("ability_id") == "vikings_aoe"
    ]


# ---------------------------------------------------------------------------
# Tests: card data
# ---------------------------------------------------------------------------

def test_vikings_loads():
    card = _load_impl_card("Vikings", "p1", "p1_v")
    assert card.name == "Vikings"
    assert card.attack == 4
    assert card.defence == 4
    assert card.cost == 5
    assert card.thresholds.fire == 2
    assert len(card.activated_abilities) == 1
    assert card.activated_abilities[0]["id"] == "vikings_aoe"
    assert card.activated_abilities[0]["cost"]["tap"] is True


# ---------------------------------------------------------------------------
# Tests: enumeration
# ---------------------------------------------------------------------------

def test_vikings_enumerates_one_action_per_adjacent_location():
    """Vikings at (2,1) targets all 4 orthogonal neighbours: (1,1), (3,1), (2,0), (2,2)."""
    state, vikings = _setup_vikings_state()
    ability_actions = _get_vikings_actions(state)
    assert len(ability_actions) == 4
    target_positions = {
        tuple(a.metadata["target_position"]) for a in ability_actions
    }
    assert target_positions == {(1, 1), (3, 1), (2, 0), (2, 2)}


def test_vikings_not_enumerated_when_tapped():
    state, vikings = _setup_vikings_state()
    vikings.tapped = True
    ability_actions = _get_vikings_actions(state)
    assert len(ability_actions) == 0


def test_vikings_does_not_target_diagonal():
    """Diagonal positions should NOT be valid targets (adjacent = orthogonal only)."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))

    vikings = _load_impl_card("Vikings", "p1", "p1_vikings")
    vikings.summoning_sick = False
    state.register_card(vikings)
    state.board.get_square(Position(2, 1)).units_on_surface.append(vikings.instance_id)

    ability_actions = _get_vikings_actions(state)
    target_positions = {tuple(a.metadata["target_position"]) for a in ability_actions}
    # (3,2) is diagonal to (2,1) — should NOT be in targets
    assert (3, 2) not in target_positions
    # But orthogonal neighbours should be present
    assert (1, 1) in target_positions
    assert (3, 1) in target_positions


def test_vikings_does_not_target_own_location():
    """Vikings should not target their own location."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))

    vikings = _load_impl_card("Vikings", "p1", "p1_vikings")
    vikings.summoning_sick = False
    state.register_card(vikings)
    state.board.get_square(Position(2, 1)).units_on_surface.append(vikings.instance_id)

    ability_actions = _get_vikings_actions(state)
    target_positions = {tuple(a.metadata["target_position"]) for a in ability_actions}
    assert (2, 1) not in target_positions


# ---------------------------------------------------------------------------
# Tests: execution
# ---------------------------------------------------------------------------

def test_vikings_deals_damage_to_units_at_target():
    """Viking tap deals 2 damage to each unit at the targeted adjacent location."""
    state, vikings = _setup_vikings_state()
    target_pos = Position(1, 1)
    enemy = _place_minion(state, target_pos, "p2", "p2_enemy", defence=5)

    ability_actions = _get_vikings_actions(state)
    action = next(a for a in ability_actions if tuple(a.metadata["target_position"]) == (1, 1))

    state, result = execute_action(state, action)
    assert result.valid, result.error
    assert enemy.damage == 2


def test_vikings_deals_damage_to_multiple_units():
    """All units at the target location take 2 damage."""
    state, vikings = _setup_vikings_state()
    target_pos = Position(1, 1)
    enemy1 = _place_minion(state, target_pos, "p2", "p2_e1", name="Enemy1", defence=5)
    enemy2 = _place_minion(state, target_pos, "p2", "p2_e2", name="Enemy2", defence=5)

    ability_actions = _get_vikings_actions(state)
    action = next(a for a in ability_actions if tuple(a.metadata["target_position"]) == (1, 1))

    state, result = execute_action(state, action)
    assert result.valid
    assert enemy1.damage == 2
    assert enemy2.damage == 2


def test_vikings_taps_after_use():
    """Using the ability taps Vikings."""
    state, vikings = _setup_vikings_state()
    _place_minion(state, Position(1, 1), "p2", "p2_enemy", defence=5)

    ability_actions = _get_vikings_actions(state)
    action = ability_actions[0]

    state, result = execute_action(state, action)
    assert result.valid
    assert vikings.tapped is True


def test_vikings_cannot_use_twice():
    """After using the ability (tapped), it cannot be used again."""
    state, vikings = _setup_vikings_state()
    _place_minion(state, Position(1, 1), "p2", "p2_enemy", defence=5)

    ability_actions = _get_vikings_actions(state)
    state, _ = execute_action(state, ability_actions[0])

    assert len(_get_vikings_actions(state)) == 0


def test_vikings_kills_low_defence_unit():
    """A unit with 2 or less defence dies from Vikings' 2 damage."""
    state, vikings = _setup_vikings_state()
    target_pos = Position(1, 1)
    enemy = _place_minion(state, target_pos, "p2", "p2_enemy", defence=2)

    ability_actions = _get_vikings_actions(state)
    action = next(a for a in ability_actions if tuple(a.metadata["target_position"]) == (1, 1))

    state, result = execute_action(state, action)
    assert result.valid
    # Unit should be dead (removed from board)
    assert enemy.instance_id not in state.board.get_square(target_pos).units_on_surface


def test_vikings_does_not_damage_units_at_other_locations():
    """Units at non-targeted adjacent locations are unaffected."""
    state, vikings = _setup_vikings_state()
    target_pos = Position(1, 1)
    other_pos = Position(3, 1)
    _place_minion(state, target_pos, "p2", "p2_target", defence=5)
    bystander = _place_minion(state, other_pos, "p2", "p2_bystander", defence=5)

    ability_actions = _get_vikings_actions(state)
    action = next(a for a in ability_actions if tuple(a.metadata["target_position"]) == (1, 1))

    state, result = execute_action(state, action)
    assert result.valid
    assert bystander.damage == 0


def test_vikings_damages_friendly_units_at_target():
    """Vikings' ability damages ALL units at the target, including friendly ones."""
    state, vikings = _setup_vikings_state()
    target_pos = Position(1, 1)
    # Place a friendly unit at the target location
    _place_site(state, target_pos, "p1", Thresholds())  # override to p1-owned
    friendly = _place_minion(state, target_pos, "p1", "p1_friendly", defence=5)

    ability_actions = _get_vikings_actions(state)
    action = next(a for a in ability_actions if tuple(a.metadata["target_position"]) == (1, 1))

    state, result = execute_action(state, action)
    assert result.valid
    assert friendly.damage == 2

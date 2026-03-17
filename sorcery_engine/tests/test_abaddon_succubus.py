"""Tests for Abaddon Succubus — activated ability: Once per turn, may lure target adjacent enemy minion
to source position, deal 2 damage, heal 2."""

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


def _setup_succubus_state() -> tuple[GameState, Card]:
    """Place Abaddon Succubus at (2,1) with adjacent sites."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(water=2))
    _place_site(state, Position(1, 1), "p2", Thresholds())
    _place_site(state, Position(3, 1), "p2", Thresholds())

    succubus = _load_impl_card("Abaddon Succubus", "p1", "p1_succubus")
    succubus.summoning_sick = False
    state.register_card(succubus)
    state.board.get_square(Position(2, 1)).units_on_surface.append(succubus.instance_id)

    return state, succubus


def _get_lure_actions(state, player="p1"):
    actions = enumerate_legal_actions(state, player)
    return [
        a for a in actions
        if a.type == ActionType.ACTIVATE_ABILITY
        and (a.metadata or {}).get("ability_id") == "lure_adjacent_enemy"
    ]


# ---------------------------------------------------------------------------
# Tests: card data
# ---------------------------------------------------------------------------

def test_succubus_loads():
    card = _load_impl_card("Abaddon Succubus", "p1", "p1_s")
    assert card.name == "Abaddon Succubus"
    assert card.attack == 3
    assert card.defence == 3
    assert card.cost == 4
    assert card.thresholds.water == 2
    assert card.rarity == Rarity.ELITE
    assert len(card.activated_abilities) == 1
    assert card.activated_abilities[0]["id"] == "lure_adjacent_enemy"
    assert card.activated_abilities[0]["cost"]["once_per_turn"] is True


# ---------------------------------------------------------------------------
# Tests: enumeration
# ---------------------------------------------------------------------------

def test_enumerates_one_action_per_adjacent_enemy_minion():
    """One lure action per adjacent enemy minion."""
    state, succubus = _setup_succubus_state()
    _place_minion(state, Position(1, 1), "p2", "p2_e1", name="Enemy1", defence=5)
    _place_minion(state, Position(3, 1), "p2", "p2_e2", name="Enemy2", defence=5)

    lure_actions = _get_lure_actions(state)
    assert len(lure_actions) == 2
    target_ids = {a.metadata["target_card_id"] for a in lure_actions}
    assert target_ids == {"p2_e1", "p2_e2"}


def test_does_not_target_friendly_minion():
    """Lure only targets enemy minions, not friendly ones."""
    state, succubus = _setup_succubus_state()
    _place_minion(state, Position(1, 1), "p1", "p1_friendly", name="Friendly", defence=5)
    _place_minion(state, Position(3, 1), "p2", "p2_enemy", name="Enemy", defence=5)

    lure_actions = _get_lure_actions(state)
    assert len(lure_actions) == 1
    assert lure_actions[0].metadata["target_card_id"] == "p2_enemy"


def test_does_not_target_avatar():
    """Lure targets enemy minions only, not avatars."""
    state, succubus = _setup_succubus_state()
    # Place p2 avatar adjacent
    state.p2_avatar.position = Position(1, 1)

    lure_actions = _get_lure_actions(state)
    assert len(lure_actions) == 0


def test_no_actions_when_no_adjacent_enemy_minions():
    """No lure actions when there are no adjacent enemy minions."""
    state, succubus = _setup_succubus_state()

    lure_actions = _get_lure_actions(state)
    assert len(lure_actions) == 0


def test_once_per_turn_prevents_second_use():
    """After using lure once, cannot use again this turn."""
    state, succubus = _setup_succubus_state()
    _place_minion(state, Position(1, 1), "p2", "p2_e1", name="Enemy1", defence=5)
    _place_minion(state, Position(3, 1), "p2", "p2_e2", name="Enemy2", defence=5)

    lure_actions = _get_lure_actions(state)
    state, result = execute_action(state, lure_actions[0])
    assert result.valid

    # Should have no more lure actions
    assert len(_get_lure_actions(state)) == 0


# ---------------------------------------------------------------------------
# Tests: execution — movement
# ---------------------------------------------------------------------------

def test_lure_moves_enemy_to_succubus_position():
    """Lured enemy minion moves to the Succubus's position."""
    state, succubus = _setup_succubus_state()
    enemy = _place_minion(state, Position(1, 1), "p2", "p2_enemy", name="Enemy", defence=5)

    lure_actions = _get_lure_actions(state)
    assert len(lure_actions) == 1
    state, result = execute_action(state, lure_actions[0])
    assert result.valid

    # Enemy should now be at the Succubus's position (2, 1)
    succubus_sq = state.board.get_square(Position(2, 1))
    assert enemy.instance_id in succubus_sq.units_on_surface
    # Enemy should be removed from original position
    enemy_sq = state.board.get_square(Position(1, 1))
    assert enemy.instance_id not in enemy_sq.units_on_surface


def test_lure_deals_2_damage_to_target():
    """Lured enemy takes 2 damage."""
    state, succubus = _setup_succubus_state()
    enemy = _place_minion(state, Position(1, 1), "p2", "p2_enemy", name="Enemy", defence=5)

    lure_actions = _get_lure_actions(state)
    state, result = execute_action(state, lure_actions[0])
    assert result.valid
    assert enemy.damage == 2


def test_lure_heals_controller_by_2():
    """Controller gains 2 life after lure."""
    state, succubus = _setup_succubus_state()
    state.p1_avatar.life = 15
    _place_minion(state, Position(1, 1), "p2", "p2_enemy", name="Enemy", defence=5)

    lure_actions = _get_lure_actions(state)
    state, result = execute_action(state, lure_actions[0])
    assert result.valid
    assert state.p1_avatar.life == 17


def test_lure_kills_low_defence_minion():
    """A minion with 2 or less defence dies from lure damage."""
    state, succubus = _setup_succubus_state()
    enemy = _place_minion(state, Position(1, 1), "p2", "p2_enemy", name="Weakling", defence=2)

    lure_actions = _get_lure_actions(state)
    state, result = execute_action(state, lure_actions[0])
    assert result.valid
    # Enemy should be dead (removed from board)
    succubus_sq = state.board.get_square(Position(2, 1))
    assert enemy.instance_id not in succubus_sq.units_on_surface


def test_lure_does_not_tap_succubus():
    """Lure has no tap cost — Succubus stays untapped."""
    state, succubus = _setup_succubus_state()
    _place_minion(state, Position(1, 1), "p2", "p2_enemy", name="Enemy", defence=5)

    lure_actions = _get_lure_actions(state)
    state, result = execute_action(state, lure_actions[0])
    assert result.valid
    assert succubus.tapped is False


def test_lure_heal_capped_at_max_life():
    """Heal does not exceed max life."""
    state, succubus = _setup_succubus_state()
    state.p1_avatar.life = 20  # already at max
    _place_minion(state, Position(1, 1), "p2", "p2_enemy", name="Enemy", defence=5)

    lure_actions = _get_lure_actions(state)
    state, result = execute_action(state, lure_actions[0])
    assert result.valid
    assert state.p1_avatar.life == 20  # still capped

"""Tests for Field Laborers — activated ability: Tap -> Gain (2) this turn."""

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


def _setup_field_laborers_state() -> tuple[GameState, Card]:
    """Place a Field Laborers unit on the board, untapped, not summoning-sick."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=2))

    fl = _load_impl_card("Field Laborers", "p1", "p1_fl")
    fl.summoning_sick = False
    state.register_card(fl)
    state.board.get_square(pos).units_on_surface.append(fl.instance_id)

    return state, fl


# ---------------------------------------------------------------------------
# Tests: card data
# ---------------------------------------------------------------------------

def test_field_laborers_loads():
    card = _load_impl_card("Field Laborers", "p1", "p1_fl")
    assert card.name == "Field Laborers"
    assert card.attack == 2
    assert card.defence == 2
    assert card.cost == 3
    assert card.thresholds.earth == 2
    assert len(card.activated_abilities) == 1
    assert card.activated_abilities[0]["id"] == "gain_mana"
    assert card.activated_abilities[0]["cost"]["tap"] is True


# ---------------------------------------------------------------------------
# Tests: enumeration
# ---------------------------------------------------------------------------

def test_gain_mana_enumerated_when_untapped():
    """Ability appears in legal actions when the unit is untapped."""
    state, fl = _setup_field_laborers_state()

    actions = enumerate_legal_actions(state, "p1")
    ability_actions = [
        a for a in actions
        if a.type == ActionType.ACTIVATE_ABILITY
        and (a.metadata or {}).get("ability_id") == "gain_mana"
    ]
    assert len(ability_actions) == 1
    assert ability_actions[0].source_id == fl.instance_id


def test_gain_mana_not_enumerated_when_tapped():
    """Ability NOT available when the unit is already tapped."""
    state, fl = _setup_field_laborers_state()
    fl.tapped = True

    actions = enumerate_legal_actions(state, "p1")
    ability_actions = [
        a for a in actions
        if a.type == ActionType.ACTIVATE_ABILITY
        and (a.metadata or {}).get("ability_id") == "gain_mana"
        and a.source_id == fl.instance_id
    ]
    assert len(ability_actions) == 0


def test_gain_mana_not_enumerated_when_summoning_sick():
    """Summoning-sick units cannot use activated abilities (they are tapped)."""
    state, fl = _setup_field_laborers_state()
    fl.summoning_sick = True
    fl.tapped = True  # summoning-sick units enter tapped

    actions = enumerate_legal_actions(state, "p1")
    ability_actions = [
        a for a in actions
        if a.type == ActionType.ACTIVATE_ABILITY
        and (a.metadata or {}).get("ability_id") == "gain_mana"
        and a.source_id == fl.instance_id
    ]
    assert len(ability_actions) == 0


# ---------------------------------------------------------------------------
# Tests: execution
# ---------------------------------------------------------------------------

def test_gain_mana_execution_adds_mana():
    """Executing the ability gains 2 mana for the controller."""
    state, _ = _setup_field_laborers_state()
    initial_mana = state.p1_mana

    actions = enumerate_legal_actions(state, "p1")
    ability_action = next(
        a for a in actions
        if a.type == ActionType.ACTIVATE_ABILITY
        and (a.metadata or {}).get("ability_id") == "gain_mana"
    )

    state, result = execute_action(state, ability_action)
    assert result.valid, result.error
    assert state.p1_mana == initial_mana + 2


def test_gain_mana_execution_taps_unit():
    """Executing the ability taps the Field Laborers unit."""
    state, fl = _setup_field_laborers_state()

    actions = enumerate_legal_actions(state, "p1")
    ability_action = next(
        a for a in actions
        if a.type == ActionType.ACTIVATE_ABILITY
        and (a.metadata or {}).get("ability_id") == "gain_mana"
    )

    state, result = execute_action(state, ability_action)
    assert result.valid
    assert fl.tapped is True


def test_gain_mana_cannot_use_twice():
    """After tapping, the ability is no longer available (tap cost blocks re-use)."""
    state, fl = _setup_field_laborers_state()

    actions = enumerate_legal_actions(state, "p1")
    ability_action = next(
        a for a in actions
        if a.type == ActionType.ACTIVATE_ABILITY
        and (a.metadata or {}).get("ability_id") == "gain_mana"
    )

    state, _ = execute_action(state, ability_action)

    # Now enumerate again — ability should NOT appear
    actions_after = enumerate_legal_actions(state, "p1")
    ability_actions_after = [
        a for a in actions_after
        if a.type == ActionType.ACTIVATE_ABILITY
        and (a.metadata or {}).get("ability_id") == "gain_mana"
        and a.source_id == fl.instance_id
    ]
    assert len(ability_actions_after) == 0


def test_multiple_field_laborers_each_enumerate():
    """Two Field Laborers on the board each produce an activated ability action."""
    state = _make_state()
    pos1 = Position(2, 1)
    pos2 = Position(3, 1)
    _place_site(state, pos1, "p1", Thresholds(earth=2))
    _place_site(state, pos2, "p1", Thresholds(earth=2))

    fl1 = _load_impl_card("Field Laborers", "p1", "p1_fl_1")
    fl1.summoning_sick = False
    state.register_card(fl1)
    state.board.get_square(pos1).units_on_surface.append(fl1.instance_id)

    fl2 = _load_impl_card("Field Laborers", "p1", "p1_fl_2")
    fl2.summoning_sick = False
    state.register_card(fl2)
    state.board.get_square(pos2).units_on_surface.append(fl2.instance_id)

    actions = enumerate_legal_actions(state, "p1")
    ability_actions = [
        a for a in actions
        if a.type == ActionType.ACTIVATE_ABILITY
        and (a.metadata or {}).get("ability_id") == "gain_mana"
    ]
    assert len(ability_actions) == 2
    source_ids = {a.source_id for a in ability_actions}
    assert source_ids == {"p1_fl_1", "p1_fl_2"}


def test_gain_mana_stacks_with_existing_mana():
    """Mana from the ability adds on top of existing mana pool."""
    state, _ = _setup_field_laborers_state()
    state.p1_mana = 3

    actions = enumerate_legal_actions(state, "p1")
    ability_action = next(
        a for a in actions
        if a.type == ActionType.ACTIVATE_ABILITY
        and (a.metadata or {}).get("ability_id") == "gain_mana"
    )

    state, result = execute_action(state, ability_action)
    assert result.valid
    assert state.p1_mana == 5

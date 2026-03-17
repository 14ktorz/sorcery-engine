"""Tests for Wraetannis Titan — Genesis: Strike each enemy here."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from action_enumeration import enumerate_legal_actions, enumerate_legal_actions_with_pass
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


def _get_cast_minion_actions(state, player="p1", card_name="Wraetannis Titan"):
    actions = enumerate_legal_actions(state, player)
    return [
        a for a in actions
        if a.type == ActionType.CAST_MINION
        and a.source_card is not None
        and a.source_card.name == card_name
    ]


# ---------------------------------------------------------------------------
# Tests: card data
# ---------------------------------------------------------------------------

def test_wraetannis_titan_loads():
    card = _load_impl_card("Wraetannis Titan", "p1", "p1_wt")
    assert card.name == "Wraetannis Titan"
    assert card.attack == 6
    assert card.defence == 6
    assert card.cost == 7
    assert card.thresholds.earth == 2
    assert card.type == CardType.MINION
    assert "Giant" in card.sub_types


# ---------------------------------------------------------------------------
# Tests: enumeration (non-targeted genesis — just summon actions)
# ---------------------------------------------------------------------------

def test_wraetannis_titan_enumerates_summon():
    """Titan should enumerate as a normal summon (no targeting needed)."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(earth=2))

    titan = _load_impl_card("Wraetannis Titan", "p1", "p1_titan")
    state.p1_zones.hand.append(titan)

    actions = _get_cast_minion_actions(state)
    assert len(actions) >= 1
    # Non-targeted genesis: no on_enter_target_card_id in metadata
    for a in actions:
        assert "on_enter_target_card_id" not in (a.metadata or {})


def test_wraetannis_titan_requires_earth_threshold():
    """Cannot summon without earth threshold 2."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(earth=1))

    titan = _load_impl_card("Wraetannis Titan", "p1", "p1_titan")
    state.p1_zones.hand.append(titan)

    actions = _get_cast_minion_actions(state)
    assert len(actions) == 0


def test_wraetannis_titan_requires_enough_mana():
    """Cannot summon with insufficient mana."""
    state = _make_state()
    state.p1_mana = 6  # costs 7
    _place_site(state, Position(2, 1), "p1", Thresholds(earth=2))

    titan = _load_impl_card("Wraetannis Titan", "p1", "p1_titan")
    state.p1_zones.hand.append(titan)

    actions = _get_cast_minion_actions(state)
    assert len(actions) == 0


# ---------------------------------------------------------------------------
# Tests: genesis strikes enemies
# ---------------------------------------------------------------------------

def test_genesis_strikes_single_enemy():
    """Titan deals 6 damage (its attack) to an enemy unit at the same location."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(earth=2))

    enemy = _place_minion(state, Position(2, 1), "p2", "p2_enemy", defence=10)

    titan = _load_impl_card("Wraetannis Titan", "p1", "p1_titan")
    state.p1_zones.hand.append(titan)

    actions = _get_cast_minion_actions(state)
    state, result = execute_action(state, actions[0])
    assert result.valid, result.error
    assert enemy.damage == 6


def test_genesis_kills_enemy_with_6_or_less_defence():
    """An enemy with 6 defence should die from the genesis strike."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(earth=2))

    enemy = _place_minion(state, Position(2, 1), "p2", "p2_enemy", defence=6)

    titan = _load_impl_card("Wraetannis Titan", "p1", "p1_titan")
    state.p1_zones.hand.append(titan)

    actions = _get_cast_minion_actions(state)
    state, result = execute_action(state, actions[0])
    assert result.valid
    assert enemy.instance_id not in state.board.get_square(Position(2, 1)).units_on_surface


def test_genesis_strikes_multiple_enemies():
    """Titan strikes ALL enemy units at its location."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(earth=2))

    enemy1 = _place_minion(state, Position(2, 1), "p2", "p2_e1", defence=10)
    enemy2 = _place_minion(state, Position(2, 1), "p2", "p2_e2", defence=10)

    titan = _load_impl_card("Wraetannis Titan", "p1", "p1_titan")
    state.p1_zones.hand.append(titan)

    actions = _get_cast_minion_actions(state)
    state, result = execute_action(state, actions[0])
    assert result.valid
    assert enemy1.damage == 6
    assert enemy2.damage == 6


def test_genesis_does_not_strike_allied_units():
    """'Strike each enemy here' — allied units are not struck."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(earth=2))

    friendly = _place_minion(state, Position(2, 1), "p1", "p1_ally", defence=10)

    titan = _load_impl_card("Wraetannis Titan", "p1", "p1_titan")
    state.p1_zones.hand.append(titan)

    actions = _get_cast_minion_actions(state)
    state, result = execute_action(state, actions[0])
    assert result.valid
    assert friendly.damage == 0


def test_genesis_does_not_strike_enemies_at_other_locations():
    """Only enemies at the same location are struck, not adjacent/nearby."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(earth=2))
    _place_site(state, Position(3, 1), "p2", Thresholds())

    far_enemy = _place_minion(state, Position(3, 1), "p2", "p2_far", defence=10)

    titan = _load_impl_card("Wraetannis Titan", "p1", "p1_titan")
    state.p1_zones.hand.append(titan)

    actions = _get_cast_minion_actions(state)
    state, result = execute_action(state, actions[0])
    assert result.valid
    assert far_enemy.damage == 0


def test_genesis_no_enemies_no_effect():
    """With no enemies at the location, genesis resolves harmlessly."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(earth=2))

    titan = _load_impl_card("Wraetannis Titan", "p1", "p1_titan")
    state.p1_zones.hand.append(titan)

    actions = _get_cast_minion_actions(state)
    state, result = execute_action(state, actions[0])
    assert result.valid
    # Titan should be on the board
    assert "p1_titan" in state.board.get_square(Position(2, 1)).units_on_surface


def test_genesis_pays_mana():
    """Summoning Wraetannis Titan costs 7 mana."""
    state = _make_state()
    state.p1_mana = 10
    _place_site(state, Position(2, 1), "p1", Thresholds(earth=2))

    titan = _load_impl_card("Wraetannis Titan", "p1", "p1_titan")
    state.p1_zones.hand.append(titan)

    actions = _get_cast_minion_actions(state)
    state, result = execute_action(state, actions[0])
    assert result.valid
    assert state.p1_mana == 3  # 10 - 7 = 3


def test_bot_can_use_wraetannis_titan():
    """Bot should be able to select from enumerated Wraetannis Titan actions."""
    from bot_strategy import choose_action

    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(earth=2))
    _place_minion(state, Position(2, 1), "p2", "p2_enemy", defence=10)

    titan = _load_impl_card("Wraetannis Titan", "p1", "p1_titan")
    state.p1_zones.hand.append(titan)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    chosen = choose_action(state, actions)
    assert chosen is not None
    assert chosen in actions

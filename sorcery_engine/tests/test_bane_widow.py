"""Tests for Bane Widow — Genesis: May kill target minion here."""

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


def _get_cast_minion_actions(state, player="p1", card_name="Bane Widow"):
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

def test_bane_widow_loads():
    card = _load_impl_card("Bane Widow", "p1", "p1_bw")
    assert card.name == "Bane Widow"
    assert card.attack == 1
    assert card.defence == 1
    assert card.cost == 4
    assert card.thresholds.fire == 2
    assert card.type == CardType.MINION
    assert "Beast" in card.sub_types


# ---------------------------------------------------------------------------
# Tests: enumeration
# ---------------------------------------------------------------------------

def test_bane_widow_enumerates_no_target_when_no_minion_here():
    """When no minions at the summon site, only the decline action is available."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))

    bw = _load_impl_card("Bane Widow", "p1", "p1_bw")
    state.p1_zones.hand.append(bw)

    actions = _get_cast_minion_actions(state)
    assert len(actions) == 1
    assert "on_enter_target_card_id" not in (actions[0].metadata or {})


def test_bane_widow_enumerates_target_for_minion_here():
    """With an enemy minion at the summon site, target + decline actions exist."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))
    enemy = _place_minion(state, Position(2, 1), "p2", "p2_enemy", defence=5)

    bw = _load_impl_card("Bane Widow", "p1", "p1_bw")
    state.p1_zones.hand.append(bw)

    actions = _get_cast_minion_actions(state)
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    decline_actions = [a for a in actions if "on_enter_target_card_id" not in (a.metadata or {})]

    assert len(targeting_actions) == 1
    assert targeting_actions[0].metadata["on_enter_target_card_id"] == enemy.instance_id
    assert len(decline_actions) == 1


def test_bane_widow_does_not_target_adjacent_minions():
    """Only minions at the same location should be targetable, not adjacent ones."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))
    _place_site(state, Position(3, 1), "p2", Thresholds())
    _place_minion(state, Position(3, 1), "p2", "p2_adj", defence=5)

    bw = _load_impl_card("Bane Widow", "p1", "p1_bw")
    state.p1_zones.hand.append(bw)

    actions = _get_cast_minion_actions(state)
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    assert len(targeting_actions) == 0


def test_bane_widow_enumerates_multiple_minions_here():
    """Multiple minions at the site = multiple target actions + 1 decline."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))
    e1 = _place_minion(state, Position(2, 1), "p2", "p2_e1", defence=5)
    e2 = _place_minion(state, Position(2, 1), "p2", "p2_e2", defence=5)

    bw = _load_impl_card("Bane Widow", "p1", "p1_bw")
    state.p1_zones.hand.append(bw)

    actions = _get_cast_minion_actions(state)
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    decline_actions = [a for a in actions if "on_enter_target_card_id" not in (a.metadata or {})]

    target_ids = {a.metadata["on_enter_target_card_id"] for a in targeting_actions}
    assert target_ids == {e1.instance_id, e2.instance_id}
    assert len(decline_actions) == 1


def test_bane_widow_can_target_allied_minion():
    """Card says 'target minion here', not 'enemy minion' — allied minions are valid."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))
    friendly = _place_minion(state, Position(2, 1), "p1", "p1_friendly", defence=5)

    bw = _load_impl_card("Bane Widow", "p1", "p1_bw")
    state.p1_zones.hand.append(bw)

    actions = _get_cast_minion_actions(state)
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    target_ids = {a.metadata["on_enter_target_card_id"] for a in targeting_actions}
    assert friendly.instance_id in target_ids


# ---------------------------------------------------------------------------
# Tests: execution (genesis kills target)
# ---------------------------------------------------------------------------

def test_bane_widow_genesis_kills_target_minion():
    """Summoning Bane Widow with a target kills that minion (destroy_card)."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))
    enemy = _place_minion(state, Position(2, 1), "p2", "p2_enemy", defence=10)

    bw = _load_impl_card("Bane Widow", "p1", "p1_bw")
    state.p1_zones.hand.append(bw)

    actions = _get_cast_minion_actions(state)
    target_action = next(
        a for a in actions
        if (a.metadata or {}).get("on_enter_target_card_id") == enemy.instance_id
    )

    state, result = execute_action(state, target_action)
    assert result.valid, result.error
    # Enemy should be destroyed (removed from board, sent to graveyard)
    assert enemy.instance_id not in state.board.get_square(Position(2, 1)).units_on_surface
    p2_zones = state.p2_zones
    assert any(c.instance_id == enemy.instance_id for c in p2_zones.graveyard)


def test_bane_widow_genesis_decline_no_kill():
    """Choosing the decline action should not kill anything."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))
    enemy = _place_minion(state, Position(2, 1), "p2", "p2_enemy", defence=5)

    bw = _load_impl_card("Bane Widow", "p1", "p1_bw")
    state.p1_zones.hand.append(bw)

    actions = _get_cast_minion_actions(state)
    decline_action = next(
        a for a in actions
        if "on_enter_target_card_id" not in (a.metadata or {})
    )

    state, result = execute_action(state, decline_action)
    assert result.valid
    # Enemy should still be alive on the board
    assert enemy.instance_id in state.board.get_square(Position(2, 1)).units_on_surface


def test_bane_widow_pays_mana():
    """Summoning Bane Widow costs 4 mana."""
    state = _make_state()
    state.p1_mana = 10
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))

    bw = _load_impl_card("Bane Widow", "p1", "p1_bw")
    state.p1_zones.hand.append(bw)

    actions = _get_cast_minion_actions(state)
    state, result = execute_action(state, actions[0])
    assert result.valid
    assert state.p1_mana == 6  # 10 - 4 = 6


def test_bane_widow_bot_can_use():
    """Bot should be able to select from enumerated Bane Widow actions."""
    from bot_strategy import choose_action
    from action_enumeration import enumerate_legal_actions_with_pass

    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))
    _place_minion(state, Position(2, 1), "p2", "p2_enemy", defence=5)

    bw = _load_impl_card("Bane Widow", "p1", "p1_bw")
    state.p1_zones.hand.append(bw)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    chosen = choose_action(state, actions)
    assert chosen is not None
    assert chosen in actions


def test_bane_widow_does_not_target_avatars():
    """Avatars are not minions — they should not be targetable by 'target minion here'."""
    state = _make_state()
    # Place site at avatar's position
    state.p2_avatar.position = Position(2, 1)
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=2))

    bw = _load_impl_card("Bane Widow", "p1", "p1_bw")
    state.p1_zones.hand.append(bw)

    actions = _get_cast_minion_actions(state)
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    # Avatar should NOT be a target
    assert len(targeting_actions) == 0

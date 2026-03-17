"""Tests for Vile Imp — Genesis: May deal 2 damage to target adjacent unit."""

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


def _get_cast_minion_actions(state, player="p1", card_name="Vile Imp"):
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

def test_vile_imp_loads():
    card = _load_impl_card("Vile Imp", "p1", "p1_vi")
    assert card.name == "Vile Imp"
    assert card.attack == 2
    assert card.defence == 2
    assert card.cost == 2
    assert card.thresholds.fire == 1
    assert card.type == CardType.MINION
    assert "Demon" in card.sub_types


# ---------------------------------------------------------------------------
# Tests: enumeration
# ---------------------------------------------------------------------------

def test_vile_imp_enumerates_no_target_when_no_adjacent_units():
    """When no adjacent units exist, only the basic (decline) summon action is available."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1))
    imp = _load_impl_card("Vile Imp", "p1", "p1_imp")
    state.p1_zones.hand.append(imp)

    actions = _get_cast_minion_actions(state)
    # Should have exactly 1 action (just summon, no targets)
    assert len(actions) == 1
    assert "on_enter_target_card_id" not in (actions[0].metadata or {})


def test_vile_imp_enumerates_one_action_per_adjacent_unit():
    """With adjacent units, there should be one action per target + one decline action."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1))
    _place_site(state, Position(3, 1), "p2", Thresholds())

    # Put enemy on adjacent site
    enemy = _place_minion(state, Position(3, 1), "p2", "p2_enemy", defence=5)

    imp = _load_impl_card("Vile Imp", "p1", "p1_imp")
    state.p1_zones.hand.append(imp)

    actions = _get_cast_minion_actions(state)
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    decline_actions = [a for a in actions if "on_enter_target_card_id" not in (a.metadata or {})]

    assert len(targeting_actions) == 1
    assert targeting_actions[0].metadata["on_enter_target_card_id"] == enemy.instance_id
    assert len(decline_actions) == 1  # the decline option


def test_vile_imp_enumerates_multiple_adjacent_units():
    """Multiple adjacent units = multiple target actions + 1 decline."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1))
    _place_site(state, Position(1, 1), "p2", Thresholds())
    _place_site(state, Position(3, 1), "p2", Thresholds())

    enemy1 = _place_minion(state, Position(1, 1), "p2", "p2_e1", defence=5)
    enemy2 = _place_minion(state, Position(3, 1), "p2", "p2_e2", defence=5)

    imp = _load_impl_card("Vile Imp", "p1", "p1_imp")
    state.p1_zones.hand.append(imp)

    actions = _get_cast_minion_actions(state)
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    decline_actions = [a for a in actions if "on_enter_target_card_id" not in (a.metadata or {})]

    target_ids = {a.metadata["on_enter_target_card_id"] for a in targeting_actions}
    assert target_ids == {enemy1.instance_id, enemy2.instance_id}
    assert len(decline_actions) == 1


def test_vile_imp_does_not_target_non_adjacent_units():
    """Units that are NOT adjacent should not be targetable."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1))
    # (4, 1) is not adjacent to (2, 1)
    _place_site(state, Position(4, 1), "p2", Thresholds())
    far_enemy = _place_minion(state, Position(4, 1), "p2", "p2_far", defence=5)

    imp = _load_impl_card("Vile Imp", "p1", "p1_imp")
    state.p1_zones.hand.append(imp)

    actions = _get_cast_minion_actions(state)
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    assert len(targeting_actions) == 0


# ---------------------------------------------------------------------------
# Tests: execution (genesis deals damage)
# ---------------------------------------------------------------------------

def test_vile_imp_genesis_deals_2_damage():
    """Summoning Vile Imp with a target deals 2 damage to that unit."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1))
    _place_site(state, Position(3, 1), "p2", Thresholds())

    enemy = _place_minion(state, Position(3, 1), "p2", "p2_enemy", defence=5)

    imp = _load_impl_card("Vile Imp", "p1", "p1_imp")
    state.p1_zones.hand.append(imp)

    actions = _get_cast_minion_actions(state)
    target_action = next(
        a for a in actions
        if (a.metadata or {}).get("on_enter_target_card_id") == enemy.instance_id
    )

    state, result = execute_action(state, target_action)
    assert result.valid, result.error
    assert enemy.damage == 2


def test_vile_imp_genesis_kills_2_defence_unit():
    """A unit with 2 defence should die from the genesis damage."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1))
    _place_site(state, Position(3, 1), "p2", Thresholds())

    enemy = _place_minion(state, Position(3, 1), "p2", "p2_enemy", defence=2)

    imp = _load_impl_card("Vile Imp", "p1", "p1_imp")
    state.p1_zones.hand.append(imp)

    actions = _get_cast_minion_actions(state)
    target_action = next(
        a for a in actions
        if (a.metadata or {}).get("on_enter_target_card_id") == enemy.instance_id
    )

    state, result = execute_action(state, target_action)
    assert result.valid
    # Unit should be destroyed
    assert enemy.instance_id not in state.board.get_square(Position(3, 1)).units_on_surface


def test_vile_imp_genesis_can_target_allied_unit():
    """Card says 'unit', not 'enemy unit' — allied units are valid targets."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1))
    _place_site(state, Position(3, 1), "p1", Thresholds())

    friendly = _place_minion(state, Position(3, 1), "p1", "p1_friendly", defence=5)

    imp = _load_impl_card("Vile Imp", "p1", "p1_imp")
    state.p1_zones.hand.append(imp)

    actions = _get_cast_minion_actions(state)
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]

    assert len(targeting_actions) >= 1
    target_ids = {a.metadata["on_enter_target_card_id"] for a in targeting_actions}
    assert friendly.instance_id in target_ids


def test_vile_imp_genesis_decline_no_damage():
    """Choosing the decline action should not deal any damage."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1))
    _place_site(state, Position(3, 1), "p2", Thresholds())

    enemy = _place_minion(state, Position(3, 1), "p2", "p2_enemy", defence=5)

    imp = _load_impl_card("Vile Imp", "p1", "p1_imp")
    state.p1_zones.hand.append(imp)

    actions = _get_cast_minion_actions(state)
    decline_action = next(
        a for a in actions
        if "on_enter_target_card_id" not in (a.metadata or {})
    )

    state, result = execute_action(state, decline_action)
    assert result.valid
    assert enemy.damage == 0


def test_vile_imp_pays_mana():
    """Summoning Vile Imp costs 2 mana."""
    state = _make_state()
    state.p1_mana = 5
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1))

    imp = _load_impl_card("Vile Imp", "p1", "p1_imp")
    state.p1_zones.hand.append(imp)

    actions = _get_cast_minion_actions(state)
    state, result = execute_action(state, actions[0])
    assert result.valid
    assert state.p1_mana == 3  # 5 - 2 = 3


def test_vile_imp_bot_can_use():
    """Bot should be able to select from enumerated Vile Imp actions."""
    from bot_strategy import choose_action
    from action_enumeration import enumerate_legal_actions_with_pass

    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1))
    _place_site(state, Position(3, 1), "p2", Thresholds())
    _place_minion(state, Position(3, 1), "p2", "p2_enemy", defence=5)

    imp = _load_impl_card("Vile Imp", "p1", "p1_imp")
    state.p1_zones.hand.append(imp)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    chosen = choose_action(state, actions)
    assert chosen is not None
    assert chosen in actions

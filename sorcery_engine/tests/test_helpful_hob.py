"""Tests for Helpful Hob — Genesis: Untap an adjacent ally."""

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
                  name: str = "Dummy", attack: int = 2, defence: int = 2,
                  tapped: bool = False) -> Card:
    """Place a simple minion on the board at pos."""
    card = Card(
        instance_id=instance_id, card_id=8000, name=name,
        type=CardType.MINION, owner=owner, rarity=Rarity.ORDINARY,
        slug="dummy", variant_id=1, attack=attack, defence=defence,
    )
    card.summoning_sick = False
    card.tapped = tapped
    state.register_card(card)
    state.board.get_square(pos).units_on_surface.append(card.instance_id)
    return card


def _get_cast_minion_actions(state, player="p1", card_name="Helpful Hob"):
    actions = enumerate_legal_actions(state, player)
    return [
        a for a in actions
        if a.type == ActionType.CAST_MINION
        and a.source_card is not None
        and a.source_card.name == card_name
    ]


def _get_cast_at_position(state, pos: Position, player="p1", card_name="Helpful Hob"):
    """Get cast minion actions for a specific summon position."""
    return [
        a for a in _get_cast_minion_actions(state, player, card_name)
        if a.target_position == pos
    ]


# ---------------------------------------------------------------------------
# Tests: card data
# ---------------------------------------------------------------------------

def test_helpful_hob_loads():
    card = _load_impl_card("Helpful Hob", "p1", "p1_hob")
    assert card.name == "Helpful Hob"
    assert card.attack == 1
    assert card.defence == 1
    assert card.cost == 4
    assert card.thresholds.water == 2
    assert card.type == CardType.MINION
    assert "Faerie" in card.sub_types


# ---------------------------------------------------------------------------
# Tests: enumeration — only adjacent ALLIED units
# ---------------------------------------------------------------------------

def test_hob_enumerates_no_target_when_no_adjacent_allies():
    """When no adjacent allied units exist, only the decline summon action is available."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(water=2))

    hob = _load_impl_card("Helpful Hob", "p1", "p1_hob")
    state.p1_zones.hand.append(hob)

    actions = _get_cast_at_position(state, Position(2, 1))
    assert len(actions) == 1
    assert "on_enter_target_card_id" not in (actions[0].metadata or {})


def test_hob_enumerates_adjacent_allied_unit():
    """An adjacent allied unit should be enumerated as a valid target."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(water=2))
    _place_site(state, Position(3, 1), "p1", Thresholds())

    ally = _place_minion(state, Position(3, 1), "p1", "p1_ally", tapped=True)

    hob = _load_impl_card("Helpful Hob", "p1", "p1_hob")
    state.p1_zones.hand.append(hob)

    # Check actions for summoning at (2,1) — ally at (3,1) is adjacent
    actions = _get_cast_at_position(state, Position(2, 1))
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    decline_actions = [a for a in actions if "on_enter_target_card_id" not in (a.metadata or {})]

    assert len(targeting_actions) == 1
    assert targeting_actions[0].metadata["on_enter_target_card_id"] == ally.instance_id
    assert len(decline_actions) == 1


def test_hob_does_not_enumerate_enemy_units():
    """Enemy units should NOT be valid targets for Helpful Hob."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(water=2))
    _place_site(state, Position(3, 1), "p2", Thresholds())

    _place_minion(state, Position(3, 1), "p2", "p2_enemy", tapped=True)

    hob = _load_impl_card("Helpful Hob", "p1", "p1_hob")
    state.p1_zones.hand.append(hob)

    actions = _get_cast_at_position(state, Position(2, 1))
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    assert len(targeting_actions) == 0


def test_hob_enumerates_multiple_adjacent_allies():
    """Multiple adjacent allies = multiple target actions + 1 decline per summon site."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(water=2))
    _place_site(state, Position(1, 1), "p1", Thresholds())
    _place_site(state, Position(3, 1), "p1", Thresholds())

    ally1 = _place_minion(state, Position(1, 1), "p1", "p1_a1", tapped=True)
    ally2 = _place_minion(state, Position(3, 1), "p1", "p1_a2", tapped=True)

    hob = _load_impl_card("Helpful Hob", "p1", "p1_hob")
    state.p1_zones.hand.append(hob)

    # At (2,1), both (1,1) and (3,1) allies are adjacent
    actions = _get_cast_at_position(state, Position(2, 1))
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    decline_actions = [a for a in actions if "on_enter_target_card_id" not in (a.metadata or {})]

    target_ids = {a.metadata["on_enter_target_card_id"] for a in targeting_actions}
    assert target_ids == {ally1.instance_id, ally2.instance_id}
    assert len(decline_actions) == 1


def test_hob_does_not_target_non_adjacent_allies():
    """Allied units that are NOT adjacent to the summon site should not be targetable."""
    state = _make_state()
    # Only one controlled site at (0,0), ally at (4,3) — not adjacent
    _place_site(state, Position(0, 0), "p1", Thresholds(water=2))
    _place_site(state, Position(4, 3), "p1", Thresholds())
    _place_minion(state, Position(4, 3), "p1", "p1_far", tapped=True)

    hob = _load_impl_card("Helpful Hob", "p1", "p1_hob")
    state.p1_zones.hand.append(hob)

    actions = _get_cast_at_position(state, Position(0, 0))
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    assert len(targeting_actions) == 0


# ---------------------------------------------------------------------------
# Tests: execution (genesis untaps ally)
# ---------------------------------------------------------------------------

def test_hob_genesis_untaps_tapped_ally():
    """Summoning Helpful Hob with a target untaps the chosen ally."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(water=2))
    _place_site(state, Position(3, 1), "p1", Thresholds())

    ally = _place_minion(state, Position(3, 1), "p1", "p1_ally", tapped=True)
    assert ally.tapped is True

    hob = _load_impl_card("Helpful Hob", "p1", "p1_hob")
    state.p1_zones.hand.append(hob)

    actions = _get_cast_at_position(state, Position(2, 1))
    target_action = next(
        a for a in actions
        if (a.metadata or {}).get("on_enter_target_card_id") == ally.instance_id
    )

    state, result = execute_action(state, target_action)
    assert result.valid, result.error
    assert ally.tapped is False


def test_hob_genesis_on_untapped_ally_is_noop():
    """Targeting an already-untapped ally should succeed (no-op)."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(water=2))
    _place_site(state, Position(3, 1), "p1", Thresholds())

    ally = _place_minion(state, Position(3, 1), "p1", "p1_ally", tapped=False)

    hob = _load_impl_card("Helpful Hob", "p1", "p1_hob")
    state.p1_zones.hand.append(hob)

    actions = _get_cast_at_position(state, Position(2, 1))
    target_action = next(
        a for a in actions
        if (a.metadata or {}).get("on_enter_target_card_id") == ally.instance_id
    )

    state, result = execute_action(state, target_action)
    assert result.valid
    assert ally.tapped is False


def test_hob_genesis_decline_does_not_untap():
    """Choosing the decline action should not untap anyone."""
    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(water=2))
    _place_site(state, Position(3, 1), "p1", Thresholds())

    ally = _place_minion(state, Position(3, 1), "p1", "p1_ally", tapped=True)

    hob = _load_impl_card("Helpful Hob", "p1", "p1_hob")
    state.p1_zones.hand.append(hob)

    actions = _get_cast_at_position(state, Position(2, 1))
    decline_action = next(
        a for a in actions
        if "on_enter_target_card_id" not in (a.metadata or {})
    )

    state, result = execute_action(state, decline_action)
    assert result.valid
    assert ally.tapped is True


def test_hob_pays_mana():
    """Summoning Helpful Hob costs 4 mana."""
    state = _make_state()
    state.p1_mana = 10
    _place_site(state, Position(2, 1), "p1", Thresholds(water=2))

    hob = _load_impl_card("Helpful Hob", "p1", "p1_hob")
    state.p1_zones.hand.append(hob)

    actions = _get_cast_at_position(state, Position(2, 1))
    state, result = execute_action(state, actions[0])
    assert result.valid
    assert state.p1_mana == 6  # 10 - 4 = 6


def test_hob_can_target_allied_avatar():
    """The avatar is an ally — should be targetable if adjacent."""
    state = _make_state()
    state.p1_avatar.position = Position(3, 1)
    _place_site(state, Position(2, 1), "p1", Thresholds(water=2))

    hob = _load_impl_card("Helpful Hob", "p1", "p1_hob")
    state.p1_zones.hand.append(hob)

    actions = _get_cast_at_position(state, Position(2, 1))
    targeting_actions = [a for a in actions if (a.metadata or {}).get("on_enter_target_card_id")]
    target_ids = {a.metadata["on_enter_target_card_id"] for a in targeting_actions}
    assert "p1_avatar" in target_ids


def test_hob_bot_can_use():
    """Bot should be able to select from enumerated Helpful Hob actions."""
    from bot_strategy import choose_action
    from action_enumeration import enumerate_legal_actions_with_pass

    state = _make_state()
    _place_site(state, Position(2, 1), "p1", Thresholds(water=2))
    _place_site(state, Position(3, 1), "p1", Thresholds())
    _place_minion(state, Position(3, 1), "p1", "p1_ally", tapped=True)

    hob = _load_impl_card("Helpful Hob", "p1", "p1_hob")
    state.p1_zones.hand.append(hob)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    chosen = choose_action(state, actions)
    assert chosen is not None
    assert chosen in actions

"""Tests for vampire cards — Airborne + lifelink (strike damage against units heals you).

Cards: Blood Ravens, Vampire Bats, Daperyll Vampire, Renatus Trueblood.
All share the same mechanic via on_after_strike_unit trigger → gain_life with dynamic amount.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from action_enumeration import enumerate_legal_actions
from action_types import ActionType
from combat import resolve_combat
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
        p1_avatar=Avatar(card=p1_avatar, life=20, max_life=20, position=Position(0, 0)),
        p2_avatar=Avatar(card=p2_avatar, life=20, max_life=20, position=Position(4, 3)),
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


def _place_unit(state: GameState, card: Card, pos: Position) -> None:
    state.register_card(card)
    square = state.board.get_square(pos)
    assert square is not None, f"No site at {pos}"
    square.units_on_surface.append(card.instance_id)


def _make_minion(owner: str, name: str, attack: int, defence: int,
                 instance_id: str | None = None, **kwargs) -> Card:
    return Card(
        instance_id=instance_id or f"{owner}_{name.lower().replace(' ', '_')}",
        card_id=200, name=name, type=CardType.MINION, owner=owner,
        rarity=Rarity.ORDINARY, slug=f"test-{name.lower()}", variant_id=1,
        cost=2, attack=attack, defence=defence, **kwargs,
    )


def _load_vampire_card(name: str, owner: str, instance_id: str | None = None) -> Card:
    """Load a vampire card from implemented_cards.json."""
    data = load_implemented_cards()
    card_data = next(c for c in data["cards"] if c["name"] == name)
    iid = instance_id or f"{owner}_{name.lower().replace(' ', '_')}"
    return _convert_card_data_to_instance(card_data, owner, iid)


# ---------------------------------------------------------------------------
# Card data loading tests
# ---------------------------------------------------------------------------

class TestCardLoading:
    """Verify all 4 vampire cards load correctly from implemented_cards.json."""

    def test_blood_ravens_stats(self):
        card = _load_vampire_card("Blood Ravens", "p1")
        assert card.attack == 1
        assert card.defence == 1
        assert card.cost == 1
        assert Keyword.AIRBORNE in card.keywords
        assert card.has_trigger("on_after_strike_unit")

    def test_vampire_bats_stats(self):
        card = _load_vampire_card("Vampire Bats", "p1")
        assert card.attack == 2
        assert card.defence == 2
        assert card.cost == 2
        assert Keyword.AIRBORNE in card.keywords
        assert card.has_trigger("on_after_strike_unit")

    def test_daperyll_vampire_stats(self):
        card = _load_vampire_card("Daperyll Vampire", "p1")
        assert card.attack == 4
        assert card.defence == 4
        assert card.cost == 5
        assert Keyword.AIRBORNE in card.keywords
        assert card.has_trigger("on_after_strike_unit")

    def test_renatus_trueblood_stats(self):
        card = _load_vampire_card("Renatus Trueblood", "p1")
        assert card.attack == 4
        assert card.defence == 4
        assert card.cost == 5
        assert card.rarity == Rarity.ELITE
        assert Keyword.AIRBORNE in card.keywords
        assert card.has_trigger("on_after_strike_unit")


# ---------------------------------------------------------------------------
# Lifelink mechanic tests
# ---------------------------------------------------------------------------

class TestLifelink:
    """Test the on_after_strike_unit → gain_life mechanic (lifelink)."""

    def test_lifelink_heals_owner_on_strike(self):
        """When a vampire strikes a minion, owner gains life equal to damage dealt."""
        state = _make_state()
        _place_site(state, Position(2, 2), "p1", Thresholds(air=1))
        _place_site(state, Position(2, 1), "p2", Thresholds(air=1))

        vampire = _load_vampire_card("Vampire Bats", "p1", "p1_vbats")
        vampire.summoning_sick = False
        _place_unit(state, vampire, Position(2, 2))

        enemy = _make_minion("p2", "Target", 3, 5)
        _place_unit(state, enemy, Position(2, 2))

        # Lower p1 life so we can detect healing
        state.p1_avatar.life = 15

        state, log = resolve_combat(state, "p1_vbats", enemy.instance_id)

        # Vampire Bats has 2 attack → should heal 2
        assert state.p1_avatar.life == 17, f"Expected 17, got {state.p1_avatar.life}; log: {log}"

    def test_lifelink_does_not_exceed_max_life(self):
        """Healing cannot exceed max life."""
        state = _make_state()
        _place_site(state, Position(2, 2), "p1", Thresholds(air=1))

        vampire = _load_vampire_card("Daperyll Vampire", "p1", "p1_dv")
        vampire.summoning_sick = False
        _place_unit(state, vampire, Position(2, 2))

        enemy = _make_minion("p2", "Target", 1, 10)
        _place_unit(state, enemy, Position(2, 2))

        # p1 at full life (20)
        state.p1_avatar.life = 20

        state, log = resolve_combat(state, "p1_dv", enemy.instance_id)

        # 4 damage heals, but capped at 20
        assert state.p1_avatar.life == 20

    def test_lifelink_no_heal_on_avatar_strike(self):
        """Lifelink does NOT trigger when striking an avatar (only units)."""
        state = _make_state()
        _place_site(state, Position(2, 2), "p1", Thresholds(air=1))
        _place_site(state, Position(2, 3), "p2", Thresholds(air=1))

        vampire = _load_vampire_card("Blood Ravens", "p1", "p1_br")
        vampire.summoning_sick = False
        _place_unit(state, vampire, Position(2, 2))

        state.p1_avatar.life = 15
        state.p2_avatar.position = Position(2, 3)

        # Combat against avatar — on_after_strike_unit should NOT fire
        state, log = resolve_combat(state, "p1_br", "p2_avatar")
        assert state.p1_avatar.life == 15, f"Should not heal on avatar strike, got {state.p1_avatar.life}"

    def test_lifelink_both_directions(self):
        """When enemy vampire strikes back, enemy owner heals too."""
        state = _make_state()
        _place_site(state, Position(2, 2), "p1", Thresholds(air=1))

        vampire_p1 = _load_vampire_card("Vampire Bats", "p1", "p1_vbats")
        vampire_p1.summoning_sick = False
        _place_unit(state, vampire_p1, Position(2, 2))

        vampire_p2 = _load_vampire_card("Vampire Bats", "p2", "p2_vbats")
        vampire_p2.summoning_sick = False
        _place_unit(state, vampire_p2, Position(2, 2))

        state.p1_avatar.life = 15
        state.p2_avatar.life = 15

        state, log = resolve_combat(state, "p1_vbats", "p2_vbats")

        # Both deal 2 damage simultaneously, both should heal 2
        assert state.p1_avatar.life == 17, f"P1 expected 17, got {state.p1_avatar.life}"
        assert state.p2_avatar.life == 17, f"P2 expected 17, got {state.p2_avatar.life}"

    def test_lifelink_zero_damage_no_heal(self):
        """If striker has 0 power, no healing happens (no strike event fires)."""
        state = _make_state()
        _place_site(state, Position(2, 2), "p1", Thresholds(air=1))

        vampire = _load_vampire_card("Blood Ravens", "p1", "p1_br")
        vampire.summoning_sick = False
        vampire.attack = 0  # Modified for test
        _place_unit(state, vampire, Position(2, 2))

        enemy = _make_minion("p2", "Target", 1, 5)
        _place_unit(state, enemy, Position(2, 2))

        state.p1_avatar.life = 15
        state, log = resolve_combat(state, "p1_br", enemy.instance_id)
        assert state.p1_avatar.life == 15, "No damage dealt → no healing"

    def test_lifelink_with_renatus_4_damage(self):
        """Renatus (4 attack) heals for 4 on strike against a unit."""
        state = _make_state()
        _place_site(state, Position(2, 2), "p1", Thresholds(air=2))

        renatus = _load_vampire_card("Renatus Trueblood", "p1", "p1_renatus")
        renatus.summoning_sick = False
        _place_unit(state, renatus, Position(2, 2))

        enemy = _make_minion("p2", "Target", 1, 10)
        _place_unit(state, enemy, Position(2, 2))

        state.p1_avatar.life = 10

        state, log = resolve_combat(state, "p1_renatus", enemy.instance_id)
        assert state.p1_avatar.life == 14, f"Expected 14, got {state.p1_avatar.life}"


# ---------------------------------------------------------------------------
# Integration tests — action enumeration and execution
# ---------------------------------------------------------------------------

class TestVampireEnumeration:
    """Test that vampire cards are enumerable and playable."""

    def test_vampire_in_hand_can_be_cast(self):
        """A vampire card in hand with enough mana/threshold can be cast."""
        state = _make_state()
        _place_site(state, Position(2, 2), "p1", Thresholds(air=1))

        vampire = _load_vampire_card("Blood Ravens", "p1", "p1_br")
        state.p1_zones.hand.append(vampire)
        state.register_card(vampire)
        state.p1_mana = 5

        actions = enumerate_legal_actions(state, "p1")
        cast_actions = [a for a in actions if a.type == ActionType.CAST_MINION
                        and a.source_card and a.source_card.name == "Blood Ravens"]
        assert len(cast_actions) > 0, "Should be able to cast Blood Ravens"

    def test_vampire_move_and_attack(self):
        """A vampire on the board can move and attack."""
        state = _make_state()
        _place_site(state, Position(2, 2), "p1", Thresholds(air=1))
        _place_site(state, Position(3, 2), "p2", Thresholds(air=1))

        vampire = _load_vampire_card("Vampire Bats", "p1", "p1_vbats")
        vampire.summoning_sick = False
        _place_unit(state, vampire, Position(2, 2))

        # Enemy at adjacent site
        enemy = _make_minion("p2", "Enemy", 2, 5)
        enemy.summoning_sick = False
        _place_unit(state, enemy, Position(3, 2))

        actions = enumerate_legal_actions(state, "p1")
        attack_actions = [a for a in actions if a.type == ActionType.MOVE_AND_ATTACK
                          and (a.metadata or {}).get("attack_type") == "unit"]
        assert len(attack_actions) > 0, "Vampire should be able to attack"

    def test_vampire_attack_heals_via_execution(self):
        """Full integration: cast vampire, then attack a unit and verify heal via execute_action."""
        state = _make_state()
        _place_site(state, Position(2, 2), "p1", Thresholds(air=1))
        _place_site(state, Position(2, 2), "p2", Thresholds())  # shared pos for combat

        vampire = _load_vampire_card("Daperyll Vampire", "p1", "p1_dv")
        vampire.summoning_sick = False
        _place_unit(state, vampire, Position(2, 2))

        enemy = _make_minion("p2", "Tough Enemy", 1, 10)
        enemy.summoning_sick = False
        _place_unit(state, enemy, Position(2, 2))

        state.p1_avatar.life = 12

        # Find attack action
        actions = enumerate_legal_actions(state, "p1")
        attack = next(
            (a for a in actions if a.type == ActionType.MOVE_AND_ATTACK
             and (a.metadata or {}).get("attack_target_id") == enemy.instance_id),
            None,
        )
        assert attack is not None, "Should find attack action"

        new_state, result = execute_action(state, attack, canonical_actions=actions)
        assert result.valid
        # Daperyll has 4 attack → heals 4
        assert new_state.p1_avatar.life == 16, f"Expected 16, got {new_state.p1_avatar.life}"

    def test_non_lifelink_unit_no_heal(self):
        """A normal minion without on_after_strike_unit does NOT heal owner."""
        state = _make_state()
        _place_site(state, Position(2, 2), "p1", Thresholds(air=1))

        normal = _make_minion("p1", "Normal", 3, 3, instance_id="p1_normal")
        normal.summoning_sick = False
        _place_unit(state, normal, Position(2, 2))

        enemy = _make_minion("p2", "Target", 1, 10)
        _place_unit(state, enemy, Position(2, 2))

        state.p1_avatar.life = 15
        state, log = resolve_combat(state, "p1_normal", enemy.instance_id)
        assert state.p1_avatar.life == 15, "Normal minion should not heal owner"

    def test_lifelink_deaths_door_no_heal(self):
        """At Death's Door, healing is blocked (avatar cannot gain life)."""
        state = _make_state()
        _place_site(state, Position(2, 2), "p1", Thresholds(air=1))

        vampire = _load_vampire_card("Vampire Bats", "p1", "p1_vbats")
        vampire.summoning_sick = False
        _place_unit(state, vampire, Position(2, 2))

        enemy = _make_minion("p2", "Target", 1, 10)
        _place_unit(state, enemy, Position(2, 2))

        state.p1_avatar.life = 0
        state.p1_avatar.at_deaths_door = True

        state, log = resolve_combat(state, "p1_vbats", enemy.instance_id)
        assert state.p1_avatar.life == 0, "Cannot heal at Death's Door"

    def test_blood_ravens_kills_enemy_still_heals(self):
        """If the vampire kills the defender, lifelink still fires (after damage, before death check)."""
        state = _make_state()
        _place_site(state, Position(2, 2), "p1", Thresholds(air=2))

        renatus = _load_vampire_card("Renatus Trueblood", "p1", "p1_renatus")
        renatus.summoning_sick = False
        _place_unit(state, renatus, Position(2, 2))

        weak_enemy = _make_minion("p2", "Weakling", 1, 2)
        _place_unit(state, weak_enemy, Position(2, 2))

        state.p1_avatar.life = 10
        state, log = resolve_combat(state, "p1_renatus", weak_enemy.instance_id)

        # Renatus deals 4 damage (kills the 2-def enemy), should still heal 4
        assert state.p1_avatar.life == 14, f"Expected 14, got {state.p1_avatar.life}"

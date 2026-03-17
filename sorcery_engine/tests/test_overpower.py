"""Tests for the Overpower spell (card 11310).

Overpower (Earth Magic, cost 1, earth_threshold 1):
  "Give an ally +2 power this turn."
  → Temporarily grants +2 attack to any allied unit (including avatar).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import pytest
from models import (
    Card, CardType, Rarity, Thresholds, Phase, Position, SiteSquare,
    Keyword, GameState, ActiveEffect,
)
from setup import create_initial_game_state
from implemented_cards_loader import _convert_card_data_to_instance
from action_enumeration import enumerate_legal_actions
from magic_spells import get_valid_spell_targets, execute_magic_effect
from decision_engine import execute_action
from execution_mode import ExecutionMode
from action_types import ActionType
from actions import start_phase, end_phase
import json


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load_implemented_cards():
    with open(DATA_DIR / "implemented_cards.json", encoding="utf-8") as f:
        return json.load(f)


def _load_impl_spell(name, owner, idx=0):
    cd = next(c for c in _load_implemented_cards()["cards"] if c["name"] == name)
    return _convert_card_data_to_instance(cd, owner, f"{owner}_spell_{idx}_{name.replace(' ', '_')}")


def _create_test_avatar(owner):
    return Card(
        instance_id=f"{owner}_avatar_1",
        card_id=1,
        name="Test Avatar",
        type=CardType.AVATAR,
        owner=owner,
        rarity=Rarity.UNIQUE,
        slug="test-avatar",
        variant_id=1,
        cost=None,
        attack=3,
        defence=3,
    )


def _create_test_minion(owner, name="Test Minion", cost=2, power=2,
                         thresholds=None, keywords=None, idx=0):
    if thresholds is None:
        thresholds = Thresholds(earth=1)
    kws = set()
    if keywords:
        for k in keywords:
            kws.add(Keyword(k) if isinstance(k, str) else k)
    return Card(
        instance_id=f"{owner}_minion_{idx}",
        card_id=200 + idx,
        name=name,
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=f"test-{name.lower().replace(' ', '_')}",
        variant_id=200 + idx,
        cost=cost,
        attack=power,
        defence=power,
        thresholds=thresholds,
        keywords=kws,
    )


def _create_test_site(owner, name="Test Site", thresholds=None, idx=0):
    if thresholds is None:
        thresholds = Thresholds(earth=1)
    return Card(
        instance_id=f"{owner}_site_{idx}",
        card_id=100 + idx,
        name=name,
        type=CardType.SITE,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="test-site",
        variant_id=100 + idx,
        thresholds=thresholds,
    )


def _create_test_decks(owner):
    atlas = []
    for i in range(30):
        th = Thresholds(earth=1) if i % 2 == 0 else Thresholds(water=1)
        atlas.append(_create_test_site(owner, f"Site_{i}", th, idx=i))
    spellbook = []
    for i in range(60):
        spellbook.append(_create_test_minion(
            owner, f"Minion_{i}", cost=2 + i % 3, power=2 + i % 3,
            thresholds=Thresholds(earth=1), idx=i,
        ))
    return atlas, spellbook


def _attach_threshold_effect(site):
    t = site.thresholds
    meta = {k: getattr(t, k) for k in ("air", "earth", "fire", "water") if getattr(t, k, 0) > 0}
    if meta:
        site.active_effects.append(ActiveEffect(effect_type="provides_threshold", metadata=meta, expires_turn=None))


def _setup_main_phase_state():
    p1_atlas, p1_spellbook = _create_test_decks("p1")
    p2_atlas, p2_spellbook = _create_test_decks("p2")
    p1_avatar = _create_test_avatar("p1")
    p2_avatar = _create_test_avatar("p2")
    state = create_initial_game_state(
        p1_id="p1", p2_id="p2",
        p1_avatar_card=p1_avatar, p2_avatar_card=p2_avatar,
        p1_atlas=p1_atlas, p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
    )
    state.phase = Phase.MAIN
    state.active_player = "p1"
    return state


_threshold_counter = 2800


def _set_thresholds(state, owner, fire=0, water=0, air=0, earth=0):
    global _threshold_counter
    positions = [Position(0, 0), Position(1, 0), Position(2, 0), Position(3, 0), Position(4, 0),
                 Position(0, 1), Position(1, 1), Position(3, 1), Position(4, 1)]
    pos_idx = 0
    for elem, amount in [("fire", fire), ("water", water), ("air", air), ("earth", earth)]:
        for _ in range(amount):
            if pos_idx >= len(positions):
                break
            pos = positions[pos_idx]
            if state.board.squares.get(pos) is not None:
                pos_idx += 1
                if pos_idx >= len(positions):
                    break
                pos = positions[pos_idx]
            th = Thresholds(
                fire=1 if elem == "fire" else 0,
                water=1 if elem == "water" else 0,
                air=1 if elem == "air" else 0,
                earth=1 if elem == "earth" else 0,
            )
            site = _create_test_site(owner, f"ThSite_{elem}_{_threshold_counter}", th, idx=_threshold_counter)
            _attach_threshold_effect(site)
            state.all_cards[site.instance_id] = site
            sq = SiteSquare(position=pos, site=site, owner=owner)
            state.board.place_site(pos, sq)
            _threshold_counter += 1
            pos_idx += 1


def _place_site(state, pos, owner, thresholds=None, idx=99):
    site = _create_test_site(owner, f"Site_placed_{idx}", thresholds or Thresholds(earth=1), idx=900 + idx)
    state.all_cards[site.instance_id] = site
    sq = SiteSquare(position=pos, site=site, owner=owner)
    state.board.place_site(pos, sq)
    _attach_threshold_effect(site)
    return site


def _place_minion_on_board(state, minion, pos):
    sq = state.board.squares.get(pos)
    if sq is None:
        raise ValueError(f"No site at {pos}")
    sq.units_on_surface.append(minion.instance_id)
    state.all_cards[minion.instance_id] = minion
    return minion


# ===========================================================================
# TESTS
# ===========================================================================

def test_overpower_loads_from_implemented_cards():
    """Overpower can be loaded from implemented_cards.json."""
    spell = _load_impl_spell("Overpower", "p1")
    assert spell.name == "Overpower"
    assert spell.type == CardType.MAGIC
    assert spell.cost == 1
    assert spell.thresholds.earth == 1
    assert spell.owner == "p1"


def test_overpower_has_on_cast_effects():
    """Overpower has on_cast effects: modify_power."""
    spell = _load_impl_spell("Overpower", "p1")
    cast_effects = spell.effects_for_trigger("on_cast")
    assert len(cast_effects) == 1
    assert cast_effects[0]["type"] == "modify_power"
    assert cast_effects[0]["amount"] == 2
    assert cast_effects[0]["duration"] == "end_of_turn"


def test_overpower_grants_plus_2_power():
    """Casting Overpower gives target +2 attack."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_thresholds(state, "p1", earth=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(earth=1), idx=1)
    ally = _create_test_minion("p1", "Warrior", cost=2, power=3,
                                thresholds=Thresholds(earth=1), idx=90)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Overpower", "p1", 10)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    new_state, result = execute_magic_effect(
        state, spell, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result.valid, f"Overpower should succeed: {result.error}"
    target_after = new_state.get_card(ally.instance_id)
    assert target_after.attack == 5  # 3 + 2


def test_overpower_creates_modify_power_active_effect():
    """Overpower creates a modify_power ActiveEffect with end-of-turn expiration."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    state.turn = 3
    _set_thresholds(state, "p1", earth=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(earth=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=2,
                                thresholds=Thresholds(earth=1), idx=91)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Overpower", "p1", 11)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    new_state, result = execute_magic_effect(
        state, spell, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result.valid
    target_after = new_state.get_card(ally.instance_id)
    mp_effects = [e for e in target_after.active_effects if e.effect_type == "modify_power"]
    assert len(mp_effects) == 1
    assert mp_effects[0].metadata.get("amount") == 2
    assert mp_effects[0].expires_turn == 3  # same turn (end_of_turn)
    assert mp_effects[0].metadata.get("controller") == "p1"


def test_overpower_buff_expires_at_end_of_turn():
    """Power buff from Overpower expires at end of caster's turn."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    state.turn = 3
    _set_thresholds(state, "p1", earth=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(earth=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=3,
                                thresholds=Thresholds(earth=1), idx=92)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Overpower", "p1", 12)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    new_state, result = execute_magic_effect(
        state, spell, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result.valid
    assert new_state.get_card(ally.instance_id).attack == 5  # 3 + 2

    # End of p1's turn — buff should expire, power reverts
    new_state.phase = Phase.END
    new_state = end_phase(new_state)
    assert new_state.get_card(ally.instance_id).attack == 3  # back to original


def test_overpower_buff_does_not_persist_through_opponent_turn():
    """Power buff does NOT carry over to opponent's turn."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    state.turn = 3
    _set_thresholds(state, "p1", earth=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(earth=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=3,
                                thresholds=Thresholds(earth=1), idx=93)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Overpower", "p1", 13)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    new_state, result = execute_magic_effect(
        state, spell, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result.valid

    # End p1's turn
    new_state.phase = Phase.END
    new_state = end_phase(new_state)
    assert new_state.get_card(ally.instance_id).attack == 3

    # Start p2's turn — should still be reverted
    new_state = start_phase(new_state, "spellbook")
    assert new_state.get_card(ally.instance_id).attack == 3


def test_overpower_can_target_avatar():
    """Overpower targets 'an ally' (unit), which includes the avatar."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_thresholds(state, "p1", earth=1)

    spell = _load_impl_spell("Overpower", "p1", 14)
    targets = get_valid_spell_targets(state, spell, "p1")
    avatar_id = state.p1_avatar.card.instance_id
    assert avatar_id in targets


def test_overpower_targets_only_allied_units():
    """Overpower should only list allied units as valid targets."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_thresholds(state, "p1", earth=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(earth=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=3,
                                thresholds=Thresholds(earth=1), idx=95)
    _place_minion_on_board(state, ally, Position(2, 1))

    _place_site(state, Position(2, 2), "p2", Thresholds(earth=1), idx=2)
    enemy = _create_test_minion("p2", "Enemy", cost=2, power=3,
                                 thresholds=Thresholds(earth=1), idx=96)
    _place_minion_on_board(state, enemy, Position(2, 2))

    spell = _load_impl_spell("Overpower", "p1", 15)
    targets = get_valid_spell_targets(state, spell, "p1")
    assert ally.instance_id in targets
    assert enemy.instance_id not in targets


def test_overpower_enumerated_as_cast_action():
    """Overpower appears in enumerated legal actions when conditions are met."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_thresholds(state, "p1", earth=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(earth=1), idx=1)
    ally = _create_test_minion("p1", "Target Ally", cost=2, power=3,
                                thresholds=Thresholds(earth=1), idx=98)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Overpower", "p1", 16)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    actions = enumerate_legal_actions(state, "p1")
    cast_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                    and a.source_card and a.source_card.instance_id == spell.instance_id]
    assert len(cast_actions) >= 1, "Overpower should be enumerable"


def test_overpower_execute_via_decision_engine():
    """Overpower can be executed through the full decision engine pipeline."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_thresholds(state, "p1", earth=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(earth=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=3,
                                thresholds=Thresholds(earth=1), idx=99)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Overpower", "p1", 17)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    actions = enumerate_legal_actions(state, "p1")
    cast_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                    and a.source_card and a.source_card.instance_id == spell.instance_id
                    and a.target_id == ally.instance_id]
    assert len(cast_actions) == 1

    new_state, _ = execute_action(state, cast_actions[0], ExecutionMode.REAL)
    target_after = new_state.get_card(ally.instance_id)
    assert target_after.attack == 5  # 3 + 2
    assert new_state.p1_mana == 4  # cost 1 deducted


def test_overpower_stacks():
    """Multiple Overpower casts stack the power buff."""
    state = _setup_main_phase_state()
    state.p1_mana = 10
    _set_thresholds(state, "p1", earth=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(earth=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=2,
                                thresholds=Thresholds(earth=1), idx=90)
    _place_minion_on_board(state, ally, Position(2, 1))

    # Cast first Overpower
    spell1 = _load_impl_spell("Overpower", "p1", 20)
    state.p1_zones.hand.append(spell1)
    state.all_cards[spell1.instance_id] = spell1
    state, result1 = execute_magic_effect(
        state, spell1, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result1.valid
    assert state.get_card(ally.instance_id).attack == 4  # 2 + 2

    # Cast second Overpower
    spell2 = _load_impl_spell("Overpower", "p1", 21)
    state.p1_zones.hand.append(spell2)
    state.all_cards[spell2.instance_id] = spell2
    state, result2 = execute_magic_effect(
        state, spell2, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result2.valid
    assert state.get_card(ally.instance_id).attack == 6  # 2 + 2 + 2

    # End of turn — both buffs expire, power reverts to original
    state.phase = Phase.END
    state = end_phase(state)
    assert state.get_card(ally.instance_id).attack == 2

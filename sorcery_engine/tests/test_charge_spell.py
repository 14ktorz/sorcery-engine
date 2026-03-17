"""Tests for the Charge spell (card 11307).

Charge (Fire Magic, cost 1, fire_threshold 1):
  "Give an ally Charge this turn."
  → Removes summoning sickness from target allied minion.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import pytest
from models import (
    Card, CardType, Rarity, Thresholds, Phase, Position, SiteSquare,
    Keyword, GameState, ActiveEffect,
)
from setup import create_initial_game_state, get_avatar_starting_position
from implemented_cards_loader import create_implemented_deck, _convert_card_data_to_instance
from action_enumeration import enumerate_legal_actions
from magic_spells import get_valid_spell_targets, execute_magic_effect
from decision_engine import execute_action
from execution_mode import ExecutionMode
from action_types import Action, ActionType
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
        thresholds = Thresholds(fire=1)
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
        thresholds = Thresholds(fire=1)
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
        th = Thresholds(fire=1) if i % 2 == 0 else Thresholds(water=1)
        atlas.append(_create_test_site(owner, f"Site_{i}", th, idx=i))
    spellbook = []
    for i in range(60):
        spellbook.append(_create_test_minion(
            owner, f"Minion_{i}", cost=2 + i % 3, power=2 + i % 3,
            thresholds=Thresholds(fire=1), idx=i,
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


def _set_p1_thresholds(state, fire=0, water=0, air=0, earth=0):
    _threshold_counter = getattr(_set_p1_thresholds, '_counter', 800)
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
            site = _create_test_site("p1", f"ThSite_{elem}_{_threshold_counter}", th, idx=_threshold_counter)
            _attach_threshold_effect(site)
            state.all_cards[site.instance_id] = site
            sq = SiteSquare(position=pos, site=site, owner="p1")
            state.board.place_site(pos, sq)
            _threshold_counter += 1
            pos_idx += 1
    _set_p1_thresholds._counter = _threshold_counter


def _place_site(state, pos, owner, thresholds=None, idx=99):
    site = _create_test_site(owner, f"Site_placed_{idx}", thresholds or Thresholds(fire=1), idx=900 + idx)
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

def test_charge_spell_loads_from_implemented_cards():
    """Charge spell can be loaded from implemented_cards.json."""
    spell = _load_impl_spell("Charge", "p1")
    assert spell.name == "Charge"
    assert spell.type == CardType.MAGIC
    assert spell.cost == 1
    assert spell.thresholds.fire == 1
    assert spell.owner == "p1"


def test_charge_spell_has_on_cast_effects():
    """Charge spell has on_cast triggered effects with remove_summoning_sickness."""
    spell = _load_impl_spell("Charge", "p1")
    cast_effects = spell.effects_for_trigger("on_cast")
    assert len(cast_effects) == 1
    assert cast_effects[0]["type"] == "remove_summoning_sickness"
    assert cast_effects[0]["target"] == "chosen_unit"


def test_charge_spell_has_targeting_info():
    """Charge spell targets allied minions."""
    spell = _load_impl_spell("Charge", "p1")
    info = spell.targeting_info
    assert info["requires_target"] is True
    assert info["target_type"] == "minion"
    assert info["target_filter"] == "allied"


def test_charge_removes_summoning_sickness():
    """Casting Charge on a summoning-sick minion removes its summoning sickness."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_p1_thresholds(state, fire=1)

    # Place an allied minion with summoning sickness
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1), idx=1)
    ally = _create_test_minion("p1", "Sick Ally", cost=2, power=3,
                                thresholds=Thresholds(fire=1), idx=90)
    ally.summoning_sick = True
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Charge", "p1", 10)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    new_state, result = execute_magic_effect(
        state, spell, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result.valid, f"Charge should succeed: {result.error}"
    target_after = new_state.get_card(ally.instance_id)
    assert target_after.summoning_sick is False


def test_charge_on_non_sick_minion_is_no_op():
    """Casting Charge on a minion without summoning sickness still succeeds (no-op)."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_p1_thresholds(state, fire=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1), idx=1)
    ally = _create_test_minion("p1", "Ready Ally", cost=2, power=3,
                                thresholds=Thresholds(fire=1), idx=91)
    ally.summoning_sick = False
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Charge", "p1", 11)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    new_state, result = execute_magic_effect(
        state, spell, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result.valid
    target_after = new_state.get_card(ally.instance_id)
    assert target_after.summoning_sick is False


def test_charge_targets_only_allied_minions():
    """Charge should only list allied minions as valid targets, not enemy minions."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_p1_thresholds(state, fire=1)

    # Place an allied minion
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=3,
                                thresholds=Thresholds(fire=1), idx=92)
    ally.summoning_sick = True
    _place_minion_on_board(state, ally, Position(2, 1))

    # Place an enemy minion
    _place_site(state, Position(2, 2), "p2", Thresholds(fire=1), idx=2)
    enemy = _create_test_minion("p2", "Enemy", cost=2, power=3,
                                 thresholds=Thresholds(fire=1), idx=93)
    enemy.summoning_sick = True
    _place_minion_on_board(state, enemy, Position(2, 2))

    spell = _load_impl_spell("Charge", "p1", 12)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    targets = get_valid_spell_targets(state, spell, "p1")
    assert ally.instance_id in targets
    assert enemy.instance_id not in targets


def test_charge_does_not_target_avatars():
    """Charge targets minions only, not avatars."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_p1_thresholds(state, fire=1)

    spell = _load_impl_spell("Charge", "p1", 13)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    targets = get_valid_spell_targets(state, spell, "p1")
    avatar_id = state.p1_avatar.card.instance_id
    assert avatar_id not in targets


def test_charge_enumerated_as_cast_action():
    """Charge spell appears in enumerated legal actions when conditions are met."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_p1_thresholds(state, fire=1)

    # Place an allied minion with summoning sickness
    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1), idx=1)
    ally = _create_test_minion("p1", "Target Ally", cost=2, power=3,
                                thresholds=Thresholds(fire=1), idx=94)
    ally.summoning_sick = True
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Charge", "p1", 14)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    actions = enumerate_legal_actions(state, "p1")
    cast_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                    and a.source_card and a.source_card.instance_id == spell.instance_id]
    assert len(cast_actions) >= 1, "Charge should be enumerable as a cast action"
    # The target should be the allied minion
    target_ids = [a.target_id for a in cast_actions]
    assert ally.instance_id in target_ids


def test_charge_not_enumerated_without_fire_threshold():
    """Charge spell should not be castable without fire threshold."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    # No fire threshold set

    _place_site(state, Position(2, 1), "p1", Thresholds(water=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=3,
                                thresholds=Thresholds(fire=1), idx=95)
    ally.summoning_sick = True
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Charge", "p1", 15)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    actions = enumerate_legal_actions(state, "p1")
    cast_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                    and a.source_card and a.source_card.instance_id == spell.instance_id]
    assert len(cast_actions) == 0, "Charge requires fire threshold"


def test_charge_execute_via_decision_engine():
    """Charge spell can be executed through the full decision engine pipeline."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_p1_thresholds(state, fire=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(fire=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=3,
                                thresholds=Thresholds(fire=1), idx=96)
    ally.summoning_sick = True
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Charge", "p1", 16)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    actions = enumerate_legal_actions(state, "p1")
    cast_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                    and a.source_card and a.source_card.instance_id == spell.instance_id
                    and a.target_id == ally.instance_id]
    assert len(cast_actions) == 1

    new_state, _ = execute_action(state, cast_actions[0], ExecutionMode.REAL)
    target_after = new_state.get_card(ally.instance_id)
    assert target_after.summoning_sick is False
    # Mana should be deducted
    assert new_state.p1_mana == 4


def test_charge_no_targets_means_no_cast():
    """If no allied minions are on the board, Charge cannot be cast."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_p1_thresholds(state, fire=1)

    spell = _load_impl_spell("Charge", "p1", 17)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    actions = enumerate_legal_actions(state, "p1")
    cast_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                    and a.source_card and a.source_card.instance_id == spell.instance_id]
    assert len(cast_actions) == 0, "No allied minions means no valid targets for Charge"

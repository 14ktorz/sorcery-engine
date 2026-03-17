"""Tests for the Power of Flight spell (card 11308).

Power of Flight (Air Magic, cost 2, air_threshold 1):
  "Give an allied minion Airborne until your next turn. Draw a spell."
  → Grants Airborne keyword temporarily + draws a spell card.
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
        thresholds = Thresholds(air=1)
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
        thresholds = Thresholds(air=1)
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
        th = Thresholds(air=1) if i % 2 == 0 else Thresholds(water=1)
        atlas.append(_create_test_site(owner, f"Site_{i}", th, idx=i))
    spellbook = []
    for i in range(60):
        spellbook.append(_create_test_minion(
            owner, f"Minion_{i}", cost=2 + i % 3, power=2 + i % 3,
            thresholds=Thresholds(air=1), idx=i,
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


_threshold_counter = 800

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
    site = _create_test_site(owner, f"Site_placed_{idx}", thresholds or Thresholds(air=1), idx=900 + idx)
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

def test_power_of_flight_loads_from_implemented_cards():
    """Power of Flight can be loaded from implemented_cards.json."""
    spell = _load_impl_spell("Power of Flight", "p1")
    assert spell.name == "Power of Flight"
    assert spell.type == CardType.MAGIC
    assert spell.cost == 2
    assert spell.thresholds.air == 1
    assert spell.owner == "p1"


def test_power_of_flight_has_on_cast_effects():
    """Power of Flight has on_cast effects: grant_keyword + draw_spell."""
    spell = _load_impl_spell("Power of Flight", "p1")
    cast_effects = spell.effects_for_trigger("on_cast")
    assert len(cast_effects) == 2
    assert cast_effects[0]["type"] == "grant_keyword"
    assert cast_effects[0]["keyword"] == "airborne"
    assert cast_effects[0]["duration"] == "until_next_turn"
    assert cast_effects[1]["type"] == "draw_spell"


def test_power_of_flight_has_targeting_info():
    """Power of Flight targets allied minions."""
    spell = _load_impl_spell("Power of Flight", "p1")
    info = spell.targeting_info
    assert info["requires_target"] is True
    assert info["target_type"] == "minion"
    assert info["target_filter"] == "allied"


def test_power_of_flight_grants_airborne():
    """Casting Power of Flight grants Airborne to target allied minion."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_thresholds(state, "p1", air=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(air=1), idx=1)
    ally = _create_test_minion("p1", "Ground Ally", cost=2, power=3,
                                thresholds=Thresholds(air=1), idx=90)
    assert Keyword.AIRBORNE not in ally.keywords
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Power of Flight", "p1", 10)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    new_state, result = execute_magic_effect(
        state, spell, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result.valid, f"Power of Flight should succeed: {result.error}"
    target_after = new_state.get_card(ally.instance_id)
    assert Keyword.AIRBORNE in target_after.keywords


def test_power_of_flight_draws_a_spell():
    """Casting Power of Flight draws a spell card."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_thresholds(state, "p1", air=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(air=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=3,
                                thresholds=Thresholds(air=1), idx=91)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Power of Flight", "p1", 11)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    hand_before = len(state.p1_zones.hand)
    spellbook_before = len(state.p1_zones.spellbook)

    new_state, result = execute_magic_effect(
        state, spell, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result.valid
    # Drew 1 spell (hand gains 1, spellbook loses 1)
    assert len(new_state.p1_zones.hand) == hand_before + 1
    assert len(new_state.p1_zones.spellbook) == spellbook_before - 1


def test_power_of_flight_creates_keyword_grant_active_effect():
    """Granting Airborne creates a keyword_grant ActiveEffect with expiration."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    state.turn = 3
    _set_thresholds(state, "p1", air=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(air=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=3,
                                thresholds=Thresholds(air=1), idx=92)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Power of Flight", "p1", 12)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    new_state, result = execute_magic_effect(
        state, spell, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result.valid
    target_after = new_state.get_card(ally.instance_id)
    kw_effects = [e for e in target_after.active_effects if e.effect_type == "keyword_grant"]
    assert len(kw_effects) == 1
    assert kw_effects[0].keyword == Keyword.AIRBORNE
    assert kw_effects[0].expires_turn == 4  # turn 3 + 1
    assert kw_effects[0].metadata.get("controller") == "p1"


def test_airborne_expires_at_caster_next_turn_p1():
    """Airborne granted by p1 expires at start of p1's next turn."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    state.turn = 3
    _set_thresholds(state, "p1", air=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(air=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=3,
                                thresholds=Thresholds(air=1), idx=93)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Power of Flight", "p1", 13)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    new_state, result = execute_magic_effect(
        state, spell, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result.valid
    assert Keyword.AIRBORNE in new_state.get_card(ally.instance_id).keywords

    # Simulate end of p1 turn + p2 turn + start of p1's next turn
    # end_phase passes turn to p2 and increments turn to 4 when p1 starts again
    new_state.phase = Phase.END
    new_state = end_phase(new_state)  # Now p2's turn, turn becomes 4 when next p1 starts
    assert new_state.active_player == "p2"
    # Airborne should still be active during p2's turn
    assert Keyword.AIRBORNE in new_state.get_card(ally.instance_id).keywords

    # p2's full turn
    new_state = start_phase(new_state, "spellbook")
    assert Keyword.AIRBORNE in new_state.get_card(ally.instance_id).keywords  # Still active during p2
    new_state.phase = Phase.END
    new_state = end_phase(new_state)  # Now p1's turn again, turn incremented
    assert new_state.active_player == "p1"

    # Start of p1's next turn — Airborne should expire
    new_state = start_phase(new_state, "spellbook")
    assert Keyword.AIRBORNE not in new_state.get_card(ally.instance_id).keywords


def test_airborne_expires_at_caster_next_turn_p2():
    """Airborne granted by p2 expires at start of p2's next turn."""
    state = _setup_main_phase_state()
    state.active_player = "p2"
    state.p2_mana = 5
    state.turn = 3

    _set_thresholds(state, "p2", air=1)
    _place_site(state, Position(2, 1), "p2", Thresholds(air=1), idx=1)
    ally = _create_test_minion("p2", "Ally", cost=2, power=3,
                                thresholds=Thresholds(air=1), idx=94)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Power of Flight", "p2", 14)
    state.p2_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    new_state, result = execute_magic_effect(
        state, spell, state.p2_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result.valid
    assert Keyword.AIRBORNE in new_state.get_card(ally.instance_id).keywords

    # End p2's turn → p1's turn
    new_state.phase = Phase.END
    new_state = end_phase(new_state)
    assert new_state.active_player == "p1"
    assert new_state.turn == 4  # incremented when p1 starts

    # p1's full turn — Airborne should persist
    new_state = start_phase(new_state, "spellbook")
    assert Keyword.AIRBORNE in new_state.get_card(ally.instance_id).keywords
    new_state.phase = Phase.END
    new_state = end_phase(new_state)
    assert new_state.active_player == "p2"

    # Start of p2's next turn — Airborne should expire
    new_state = start_phase(new_state, "spellbook")
    assert Keyword.AIRBORNE not in new_state.get_card(ally.instance_id).keywords


def test_power_of_flight_targets_only_allied_minions():
    """Power of Flight should only list allied minions as valid targets."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_thresholds(state, "p1", air=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(air=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=3,
                                thresholds=Thresholds(air=1), idx=95)
    _place_minion_on_board(state, ally, Position(2, 1))

    _place_site(state, Position(2, 2), "p2", Thresholds(air=1), idx=2)
    enemy = _create_test_minion("p2", "Enemy", cost=2, power=3,
                                 thresholds=Thresholds(air=1), idx=96)
    _place_minion_on_board(state, enemy, Position(2, 2))

    spell = _load_impl_spell("Power of Flight", "p1", 15)
    targets = get_valid_spell_targets(state, spell, "p1")
    assert ally.instance_id in targets
    assert enemy.instance_id not in targets


def test_power_of_flight_does_not_target_avatars():
    """Power of Flight targets minions only, not avatars."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_thresholds(state, "p1", air=1)

    spell = _load_impl_spell("Power of Flight", "p1", 16)
    targets = get_valid_spell_targets(state, spell, "p1")
    avatar_id = state.p1_avatar.card.instance_id
    assert avatar_id not in targets


def test_already_airborne_minion_no_duplicate_effect():
    """If minion already has Airborne, no duplicate ActiveEffect is created."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_thresholds(state, "p1", air=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(air=1), idx=1)
    ally = _create_test_minion("p1", "Flying Ally", cost=2, power=3,
                                thresholds=Thresholds(air=1),
                                keywords=[Keyword.AIRBORNE], idx=97)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Power of Flight", "p1", 17)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    new_state, result = execute_magic_effect(
        state, spell, state.p1_avatar.card.instance_id, target_card_id=ally.instance_id,
    )
    assert result.valid
    target_after = new_state.get_card(ally.instance_id)
    assert Keyword.AIRBORNE in target_after.keywords
    # No keyword_grant ActiveEffect should be created since it already had Airborne
    kw_effects = [e for e in target_after.active_effects if e.effect_type == "keyword_grant"]
    assert len(kw_effects) == 0


def test_power_of_flight_enumerated_as_cast_action():
    """Power of Flight appears in enumerated legal actions when conditions are met."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_thresholds(state, "p1", air=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(air=1), idx=1)
    ally = _create_test_minion("p1", "Target Ally", cost=2, power=3,
                                thresholds=Thresholds(air=1), idx=98)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Power of Flight", "p1", 18)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    actions = enumerate_legal_actions(state, "p1")
    cast_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                    and a.source_card and a.source_card.instance_id == spell.instance_id]
    assert len(cast_actions) >= 1, "Power of Flight should be enumerable"
    target_ids = [a.target_id for a in cast_actions]
    assert ally.instance_id in target_ids


def test_power_of_flight_execute_via_decision_engine():
    """Power of Flight can be executed through the full decision engine pipeline."""
    state = _setup_main_phase_state()
    state.p1_mana = 5
    _set_thresholds(state, "p1", air=1)

    _place_site(state, Position(2, 1), "p1", Thresholds(air=1), idx=1)
    ally = _create_test_minion("p1", "Ally", cost=2, power=3,
                                thresholds=Thresholds(air=1), idx=99)
    _place_minion_on_board(state, ally, Position(2, 1))

    spell = _load_impl_spell("Power of Flight", "p1", 19)
    state.p1_zones.hand.append(spell)
    state.all_cards[spell.instance_id] = spell

    actions = enumerate_legal_actions(state, "p1")
    cast_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                    and a.source_card and a.source_card.instance_id == spell.instance_id
                    and a.target_id == ally.instance_id]
    assert len(cast_actions) == 1

    new_state, _ = execute_action(state, cast_actions[0], ExecutionMode.REAL)
    target_after = new_state.get_card(ally.instance_id)
    assert Keyword.AIRBORNE in target_after.keywords
    # Mana should be deducted (cost 2)
    assert new_state.p1_mana == 3

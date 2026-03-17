"""Tests for the Riptide spell (card 11312).

Riptide (Water Magic, cost 2, water_threshold 1):
  "Target water site pulls in an aboveground unit it's adjacent to. Draw a card."
  -> Compound targeting: water site + adjacent surface unit.
  -> Moves the unit to the water site's position, then draws a card (spell).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import pytest
from models import (
    Card, CardType, Rarity, Thresholds, Phase, Position, SiteSquare,
    Region, Keyword, GameState, ActiveEffect, Location,
)
from setup import create_initial_game_state
from implemented_cards_loader import _convert_card_data_to_instance
from action_enumeration import enumerate_legal_actions
from magic_spells import get_valid_spell_target_sites
from decision_engine import execute_action
from location_helpers import get_card_location
from action_types import ActionType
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


# ===========================================================================
# TESTS
# ===========================================================================

def test_riptide_loads_from_implemented_cards():
    """Riptide spell can be loaded from implemented_cards.json."""
    spell = _load_impl_spell("Riptide", "p1")
    assert spell.name == "Riptide"
    assert spell.type == CardType.MAGIC
    assert spell.cost == 2
    assert spell.thresholds.water == 1
    assert spell.owner == "p1"


def test_riptide_has_on_cast_effects():
    """Riptide has on_cast triggered effects with move_card_location + draw_card."""
    spell = _load_impl_spell("Riptide", "p1")
    effects = spell.effects_for_trigger("on_cast")
    assert len(effects) == 2
    assert effects[0]["type"] == "move_card_location"
    assert effects[0]["target"] == "chosen_adjacent_unit"
    assert effects[1]["type"] == "draw_card"


def test_riptide_basic_pull_enemy():
    """Riptide pulls an adjacent enemy minion to the water site."""
    state = _setup_main_phase_state()
    _set_p1_thresholds(state, water=1)
    state.p1_mana = 10

    # Place water site at (2,1)
    water_site = _place_site(state, Position(2, 1), "p1", Thresholds(water=1), idx=50)

    # Place enemy minion adjacent to water site at (3,1)
    enemy_site = _place_site(state, Position(3, 1), "p2", Thresholds(fire=1), idx=51)
    enemy = _create_test_minion("p2", "Enemy Fighter", cost=2, power=3, idx=10)
    _place_minion_on_board(state, enemy, Position(3, 1))

    # Give Riptide to p1's hand
    spell = _load_impl_spell("Riptide", "p1", idx=1)
    state.all_cards[spell.instance_id] = spell
    state.p1_zones.hand.append(spell)

    spellbook_before = len(state.p1_zones.spellbook)

    # Find and execute the Riptide action targeting water site + enemy
    actions = enumerate_legal_actions(state, "p1")
    riptide_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                       and a.source_card and a.source_card.name == "Riptide"]
    assert len(riptide_actions) >= 1

    # Find the action targeting our enemy
    target_action = [a for a in riptide_actions if a.target_id == enemy.instance_id]
    assert len(target_action) == 1
    action = target_action[0]
    assert action.target_position == Position(2, 1)  # water site position

    state, result = execute_action(state, action)
    assert result.valid

    # Enemy should now be at the water site position (2,1)
    loc = get_card_location(state, enemy.instance_id)
    assert loc is not None
    assert loc.position == Position(2, 1)

    # A spell should have been drawn
    assert len(state.p1_zones.spellbook) == spellbook_before - 1


def test_riptide_pull_ally():
    """Riptide can pull own minion (card says 'unit', not 'enemy')."""
    state = _setup_main_phase_state()
    _set_p1_thresholds(state, water=1)
    state.p1_mana = 10

    water_site = _place_site(state, Position(2, 1), "p1", Thresholds(water=1), idx=50)
    ally_site = _place_site(state, Position(2, 2), "p1", Thresholds(fire=1), idx=51)
    ally = _create_test_minion("p1", "Ally Fighter", cost=2, power=3, idx=10)
    _place_minion_on_board(state, ally, Position(2, 2))

    spell = _load_impl_spell("Riptide", "p1", idx=1)
    state.all_cards[spell.instance_id] = spell
    state.p1_zones.hand.append(spell)

    actions = enumerate_legal_actions(state, "p1")
    riptide_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                       and a.source_card and a.source_card.name == "Riptide"
                       and a.target_id == ally.instance_id]
    assert len(riptide_actions) == 1

    state, result = execute_action(state, riptide_actions[0])
    assert result.valid
    loc = get_card_location(state, ally.instance_id)
    assert loc.position == Position(2, 1)


def test_riptide_pull_avatar():
    """Riptide can pull an avatar (avatars are units)."""
    state = _setup_main_phase_state()
    _set_p1_thresholds(state, water=1)
    state.p1_mana = 10

    # Place water site adjacent to p2's avatar
    p2_avatar_pos = state.p2_avatar.position
    # Water site one step left
    water_pos = Position(p2_avatar_pos.x - 1, p2_avatar_pos.y)
    water_site = _place_site(state, water_pos, "p1", Thresholds(water=1), idx=50)

    spell = _load_impl_spell("Riptide", "p1", idx=1)
    state.all_cards[spell.instance_id] = spell
    state.p1_zones.hand.append(spell)

    actions = enumerate_legal_actions(state, "p1")
    riptide_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                       and a.source_card and a.source_card.name == "Riptide"
                       and a.target_id == state.p2_avatar.card.instance_id]
    assert len(riptide_actions) == 1

    state, result = execute_action(state, riptide_actions[0])
    assert result.valid
    assert state.p2_avatar.position == water_pos


def test_riptide_only_targets_water_sites():
    """Non-water sites are not valid targets for Riptide."""
    state = _setup_main_phase_state()
    _set_p1_thresholds(state, water=1)
    state.p1_mana = 10

    # Place a fire site with an adjacent enemy
    fire_site = _place_site(state, Position(2, 1), "p1", Thresholds(fire=1), idx=50)
    enemy_site = _place_site(state, Position(3, 1), "p2", Thresholds(fire=1), idx=51)
    enemy = _create_test_minion("p2", "Enemy", cost=2, power=2, idx=10)
    _place_minion_on_board(state, enemy, Position(3, 1))

    spell = _load_impl_spell("Riptide", "p1", idx=1)
    state.all_cards[spell.instance_id] = spell
    state.p1_zones.hand.append(spell)

    actions = enumerate_legal_actions(state, "p1")
    riptide_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                       and a.source_card and a.source_card.name == "Riptide"]
    # No water sites → no valid Riptide actions
    assert len(riptide_actions) == 0


def test_riptide_aboveground_only():
    """Underground units are not valid Riptide targets."""
    state = _setup_main_phase_state()
    _set_p1_thresholds(state, water=1)
    state.p1_mana = 10

    water_site = _place_site(state, Position(2, 1), "p1", Thresholds(water=1), idx=50)
    # Adjacent land site with underground unit
    land_site = _place_site(state, Position(3, 1), "p2", Thresholds(earth=1), idx=51)
    underground_minion = _create_test_minion("p2", "Burrower", cost=2, power=2,
                                              keywords=[Keyword.BURROWING], idx=10)
    state.all_cards[underground_minion.instance_id] = underground_minion
    sq = state.board.squares[Position(3, 1)]
    sq.units_underground.append(underground_minion.instance_id)

    spell = _load_impl_spell("Riptide", "p1", idx=1)
    state.all_cards[spell.instance_id] = spell
    state.p1_zones.hand.append(spell)

    actions = enumerate_legal_actions(state, "p1")
    riptide_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                       and a.source_card and a.source_card.name == "Riptide"
                       and a.target_id == underground_minion.instance_id]
    assert len(riptide_actions) == 0


def test_riptide_adjacent_only():
    """Non-adjacent units are not valid Riptide targets."""
    state = _setup_main_phase_state()
    _set_p1_thresholds(state, water=1)
    state.p1_mana = 10

    water_site = _place_site(state, Position(2, 1), "p1", Thresholds(water=1), idx=50)
    # Place enemy far from water site (not adjacent)
    far_site = _place_site(state, Position(4, 3), "p2", Thresholds(fire=1), idx=51)
    far_enemy = _create_test_minion("p2", "Far Enemy", cost=2, power=2, idx=10)
    _place_minion_on_board(state, far_enemy, Position(4, 3))

    spell = _load_impl_spell("Riptide", "p1", idx=1)
    state.all_cards[spell.instance_id] = spell
    state.p1_zones.hand.append(spell)

    actions = enumerate_legal_actions(state, "p1")
    riptide_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                       and a.source_card and a.source_card.name == "Riptide"
                       and a.target_id == far_enemy.instance_id]
    assert len(riptide_actions) == 0


def test_riptide_no_adjacent_units_means_no_actions():
    """Riptide can't be cast on a water site with no adjacent surface units."""
    state = _setup_main_phase_state()
    _set_p1_thresholds(state, water=1)
    state.p1_mana = 10

    # Isolated water site far from any avatar (p1 at 2,0; p2 at 2,3)
    water_site = _place_site(state, Position(0, 2), "p1", Thresholds(water=1), idx=50)

    spell = _load_impl_spell("Riptide", "p1", idx=1)
    state.all_cards[spell.instance_id] = spell
    state.p1_zones.hand.append(spell)

    actions = enumerate_legal_actions(state, "p1")
    riptide_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                       and a.source_card and a.source_card.name == "Riptide"]
    assert len(riptide_actions) == 0


def test_riptide_multiple_water_sites():
    """Multiple water sites each enumerate their own adjacent units."""
    state = _setup_main_phase_state()
    _set_p1_thresholds(state, water=1)
    state.p1_mana = 10

    # Two water sites
    ws1 = _place_site(state, Position(2, 1), "p1", Thresholds(water=1), idx=50)
    ws2 = _place_site(state, Position(2, 3), "p1", Thresholds(water=1), idx=52)

    # One enemy adjacent to ws1 only
    enemy_site1 = _place_site(state, Position(3, 1), "p2", Thresholds(fire=1), idx=51)
    e1 = _create_test_minion("p2", "Enemy1", cost=2, power=2, idx=10)
    _place_minion_on_board(state, e1, Position(3, 1))

    # One enemy adjacent to ws2 only
    enemy_site2 = _place_site(state, Position(3, 3), "p2", Thresholds(fire=1), idx=53)
    e2 = _create_test_minion("p2", "Enemy2", cost=2, power=2, idx=11)
    _place_minion_on_board(state, e2, Position(3, 3))

    spell = _load_impl_spell("Riptide", "p1", idx=1)
    state.all_cards[spell.instance_id] = spell
    state.p1_zones.hand.append(spell)

    actions = enumerate_legal_actions(state, "p1")
    riptide_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                       and a.source_card and a.source_card.name == "Riptide"]

    # Should have at least 2 actions: one per (water_site, enemy) pair
    target_ids = {a.target_id for a in riptide_actions}
    assert e1.instance_id in target_ids
    assert e2.instance_id in target_ids

    # e1 should be pulled to ws1's position
    e1_action = [a for a in riptide_actions if a.target_id == e1.instance_id
                 and a.target_position == Position(2, 1)]
    assert len(e1_action) == 1

    # e2 should be pulled to ws2's position
    e2_action = [a for a in riptide_actions if a.target_id == e2.instance_id
                 and a.target_position == Position(2, 3)]
    assert len(e2_action) == 1


def test_riptide_draws_a_card():
    """After pulling, Riptide draws a card (spell from spellbook)."""
    state = _setup_main_phase_state()
    _set_p1_thresholds(state, water=1)
    state.p1_mana = 10

    water_site = _place_site(state, Position(2, 1), "p1", Thresholds(water=1), idx=50)
    enemy_site = _place_site(state, Position(3, 1), "p2", Thresholds(fire=1), idx=51)
    enemy = _create_test_minion("p2", "Enemy", cost=2, power=2, idx=10)
    _place_minion_on_board(state, enemy, Position(3, 1))

    spell = _load_impl_spell("Riptide", "p1", idx=1)
    state.all_cards[spell.instance_id] = spell
    state.p1_zones.hand.append(spell)

    spellbook_before = len(state.p1_zones.spellbook)

    actions = enumerate_legal_actions(state, "p1")
    action = next(a for a in actions if a.type == ActionType.CAST_MAGIC
                  and a.source_card and a.source_card.name == "Riptide"
                  and a.target_id == enemy.instance_id)
    state, result = execute_action(state, action)
    assert result.valid

    # Riptide went to graveyard (-1 from hand), drew a spell (+1 to hand)
    # Net: hand size unchanged (Riptide removed, drawn card added)
    assert len(state.p1_zones.spellbook) == spellbook_before - 1


def test_riptide_goes_to_graveyard():
    """Riptide goes to graveyard after cast."""
    state = _setup_main_phase_state()
    _set_p1_thresholds(state, water=1)
    state.p1_mana = 10

    water_site = _place_site(state, Position(2, 1), "p1", Thresholds(water=1), idx=50)
    enemy_site = _place_site(state, Position(3, 1), "p2", Thresholds(fire=1), idx=51)
    enemy = _create_test_minion("p2", "Enemy", cost=2, power=2, idx=10)
    _place_minion_on_board(state, enemy, Position(3, 1))

    spell = _load_impl_spell("Riptide", "p1", idx=1)
    state.all_cards[spell.instance_id] = spell
    state.p1_zones.hand.append(spell)

    actions = enumerate_legal_actions(state, "p1")
    action = next(a for a in actions if a.type == ActionType.CAST_MAGIC
                  and a.source_card and a.source_card.name == "Riptide")
    state, result = execute_action(state, action)
    assert result.valid
    assert any(c.instance_id == spell.instance_id for c in state.p1_zones.graveyard)
    assert not any(c.instance_id == spell.instance_id for c in state.p1_zones.hand)


def test_riptide_requires_water_threshold():
    """Riptide requires water_threshold 1 to cast — fire threshold alone is insufficient."""
    state = _setup_main_phase_state()
    # Give fire threshold only (no water) to p1
    _set_p1_thresholds(state, fire=1)
    state.p1_mana = 10

    # Place water site as enemy (p2) — so it does NOT give p1 water threshold
    water_site = _place_site(state, Position(2, 1), "p2", Thresholds(water=1), idx=50)
    enemy_site = _place_site(state, Position(3, 1), "p2", Thresholds(fire=1), idx=51)
    enemy = _create_test_minion("p2", "Enemy", cost=2, power=2, idx=10)
    _place_minion_on_board(state, enemy, Position(3, 1))

    spell = _load_impl_spell("Riptide", "p1", idx=1)
    state.all_cards[spell.instance_id] = spell
    state.p1_zones.hand.append(spell)

    actions = enumerate_legal_actions(state, "p1")
    riptide_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC
                       and a.source_card and a.source_card.name == "Riptide"]
    assert len(riptide_actions) == 0


def test_riptide_deducts_mana():
    """Riptide costs 2 mana."""
    state = _setup_main_phase_state()
    _set_p1_thresholds(state, water=1)
    state.p1_mana = 5

    water_site = _place_site(state, Position(2, 1), "p1", Thresholds(water=1), idx=50)
    enemy_site = _place_site(state, Position(3, 1), "p2", Thresholds(fire=1), idx=51)
    enemy = _create_test_minion("p2", "Enemy", cost=2, power=2, idx=10)
    _place_minion_on_board(state, enemy, Position(3, 1))

    spell = _load_impl_spell("Riptide", "p1", idx=1)
    state.all_cards[spell.instance_id] = spell
    state.p1_zones.hand.append(spell)

    actions = enumerate_legal_actions(state, "p1")
    action = next(a for a in actions if a.type == ActionType.CAST_MAGIC
                  and a.source_card and a.source_card.name == "Riptide")
    state, result = execute_action(state, action)
    assert result.valid
    assert state.p1_mana == 3  # 5 - 2 = 3

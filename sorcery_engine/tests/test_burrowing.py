"""
Burrowing V0 tests:
- underground summoning on land sites
- vertical movement (surface <-> underground)
- region-safe spell/attack targeting
- underground occupancy state-based deaths
"""

from __future__ import annotations

import pytest

from action_enumeration import enumerate_legal_actions_with_pass
from action_types import ActionType, make_move_and_attack_action
from actions import (
    cast_minion,
    move_minion,
    resolve_attack_unit,
    validate_attack,
    validate_minion_summon,
    validate_move,
    validate_move_vertical,
)
from decision_engine import execute_action, resolve_state_based_effects
from implemented_cards_loader import _convert_card_data_to_instance, load_implemented_cards
from magic_spells import execute_magic_effect, get_valid_spell_targets
from models import (
    ActiveEffect,
    Card,
    CardType,
    Keyword,
    Phase,
    Position,
    Rarity,
    Region,
    SiteSquare,
    Thresholds,
)
from setup import create_initial_game_state
from tests.helpers import create_test_avatar, create_test_decks, create_test_minion, create_test_site


def _setup_main_state():
    p1_avatar = create_test_avatar("p1", "P1 Avatar")
    p2_avatar = create_test_avatar("p2", "P2 Avatar")
    p1_atlas, p1_spellbook = create_test_decks("p1")
    p2_atlas, p2_spellbook = create_test_decks("p2")
    state = create_initial_game_state(
        p1_id="p1",
        p2_id="p2",
        p1_avatar_card=p1_avatar,
        p2_avatar_card=p2_avatar,
        p1_atlas=p1_atlas,
        p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas,
        p2_spellbook=p2_spellbook,
        first_player="p1",
        shuffle_seed=7,
    )
    state.active_player = "p1"
    state.phase = Phase.MAIN
    state.p1_mana = 20
    state.p2_mana = 20
    state.p1_zones.hand = []
    state.p2_zones.hand = []
    return state


def _place_site(state, pos: Position, owner: str, thresholds: Thresholds) -> SiteSquare:
    site = create_test_site(owner, f"site_{owner}_{pos.x}_{pos.y}", thresholds)
    state.register_card(site)
    square = SiteSquare(position=pos, site=site, owner=owner)
    state.board.place_site(pos, square)
    # Create provides_threshold effect when site enters the realm (lifecycle rule)
    meta = {k: getattr(thresholds, k) for k in ("air", "earth", "fire", "water") if getattr(thresholds, k, 0) > 0}
    if meta:
        site.active_effects.append(ActiveEffect(effect_type="provides_threshold", metadata=meta, expires_turn=None))
    return square


def _add_card_to_hand(state, card: Card):
    state.register_card(card)
    zones = state.p1_zones if card.owner == "p1" else state.p2_zones
    zones.hand.append(card)


def _load_impl_card(name: str, owner: str, instance_id: str) -> Card:
    card_data = next(card for card in load_implemented_cards()["cards"] if card["name"] == name)
    return _convert_card_data_to_instance(card_data, owner, instance_id)


def _put_on_surface(state, card: Card, pos: Position):
    state.register_card(card)
    square = state.board.get_square(pos)
    assert square is not None
    square.units_on_surface.append(card.instance_id)


def _put_underground(state, card: Card, pos: Position):
    state.register_card(card)
    square = state.board.get_square(pos)
    assert square is not None
    square.units_underground.append(card.instance_id)


def test_cave_trolls_data_and_keyword_mapping():
    data = next(card for card in load_implemented_cards()["cards"] if card["name"] == "Cave Trolls")
    assert data["cost"] == 3
    assert data["attack"] == 3
    assert data["defence"] == 3
    assert data["earth_threshold"] == 1
    assert "burrowing" in data["static_effects"]

    card = _convert_card_data_to_instance(data, "p1", "p1_cave_trolls_data")
    assert Keyword.BURROWING in card.keywords


def test_cast_cave_trolls_underground_on_allied_land_site():
    state = _setup_main_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=1))
    cave_trolls = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_cast")
    _add_card_to_hand(state, cave_trolls)

    validation = validate_minion_summon(
        state, cave_trolls, pos, "p1", target_region=Region.UNDERGROUND
    )
    assert validation.valid, validation.error

    new_state, result = cast_minion(
        state, cave_trolls, pos, "p1", target_region=Region.UNDERGROUND
    )
    assert result.valid, result.error

    square = new_state.board.get_square(pos)
    assert cave_trolls.instance_id in square.units_underground
    assert cave_trolls.instance_id not in [card.instance_id for card in new_state.p1_zones.hand]
    assert new_state.p1_mana == 17
    assert cave_trolls.summoning_sick is True


def test_cast_underground_requires_land_and_burrowing():
    state = _setup_main_state()
    water_pos = Position(2, 1)
    land_pos = Position(1, 1)
    _place_site(state, water_pos, "p1", Thresholds(water=1, earth=1))
    _place_site(state, land_pos, "p1", Thresholds(earth=1))

    cave_trolls = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_water_check")
    _add_card_to_hand(state, cave_trolls)
    bad_region = validate_minion_summon(
        state, cave_trolls, water_pos, "p1", target_region=Region.UNDERGROUND
    )
    assert not bad_region.valid

    vanilla = create_test_minion(
        "p1", "NoBurrow", cost=1, power=2, thresholds=Thresholds(earth=0)
    )
    _add_card_to_hand(state, vanilla)
    no_burrow = validate_minion_summon(
        state, vanilla, land_pos, "p1", target_region=Region.UNDERGROUND
    )
    assert not no_burrow.valid


def test_underground_cast_still_runs_on_enter_trigger():
    state = _setup_main_state()
    pos = Position(3, 1)
    _place_site(state, pos, "p1", Thresholds(earth=1))
    burrow_charge = Card(
        instance_id="p1_burrow_charge",
        card_id=5555,
        name="Burrow Charger",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="burrow-charger",
        variant_id=1,
        cost=2,
        attack=2,
        defence=2,
        thresholds=Thresholds(earth=1),
        keywords={Keyword.BURROWING},
        triggered_effects=[
            {"trigger": "on_enter", "effects": [{"type": "remove_summoning_sickness", "target": "self"}]}
        ],
    )
    _add_card_to_hand(state, burrow_charge)

    new_state, result = cast_minion(
        state, burrow_charge, pos, "p1", target_region=Region.UNDERGROUND
    )
    assert result.valid, result.error
    assert burrow_charge.instance_id in new_state.board.get_square(pos).units_underground
    assert burrow_charge.summoning_sick is False


def test_move_vertical_surface_to_underground_and_back():
    state = _setup_main_state()
    pos = Position(2, 2)
    _place_site(state, pos, "p1", Thresholds(earth=1))
    cave_trolls = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_move")
    cave_trolls.summoning_sick = False
    _put_on_surface(state, cave_trolls, pos)

    from models import Location
    down_check = validate_move_vertical(state, cave_trolls.instance_id, Region.UNDERGROUND, "p1")
    assert down_check.valid, down_check.error
    state, down_result = execute_action(
        state,
        make_move_and_attack_action("p1", cave_trolls.instance_id, move_to=Location(pos, Region.UNDERGROUND)),
    )
    assert down_result.valid, down_result.error
    square = state.board.get_square(pos)
    assert cave_trolls.instance_id in square.units_underground
    assert cave_trolls.instance_id not in square.units_on_surface
    assert cave_trolls.tapped is True
    assert cave_trolls.instance_id in state.units_that_moved_this_turn

    cave_trolls.tapped = False
    up_check = validate_move_vertical(state, cave_trolls.instance_id, Region.SURFACE, "p1")
    assert up_check.valid, up_check.error
    state, up_result = execute_action(
        state,
        make_move_and_attack_action("p1", cave_trolls.instance_id, move_to=Location(pos, Region.SURFACE)),
    )
    assert up_result.valid, up_result.error
    square = state.board.get_square(pos)
    assert cave_trolls.instance_id in square.units_on_surface
    assert cave_trolls.instance_id not in square.units_underground


def test_move_vertical_restrictions():
    state = _setup_main_state()
    land_pos = Position(1, 2)
    water_pos = Position(3, 2)
    _place_site(state, land_pos, "p1", Thresholds(earth=1))
    _place_site(state, water_pos, "p1", Thresholds(water=1))

    cave_trolls = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_restrict")
    cave_trolls.summoning_sick = False
    _put_on_surface(state, cave_trolls, water_pos)
    bad_water = validate_move_vertical(state, cave_trolls.instance_id, Region.UNDERGROUND, "p1")
    assert not bad_water.valid

    vanilla = create_test_minion("p1", "NoBurrowMove", cost=1, power=2, thresholds=Thresholds(earth=0))
    vanilla.summoning_sick = False
    _put_on_surface(state, vanilla, land_pos)
    bad_no_burrow = validate_move_vertical(state, vanilla.instance_id, Region.UNDERGROUND, "p1")
    assert not bad_no_burrow.valid


def test_move_underground_adjacent_land_sites():
    state = _setup_main_state()
    source = Position(1, 1)
    target = Position(2, 1)
    _place_site(state, source, "p1", Thresholds(earth=1))
    _place_site(state, target, "p1", Thresholds(earth=1))
    cave_trolls = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_move_adjacent")
    cave_trolls.summoning_sick = False
    _put_underground(state, cave_trolls, source)

    check = validate_move(
        state,
        cave_trolls.instance_id,
        target,
        "p1",
        target_region=Region.UNDERGROUND,
    )
    assert check.valid, check.error

    state, result = move_minion(
        state,
        cave_trolls.instance_id,
        target,
        "p1",
        target_region=Region.UNDERGROUND,
    )
    assert result.valid, result.error
    source_square = state.board.get_square(source)
    target_square = state.board.get_square(target)
    assert cave_trolls.instance_id not in source_square.units_underground
    assert cave_trolls.instance_id in target_square.units_underground
    assert cave_trolls.tapped is True


def test_move_underground_restrictions():
    state = _setup_main_state()
    source = Position(1, 1)
    water_target = Position(2, 1)
    _place_site(state, source, "p1", Thresholds(earth=1))
    _place_site(state, water_target, "p1", Thresholds(water=1))
    cave_trolls = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_move_bad_water")
    cave_trolls.summoning_sick = False
    _put_underground(state, cave_trolls, source)

    bad_water = validate_move(
        state,
        cave_trolls.instance_id,
        water_target,
        "p1",
        target_region=Region.UNDERGROUND,
    )
    assert not bad_water.valid

    non_burrower = create_test_minion("p1", "NoBurrowUnderground", cost=1, power=2, thresholds=Thresholds(earth=0))
    non_burrower.summoning_sick = False
    target_land = Position(1, 2)
    _place_site(state, target_land, "p1", Thresholds(earth=1))
    _put_underground(state, non_burrower, source)
    bad_no_burrow = validate_move(
        state,
        non_burrower.instance_id,
        target_land,
        "p1",
        target_region=Region.UNDERGROUND,
    )
    assert not bad_no_burrow.valid


def test_action_enumeration_includes_underground_cast_and_vertical_moves():
    state = _setup_main_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=1))
    cave_trolls = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_enum_hand")
    _add_card_to_hand(state, cave_trolls)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    casts = [
        action
        for action in actions
        if action.type == ActionType.CAST_MINION
        and action.source_card is not None
        and action.source_card.instance_id == cave_trolls.instance_id
        and action.target_position == pos
    ]
    cast_regions = {action.metadata.get("target_region") for action in casts}
    assert Region.SURFACE.value in cast_regions
    assert Region.UNDERGROUND.value in cast_regions

    surface_troll = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_enum_move")
    surface_troll.summoning_sick = False
    _put_on_surface(state, surface_troll, pos)
    actions = enumerate_legal_actions_with_pass(state, "p1")
    vertical_moves = [
        action
        for action in actions
        if action.type == ActionType.MOVE_AND_ATTACK
        and action.source_id == surface_troll.instance_id
        and action.metadata.get("move_to") is not None
        and action.metadata["move_to"].position == pos
        and action.metadata["move_to"].region == Region.UNDERGROUND
    ]
    assert vertical_moves

    surface_troll.tapped = True
    underground_troll = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_enum_horizontal")
    underground_troll.summoning_sick = False
    _put_underground(state, underground_troll, pos)
    adjacent = Position(3, 1)
    _place_site(state, adjacent, "p1", Thresholds(earth=1))
    actions = enumerate_legal_actions_with_pass(state, "p1")
    underground_moves = [
        action
        for action in actions
        if action.type == ActionType.MOVE_AND_ATTACK
        and action.source_id == underground_troll.instance_id
        and action.metadata.get("move_to") is not None
        and action.metadata["move_to"].region == Region.UNDERGROUND
        and action.metadata["move_to"].position == adjacent
    ]
    assert underground_moves


def test_spell_targeting_is_region_safe():
    state = _setup_main_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p2", Thresholds(earth=1))

    surface_enemy = create_test_minion("p2", "SurfaceTarget", cost=1, power=2, thresholds=Thresholds(earth=0))
    underground_enemy = _load_impl_card("Cave Trolls", "p2", "p2_cave_trolls_target")
    _put_on_surface(state, surface_enemy, pos)
    _put_underground(state, underground_enemy, pos)

    zap = _load_impl_card("Zap!", "p1", "p1_zap_spell")
    targets = get_valid_spell_targets(state, zap, "p1")
    assert surface_enemy.instance_id in targets
    assert underground_enemy.instance_id not in targets

    _, forced_cross_region = execute_magic_effect(
        state,
        zap,
        state.p1_avatar.card.instance_id,
        target_unit_id=underground_enemy.instance_id,
    )
    assert not forced_cross_region.valid


def test_attack_targeting_is_region_safe():
    state = _setup_main_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=1))

    surface_attacker = create_test_minion("p1", "SurfaceAttacker", cost=1, power=2, thresholds=Thresholds(earth=0))
    surface_attacker.summoning_sick = False
    underground_attacker = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_attacker")
    underground_attacker.summoning_sick = False
    underground_defender = _load_impl_card("Cave Trolls", "p2", "p2_cave_trolls_defender")
    underground_defender.summoning_sick = False
    surface_defender = create_test_minion("p2", "SurfaceDefender", cost=1, power=2, thresholds=Thresholds(earth=0))
    surface_defender.summoning_sick = False

    _put_on_surface(state, surface_attacker, pos)
    _put_underground(state, underground_attacker, pos)
    _put_underground(state, underground_defender, pos)
    _put_on_surface(state, surface_defender, pos)

    cross_down = validate_attack(state, surface_attacker.instance_id, underground_defender.instance_id, None, "p1")
    assert not cross_down.valid

    same_region_underground = validate_attack(
        state, underground_attacker.instance_id, underground_defender.instance_id, None, "p1"
    )
    assert same_region_underground.valid, same_region_underground.error

    cross_up = validate_attack(state, underground_attacker.instance_id, surface_defender.instance_id, None, "p1")
    assert not cross_up.valid


def test_burrowing_attack_can_step_to_adjacent_underground_location():
    state = _setup_main_state()
    source = Position(1, 1)
    target = Position(2, 1)
    _place_site(state, source, "p1", Thresholds(earth=1))
    _place_site(state, target, "p2", Thresholds(earth=1))

    attacker = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_attack_step")
    attacker.summoning_sick = False
    defender = Card(
        instance_id="p2_burrow_defender_step",
        card_id=8801,
        name="Burrow Defender",
        type=CardType.MINION,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="burrow-defender",
        variant_id=1,
        cost=1,
        attack=1,
        defence=5,
        thresholds=Thresholds(earth=0),
        keywords={Keyword.BURROWING},
    )
    defender.summoning_sick = False

    _put_underground(state, attacker, source)
    _put_underground(state, defender, target)

    valid = validate_attack(state, attacker.instance_id, defender.instance_id, None, "p1")
    assert valid.valid, valid.error

    new_state, result = resolve_attack_unit(
        state,
        attacker.instance_id,
        defender.instance_id,
        "p1",
    )
    assert result.valid, result.error

    source_square = new_state.board.get_square(source)
    target_square = new_state.board.get_square(target)
    assert attacker.instance_id not in source_square.units_underground
    assert attacker.instance_id in target_square.units_underground
    assert attacker.tapped is True
    defender_after = new_state.get_card(defender.instance_id)
    assert defender_after.damage == 3


def test_attack_enumeration_only_lists_same_region_targets():
    """Without moving, an underground unit can only attack underground targets.
    With a vertical move (unburrow), it can also attack surface targets.
    """
    state = _setup_main_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=1))

    underground_attacker = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_enum_attacker")
    underground_attacker.summoning_sick = False
    underground_defender = _load_impl_card("Cave Trolls", "p2", "p2_cave_trolls_enum_defender")
    underground_defender.summoning_sick = False
    surface_defender = create_test_minion("p2", "SurfaceVictim", cost=1, power=2, thresholds=Thresholds(earth=0))
    surface_defender.summoning_sick = False

    _put_underground(state, underground_attacker, pos)
    _put_underground(state, underground_defender, pos)
    _put_on_surface(state, surface_defender, pos)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    attacker_id = underground_attacker.instance_id

    # Attack-only (no move): only same-region (underground) targets.
    no_move_targets = {
        action.metadata.get("attack_target_id")
        for action in actions
        if action.type == ActionType.MOVE_AND_ATTACK
        and action.source_id == attacker_id
        and action.metadata.get("attack_type") == "unit"
        and action.metadata.get("move_to") is None
    }
    assert underground_defender.instance_id in no_move_targets
    assert surface_defender.instance_id not in no_move_targets

    # With a vertical move (unburrow): surface targets become reachable.
    vertical_move_targets = {
        action.metadata.get("attack_target_id")
        for action in actions
        if action.type == ActionType.MOVE_AND_ATTACK
        and action.source_id == attacker_id
        and action.metadata.get("attack_type") == "unit"
        and action.metadata.get("move_to") is not None
    }
    assert surface_defender.instance_id in vertical_move_targets


def test_attack_enumeration_lists_adjacent_underground_targets():
    state = _setup_main_state()
    attacker_pos = Position(1, 1)
    defender_pos = Position(2, 1)
    _place_site(state, attacker_pos, "p1", Thresholds(earth=1))
    _place_site(state, defender_pos, "p2", Thresholds(earth=1))

    underground_attacker = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_enum_adj_attacker")
    underground_attacker.summoning_sick = False
    underground_defender = _load_impl_card("Cave Trolls", "p2", "p2_cave_trolls_enum_adj_defender")
    underground_defender.summoning_sick = False
    _put_underground(state, underground_attacker, attacker_pos)
    _put_underground(state, underground_defender, defender_pos)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    attack_targets = {
        action.metadata.get("attack_target_id")
        for action in actions
        if action.type == ActionType.MOVE_AND_ATTACK
        and action.source_id == underground_attacker.instance_id
        and action.metadata.get("attack_type") == "unit"
    }
    assert underground_defender.instance_id in attack_targets


def test_state_based_underground_deaths_and_artifact_exception():
    state = _setup_main_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=1))

    doomed_minion = create_test_minion("p1", "DoomedUnderground", cost=1, power=2, thresholds=Thresholds(earth=0))
    burrow_minion = _load_impl_card("Cave Trolls", "p1", "p1_cave_trolls_survivor")
    automaton = Card(
        instance_id="p1_automaton_no_burrow",
        card_id=7771,
        name="No Burrow Automaton",
        type=CardType.ARTIFACT,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="no-burrow-automaton",
        variant_id=1,
        attack=1,
        defence=1,
        sub_types="Automaton",
    )
    buried_relic = Card(
        instance_id="p1_buried_relic",
        card_id=7772,
        name="Buried Relic",
        type=CardType.ARTIFACT,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="buried-relic",
        variant_id=1,
        defence=1,
        sub_types="Relic",
    )

    _put_underground(state, doomed_minion, pos)
    _put_underground(state, burrow_minion, pos)
    _put_underground(state, automaton, pos)
    _put_underground(state, buried_relic, pos)

    new_state = resolve_state_based_effects(state)
    square = new_state.board.get_square(pos)

    assert doomed_minion.instance_id not in square.units_underground
    assert burrow_minion.instance_id in square.units_underground
    assert automaton.instance_id not in square.units_underground
    assert buried_relic.instance_id in square.units_underground

    graveyard_ids = {card.instance_id for card in new_state.p1_zones.graveyard}
    assert doomed_minion.instance_id in graveyard_ids
    assert automaton.instance_id in graveyard_ids
    assert buried_relic.instance_id not in graveyard_ids

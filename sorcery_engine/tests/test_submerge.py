"""
Submerge parity tests:
- underwater summoning on water sites
- vertical movement (surface <-> underwater)
- horizontal underwater movement between adjacent water sites
- underwater attack step to adjacent underwater locations
- underwater occupancy state-based deaths
"""

from __future__ import annotations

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
        shuffle_seed=11,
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


def _make_submerge_minion(owner: str, instance_id: str, name: str = "Submerge Minion") -> Card:
    return Card(
        instance_id=instance_id,
        card_id=9901,
        name=name,
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=name.lower().replace(" ", "-"),
        variant_id=1,
        cost=2,
        attack=3,
        defence=3,
        thresholds=Thresholds(water=1),
        keywords={Keyword.SUBMERGE},
    )


def _put_on_surface(state, card: Card, pos: Position):
    state.register_card(card)
    square = state.board.get_square(pos)
    assert square is not None
    square.units_on_surface.append(card.instance_id)


def _put_underwater(state, card: Card, pos: Position):
    state.register_card(card)
    square = state.board.get_square(pos)
    assert square is not None
    square.units_underwater.append(card.instance_id)


def test_submerge_minion_can_be_summoned_underwater_on_water_site():
    state = _setup_main_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(water=1))
    submerge = _make_submerge_minion("p1", "p1_submerge_cast")
    _add_card_to_hand(state, submerge)

    check = validate_minion_summon(state, submerge, pos, "p1", target_region=Region.UNDERWATER)
    assert check.valid, check.error

    state, result = cast_minion(state, submerge, pos, "p1", target_region=Region.UNDERWATER)
    assert result.valid, result.error
    square = state.board.get_square(pos)
    assert submerge.instance_id in square.units_underwater
    assert submerge.instance_id not in [card.instance_id for card in state.p1_zones.hand]


def test_underwater_summon_requires_water_site_and_submerge():
    state = _setup_main_state()
    water_pos = Position(2, 1)
    land_pos = Position(1, 1)
    _place_site(state, water_pos, "p1", Thresholds(water=1))
    _place_site(state, land_pos, "p1", Thresholds(earth=1))

    submerge = _make_submerge_minion("p1", "p1_submerge_water")
    _add_card_to_hand(state, submerge)
    bad_land = validate_minion_summon(state, submerge, land_pos, "p1", target_region=Region.UNDERWATER)
    assert not bad_land.valid

    vanilla = create_test_minion("p1", "NoSubmerge", cost=1, power=2, thresholds=Thresholds(water=0))
    _add_card_to_hand(state, vanilla)
    bad_keyword = validate_minion_summon(
        state, vanilla, water_pos, "p1", target_region=Region.UNDERWATER
    )
    assert not bad_keyword.valid


def test_move_vertical_surface_to_underwater_and_back():
    state = _setup_main_state()
    pos = Position(2, 2)
    _place_site(state, pos, "p1", Thresholds(water=1))
    submerge = _make_submerge_minion("p1", "p1_submerge_vertical")
    submerge.summoning_sick = False
    _put_on_surface(state, submerge, pos)

    from models import Location
    down_check = validate_move_vertical(state, submerge.instance_id, Region.UNDERWATER, "p1")
    assert down_check.valid, down_check.error
    state, down_result = execute_action(
        state,
        make_move_and_attack_action("p1", submerge.instance_id, move_to=Location(pos, Region.UNDERWATER)),
    )
    assert down_result.valid, down_result.error
    square = state.board.get_square(pos)
    assert submerge.instance_id in square.units_underwater
    assert submerge.instance_id not in square.units_on_surface

    submerge.tapped = False
    up_check = validate_move_vertical(state, submerge.instance_id, Region.SURFACE, "p1")
    assert up_check.valid, up_check.error
    state, up_result = execute_action(
        state,
        make_move_and_attack_action("p1", submerge.instance_id, move_to=Location(pos, Region.SURFACE)),
    )
    assert up_result.valid, up_result.error
    square = state.board.get_square(pos)
    assert submerge.instance_id in square.units_on_surface
    assert submerge.instance_id not in square.units_underwater


def test_move_underwater_between_adjacent_water_sites():
    state = _setup_main_state()
    source = Position(1, 1)
    target = Position(2, 1)
    _place_site(state, source, "p1", Thresholds(water=1))
    _place_site(state, target, "p1", Thresholds(water=1))
    submerge = _make_submerge_minion("p1", "p1_submerge_move")
    submerge.summoning_sick = False
    _put_underwater(state, submerge, source)

    check = validate_move(state, submerge.instance_id, target, "p1", target_region=Region.UNDERWATER)
    assert check.valid, check.error
    state, result = move_minion(state, submerge.instance_id, target, "p1", target_region=Region.UNDERWATER)
    assert result.valid, result.error
    assert submerge.instance_id not in state.board.get_square(source).units_underwater
    assert submerge.instance_id in state.board.get_square(target).units_underwater


def test_underwater_move_restrictions():
    state = _setup_main_state()
    source = Position(1, 1)
    land_target = Position(2, 1)
    _place_site(state, source, "p1", Thresholds(water=1))
    _place_site(state, land_target, "p1", Thresholds(earth=1))
    submerge = _make_submerge_minion("p1", "p1_submerge_move_bad")
    submerge.summoning_sick = False
    _put_underwater(state, submerge, source)

    bad_land = validate_move(state, submerge.instance_id, land_target, "p1", target_region=Region.UNDERWATER)
    assert not bad_land.valid

    nonsub = create_test_minion("p1", "NoSubmergeMove", cost=1, power=2, thresholds=Thresholds(water=0))
    nonsub.summoning_sick = False
    water_target = Position(1, 2)
    _place_site(state, water_target, "p1", Thresholds(water=1))
    _put_underwater(state, nonsub, source)
    bad_keyword = validate_move(state, nonsub.instance_id, water_target, "p1", target_region=Region.UNDERWATER)
    assert not bad_keyword.valid


def test_action_enumeration_includes_underwater_cast_vertical_and_move():
    state = _setup_main_state()
    pos = Position(2, 1)
    adj = Position(3, 1)
    _place_site(state, pos, "p1", Thresholds(water=1))
    _place_site(state, adj, "p1", Thresholds(water=1))
    submerge_hand = _make_submerge_minion("p1", "p1_submerge_hand")
    _add_card_to_hand(state, submerge_hand)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    casts = [
        a for a in actions
        if a.type == ActionType.CAST_MINION
        and a.source_card is not None
        and a.source_card.instance_id == submerge_hand.instance_id
        and a.target_position == pos
    ]
    cast_regions = {a.metadata.get("target_region") for a in casts}
    assert Region.SURFACE.value in cast_regions
    assert Region.UNDERWATER.value in cast_regions

    submerge_board = _make_submerge_minion("p1", "p1_submerge_board")
    submerge_board.summoning_sick = False
    _put_on_surface(state, submerge_board, pos)
    actions = enumerate_legal_actions_with_pass(state, "p1")
    verticals = [
        a for a in actions
        if a.type == ActionType.MOVE_AND_ATTACK
        and a.source_id == submerge_board.instance_id
        and a.metadata.get("move_to") is not None
        and a.metadata["move_to"].position == pos
        and a.metadata["move_to"].region == Region.UNDERWATER
    ]
    assert verticals

    submerge_board.tapped = True
    mover = _make_submerge_minion("p1", "p1_submerge_underwater_move")
    mover.summoning_sick = False
    _put_underwater(state, mover, pos)
    actions = enumerate_legal_actions_with_pass(state, "p1")
    underwater_moves = [
        a for a in actions
        if a.type == ActionType.MOVE_AND_ATTACK
        and a.source_id == mover.instance_id
        and a.metadata.get("move_to") is not None
        and a.metadata["move_to"].region == Region.UNDERWATER
        and a.metadata["move_to"].position == adj
    ]
    assert underwater_moves


def test_spell_targeting_is_region_safe_for_underwater_targets():
    state = _setup_main_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p2", Thresholds(water=1))
    underwater_enemy = _make_submerge_minion("p2", "p2_underwater_spell_target")
    _put_underwater(state, underwater_enemy, pos)
    surface_enemy = create_test_minion("p2", "SurfaceSpellTarget", cost=1, power=2, thresholds=Thresholds(water=0))
    _put_on_surface(state, surface_enemy, pos)

    zap = _load_impl_card("Zap!", "p1", "p1_zap_submerge")
    targets = get_valid_spell_targets(state, zap, "p1")
    assert surface_enemy.instance_id in targets
    assert underwater_enemy.instance_id not in targets

    _, forced = execute_magic_effect(
        state,
        zap,
        state.p1_avatar.card.instance_id,
        target_unit_id=underwater_enemy.instance_id,
    )
    assert not forced.valid


def test_submerge_attack_can_step_to_adjacent_underwater_location():
    state = _setup_main_state()
    source = Position(1, 1)
    target = Position(2, 1)
    _place_site(state, source, "p1", Thresholds(water=1))
    _place_site(state, target, "p2", Thresholds(water=1))

    attacker = _make_submerge_minion("p1", "p1_submerge_attack_step")
    attacker.summoning_sick = False
    defender = _make_submerge_minion("p2", "p2_submerge_attack_step")
    defender.summoning_sick = False
    defender.attack = 0
    defender.defence = 5

    _put_underwater(state, attacker, source)
    _put_underwater(state, defender, target)

    check = validate_attack(state, attacker.instance_id, defender.instance_id, None, "p1")
    assert check.valid, check.error

    new_state, result = resolve_attack_unit(state, attacker.instance_id, defender.instance_id, "p1")
    assert result.valid, result.error
    assert attacker.instance_id not in new_state.board.get_square(source).units_underwater
    assert attacker.instance_id in new_state.board.get_square(target).units_underwater
    assert new_state.get_card(defender.instance_id).damage == 3


def test_attack_enumeration_lists_adjacent_underwater_targets():
    state = _setup_main_state()
    attacker_pos = Position(1, 1)
    defender_pos = Position(2, 1)
    _place_site(state, attacker_pos, "p1", Thresholds(water=1))
    _place_site(state, defender_pos, "p2", Thresholds(water=1))

    attacker = _make_submerge_minion("p1", "p1_submerge_enum_attacker")
    attacker.summoning_sick = False
    defender = _make_submerge_minion("p2", "p2_submerge_enum_defender")
    defender.summoning_sick = False
    _put_underwater(state, attacker, attacker_pos)
    _put_underwater(state, defender, defender_pos)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    targets = {
        a.metadata.get("attack_target_id")
        for a in actions
        if a.type == ActionType.MOVE_AND_ATTACK
        and a.source_id == attacker.instance_id
        and a.metadata.get("attack_type") == "unit"
    }
    assert defender.instance_id in targets


def test_underwater_state_based_deaths_and_artifact_exception():
    state = _setup_main_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(water=1))

    doomed_minion = create_test_minion("p1", "DoomedUnderwater", cost=1, power=2, thresholds=Thresholds(water=0))
    submerged_minion = _make_submerge_minion("p1", "p1_submerge_survivor")
    automaton = Card(
        instance_id="p1_automaton_no_submerge",
        card_id=9930,
        name="No Submerge Automaton",
        type=CardType.ARTIFACT,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="no-submerge-automaton",
        variant_id=1,
        attack=1,
        defence=1,
        sub_types="Automaton",
    )
    sunken_relic = Card(
        instance_id="p1_sunken_relic",
        card_id=9931,
        name="Sunken Relic",
        type=CardType.ARTIFACT,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="sunken-relic",
        variant_id=1,
        defence=1,
        sub_types="Relic",
    )

    _put_underwater(state, doomed_minion, pos)
    _put_underwater(state, submerged_minion, pos)
    _put_underwater(state, automaton, pos)
    _put_underwater(state, sunken_relic, pos)

    new_state = resolve_state_based_effects(state)
    square = new_state.board.get_square(pos)
    assert doomed_minion.instance_id not in square.units_underwater
    assert submerged_minion.instance_id in square.units_underwater
    assert automaton.instance_id not in square.units_underwater
    assert sunken_relic.instance_id in square.units_underwater

    grave_ids = {card.instance_id for card in new_state.p1_zones.graveyard}
    assert doomed_minion.instance_id in grave_ids
    assert automaton.instance_id in grave_ids
    assert sunken_relic.instance_id not in grave_ids

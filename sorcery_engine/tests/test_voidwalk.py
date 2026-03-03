"""
Voidwalk tests:
- movement to/from void region
- adjacent void attack step
- state-based death for non-voidwalk cards in void
"""

from __future__ import annotations

from action_enumeration import enumerate_legal_actions_with_pass
from action_types import ActionType
from actions import move_minion, resolve_attack_unit, validate_attack, validate_move
from decision_engine import resolve_state_based_effects
from implemented_cards_loader import _convert_card_data_to_instance, load_implemented_cards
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
        shuffle_seed=33,
    )
    state.active_player = "p1"
    state.phase = Phase.MAIN
    state.p1_mana = 20
    state.p2_mana = 20
    state.p1_zones.hand = []
    state.p2_zones.hand = []
    return state


def _place_site(state, pos: Position, owner: str, thresholds: Thresholds):
    site = create_test_site(owner, f"site_{owner}_{pos.x}_{pos.y}", thresholds)
    state.register_card(site)
    state.board.place_site(pos, SiteSquare(position=pos, site=site, owner=owner))
    # Create provides_threshold effect when site enters the realm (lifecycle rule)
    meta = {k: getattr(thresholds, k) for k in ("air", "earth", "fire", "water") if getattr(thresholds, k, 0) > 0}
    if meta:
        site.active_effects.append(ActiveEffect(effect_type="provides_threshold", metadata=meta, expires_turn=None))


def _load_impl_card(name: str, owner: str, instance_id: str) -> Card:
    card_data = next(card for card in load_implemented_cards()["cards"] if card["name"] == name)
    return _convert_card_data_to_instance(card_data, owner, instance_id)


def test_voidwalk_move_surface_to_void_and_back():
    state = _setup_main_state()
    surface_pos = Position(2, 1)
    void_pos = Position(2, 2)
    _place_site(state, surface_pos, "p1", Thresholds(air=1))

    stalker = _load_impl_card("Spectral Stalker", "p1", "p1_spectral_stalker_move")
    stalker.summoning_sick = False
    state.register_card(stalker)
    state.board.get_square(surface_pos).units_on_surface.append(stalker.instance_id)

    check_to_void = validate_move(
        state,
        stalker.instance_id,
        void_pos,
        "p1",
        target_region=Region.VOID,
    )
    assert check_to_void.valid, check_to_void.error

    state, move_result = move_minion(
        state,
        stalker.instance_id,
        void_pos,
        "p1",
        target_region=Region.VOID,
    )
    assert move_result.valid, move_result.error
    assert stalker.instance_id in state.void_units.get(void_pos, [])
    assert stalker.instance_id not in state.board.get_square(surface_pos).units_on_surface

    stalker.tapped = False
    check_to_surface = validate_move(
        state,
        stalker.instance_id,
        surface_pos,
        "p1",
        target_region=Region.SURFACE,
    )
    assert check_to_surface.valid, check_to_surface.error

    state, return_result = move_minion(
        state,
        stalker.instance_id,
        surface_pos,
        "p1",
        target_region=Region.SURFACE,
    )
    assert return_result.valid, return_result.error
    assert stalker.instance_id in state.board.get_square(surface_pos).units_on_surface
    assert stalker.instance_id not in state.void_units.get(void_pos, [])


def test_voidwalk_attack_can_step_to_adjacent_void_location():
    state = _setup_main_state()
    attacker_pos = Position(1, 1)
    defender_pos = Position(2, 1)

    attacker = Card(
        instance_id="p1_void_attacker",
        card_id=9901,
        name="Void Attacker",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="void-attacker",
        variant_id=1,
        attack=3,
        defence=3,
        keywords={Keyword.VOIDWALK},
        summoning_sick=False,
    )
    defender = Card(
        instance_id="p2_void_defender",
        card_id=9902,
        name="Void Defender",
        type=CardType.MINION,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="void-defender",
        variant_id=1,
        attack=0,
        defence=5,
        keywords={Keyword.VOIDWALK},
        summoning_sick=False,
    )
    state.register_card(attacker)
    state.register_card(defender)
    state.void_units.setdefault(attacker_pos, []).append(attacker.instance_id)
    state.void_units.setdefault(defender_pos, []).append(defender.instance_id)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    attack_actions = [
        action
        for action in actions
        if action.type == ActionType.MOVE_AND_ATTACK
        and action.source_id == attacker.instance_id
        and action.metadata.get("attack_target_id") == defender.instance_id
    ]
    assert attack_actions

    valid = validate_attack(state, attacker.instance_id, defender.instance_id, None, "p1")
    assert valid.valid, valid.error

    new_state, result = resolve_attack_unit(
        state,
        attacker.instance_id,
        defender.instance_id,
        "p1",
    )
    assert result.valid, result.error
    assert attacker.instance_id not in new_state.void_units.get(attacker_pos, [])
    assert attacker.instance_id in new_state.void_units.get(defender_pos, [])
    assert new_state.get_card(defender.instance_id).damage == 3


def test_non_voidwalk_cards_die_in_void_state_based():
    state = _setup_main_state()
    pos = Position(0, 2)

    doomed = create_test_minion("p1", "DoomedVoid", cost=1, power=2, thresholds=Thresholds(air=0))
    survivor = Card(
        instance_id="p1_void_survivor",
        card_id=9911,
        name="Void Survivor",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="void-survivor",
        variant_id=1,
        attack=2,
        defence=2,
        keywords={Keyword.VOIDWALK},
    )
    state.register_card(doomed)
    state.register_card(survivor)
    state.void_units.setdefault(pos, []).extend([doomed.instance_id, survivor.instance_id])

    new_state = resolve_state_based_effects(state)
    grave_ids = {card.instance_id for card in new_state.p1_zones.graveyard}
    assert doomed.instance_id in grave_ids
    assert doomed.instance_id not in new_state.void_units.get(pos, [])
    assert survivor.instance_id in new_state.void_units.get(pos, [])

"""
Tests for:
- non-avatar spellcaster casting by region
- artifact spell targeting across subsurface regions
- forced burrow/unburrow semantics for artifacts
"""

from __future__ import annotations

from action_enumeration import enumerate_legal_actions_with_pass
from action_types import ActionType
from decision_engine import execute_action, resolve_state_based_effects
from effects import Effect, EffectType, resolve_effect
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
        shuffle_seed=21,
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


def _load_impl_card(name: str, owner: str, instance_id: str) -> Card:
    card_data = next(card for card in load_implemented_cards()["cards"] if card["name"] == name)
    return _convert_card_data_to_instance(card_data, owner, instance_id)


def test_non_avatar_spellcaster_can_cast_from_underground():
    state = _setup_main_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(air=1, earth=1))

    caster = Card(
        instance_id="p1_underground_wizard",
        card_id=8801,
        name="Underground Wizard",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="underground-wizard",
        variant_id=1,
        cost=2,
        attack=2,
        defence=2,
        thresholds=Thresholds(air=1),
        keywords={Keyword.SPELLCASTER, Keyword.BURROWING},
    )
    caster.summoning_sick = False
    target = Card(
        instance_id="p2_burrow_target",
        card_id=8802,
        name="Burrow Target",
        type=CardType.MINION,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="burrow-target",
        variant_id=1,
        cost=2,
        attack=2,
        defence=2,
        thresholds=Thresholds(earth=1),
        keywords={Keyword.BURROWING},
    )
    target.summoning_sick = False
    state.register_card(caster)
    state.register_card(target)
    square = state.board.get_square(pos)
    square.units_underground.extend([caster.instance_id, target.instance_id])

    zap = _load_impl_card("Zap!", "p1", "p1_zap_from_underground")
    state.register_card(zap)
    state.p1_zones.hand.append(zap)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    underground_casts = [
        action
        for action in actions
        if action.type == ActionType.CAST_MAGIC
        and action.source_card is not None
        and action.source_card.instance_id == zap.instance_id
        and action.source_id == caster.instance_id
        and action.target_id == target.instance_id
    ]
    assert underground_casts

    avatar_id = state.p1_avatar.card.instance_id
    avatar_cross_region_casts = [
        action
        for action in actions
        if action.type == ActionType.CAST_MAGIC
        and action.source_card is not None
        and action.source_card.instance_id == zap.instance_id
        and action.source_id == avatar_id
        and action.target_id == target.instance_id
    ]
    assert not avatar_cross_region_casts

    new_state, validation = execute_action(state, underground_casts[0], canonical_actions=actions)
    assert validation.valid, validation.error
    assert new_state.get_card(target.instance_id).damage == 1


def test_spell_targets_include_underground_artifact_for_underground_caster():
    state = _setup_main_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(air=1, earth=1))

    caster = Card(
        instance_id="p1_underground_spellcaster",
        card_id=8810,
        name="Underground Spellcaster",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="underground-spellcaster",
        variant_id=1,
        cost=2,
        attack=2,
        defence=2,
        thresholds=Thresholds(air=1),
        keywords={Keyword.SPELLCASTER, Keyword.BURROWING},
    )
    artifact = Card(
        instance_id="p2_buried_artifact",
        card_id=8811,
        name="Buried Artifact",
        type=CardType.ARTIFACT,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="buried-artifact",
        variant_id=1,
        defence=3,
        sub_types="Relic",
    )
    state.register_card(caster)
    state.register_card(artifact)
    square = state.board.get_square(pos)
    square.units_underground.append(caster.instance_id)
    square.units_underground.append(artifact.instance_id)

    zap = _load_impl_card("Zap!", "p1", "p1_zap_artifact_target")
    underground_targets = get_valid_spell_targets(
        state,
        zap,
        "p1",
        caster_id=caster.instance_id,
    )
    assert artifact.instance_id in underground_targets

    avatar_targets = get_valid_spell_targets(
        state,
        zap,
        "p1",
        caster_id=state.p1_avatar.card.instance_id,
    )
    assert artifact.instance_id not in avatar_targets

    _, result = execute_magic_effect(
        state,
        zap,
        caster.instance_id,
        target_unit_id=artifact.instance_id,
    )
    assert result.valid, result.error
    assert artifact.damage == 1


def test_forced_burrow_and_unburrow_handle_artifacts_correctly():
    state = _setup_main_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=1))
    square = state.board.get_square(pos)

    carrier = create_test_minion("p1", "Carrier", cost=1, power=2, thresholds=Thresholds(earth=0))
    carrier.summoning_sick = False
    state.register_card(carrier)
    square.units_on_surface.append(carrier.instance_id)

    carried = Card(
        instance_id="p1_carried_relic",
        card_id=8820,
        name="Carried Relic",
        type=CardType.ARTIFACT,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="carried-relic",
        variant_id=1,
        sub_types="Relic",
    )
    carried.bearer_id = carrier.instance_id
    carrier.carried_artifact_ids.append(carried.instance_id)
    state.register_card(carried)

    ground_relic = Card(
        instance_id="p1_ground_relic",
        card_id=8821,
        name="Ground Relic",
        type=CardType.ARTIFACT,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="ground-relic",
        variant_id=1,
        sub_types="Relic",
    )
    state.register_card(ground_relic)
    square.artifacts_on_surface.append(ground_relic.instance_id)

    automaton = Card(
        instance_id="p1_surface_automaton",
        card_id=8822,
        name="Surface Automaton",
        type=CardType.ARTIFACT,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="surface-automaton",
        variant_id=1,
        attack=1,
        defence=1,
        sub_types="Automaton",
    )
    state.register_card(automaton)
    square.units_on_surface.append(automaton.instance_id)

    state, _ = resolve_effect(
        state,
        Effect(effect_type=EffectType.BURROW_ALL_IN_SITE, target_position=pos),
        "p1",
    )
    square = state.board.get_square(pos)
    assert carrier.instance_id in square.units_underground
    assert ground_relic.instance_id in square.units_underground
    assert carried.instance_id in square.units_underground
    assert automaton.instance_id in square.units_underground
    assert carried.bearer_id is None
    assert carried.instance_id not in carrier.carried_artifact_ids

    state = resolve_state_based_effects(state)
    square = state.board.get_square(pos)
    grave_ids = {card.instance_id for card in state.p1_zones.graveyard}
    assert carrier.instance_id in grave_ids
    assert automaton.instance_id in grave_ids
    assert ground_relic.instance_id in square.units_underground
    assert carried.instance_id in square.units_underground

    state, _ = resolve_effect(
        state,
        Effect(effect_type=EffectType.UNBURROW_ALL_IN_SITE, target_position=pos),
        "p1",
    )
    square = state.board.get_square(pos)
    assert ground_relic.instance_id in square.artifacts_on_surface
    assert carried.instance_id in square.artifacts_on_surface
    assert ground_relic.instance_id not in square.units_underground
    assert carried.instance_id not in square.units_underground

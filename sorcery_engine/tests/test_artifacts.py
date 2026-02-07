"""
Tests for minimal artifact pickup/drop system.
"""

from action_enumeration import enumerate_legal_actions
from action_types import ActionType
from actions import attack_unit, cast_artifact, drop_artifact, move_minion, pick_up_artifact
from models import (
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
)


def _make_state_with_artifact() -> tuple[GameState, str, str, Position, Position]:
    p1_avatar_card = Card(
        instance_id="p1_avatar",
        card_id=1,
        name="P1 Avatar",
        type=CardType.AVATAR,
        owner="p1",
        rarity=Rarity.UNIQUE,
        slug="p1-avatar",
        variant_id=1,
    )
    p2_avatar_card = Card(
        instance_id="p2_avatar",
        card_id=2,
        name="P2 Avatar",
        type=CardType.AVATAR,
        owner="p2",
        rarity=Rarity.UNIQUE,
        slug="p2-avatar",
        variant_id=1,
    )

    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=Avatar(card=p1_avatar_card, life=20, max_life=20),
        p2_avatar=Avatar(card=p2_avatar_card, life=20, max_life=20),
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        phase=Phase.MAIN,
        p1_mana=5,
    )
    state.register_card(p1_avatar_card)
    state.register_card(p2_avatar_card)

    pos_a = Position(2, 1)
    pos_b = Position(3, 1)

    site_a = Card(
        instance_id="site_a",
        card_id=10,
        name="Site A",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="site-a",
        variant_id=1,
    )
    site_b = Card(
        instance_id="site_b",
        card_id=11,
        name="Site B",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="site-b",
        variant_id=1,
    )
    square_a = SiteSquare(position=pos_a, site=site_a, owner="p1")
    square_b = SiteSquare(position=pos_b, site=site_b, owner="p1")
    state.board.place_site(pos_a, square_a)
    state.board.place_site(pos_b, square_b)
    state.register_card(site_a)
    state.register_card(site_b)

    minion = Card(
        instance_id="p1_minion_1",
        card_id=20,
        name="Carrier",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="carrier",
        variant_id=1,
        attack=2,
        defence=2,
        summoning_sick=False,
    )
    artifact = Card(
        instance_id="artifact_1",
        card_id=30,
        name="Test Artifact",
        type=CardType.ARTIFACT,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="artifact",
        variant_id=1,
    )

    square_a.units_on_surface.append(minion.instance_id)
    square_a.artifacts_on_surface.append(artifact.instance_id)
    state.register_card(minion)
    state.register_card(artifact)

    return state, minion.instance_id, artifact.instance_id, pos_a, pos_b


def test_pick_up_artifact_updates_bearer_relationship():
    state, unit_id, artifact_id, pos_a, _ = _make_state_with_artifact()

    new_state, result = pick_up_artifact(state, unit_id, artifact_id, "p1")
    assert result.valid

    artifact = new_state.get_card(artifact_id)
    unit = new_state.get_card(unit_id)
    square = new_state.board.get_square(pos_a)

    assert artifact.bearer_id == unit_id
    assert artifact_id in unit.carried_artifact_ids
    assert artifact_id not in square.artifacts_on_surface


def test_drop_artifact_places_on_current_square():
    state, unit_id, artifact_id, pos_a, _ = _make_state_with_artifact()
    carried_state, result = pick_up_artifact(state, unit_id, artifact_id, "p1")
    assert result.valid

    dropped_state, drop_result = drop_artifact(carried_state, unit_id, artifact_id, "p1")
    assert drop_result.valid

    artifact = dropped_state.get_card(artifact_id)
    unit = dropped_state.get_card(unit_id)
    square = dropped_state.board.get_square(pos_a)

    assert artifact.bearer_id is None
    assert artifact_id not in unit.carried_artifact_ids
    assert artifact_id in square.artifacts_on_surface


def test_moving_unit_keeps_carried_artifact_link():
    state, unit_id, artifact_id, pos_a, pos_b = _make_state_with_artifact()
    carried_state, result = pick_up_artifact(state, unit_id, artifact_id, "p1")
    assert result.valid

    moved_state, move_result = move_minion(carried_state, unit_id, pos_b, "p1")
    assert move_result.valid

    artifact = moved_state.get_card(artifact_id)
    origin_square = moved_state.board.get_square(pos_a)
    target_square = moved_state.board.get_square(pos_b)

    assert artifact.bearer_id == unit_id
    assert artifact_id not in origin_square.artifacts_on_surface
    assert artifact_id not in target_square.artifacts_on_surface


def test_enumeration_includes_pickup_and_drop_actions():
    state, unit_id, artifact_id, _, _ = _make_state_with_artifact()

    actions_before = enumerate_legal_actions(state, "p1")
    assert any(
        action.type == ActionType.PICK_UP_ARTIFACT
        and action.source_id == unit_id
        and action.target_id == artifact_id
        for action in actions_before
    )

    carried_state, result = pick_up_artifact(state, unit_id, artifact_id, "p1")
    assert result.valid

    actions_after = enumerate_legal_actions(carried_state, "p1")
    assert any(
        action.type == ActionType.DROP_ARTIFACT
        and action.source_id == unit_id
        and action.target_id == artifact_id
        for action in actions_after
    )


def test_cast_automaton_enters_as_unit_and_cannot_be_picked_up():
    state, unit_id, _, pos_a, _ = _make_state_with_artifact()

    automaton = Card(
        instance_id="automaton_1",
        card_id=31,
        name="Test Automaton",
        type=CardType.ARTIFACT,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="automaton",
        variant_id=1,
        cost=1,
        attack=2,
        defence=2,
        sub_types="Automaton",
    )
    state.p1_zones.hand.append(automaton)
    state.register_card(automaton)

    cast_state, cast_result = cast_artifact(state, automaton, pos_a, "p1")
    assert cast_result.valid

    square = cast_state.board.get_square(pos_a)
    assert automaton.instance_id in square.units_on_surface
    assert automaton.instance_id not in square.artifacts_on_surface

    pickup_state, pickup_result = pick_up_artifact(cast_state, unit_id, automaton.instance_id, "p1")
    assert pickup_state is cast_state
    assert not pickup_result.valid


def test_cast_monument_enters_artifact_slot_and_cannot_move():
    state, _, _, pos_a, pos_b = _make_state_with_artifact()

    monument = Card(
        instance_id="monument_1",
        card_id=32,
        name="Test Monument",
        type=CardType.ARTIFACT,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="monument",
        variant_id=1,
        cost=1,
        defence=3,
        sub_types="Monument",
    )
    state.p1_zones.hand.append(monument)
    state.register_card(monument)

    cast_state, cast_result = cast_artifact(state, monument, pos_a, "p1")
    assert cast_result.valid

    square = cast_state.board.get_square(pos_a)
    assert monument.instance_id in square.artifacts_on_surface
    assert monument.instance_id not in square.units_on_surface

    moved_state, move_result = move_minion(cast_state, monument.instance_id, pos_b, "p1")
    assert moved_state is cast_state
    assert not move_result.valid


def test_monument_can_be_attacked_and_destroyed():
    state, _, _, pos_a, _ = _make_state_with_artifact()

    attacker = Card(
        instance_id="p1_attacker_for_monument",
        card_id=40,
        name="Monument Breaker",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="breaker",
        variant_id=1,
        attack=3,
        defence=2,
        summoning_sick=False,
    )
    monument = Card(
        instance_id="enemy_monument_1",
        card_id=41,
        name="Enemy Monument",
        type=CardType.ARTIFACT,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="enemy-monument",
        variant_id=1,
        defence=2,
        sub_types="Monument",
    )
    state.register_card(attacker)
    state.register_card(monument)
    square = state.board.get_square(pos_a)
    square.units_on_surface.append(attacker.instance_id)
    square.artifacts_on_surface.append(monument.instance_id)

    new_state, result = attack_unit(state, attacker.instance_id, monument.instance_id, "p1")
    assert result.valid
    assert monument.instance_id not in new_state.board.get_square(pos_a).artifacts_on_surface
    assert any(card.instance_id == monument.instance_id for card in new_state.p2_zones.graveyard)

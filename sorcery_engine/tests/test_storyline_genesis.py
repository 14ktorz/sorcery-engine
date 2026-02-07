"""
Focused tests for the Genesis storyline dispatcher.
"""

from __future__ import annotations

from models import Avatar, Board, Card, CardType, GameState, PlayerZones, Rarity
from storyline import StorylineEvent, StorylineEventType, resolve_storyline_event


def _make_state() -> GameState:
    p1_avatar_card = Card(
        instance_id="p1_avatar",
        card_id=100,
        name="Avatar P1",
        type=CardType.AVATAR,
        owner="p1",
        rarity=Rarity.UNIQUE,
        slug="avatar-p1",
        variant_id=1,
    )
    p2_avatar_card = Card(
        instance_id="p2_avatar",
        card_id=101,
        name="Avatar P2",
        type=CardType.AVATAR,
        owner="p2",
        rarity=Rarity.UNIQUE,
        slug="avatar-p2",
        variant_id=1,
    )

    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=Avatar(card=p1_avatar_card, life=10, max_life=20),
        p2_avatar=Avatar(card=p2_avatar_card, life=10, max_life=20),
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
    )
    state.register_card(p1_avatar_card)
    state.register_card(p2_avatar_card)
    return state


def test_grain_sparrow_genesis_gains_life():
    state = _make_state()
    sparrow = Card(
        instance_id="grain_sparrow_1",
        card_id=200,
        name="Grain Sparrow",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="grain-sparrow",
        variant_id=1,
        text="Airborne\n\nGenesis \u2192 Gain 2 life.",
    )
    state.register_card(sparrow)

    event = StorylineEvent(
        event_type=StorylineEventType.GENESIS_ON_ENTER,
        source_card_id=sparrow.instance_id,
        controller="p1",
    )
    new_state, logs = resolve_storyline_event(state, event)

    assert new_state is state
    assert state.p1_avatar.life == 12
    assert any("Genesis trigger" in entry for entry in logs)


def test_lesser_blood_demon_genesis_loses_life():
    state = _make_state()
    demon = Card(
        instance_id="lesser_blood_demon_1",
        card_id=201,
        name="Lesser Blood Demon",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="lesser-blood-demon",
        variant_id=1,
        text="Genesis \u2192 Lose 2 life.",
    )
    state.register_card(demon)

    event = StorylineEvent(
        event_type=StorylineEventType.GENESIS_ON_ENTER,
        source_card_id=demon.instance_id,
        controller="p1",
    )
    resolve_storyline_event(state, event)
    assert state.p1_avatar.life == 8


def test_unimplemented_canonical_genesis_returns_todo_log():
    state = _make_state()
    static_servant = Card(
        instance_id="static_servant_1",
        card_id=202,
        name="Static Servant",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="static-servant",
        variant_id=1,
        text="Genesis \u2192 Each other unit here takes 1 damage.",
    )
    state.register_card(static_servant)

    event = StorylineEvent(
        event_type=StorylineEventType.GENESIS_ON_ENTER,
        source_card_id=static_servant.instance_id,
        controller="p1",
    )
    _, logs = resolve_storyline_event(state, event)
    assert any("TODO: Genesis effect not implemented" in entry for entry in logs)


def test_genesis_text_mismatch_is_marked_temporary():
    state = _make_state()
    mismatched = Card(
        instance_id="ls_mismatch_1",
        card_id=203,
        name="Land Surveyor",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="land-surveyor",
        variant_id=5,
        text="Genesis - custom non-canonical text",
    )
    state.register_card(mismatched)

    event = StorylineEvent(
        event_type=StorylineEventType.GENESIS_ON_ENTER,
        source_card_id=mismatched.instance_id,
        controller="p1",
    )
    _, logs = resolve_storyline_event(state, event)
    assert any("TEMPORARY" in entry for entry in logs)

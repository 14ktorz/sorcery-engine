"""
Focused tests for the Genesis storyline dispatcher.

All Genesis effects are data-driven (card.genesis_effects + Keyword.GENESIS).
No text parsing is involved.
"""

from __future__ import annotations

from models import Avatar, Board, Card, CardType, GameState, Keyword, PlayerZones, Rarity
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
        keywords={Keyword.AIRBORNE, Keyword.GENESIS},
        genesis_effects=[{"type": "gain_life", "amount": 2, "target": "controller"}],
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
        keywords={Keyword.GENESIS},
        genesis_effects=[{"type": "lose_life", "amount": 2, "target": "controller"}],
    )
    state.register_card(demon)

    event = StorylineEvent(
        event_type=StorylineEventType.GENESIS_ON_ENTER,
        source_card_id=demon.instance_id,
        controller="p1",
    )
    resolve_storyline_event(state, event)
    assert state.p1_avatar.life == 8


def test_genesis_keyword_without_effects_logs_todo():
    """
    A card with Keyword.GENESIS but no genesis_effects declared
    must log a TODO (not silently skip).
    """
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
        keywords={Keyword.GENESIS},
        genesis_effects=[],  # declared as Genesis but effects not yet defined
    )
    state.register_card(static_servant)

    event = StorylineEvent(
        event_type=StorylineEventType.GENESIS_ON_ENTER,
        source_card_id=static_servant.instance_id,
        controller="p1",
    )
    _, logs = resolve_storyline_event(state, event)
    assert any("TODO" in entry for entry in logs)


def test_apprentice_wizard_genesis_draws_spell():
    state = _make_state()

    # Seed the spellbook so there is a card to draw.
    spell_card = Card(
        instance_id="spell_1",
        card_id=300,
        name="Test Spell",
        type=CardType.MAGIC,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="test-spell",
        variant_id=1,
    )
    state.p1_zones.spellbook.append(spell_card)

    wizard = Card(
        instance_id="apprentice_wizard_1",
        card_id=1064,
        name="Apprentice Wizard",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="apprentice-wizard",
        variant_id=1,
        keywords={Keyword.SPELLCASTER, Keyword.GENESIS},
        genesis_effects=[{"type": "draw_spell", "count": 1, "target": "controller"}],
    )
    state.register_card(wizard)

    hand_before = len(state.p1_zones.hand)

    event = StorylineEvent(
        event_type=StorylineEventType.GENESIS_ON_ENTER,
        source_card_id=wizard.instance_id,
        controller="p1",
    )
    new_state, logs = resolve_storyline_event(state, event)

    # Genesis trigger log present
    assert any("Genesis trigger" in entry for entry in logs)
    # Spell was drawn into hand
    assert len(new_state.p1_zones.hand) == hand_before + 1
    # Spellbook is now empty
    assert len(new_state.p1_zones.spellbook) == 0


def test_no_genesis_keyword_no_trigger():
    """A card without Keyword.GENESIS must not trigger Genesis even if text mentions it."""
    state = _make_state()
    no_keyword = Card(
        instance_id="no_kw_1",
        card_id=203,
        name="Plain Minion",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="plain-minion",
        variant_id=1,
        keywords=set(),  # no Genesis keyword
        genesis_effects=[],
    )
    state.register_card(no_keyword)

    event = StorylineEvent(
        event_type=StorylineEventType.GENESIS_ON_ENTER,
        source_card_id=no_keyword.instance_id,
        controller="p1",
    )
    _, logs = resolve_storyline_event(state, event)
    # No Genesis-related logs
    assert not any("Genesis" in entry for entry in logs)

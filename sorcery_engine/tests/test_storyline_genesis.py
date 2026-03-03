"""
Focused tests for the on_enter storyline dispatcher.

on_enter effects are data-driven: card.triggered_effects with trigger="on_enter".
No Keyword.GENESIS / Keyword.CHARGE — trigger presence is determined by
card.has_trigger("on_enter") / card.effects_for_trigger("on_enter").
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


def test_on_enter_gain_life():
    """on_enter: gain_life effect fires through the storyline."""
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
        keywords={Keyword.AIRBORNE},
        triggered_effects=[
            {"trigger": "on_enter", "effects": [{"type": "gain_life", "amount": 2, "target": "controller"}]}
        ],
    )
    state.register_card(sparrow)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_ENTER,
        source_card_id=sparrow.instance_id,
        controller="p1",
    )
    new_state, logs = resolve_storyline_event(state, event)

    assert new_state is state
    assert state.p1_avatar.life == 12
    assert any("on_enter trigger" in entry for entry in logs)


def test_on_enter_lose_life():
    """on_enter: lose_life effect fires through the storyline."""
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
        triggered_effects=[
            {"trigger": "on_enter", "effects": [{"type": "lose_life", "amount": 2, "target": "controller"}]}
        ],
    )
    state.register_card(demon)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_ENTER,
        source_card_id=demon.instance_id,
        controller="p1",
    )
    resolve_storyline_event(state, event)
    assert state.p1_avatar.life == 8


def test_on_enter_draw_spell():
    """on_enter: draw_spell effect fires through the storyline."""
    state = _make_state()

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
        keywords={Keyword.SPELLCASTER},
        triggered_effects=[
            {"trigger": "on_enter", "effects": [{"type": "draw_spell", "count": 1, "target": "controller"}]}
        ],
    )
    state.register_card(wizard)

    hand_before = len(state.p1_zones.hand)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_ENTER,
        source_card_id=wizard.instance_id,
        controller="p1",
    )
    new_state, logs = resolve_storyline_event(state, event)

    assert any("on_enter trigger" in entry for entry in logs)
    assert len(new_state.p1_zones.hand) == hand_before + 1
    assert len(new_state.p1_zones.spellbook) == 0


def test_no_on_enter_effects_produces_no_output():
    """A card with no on_enter triggered_effects fires the event but produces no effect."""
    state = _make_state()
    plain = Card(
        instance_id="plain_1",
        card_id=203,
        name="Plain Minion",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="plain-minion",
        variant_id=1,
        triggered_effects=[],
    )
    state.register_card(plain)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_ENTER,
        source_card_id=plain.instance_id,
        controller="p1",
    )
    _, logs = resolve_storyline_event(state, event)
    assert logs == []

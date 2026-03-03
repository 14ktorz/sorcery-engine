"""
Tests for structured effect model and resolver.
"""

from effects import Effect, EffectType, resolve_effect
from models import Avatar, Board, Card, CardType, GameState, PlayerZones, Rarity


def _make_state() -> GameState:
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


def test_effect_draw_site_moves_card_to_hand():
    state = _make_state()
    site = Card(
        instance_id="site_1",
        card_id=3,
        name="Test Site",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="site-1",
        variant_id=1,
    )
    state.p1_zones.atlas.append(site)
    state.register_card(site)

    effect = Effect(effect_type=EffectType.DRAW_SITE, count=1, target_player="controller")
    new_state, _ = resolve_effect(state, effect, "p1")

    assert new_state is state
    assert len(state.p1_zones.atlas) == 0
    assert len(state.p1_zones.hand) == 1
    assert state.p1_zones.hand[0].instance_id == "site_1"


def test_effect_gain_life_respects_deaths_door():
    state = _make_state()
    state.p1_avatar.life = 0
    state.p1_avatar.at_deaths_door = True

    effect = Effect(effect_type=EffectType.GAIN_LIFE, amount=2, target_player="controller")
    resolve_effect(state, effect, "p1")

    assert state.p1_avatar.life == 0




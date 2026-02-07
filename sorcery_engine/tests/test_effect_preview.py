"""
Tests for deterministic action -> effect preview.
"""

from action_types import make_attack_unit_action, make_cast_minion_action
from effect_preview import predict_effects
from effects import EffectType
from models import Avatar, Board, Card, CardType, GameState, PlayerZones, Position, Rarity, SiteSquare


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
        p1_avatar=Avatar(card=p1_avatar_card, life=20, max_life=20),
        p2_avatar=Avatar(card=p2_avatar_card, life=20, max_life=20),
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
    )
    state.register_card(p1_avatar_card)
    state.register_card(p2_avatar_card)
    return state


def test_predict_effects_attack_unit_damage_preview():
    state = _make_state()
    pos = Position(2, 1)

    site = Card(
        instance_id="site_1",
        card_id=10,
        name="Site",
        type=CardType.SITE,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="site",
        variant_id=1,
    )
    state.board.squares[pos] = SiteSquare(position=pos, site=site, owner="p1")
    state.register_card(site)

    attacker = Card(
        instance_id="attacker_1",
        card_id=11,
        name="Attacker",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="attacker",
        variant_id=1,
        attack=3,
        defence=3,
    )
    defender = Card(
        instance_id="defender_1",
        card_id=12,
        name="Defender",
        type=CardType.MINION,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="defender",
        variant_id=1,
        attack=2,
        defence=2,
    )
    state.register_card(attacker)
    state.register_card(defender)
    state.board.squares[pos].units_on_surface.extend([attacker.instance_id, defender.instance_id])

    action = make_attack_unit_action("p1", attacker.instance_id, defender.instance_id)
    effects = predict_effects(action, state)

    assert len(effects) == 2
    assert effects[0].effect_type == EffectType.DEAL_DAMAGE
    assert effects[0].target_card_id == defender.instance_id
    assert effects[0].amount == 3
    assert effects[1].effect_type == EffectType.DEAL_DAMAGE
    assert effects[1].target_card_id == attacker.instance_id
    assert effects[1].amount == 2


def test_predict_effects_attack_avatar_damage_preview():
    state = _make_state()
    attacker = Card(
        instance_id="attacker_2",
        card_id=13,
        name="Attacker",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="attacker",
        variant_id=1,
        attack=4,
        defence=2,
    )
    state.register_card(attacker)

    action = make_attack_unit_action("p1", attacker.instance_id, state.p2_avatar.card.instance_id)
    effects = predict_effects(action, state)

    assert len(effects) == 1
    assert effects[0].effect_type == EffectType.DEAL_DAMAGE
    assert effects[0].target_card_id == state.p2_avatar.card.instance_id
    assert effects[0].amount == 4


def test_predict_effects_cast_minion_includes_migrated_genesis_effects():
    state = _make_state()
    surveyor = Card(
        instance_id="surveyor_1",
        card_id=14,
        name="Land Surveyor",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="land-surveyor",
        variant_id=1,
        text="Genesis -> Draw a site.",
    )

    action = make_cast_minion_action("p1", surveyor, Position(2, 1))
    effects = predict_effects(action, state)

    assert len(effects) == 1
    assert effects[0].effect_type == EffectType.DRAW_SITE


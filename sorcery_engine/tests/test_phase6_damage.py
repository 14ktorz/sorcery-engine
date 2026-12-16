import pytest
from models import Card, CardType, Keyword, GameState, Position, ActiveEffect
from effects import Effect, EffectType
from setup import create_initial_game_state
from tests.helpers import create_test_avatar, create_test_minion, create_test_decks

def test_flat_damage_reduction():
    p1_atlas, p1_spellbook = create_test_decks("p1")
    p2_atlas, p2_spellbook = create_test_decks("p2")
    state = create_initial_game_state(
        p1_id="bot1", p2_id="bot2",
        p1_avatar_card=create_test_avatar("p1"),
        p2_avatar_card=create_test_avatar("p2"),
        p1_atlas=p1_atlas, p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
        first_player="p1", shuffle_seed=1
    )

    target = create_test_minion("p2", name="Tank", power=5)
    target.defence = 5
    target.active_effects.append(ActiveEffect(
        effect_type="damage_reduction",
        metadata={"amount": 1}
    ))
    target.position = Position(0, 0)
    state.register_card(target)

    from models import SiteSquare
    state.board.squares[target.position] = SiteSquare(position=target.position, owner="p1", site=create_test_decks("p1")[0][0])
    state.board.squares[target.position].units_on_surface.append(target.instance_id)

    effect = Effect(
        effect_type=EffectType.DEAL_DAMAGE,
        target_card_id=target.instance_id,
        source_card_id=None,
        amount=3,
        metadata={"check_destruction": True}
    )
    state, logs = effect.apply(state, "p1")

    assert target.damage == 2

def test_damage_reduced_to_zero():
    p1_atlas, p1_spellbook = create_test_decks("p1")
    p2_atlas, p2_spellbook = create_test_decks("p2")
    state = create_initial_game_state(
        p1_id="bot1", p2_id="bot2",
        p1_avatar_card=create_test_avatar("p1"),
        p2_avatar_card=create_test_avatar("p2"),
        p1_atlas=p1_atlas, p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
        first_player="p1", shuffle_seed=1
    )

    target = create_test_minion("p2", name="Tank", power=5)
    target.defence = 5
    target.active_effects.append(ActiveEffect(
        effect_type="damage_reduction",
        metadata={"amount": 1}
    ))
    target.position = Position(0, 0)
    state.register_card(target)

    from models import SiteSquare
    state.board.squares[target.position] = SiteSquare(position=target.position, owner="p1", site=create_test_decks("p1")[0][0])
    state.board.squares[target.position].units_on_surface.append(target.instance_id)

    effect = Effect(
        effect_type=EffectType.DEAL_DAMAGE,
        target_card_id=target.instance_id,
        source_card_id=None,
        amount=1,
        metadata={"check_destruction": True}
    )
    state, logs = effect.apply(state, "p1")

    assert target.damage == 0

def test_damage_immunity():
    p1_atlas, p1_spellbook = create_test_decks("p1")
    p2_atlas, p2_spellbook = create_test_decks("p2")
    state = create_initial_game_state(
        p1_id="bot1", p2_id="bot2",
        p1_avatar_card=create_test_avatar("p1"),
        p2_avatar_card=create_test_avatar("p2"),
        p1_atlas=p1_atlas, p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
        first_player="p1", shuffle_seed=1
    )

    target = create_test_minion("p2", name="Tank", power=5)
    target.defence = 5
    target.active_effects.append(ActiveEffect(
        effect_type="immunity",
        metadata={"source_type": "Fire"}
    ))
    target.position = Position(0, 0)
    state.register_card(target)

    source = create_test_minion("p1", name="Fireball", power=5)
    source.sub_types = "Magic,Fire"
    state.register_card(source)

    from models import SiteSquare
    state.board.squares[target.position] = SiteSquare(position=target.position, owner="p1", site=create_test_decks("p1")[0][0])
    state.board.squares[target.position].units_on_surface.append(target.instance_id)

    effect = Effect(
        effect_type=EffectType.DEAL_DAMAGE,
        target_card_id=target.instance_id,
        source_card_id=source.instance_id,
        amount=5,
        metadata={"check_destruction": True}
    )
    state, logs = effect.apply(state, "p1")

    assert target.damage == 0

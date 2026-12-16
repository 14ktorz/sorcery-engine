import pytest
from models import Card, CardType, Keyword, GameState, Region, Position
from effects import Effect, EffectType
from setup import create_initial_game_state
from tests.helpers import create_test_avatar, create_test_minion, create_test_decks

def test_lethal_spell_destroys_minion():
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
    
    target = create_test_minion("p2", name="Beefy Minion", power=10)
    target.position = Position(0, 0)
    state.register_card(target)
    
    from models import SiteSquare
    state.board.squares[target.position] = SiteSquare(position=target.position, owner="p1", site=create_test_decks("p1")[0][0])
    state.board.squares[target.position].units_on_surface.append(target.instance_id)
    
    spell = create_test_minion("p1", name="Poison Nova")
    spell.type = CardType.MAGIC
    spell.keywords = {Keyword.LETHAL}
    state.register_card(spell)
    
    effect = Effect(
        effect_type=EffectType.DEAL_DAMAGE,
        target_card_id=target.instance_id,
        source_card_id=spell.instance_id,
        amount=1,
        metadata={"check_destruction": True}
    )
    
    state, _ = effect.apply(state, "p1")
    
    assert target.damage >= target.defence
    assert any(c.instance_id == target.instance_id for c in state.p2_zones.graveyard)

def test_lethal_spell_respects_zero_damage():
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
    
    target = create_test_minion("p2", name="Beefy Minion", power=10)
    target.position = Position(0, 0)
    state.register_card(target)
    
    from models import SiteSquare
    state.board.squares[target.position] = SiteSquare(position=target.position, owner="p1", site=create_test_decks("p1")[0][0])
    state.board.squares[target.position].units_on_surface.append(target.instance_id)
    
    spell = create_test_minion("p1", name="Poison Nova")
    spell.type = CardType.MAGIC
    spell.keywords = {Keyword.LETHAL}
    state.register_card(spell)
    
    effect = Effect(
        effect_type=EffectType.DEAL_DAMAGE,
        target_card_id=target.instance_id,
        source_card_id=spell.instance_id,
        amount=0,  # Simulate damage reduced to 0
        metadata={"check_destruction": True}
    )
    
    state, _ = effect.apply(state, "p1")
    
    assert target.damage == 0
    assert target.instance_id not in state.p2_zones.graveyard


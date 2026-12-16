import pytest
from models import GameState, Position, Region, CardType, Keyword, Card, Avatar, Thresholds
from tests.helpers import create_test_avatar, create_test_minion, create_test_decks
from setup import create_initial_game_state
from decision_engine import execute_action, resolve_state_based_effects
from action_types import make_activate_ability_action, Action, ActionType
from targeting import Target
from state_consistency import apply_passive_abilities

def create_test_state():
    p1_avatar = create_test_avatar("p1", "Fire Avatar")
    p2_avatar = create_test_avatar("p2", "Water Avatar")
    p1_atlas, p1_spellbook = create_test_decks("p1")
    p2_atlas, p2_spellbook = create_test_decks("p2")

    return create_initial_game_state(
        p1_id="player_1",
        p2_id="player_2",
        p1_avatar_card=p1_avatar,
        p2_avatar_card=p2_avatar,
        p1_atlas=p1_atlas,
        p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas,
        p2_spellbook=p2_spellbook,
        first_player="p1",
        shuffle_seed=42,
    )

def create_aura(name: str):
    card = create_test_minion("p1", name)
    card.type = CardType.AURA
    return card

def test_aura_recalculation():
    """Test that auras apply buffs properly and recalculate."""
    state = create_test_state()
    from models import Phase
    state.phase = Phase.MAIN
    state.p1_mana = 10
    state.p1_mana = 10
    state.active_player = "p1"
    
    # Create an Aura
    aura_card = create_aura("Test Aura")
    aura_card.thresholds = Thresholds()
    aura_card.static_abilities = [
        {
            "type": "power_bonus",
            "amount": 2,
            "scope": "here",
            "target_filter": "allied"
        }
    ]
    state.p1_zones.hand.append(aura_card)
    
    # Place a site
    site_card = create_test_minion("p1", "Site")
    site_card.type = CardType.SITE
    from models import SiteSquare
    state.board.squares[Position(0, 0)] = SiteSquare(Position(0, 0), site_card, owner="p1")
    
    # Create a Minion
    minion_card = create_test_minion("p1", "Test Minion")
    state.board.squares[Position(0, 0)].units_on_surface.append(minion_card.instance_id)
    state.all_cards[minion_card.instance_id] = minion_card
    
    # Cast Aura
    action = Action(
        player="p1",
        type=ActionType.CAST_AURA,
        source_card=aura_card,
        target_position=Position(0, 0)
    )
    from action_enumeration import _enumerate_cast_aura_actions
    legal = _enumerate_cast_aura_actions(state, "p1")
    print("\nLEGAL AURAS:", legal)
    print("MY ACTION:", action)
    new_state, validation = execute_action(state, action)
    assert validation.valid, validation.error
    
    # Passives are applied during state resolution
    apply_passive_abilities(new_state)
    
    # Minion should get +2 power (base 1 + 2 = 3)
    updated_minion = new_state.get_card(minion_card.instance_id)
    assert any(effect.get("type") == "power_bonus" and effect.get("amount") == 2 for effect in updated_minion.active_effects)

def test_banish_mechanic():
    """Test that banish removes to banished zone."""
    state = create_test_state()
    minion_card = create_test_minion("p1", "Test Minion")
    
    # Add to board
    from models import SiteSquare
    site_card = create_test_minion("p1", "Site")
    site_card.type = CardType.SITE
    state.board.squares[Position(0, 0)] = SiteSquare(Position(0, 0), site_card, owner="p1")
    state.board.squares[Position(0, 0)].units_on_surface.append(minion_card.instance_id)
    state.all_cards[minion_card.instance_id] = minion_card
    
    from effects import Effect, EffectType, resolve_effect
    effect = Effect(effect_type=EffectType.BANISH_CARD, target_card_id=minion_card.instance_id)
    new_state, _ = resolve_effect(state, effect, "p1")
    
    # Should be in banished zone
    assert len(new_state.p1_zones.banished) == 1
    assert new_state.p1_zones.banished[0].instance_id == minion_card.instance_id
    
    # Should not be on board
    assert minion_card.instance_id not in new_state.board.squares[Position(0, 0)].units_on_surface

def test_sacrifice_cost_primitive():
    """Test sacrifice_self cost."""
    state = create_test_state()
    from models import Phase
    state.phase = Phase.MAIN
    state.p1_mana = 10
    state.p1_mana = 10
    state.active_player = "p1"
    
    minion_card = create_test_minion("p1", "Test Minion")
    minion_card.activated_abilities = [
        {
            "id": "test_sac",
            "cost": {"sacrifice_self": True},
            "effects": [{"type": "deal_damage", "amount": 1, "target_card_id": state.p2_avatar.card.instance_id}]
        }
    ]
    
    # Add to board
    from models import SiteSquare
    site_card = create_test_minion("p1", "Site")
    site_card.type = CardType.SITE
    state.board.squares[Position(0, 0)] = SiteSquare(Position(0, 0), site_card, owner="p1")
    state.board.squares[Position(0, 0)].units_on_surface.append(minion_card.instance_id)
    state.all_cards[minion_card.instance_id] = minion_card
    
    action = make_activate_ability_action("p1", minion_card.instance_id, "test_sac")
    new_state, validation = execute_action(state, action)
    assert validation.valid
    
    # Minion should be in graveyard
    assert any(c.instance_id == minion_card.instance_id for c in new_state.p1_zones.graveyard)

def test_cast_from_graveyard():
    """Test casting a minion from the graveyard."""
    state = create_test_state()
    from models import Phase
    state.phase = Phase.MAIN
    state.p1_mana = 10
    state.p1_mana = 10
    state.active_player = "p1"
    
    minion_card = create_test_minion("p1", "Grave Minion")
    minion_card.thresholds = Thresholds()
    minion_card.keywords.add(Keyword.CAST_FROM_GRAVEYARD)
    state.p1_zones.graveyard.append(minion_card)
    
    from models import SiteSquare
    site_card = create_test_minion("p1", "Site")
    site_card.type = CardType.SITE
    state.board.squares[Position(0, 0)] = SiteSquare(Position(0, 0), site_card, owner="p1")
    
    from action_types import make_cast_minion_action
    # Since we are casting from grave, we need the actual card instance, but make_cast_minion_action takes a card.
    action = make_cast_minion_action("p1", minion_card, Position(0, 0))
    from action_enumeration import _enumerate_cast_minion_actions
    print("\nLEGAL MINIONS GRAVE:", _enumerate_cast_minion_actions(state, "p1"))
    print("MY ACTION:", action)
    new_state, validation = execute_action(state, action)
    
    assert validation.valid, validation.error
    # Minion should be removed from graveyard
    assert not any(c.instance_id == minion_card.instance_id for c in new_state.p1_zones.graveyard)
    # Minion should be on board
    assert minion_card.instance_id in new_state.board.squares[Position(0, 0)].units_on_surface

def test_cast_from_collection():
    """Test casting a minion from the collection."""
    state = create_test_state()
    from models import Phase
    state.phase = Phase.MAIN
    state.p1_mana = 10
    state.p1_mana = 10
    state.active_player = "p1"
    
    minion_card = create_test_minion("p1", "Collection Minion")
    minion_card.thresholds = Thresholds()
    minion_card.keywords.add(Keyword.CAST_FROM_COLLECTION)
    state.p1_zones.collection.append(minion_card)
    
    from models import SiteSquare
    site_card = create_test_minion("p1", "Site")
    site_card.type = CardType.SITE
    state.board.squares[Position(0, 0)] = SiteSquare(Position(0, 0), site_card, owner="p1")
    
    from action_types import make_cast_minion_action
    action = make_cast_minion_action("p1", minion_card, Position(0, 0))
    from action_enumeration import _enumerate_cast_minion_actions
    print("\nLEGAL MINIONS COLLECTION:", _enumerate_cast_minion_actions(state, "p1"))
    new_state, validation = execute_action(state, action)
    
    assert validation.valid, validation.error
    # Minion should be removed from collection
    assert not any(c.instance_id == minion_card.instance_id for c in new_state.p1_zones.collection)
    # Minion should be on board
    assert minion_card.instance_id in new_state.board.squares[Position(0, 0)].units_on_surface

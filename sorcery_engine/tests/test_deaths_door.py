"""
Tests for Death's Door System (pg 11, 23)

Critical game mechanic that determines how the game ends.
"""

import pytest
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from models import GameState, Avatar, Card, CardType, Rarity, Position, Board, PlayerZones, Phase, SiteSquare
from actions import apply_damage_to_avatar, apply_life_loss_to_avatar, can_avatar_gain_life, attack_unit

def create_test_avatar(owner="p1", life=25):
    """Create a test avatar"""
    avatar_card = Card(
        instance_id=f"avatar_{owner}",
        card_id=1,
        name="Test Avatar",
        type=CardType.AVATAR,
        owner=owner,
        rarity=Rarity.UNIQUE,
        slug="test",
        variant_id=1,
        attack=3
    )
    return Avatar(card=avatar_card, life=life, max_life=25)

def create_test_state():
    """Create minimal game state"""
    p1_avatar = create_test_avatar("p1")
    p2_avatar = create_test_avatar("p2")

    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=p1_avatar,
        p2_avatar=p2_avatar,
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        turn=1
    )

    state.register_card(p1_avatar.card)
    state.register_card(p2_avatar.card)
    return state

class TestDeathsDoor:
    """Test Death's Door mechanics"""
    
    def test_normal_damage_reduces_life(self):
        """Normal damage to avatar reduces life"""
        state = create_test_state()
        assert state.p1_avatar.life == 25
        
        # Deal 10 damage
        new_state = apply_damage_to_avatar(state, "p1", 10)
        
        assert new_state.p1_avatar.life == 15
        assert not new_state.p1_avatar.at_deaths_door
        assert not new_state.game_over
    
    def test_damage_to_zero_life_enters_deaths_door(self):
        """Avatar enters death's door when life reaches 0"""
        state = create_test_state()
        state.p1_avatar.life = 5
        
        # Deal 5+ damage
        new_state = apply_damage_to_avatar(state, "p1", 10)
        
        assert new_state.p1_avatar.life == 0
        assert new_state.p1_avatar.at_deaths_door
        assert new_state.p1_avatar.deaths_door_immunity_turn == 1
        assert not new_state.game_over  # Still immune this turn
    
    def test_immune_to_damage_same_turn(self):
        """Avatar immune to damage on turn they enter death's door"""
        state = create_test_state()
        state.p1_avatar.life = 1
        state.turn = 5
        
        # First damage - enters death's door
        new_state = apply_damage_to_avatar(state, "p1", 1)
        assert new_state.p1_avatar.at_deaths_door
        assert new_state.p1_avatar.deaths_door_immunity_turn == 5
        assert not new_state.game_over
        
        # Second damage same turn - immune!
        new_state2 = apply_damage_to_avatar(new_state, "p1", 10)
        assert not new_state2.game_over
        assert new_state2.p1_avatar.life == 0
    
    def test_death_blow_after_immunity_ends(self):
        """Any damage after immunity ends is death blow"""
        state = create_test_state()
        state.p1_avatar.at_deaths_door = True
        state.p1_avatar.life = 0
        state.p1_avatar.deaths_door_immunity_turn = 5
        state.turn = 6  # Next turn - immunity ended
        
        # Any damage = death blow
        new_state = apply_damage_to_avatar(state, "p1", 1)
        
        assert new_state.game_over
        assert new_state.winner == "p2"
    
    def test_life_loss_enters_deaths_door(self):
        """Life loss can put avatar at death's door"""
        state = create_test_state()
        state.p1_avatar.life = 3
        
        # Life loss from site attack
        new_state = apply_life_loss_to_avatar(state, "p1", 5)
        
        assert new_state.p1_avatar.life == 0
        assert new_state.p1_avatar.at_deaths_door
        assert not new_state.game_over  # Life loss never causes death blow
    
    def test_life_loss_cannot_cause_death_blow(self):
        """Life loss cannot deliver death blow, even after immunity"""
        state = create_test_state()
        state.p1_avatar.at_deaths_door = True
        state.p1_avatar.life = 0
        state.p1_avatar.deaths_door_immunity_turn = 5
        state.turn = 6  # Immunity ended
        
        # Life loss - still no death blow
        new_state = apply_life_loss_to_avatar(state, "p1", 10)
        
        assert not new_state.game_over  # Rulebook pg 23
        assert new_state.p1_avatar.life == 0
    
    def test_cannot_gain_life_at_deaths_door(self):
        """Avatar at death's door cannot gain life"""
        avatar = create_test_avatar("p1")
        assert can_avatar_gain_life(avatar)
        
        avatar.at_deaths_door = True
        assert not can_avatar_gain_life(avatar)
    
    def test_zero_damage_has_no_effect(self):
        """Zero or negative damage has no effect"""
        state = create_test_state()
        
        new_state = apply_damage_to_avatar(state, "p1", 0)
        assert new_state.p1_avatar.life == 25
        
        new_state2 = apply_damage_to_avatar(state, "p1", -5)
        assert new_state2.p1_avatar.life == 25

class TestDeathsDoorIntegration:
    """Test Death's Door in game context"""
    
    def test_scenario_typical_death_sequence(self):
        """Typical game ending scenario"""
        state = create_test_state()
        state.p1_avatar.life = 3
        state.turn = 10
        
        # Turn 10: P2 attacks, P1 goes to death's door
        state1 = apply_damage_to_avatar(state, "p1", 5)
        assert state1.p1_avatar.at_deaths_door
        assert state1.p1_avatar.deaths_door_immunity_turn == 10
        assert not state1.game_over
        
        # Still turn 10: Another attack - immune!
        state2 = apply_damage_to_avatar(state1, "p1", 100)
        assert not state2.game_over
        
        # Turn 11: New turn, immunity ended
        state2.turn = 11
        
        # Turn 11: Any damage = death blow
        state3 = apply_damage_to_avatar(state2, "p1", 1)
        assert state3.game_over
        assert state3.winner == "p2"
    
    def test_scenario_site_attack_then_death_blow(self):
        """Site attack puts at death's door, then unit delivers death blow"""
        state = create_test_state()
        state.p1_avatar.life = 2
        state.turn = 8
        
        # Site attack - life loss
        state1 = apply_life_loss_to_avatar(state, "p1", 3)
        assert state1.p1_avatar.at_deaths_door
        assert not state1.game_over
        
        # Same turn - unit attack is damage, not life loss
        # But still immune this turn!
        state2 = apply_damage_to_avatar(state1, "p1", 10)
        assert not state2.game_over
        
        # Next turn - death blow
        state2.turn = 9
        state3 = apply_damage_to_avatar(state2, "p1", 1)
        assert state3.game_over

    def test_check_win_conditions_does_not_auto_lose_at_zero(self):
        state = create_test_state()
        state.p1_avatar.life = 0
        state.p1_avatar.at_deaths_door = True
        state.p1_avatar.deaths_door_immunity_turn = state.turn

        state.check_win_conditions()

        assert not state.game_over
        assert state.winner is None

    def test_attack_to_zero_enters_deaths_door_not_immediate_loss(self):
        state = create_test_state()
        state.active_player = "p2"
        state.phase = Phase.MAIN
        state.turn = 7
        state.p1_avatar.life = 1

        def add_attacker(instance_id: str, _x: int) -> str:
            attacker = Card(
                instance_id=instance_id,
                card_id=500,
                name=f"Attacker {instance_id}",
                type=CardType.MINION,
                owner="p2",
                rarity=Rarity.ORDINARY,
                slug=f"attacker-{instance_id}",
                variant_id=1,
                attack=1,
                defence=1,
                summoning_sick=False,
                tapped=False,
            )
            site = Card(
                instance_id=f"site_{instance_id}",
                card_id=501,
                name=f"Site {instance_id}",
                type=CardType.SITE,
                owner="p2",
                rarity=Rarity.ORDINARY,
                slug=f"site-{instance_id}",
                variant_id=1,
            )
            # Avatar attacks require same location in the current combat model.
            pos = Position(2, 0)
            state.board.squares[pos] = SiteSquare(position=pos, site=site, owner="p2")
            state.board.squares[pos].units_on_surface.append(attacker.instance_id)
            state.register_card(site)
            state.register_card(attacker)
            return attacker.instance_id

        attacker_1 = add_attacker("a1", 0)
        attacker_2 = add_attacker("a2", 1)
        attacker_3 = add_attacker("a3", 2)

        state1, result1 = attack_unit(state, attacker_1, state.p1_avatar.card.instance_id, "p2")
        assert result1.valid
        assert state1.p1_avatar.life == 0
        assert state1.p1_avatar.at_deaths_door
        assert not state1.game_over

        state2, result2 = attack_unit(state1, attacker_2, state1.p1_avatar.card.instance_id, "p2")
        assert result2.valid
        assert not state2.game_over

        state2.turn += 1
        state3, result3 = attack_unit(state2, attacker_3, state2.p1_avatar.card.instance_id, "p2")
        assert result3.valid
        assert state3.game_over
        assert state3.winner == "p2"

if __name__ == "__main__":
    pytest.main([__file__, "-v"])

import sys
import json
import random
import traceback
from pathlib import Path
from copy import deepcopy

sys.path.insert(0, str(Path(__file__).parent.parent / "sorcery_engine"))
sys.path.insert(0, str(Path(__file__).parent.parent / "sorcery_engine" / "src"))

from models import GameState, Phase, Region, Position, Avatar
from implemented_cards_loader import _convert_card_data_to_instance, create_implemented_deck
from setup import create_initial_game_state
from action_enumeration import _enumerate_play_site_actions, _enumerate_cast_minion_actions, _enumerate_cast_magic_actions, _enumerate_cast_artifact_actions, _enumerate_cast_aura_actions
from decision_engine import execute_action

def test_cards():
    with open('data/implemented_cards.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    cards = data['cards']
    cards_to_test = [c for c in cards if c["type"] not in ["Avatar"]]
    
    print(f"Starting DIRECT ACTION exhaustive test of {len(cards_to_test)} cards...")
    
    tested = set()
    failed = []
    
    for c in cards_to_test:
        name = c["name"]
        print(f"Testing {name}...", end=" ", flush=True)
        
        p1_avatar, p1_life, p1_atlas, p1_spellbook = create_implemented_deck("earth", "p1")
        p2_avatar, p2_life, p2_atlas, p2_spellbook = create_implemented_deck("water", "p2")
        state = create_initial_game_state(
            p1_id="p1", p2_id="p2",
            p1_avatar_card=p1_avatar, p2_avatar_card=p2_avatar,
            p1_atlas=p1_atlas, p1_spellbook=p1_spellbook,
            p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
        )
        state.phase = Phase.MAIN
        state.active_player = "p1"
        state.p1_mana = 99
        
        # Inject some sites into the board so targets exist
        from models import SiteSquare, Card, CardType, Rarity, Keyword, ActiveEffect
        state.board.squares[Position(0, 0)] = SiteSquare(position=Position(0, 0), owner="p1", site=p1_atlas[0])
        state.board.squares[Position(1, 0)] = SiteSquare(position=Position(1, 0), owner="p1", site=p1_atlas[1])
        state.board.squares[Position(2, 0)] = SiteSquare(position=Position(2, 0), owner="p2", site=p2_atlas[0])
        
        # Grant infinite thresholds
        p1_atlas[0].active_effects.append(ActiveEffect(
            effect_type="provides_threshold", 
            metadata={"air": 99, "earth": 99, "fire": 99, "water": 99}
        ))
        
        # Inject dummy units to allow targeting spells/minions
        dummy_p1_minion = Card("dummy_p1_min", 9991, "Dummy P1 Minion", CardType.MINION, "p1", Rarity.ORDINARY, "dummy-p1", 1)
        dummy_p2_minion = Card("dummy_p2_min", 9992, "Dummy P2 Minion", CardType.MINION, "p2", Rarity.ORDINARY, "dummy-p2", 1)
        state.register_card(dummy_p1_minion)
        state.register_card(dummy_p2_minion)
        
        state.board.squares[Position(0, 0)].units_on_surface.append("dummy_p1_min")
        state.board.squares[Position(2, 0)].units_on_surface.append("dummy_p2_min")
        
        # 2. Inject the card
        new_card = _convert_card_data_to_instance(c, "p1", f"p1_test_{name}")
        state.p1_zones.hand.append(new_card)
        state.all_cards[new_card.instance_id] = new_card
        
        # 3. Enumerate actions
        actions = []
        try:
            if c["type"] == "Site":
                actions = _enumerate_play_site_actions(state, "p1")
            elif c["type"] == "Minion":
                actions = _enumerate_cast_minion_actions(state, "p1")
            elif c["type"] == "Magic":
                actions = _enumerate_cast_magic_actions(state, "p1")
            elif c["type"] == "Artifact":
                actions = _enumerate_cast_artifact_actions(state, "p1")
            elif c["type"] == "Aura":
                actions = _enumerate_cast_aura_actions(state, "p1")
        except Exception as e:
            print(f"FAILED (Enumeration error: {e})")
            failed.append(name)
            continue
            
        # Filter for our card
        target_actions = [a for a in actions if a.source_card and a.source_card.name == name]
        
        if not target_actions:
            # Maybe it requires specific targets that don't exist in our dummy state, we will consider it a warning but we'll try one more trick
            print(f"WARNING: No valid actions enumerated (maybe no valid targets?).", end=" ")
            
            # Let's try to just forcibly execute it without targeting constraints if possible, or mark as skipped
            failed.append(name)
            print("FAILED")
            continue
            
        # 4. Execute the first action to see if it crashes
        action_to_test = target_actions[0]
        success = False
        try:
            new_state, logs = execute_action(deepcopy(state), action_to_test)
            success = True
            print("OK")
            tested.add(name)
        except Exception as e:
            print(f"FAILED (Execution crash: {e})")
            # traceback.print_exc()
            failed.append(name)
            
    print("\n=== EXHAUSTIVE TEST COMPLETE ===")
    print(f"Successfully tested: {len(tested)}/{len(cards_to_test)}")
    if failed:
        print("Failed to play (or no targets available) for:")
        for f in failed:
            print(f" - {f}")

if __name__ == "__main__":
    test_cards()

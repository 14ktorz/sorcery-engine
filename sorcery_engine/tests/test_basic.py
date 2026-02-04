"""
Sorcery: Contested Realm - Engine tests.
Demonstrate engine usage and validate basic functionality.
"""

from models import Card, CardType, Rarity, Thresholds, Position
from setup import create_initial_game_state, execute_mulligan
from actions import play_site, cast_minion, advance_phase, start_phase
import setup

from tests.helpers import (
    create_test_avatar,
    create_test_site,
    create_test_minion,
    create_test_decks,
)


def test_basic_setup():
    """Test basic game setup"""
    print("=" * 60)
    print("TEST: Basic Game Setup")
    print("=" * 60)

    p1_avatar = create_test_avatar("p1", "Fire Avatar")
    p2_avatar = create_test_avatar("p2", "Water Avatar")
    p1_atlas, p1_spellbook = create_test_decks("p1")
    p2_atlas, p2_spellbook = create_test_decks("p2")

    state = create_initial_game_state(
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

    assert state.turn == 1
    assert state.active_player == "p1"
    assert state.phase.value == "start"
    assert len(state.p1_zones.hand) == 6
    assert len(state.p2_zones.hand) == 6
    assert state.p1_avatar.life == 30
    assert state.p2_avatar.life == 30

    print(f"✓ Turn: {state.turn}")
    print(f"✓ Active player: {state.active_player}")
    print(f"✓ Phase: {state.phase.value}")
    print(f"✓ P1 hand size: {len(state.p1_zones.hand)}")
    print(f"✓ P2 hand size: {len(state.p2_zones.hand)}")
    print(f"✓ P1 avatar life: {state.p1_avatar.life}/{state.p1_avatar.max_life}")
    print(f"✓ P2 avatar life: {state.p2_avatar.life}/{state.p2_avatar.max_life}")
    print("\nSUCCESS: Basic setup working!\n")

    return state


def test_first_turn():
    """Test first turn sequence"""
    print("=" * 60)
    print("TEST: First Turn - Establish Domain")
    print("=" * 60)

    state = test_basic_setup()

    print("\n--- START PHASE ---")
    state = advance_phase(state)

    assert state.phase.value == "main"
    assert len(state.p1_zones.hand) == 6
    print(f"✓ Phase: {state.phase.value}")
    print(f"✓ P1 hand size (no draw): {len(state.p1_zones.hand)}")
    print(f"✓ P1 mana: {state.p1_mana}")

    must_establish = setup.must_establish_domain(state)
    print(f"✓ Must establish domain: {must_establish}")
    assert must_establish is True

    site_card = None
    for card in state.p1_zones.hand:
        if card.type == CardType.SITE:
            site_card = card
            break

    assert site_card is not None
    print(f"✓ Found site in hand: {site_card.name}")

    print("\n--- PLAY FIRST SITE ---")
    avatar_pos = setup.get_avatar_starting_position("p1")
    print(f"Avatar starting position: ({avatar_pos.x}, {avatar_pos.y})")

    new_state, result = play_site(state, site_card, avatar_pos, "p1")

    assert result.valid
    assert new_state.p1_avatar.card.tapped is True
    assert new_state.p1_mana == 1
    assert new_state.board.get_square(avatar_pos) is not None

    print(f"✓ Site placed successfully")
    print(f"✓ Avatar tapped: {new_state.p1_avatar.card.tapped}")
    print(f"✓ P1 mana after site: {new_state.p1_mana}")
    print(f"✓ Site at position: {new_state.board.get_square(avatar_pos).site.name}")

    site_card_2 = None
    for card in new_state.p1_zones.hand:
        if card.type == CardType.SITE:
            site_card_2 = card
            break

    if site_card_2:
        _, result = play_site(new_state, site_card_2, Position(1, 0), "p1")
        assert not result.valid
        print(f"✓ Cannot play second site (avatar tapped): {result.error}")

    print("\nSUCCESS: First turn working!\n")
    return new_state


def test_cast_minion():
    """Test casting a minion"""
    print("=" * 60)
    print("TEST: Cast Minion")
    print("=" * 60)

    state = test_first_turn()

    minion_card = None
    for card in state.p1_zones.hand:
        if card.type == CardType.MINION:
            affinity = state.get_elemental_affinity("p1")
            if (
                card.cost is not None
                and card.cost <= state.p1_mana
                and card.thresholds <= affinity
            ):
                minion_card = card
                break

    if minion_card is None:
        print("⚠ No castable minion found, skipping test")
        return state

    print(f"Found castable minion: {minion_card.name}")
    print(f"  Cost: {minion_card.cost}, Threshold: {minion_card.thresholds.__dict__}")
    print(f"  Current mana: {state.p1_mana}")
    print(f"  Current affinity: {state.get_elemental_affinity('p1').__dict__}")

    site_pos = setup.get_avatar_starting_position("p1")
    new_state, result = cast_minion(state, minion_card, site_pos, "p1")

    assert result.valid
    assert new_state.p1_mana == state.p1_mana - minion_card.cost

    site = new_state.board.get_square(site_pos)
    assert minion_card.instance_id in site.units_on_surface

    print(f"✓ Minion cast successfully")
    print(f"✓ Mana after cast: {new_state.p1_mana}")
    print(f"✓ Minion on surface: {len(site.units_on_surface)} unit(s)")

    print("\nSUCCESS: Casting working!\n")
    return new_state


def test_end_turn():
    """Test end of turn and passing to next player"""
    print("=" * 60)
    print("TEST: End Turn")
    print("=" * 60)

    state = test_cast_minion()

    print(f"Before end: Turn {state.turn}, Active: {state.active_player}")

    state = advance_phase(state)
    assert state.phase.value == "end"
    print(f"✓ Advanced to END phase")

    state = advance_phase(state)

    assert state.phase.value == "start"
    assert state.active_player == "p2"
    assert state.turn == 1
    assert state.p1_mana == 0

    print(f"✓ Now P2's turn (still turn {state.turn})")
    print(f"✓ Active player: {state.active_player}")
    print(f"✓ Phase: {state.phase.value}")
    print(f"✓ P1 mana reset to: {state.p1_mana}")

    print("\nSUCCESS: Turn transitions working!\n")
    return state


def test_p2_turn():
    """Test P2's first turn"""
    print("=" * 60)
    print("TEST: P2 First Turn")
    print("=" * 60)

    state = test_end_turn()

    print(f"P2 hand before start phase: {len(state.p2_zones.hand)}")

    state = advance_phase(state)

    assert state.phase.value == "main"
    assert len(state.p2_zones.hand) == 7
    print(f"✓ P2 hand after start phase: {len(state.p2_zones.hand)} (drew 1)")

    must_establish = setup.must_establish_domain(state)
    assert must_establish is True
    print(f"✓ P2 must establish domain: {must_establish}")

    site_card = None
    for card in state.p2_zones.hand:
        if card.type == CardType.SITE:
            site_card = card
            break

    avatar_pos = setup.get_avatar_starting_position("p2")
    new_state, result = play_site(state, site_card, avatar_pos, "p2")

    assert result.valid
    print(f"✓ P2 played site at ({avatar_pos.x}, {avatar_pos.y})")
    print(f"✓ P2 mana: {new_state.p2_mana}")

    print("\nSUCCESS: P2 turn working!\n")
    return new_state


def run_all_tests():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("SORCERY ENGINE - TEST SUITE")
    print("=" * 60 + "\n")

    try:
        state = test_basic_setup()
        state = test_first_turn()
        state = test_cast_minion()
        state = test_end_turn()
        state = test_p2_turn()

        print("\n" + "=" * 60)
        print("ALL TESTS PASSED! ✓")
        print("=" * 60 + "\n")

        return state

    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        raise
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        raise


if __name__ == "__main__":
    final_state = run_all_tests()

    print("=" * 60)
    print("FINAL GAME STATE")
    print("=" * 60)
    print(f"Turn: {final_state.turn}")
    print(f"Active Player: {final_state.active_player}")
    print(f"Phase: {final_state.phase.value}")
    print(f"\nP1:")
    print(f"  Hand: {len(final_state.p1_zones.hand)} cards")
    print(f"  Mana: {final_state.p1_mana}")
    print(f"  Life: {final_state.p1_avatar.life}/{final_state.p1_avatar.max_life}")
    print(f"\nP2:")
    print(f"  Hand: {len(final_state.p2_zones.hand)} cards")
    print(f"  Mana: {final_state.p2_mana}")
    print(f"  Life: {final_state.p2_avatar.life}/{final_state.p2_avatar.max_life}")
    print(f"\nBoard:")
    sites_count = sum(1 for sq in final_state.board.squares.values() if sq is not None)
    print(f"  Sites: {sites_count}")
    print("=" * 60)

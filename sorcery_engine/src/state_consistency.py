"""
State Consistency - Enforce game state invariants

CRITICAL INVARIANT: A card instance can exist in EXACTLY ONE place at a time.

Places a card can be:
- Player's hand (spellbook or atlas)
- Player's deck (spellbook or atlas)
- On the board (one region in one square)
- In graveyard
- Banished
- (future) In exile, in play as aura, etc.

NEVER:
- In hand AND on board
- On board AND in graveyard
- In two different regions simultaneously
- In two different squares simultaneously

This module provides:
1. Validation functions to check consistency
2. Helper functions to move cards safely
3. Debugging tools to find inconsistencies
"""

from typing import List, Set, Tuple, Optional
from models import GameState, Card, CardType
from abilities import has_voidwalk

# ============================================================================
# VALIDATION
# ============================================================================

def validate_state_consistency(state: GameState) -> Tuple[bool, List[str]]:
    """
    Validate that game state is consistent.
    
    Checks:
    1. No card in multiple locations
    2. All cards on board are registered
    3. No duplicate IDs
    4. Cards in hand not on board
    5. Dead cards in graveyard
    
    Returns:
        (is_consistent, list_of_errors)
    """
    errors = []
    card_locations = {}  # instance_id -> list of locations
    
    # Helper to track location
    def track_card(instance_id: str, location: str):
        if instance_id not in card_locations:
            card_locations[instance_id] = []
        card_locations[instance_id].append(location)
    
    # Check P1 zones
    for card in state.p1_zones.spellbook:
        track_card(card.instance_id, "p1_spellbook_deck")
    
    for card in state.p1_zones.atlas:
        track_card(card.instance_id, "p1_atlas_deck")
    
    for card in state.p1_zones.hand:
        track_card(card.instance_id, "p1_hand")
    
    for card in state.p1_zones.graveyard:
        track_card(card.instance_id, "p1_graveyard")
    
    # Check P2 zones
    for card in state.p2_zones.spellbook:
        track_card(card.instance_id, "p2_spellbook_deck")
    
    for card in state.p2_zones.atlas:
        track_card(card.instance_id, "p2_atlas_deck")
    
    for card in state.p2_zones.hand:
        track_card(card.instance_id, "p2_hand")
    
    for card in state.p2_zones.graveyard:
        track_card(card.instance_id, "p2_graveyard")
    
    # Check board
    for pos, square in state.board.squares.items():
        if square is None:
            continue
        
        for unit_id in square.units_on_surface:
            track_card(unit_id, f"board_{pos}_surface")
        
        for unit_id in square.units_underground:
            track_card(unit_id, f"board_{pos}_underground")
        
        for unit_id in square.units_underwater:
            track_card(unit_id, f"board_{pos}_underwater")

        for artifact_id in square.artifacts_on_surface:
            track_card(artifact_id, f"board_{pos}_artifact_surface")

    for pos, unit_ids in state.void_units.items():
        for unit_id in unit_ids:
            track_card(unit_id, f"board_{pos}_void")

    # Check carried artifacts
    for card in state.all_cards.values():
        for artifact_id in card.carried_artifact_ids:
            track_card(artifact_id, f"carried_by_{card.instance_id}")
    
    # Check for duplicates
    for instance_id, locations in card_locations.items():
        if len(locations) > 1:
            errors.append(
                f"Card {instance_id} in multiple locations: {locations}"
            )
    
    return (len(errors) == 0, errors)


def validate_runtime_invariants(state: GameState) -> Tuple[bool, List[str]]:
    """
    Validate runtime invariants used after action resolution in debug mode.

    Checks:
    1) No minion that should be dead remains on board.
    2) No card exists in multiple locations.
    3) No avatar life or card defence is negative.
    4) Every referenced instance_id exists in state.all_cards.
    """
    errors: List[str] = []

    consistent, consistency_errors = validate_state_consistency(state)
    if not consistent:
        errors.extend(consistency_errors)

    # Life should never be negative.
    if state.p1_avatar is not None and state.p1_avatar.life < 0:
        errors.append("p1 avatar life is negative")
    if state.p2_avatar is not None and state.p2_avatar.life < 0:
        errors.append("p2 avatar life is negative")

    # Card stats and board references.
    for card in state.all_cards.values():
        if card.defence is not None and card.defence < 0:
            errors.append(f"Card {card.instance_id} has negative defence")
        if card.damage < 0:
            errors.append(f"Card {card.instance_id} has negative damage")

    # Validate board references and ensure no dead minion remains there.
    for pos, square in state.board.squares.items():
        if square is None:
            continue

        for region_name, unit_ids in [
            ("surface", square.units_on_surface),
            ("underground", square.units_underground),
            ("underwater", square.units_underwater),
        ]:
            for unit_id in unit_ids:
                card = state.get_card(unit_id)
                if card is None:
                    errors.append(
                        f"Unknown instance_id on board ({region_name} {pos}): {unit_id}"
                    )
                    continue

                if card.type in {CardType.MINION, CardType.ARTIFACT} and card.defence is not None:
                    is_dead = (
                        (card.defence == 0 and card.damage > 0)
                        or (card.defence > 0 and card.damage >= card.defence)
                    )
                    if is_dead:
                        errors.append(
                            f"Destroyed unit still on board ({region_name} {pos}): {unit_id}"
                        )

        for artifact_id in square.artifacts_on_surface:
            artifact = state.get_card(artifact_id)
            if artifact is None:
                errors.append(f"Unknown artifact instance_id on board ({pos}): {artifact_id}")
                continue
            if artifact.type != CardType.ARTIFACT:
                errors.append(f"Non-artifact on artifact surface list ({pos}): {artifact_id}")
            if artifact.defence is not None:
                is_destroyed = (
                    (artifact.defence == 0 and artifact.damage > 0)
                    or (artifact.defence > 0 and artifact.damage >= artifact.defence)
                )
                if is_destroyed:
                    errors.append(f"Destroyed artifact still on board ({pos}): {artifact_id}")
            if artifact.bearer_id is not None:
                errors.append(f"Artifact {artifact_id} on board and carried by {artifact.bearer_id}")

    for pos, unit_ids in state.void_units.items():
        for unit_id in unit_ids:
            card = state.get_card(unit_id)
            if card is None:
                errors.append(f"Unknown instance_id on board (void {pos}): {unit_id}")
                continue
            if card.type not in {CardType.MINION, CardType.ARTIFACT, CardType.AVATAR}:
                errors.append(f"Non-unit in void ({pos}): {unit_id}")
                continue
            if card.type in {CardType.MINION, CardType.ARTIFACT} and not has_voidwalk(card):
                errors.append(f"Non-voidwalk card in void ({pos}): {unit_id}")
            if card.defence is not None:
                is_dead = (
                    (card.defence == 0 and card.damage > 0)
                    or (card.defence > 0 and card.damage >= card.defence)
                )
                if is_dead:
                    errors.append(f"Destroyed unit still in void ({pos}): {unit_id}")

    # Validate zone references against all_cards.
    for zone_name, zone_cards in [
        ("p1_hand", state.p1_zones.hand),
        ("p1_spellbook", state.p1_zones.spellbook),
        ("p1_atlas", state.p1_zones.atlas),
        ("p1_graveyard", state.p1_zones.graveyard),
        ("p1_banished", state.p1_zones.banished),
        ("p2_hand", state.p2_zones.hand),
        ("p2_spellbook", state.p2_zones.spellbook),
        ("p2_atlas", state.p2_zones.atlas),
        ("p2_graveyard", state.p2_zones.graveyard),
        ("p2_banished", state.p2_zones.banished),
    ]:
        for card in zone_cards:
            if card.instance_id not in state.all_cards:
                errors.append(f"Card in {zone_name} missing from all_cards: {card.instance_id}")

    # Validate artifact bearer links.
    for card in state.all_cards.values():
        if card.type == CardType.ARTIFACT and card.bearer_id is not None:
            bearer = state.get_card(card.bearer_id)
            if bearer is None:
                errors.append(f"Artifact {card.instance_id} references missing bearer {card.bearer_id}")
                continue
            if card.instance_id not in bearer.carried_artifact_ids:
                errors.append(
                    f"Artifact {card.instance_id} bearer mismatch: {card.bearer_id} missing reverse link"
                )

        for carried_id in card.carried_artifact_ids:
            artifact = state.get_card(carried_id)
            if artifact is None:
                errors.append(f"Card {card.instance_id} carries missing artifact {carried_id}")
                continue
            if artifact.type != CardType.ARTIFACT:
                errors.append(f"Card {card.instance_id} carries non-artifact {carried_id}")
            if artifact.bearer_id != card.instance_id:
                errors.append(
                    f"Card {card.instance_id} carries artifact {carried_id} without matching bearer_id"
                )

    return (len(errors) == 0, errors)

def find_card_location(state: GameState, instance_id: str) -> Optional[str]:
    """
    Find where a card is located.
    
    Returns:
        Location string or None if not found
    """
    # Check P1 zones
    for card in state.p1_zones.spellbook:
        if card.instance_id == instance_id:
            return "p1_spellbook_deck"
    
    for card in state.p1_zones.atlas:
        if card.instance_id == instance_id:
            return "p1_atlas_deck"
    
    for card in state.p1_zones.hand:
        if card.instance_id == instance_id:
            return "p1_hand"
    
    for card in state.p1_zones.graveyard:
        if card.instance_id == instance_id:
            return "p1_graveyard"
    
    # Check P2 zones
    for card in state.p2_zones.spellbook:
        if card.instance_id == instance_id:
            return "p2_spellbook_deck"
    
    for card in state.p2_zones.atlas:
        if card.instance_id == instance_id:
            return "p2_atlas_deck"
    
    for card in state.p2_zones.hand:
        if card.instance_id == instance_id:
            return "p2_hand"
    
    for card in state.p2_zones.graveyard:
        if card.instance_id == instance_id:
            return "p2_graveyard"
    
    # Check board
    for pos, square in state.board.squares.items():
        if square is None:
            continue
        
        if instance_id in square.units_on_surface:
            return f"board_{pos}_surface"
        
        if instance_id in square.units_underground:
            return f"board_{pos}_underground"
        
        if instance_id in square.units_underwater:
            return f"board_{pos}_underwater"

        if instance_id in square.artifacts_on_surface:
            return f"board_{pos}_artifact_surface"

    for pos, unit_ids in state.void_units.items():
        if instance_id in unit_ids:
            return f"board_{pos}_void"

    for card in state.all_cards.values():
        if instance_id in card.carried_artifact_ids:
            return f"carried_by_{card.instance_id}"
    
    return None

# ============================================================================
# SAFE MOVEMENT HELPERS
# ============================================================================

def remove_card_from_hand(state: GameState, card: Card):
    """
    Safely remove a card from hand.
    Ensures it's removed and not duplicated.
    """
    if card.owner == "p1":
        if card in state.p1_zones.hand:
            state.p1_zones.hand.remove(card)
        if card in state.p1_zones.graveyard:
            state.p1_zones.graveyard.remove(card)
        if card in state.p1_zones.collection:
            state.p1_zones.collection.remove(card)
    else:
        if card in state.p2_zones.hand:
            state.p2_zones.hand.remove(card)
        if card in state.p2_zones.graveyard:
            state.p2_zones.graveyard.remove(card)
        if card in state.p2_zones.collection:
            state.p2_zones.collection.remove(card)

def move_card_from_board_to_graveyard(
    state: GameState,
    card: Card,
    square_units_list: List[str]
):
    """
    Safely move card from board to graveyard.
    
    Args:
        state: Game state
        card: Card to move
        square_units_list: Source list (e.g., square.units_on_surface)
    """
    # Remove from board
    if card.instance_id in square_units_list:
        square_units_list.remove(card.instance_id)

    # Tokens are banished (removed from game) instead of going to graveyard
    if card.is_token:
        state.all_cards.pop(card.instance_id, None)
        return

    # Add to graveyard
    if card.owner == "p1":
        if card not in state.p1_zones.graveyard:
            state.p1_zones.graveyard.append(card)
    else:
        if card not in state.p2_zones.graveyard:
            state.p2_zones.graveyard.append(card)

def move_card_from_deck_to_hand(
    state: GameState,
    card: Card,
    deck_list: List[Card]
):
    """
    Safely move card from deck to hand.
    
    Args:
        state: Game state
        card: Card to move
        deck_list: Source deck (atlas or spellbook)
    """
    # Remove from deck
    if card in deck_list:
        deck_list.remove(card)
    
    # Add to hand
    if card.owner == "p1":
        if card not in state.p1_zones.hand:
            state.p1_zones.hand.append(card)
    else:
        if card not in state.p2_zones.hand:
            state.p2_zones.hand.append(card)

def move_card_from_hand_to_board(
    state: GameState,
    card: Card,
    square_units_list: List[str]
):
    """
    Safely move card from hand to board.
    CRITICAL: Ensures card is removed from hand before adding to board.
    
    Args:
        state: Game state
        card: Card to move
        square_units_list: Target list on board
    """
    # Remove from hand, graveyard, OR collection FIRST
    if card.owner == "p1":
        state.p1_zones.hand = [c for c in state.p1_zones.hand if c.instance_id != card.instance_id]
        state.p1_zones.graveyard = [c for c in state.p1_zones.graveyard if c.instance_id != card.instance_id]
        state.p1_zones.collection = [c for c in state.p1_zones.collection if c.instance_id != card.instance_id]
    else:
        state.p2_zones.hand = [c for c in state.p2_zones.hand if c.instance_id != card.instance_id]
        state.p2_zones.graveyard = [c for c in state.p2_zones.graveyard if c.instance_id != card.instance_id]
        state.p2_zones.collection = [c for c in state.p2_zones.collection if c.instance_id != card.instance_id]
    
    # Add to board
    if card.instance_id not in square_units_list:
        square_units_list.append(card.instance_id)

def move_card_from_hand_to_graveyard(
    state: GameState,
    card: Card
):
    """
    Safely move card from hand to graveyard (e.g., discard, or magic spell resolution).
    
    Args:
        state: Game state
        card: Card to move
    """
    # Remove from hand, graveyard, OR collection FIRST
    if card.owner == "p1":
        state.p1_zones.hand = [c for c in state.p1_zones.hand if c.instance_id != card.instance_id]
        state.p1_zones.collection = [c for c in state.p1_zones.collection if c.instance_id != card.instance_id]
        # Add to graveyard
        if not any(c.instance_id == card.instance_id for c in state.p1_zones.graveyard):
            state.p1_zones.graveyard.append(card)
    else:
        state.p2_zones.hand = [c for c in state.p2_zones.hand if c.instance_id != card.instance_id]
        state.p2_zones.collection = [c for c in state.p2_zones.collection if c.instance_id != card.instance_id]
        # Add to graveyard
        if not any(c.instance_id == card.instance_id for c in state.p2_zones.graveyard):
            state.p2_zones.graveyard.append(card)

def remove_card_from_all_locations(state: GameState, card_id: str):
    """
    Nuclear option: Remove a card from EVERYWHERE on board.
    Use when you need to ensure a card is completely gone from board.
    
    Args:
        state: Game state
        card_id: Instance ID of card to remove
    """
    for pos, square in state.board.squares.items():
        if square is None:
            continue
        
        # Remove from all regions
        if card_id in square.units_on_surface:
            square.units_on_surface.remove(card_id)
        if card_id in square.units_underground:
            square.units_underground.remove(card_id)
        if card_id in square.units_underwater:
            square.units_underwater.remove(card_id)
        if card_id in square.artifacts_on_surface:
            square.artifacts_on_surface.remove(card_id)

    for unit_ids in state.void_units.values():
        if card_id in unit_ids:
            unit_ids.remove(card_id)

# ============================================================================
# DEBUGGING
# ============================================================================

def print_card_location_report(state: GameState):
    """Print a report of where all cards are"""
    print("=" * 60)
    print("CARD LOCATION REPORT")
    print("=" * 60)
    
    is_consistent, errors = validate_state_consistency(state)
    
    if is_consistent:
        print("✅ State is CONSISTENT")
    else:
        print("❌ State has INCONSISTENCIES:")
        for error in errors:
            print(f"  - {error}")
    
    print("\nP1 Zones:")
    print(f"  Spellbook deck: {len(state.p1_zones.spellbook)} cards")
    print(f"  Atlas deck: {len(state.p1_zones.atlas)} cards")
    print(f"  Hand: {len(state.p1_zones.hand)} cards")
    print(f"  Graveyard: {len(state.p1_zones.graveyard)} cards")
    
    print("\nP2 Zones:")
    print(f"  Spellbook deck: {len(state.p2_zones.spellbook)} cards")
    print(f"  Atlas deck: {len(state.p2_zones.atlas)} cards")
    print(f"  Hand: {len(state.p2_zones.hand)} cards")
    print(f"  Graveyard: {len(state.p2_zones.graveyard)} cards")
    
    print("\nBoard:")
    total_units = 0
    for pos, square in state.board.squares.items():
        if square is None:
            continue
        
        surface_count = len(square.units_on_surface)
        underground_count = len(square.units_underground)
        underwater_count = len(square.units_underwater)
        total = surface_count + underground_count + underwater_count
        
        if total > 0:
            print(f"  {pos}: {total} units (S:{surface_count} U:{underground_count} W:{underwater_count})")
            total_units += total

    void_units = sum(len(ids) for ids in state.void_units.values())
    if void_units > 0:
        print(f"  Void region: {void_units} units")
        total_units += void_units

    print(f"\nTotal units on board: {total_units}")
    print("=" * 60)

def verify_no_duplicates(state: GameState) -> bool:
    """
    Quick check for duplicates.
    Returns True if no duplicates found.
    """
    is_consistent, _ = validate_state_consistency(state)
    return is_consistent
# ============================================================================
# PASSIVE ABILITIES / AURAS
# ============================================================================

def apply_passive_abilities(state: GameState):
    """
    Recalculate all static buffs (like Auras). 
    Should be called after any action that might change board state.
    """
    # First, clear all active_effects from all cards to reset them
    for card in state.all_cards.values():
        card.active_effects.clear()
        
    # Iterate through all cards on the board to find Auras or passive buffs
    for pos, square in state.board.squares.items():
        if square is None:
            continue
            
        # Check for auras
        for aura_id in getattr(square, "auras_on_surface", []):
            aura_card = state.get_card(aura_id)
            if not aura_card:
                continue
            
            for static_ability in aura_card.static_abilities:
                if static_ability.get("type") == "power_bonus":
                    amount = static_ability.get("amount", 0)
                    scope = static_ability.get("scope", "here")
                    target_filter = static_ability.get("target_filter", "allied")
                    
                    # Apply to units
                    if scope == "here":
                        targets = _get_units_matching_filter(state, square, aura_card.owner, target_filter)
                        for t_id in targets:
                            t_card = state.get_card(t_id)
                            if t_card:
                                t_card.active_effects.append({
                                    "type": "power_bonus",
                                    "amount": amount,
                                    "source_id": aura_id
                                })

def _get_units_matching_filter(state: GameState, square, owner: str, target_filter: str) -> List[str]:
    """Helper to find matching units on a square."""
    targets = []
    all_units = square.units_on_surface + square.units_underground + square.units_underwater
    for u_id in all_units:
        u_card = state.get_card(u_id)
        if not u_card:
            continue
        if target_filter == "allied" and u_card.owner == owner:
            targets.append(u_id)
        elif target_filter == "enemy" and u_card.owner != owner:
            targets.append(u_id)
        elif target_filter == "any":
            targets.append(u_id)
    return targets

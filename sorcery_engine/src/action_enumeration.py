"""
Action Enumeration - COMPLETE REFACTOR
Enumerate ALL legal actions that the engine can execute.

CRITICAL PRINCIPLES:
1. ❌ NO implicit choices - everything explicit
2. ❌ NO "choose target later" - enumerate NOW
3. ❌ NO invented rules - use engine validation only
4. ✅ EVERY action engine supports MUST appear
5. ✅ Each valid choice = distinct Action

Design:
- If engine can execute it → must enumerate it
- If spell has 3 valid targets → 3 distinct Actions
- If unit can move to 5 locations → 5 distinct Actions
- No shortcuts. No assumptions. Complete fidelity.

"""

from typing import List, Literal, Optional
from copy import deepcopy

from models import GameState, CardType, Position, Location, Region, Phase, Card
from action_types import (
    Action, ActionType,
    make_pass_action,
    make_play_site_action,
    make_cast_minion_action,
    make_cast_magic_action,
    make_cast_artifact_action,
    make_move_and_attack_action,
    make_pick_up_artifact_action,
    make_drop_artifact_action,
    make_use_ranged_action,
    make_choose_draw_source_action,
    make_intercept_action,
    make_activate_ability_action,
)

# Import validation from engine
from actions import (
    validate_avatar_play_site,
    validate_minion_summon,
    validate_spell_cast,
    validate_cast_artifact,
    validate_move,
    validate_move_vertical,
    validate_use_ranged,
    validate_pick_up_artifact,
    validate_drop_artifact,
    find_closest_void_to_avatar,
    get_ranged_hit_target_id,
    is_automaton_artifact,
    is_monument_artifact,
)
from abilities import (
    can_be_targeted_by_attack,
    has_burrowing,
    has_charge,
    has_immobile,
    has_submerge,
    has_voidwalk,
    get_movement_plus,
    get_ranged_value,
)
from location_helpers import get_card_location

# Import magic spell helpers
from magic_spells import get_valid_spell_targets, get_valid_spell_target_sites, get_valid_spellcasters

# ============================================================================
# HELPERS: AFFORDABILITY & CASTING
# ============================================================================

def can_afford_spell(state: GameState, card: Card, player: Literal["p1", "p2"]) -> bool:
    """
    Check if player can afford to cast a spell (mana + threshold).
    
    Uses engine's existing logic (pg 17-18).
    """
    # Get player resources
    mana = state.p1_mana if player == "p1" else state.p2_mana
    
    # Check mana cost
    if card.cost and card.cost > mana:
        return False
    
    # Check threshold — only sites provide threshold (pg 18)
    affinity = state.compute_threshold(player)
    
    # Check if threshold is met
    if card.thresholds:
        if not (card.thresholds <= affinity):
            return False
    
    return True

def get_avatar_position(state: GameState, player: Literal["p1", "p2"]) -> Position:
    """Get avatar's current board position."""
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    return avatar.position


def _enumerate_choose_draw_source_actions(
    state: GameState, player: Literal["p1", "p2"]
) -> List[Action]:
    """
    Enumerate START-phase draw source choices.
    """
    actions: List[Action] = []

    if state.phase != Phase.START:
        return actions
    if state.active_player != player:
        return actions
    if state.is_game_over():
        return actions

    zones = state.p1_zones if player == "p1" else state.p2_zones

    if len(zones.atlas) > 0:
        actions.append(make_choose_draw_source_action(player, "atlas"))
    if len(zones.spellbook) > 0:
        actions.append(make_choose_draw_source_action(player, "spellbook"))

    if not actions:
        actions.append(make_choose_draw_source_action(player, "none"))

    return actions

# ============================================================================
# ENUMERATION: STRUCTURAL ACTIONS
# ============================================================================

def _enumerate_on_enter_optional_choices(
    card: Card,
    available_mana: int,
) -> List[dict[str, bool]]:
    """
    Enumerate feasible optional on_enter choices for a card.

    Current supported optional wrapper:
      {"id": "...", "type": "optional_pay_mana", "optional": true, "mana": N}

    Returns:
      - [] when the card has no optional wrappers (caller emits base action)
      - list of choice maps {spec_id: bool} for explicit action branching
    """
    on_enter_specs = card.effects_for_trigger("on_enter")
    optional_specs: list[tuple[str, int]] = []
    for spec in on_enter_specs:
        if spec.get("type") != "optional_pay_mana":
            continue
        if not bool(spec.get("optional", True)):
            continue
        spec_id = spec.get("id")
        if not isinstance(spec_id, str) or not spec_id:
            continue
        mana_cost = max(0, int(spec.get("mana", 0) or 0))
        optional_specs.append((spec_id, mana_cost))

    if not optional_specs:
        return []

    branches: list[tuple[dict[str, bool], int]] = [({}, available_mana)]
    for spec_id, mana_cost in optional_specs:
        next_branches: list[tuple[dict[str, bool], int]] = []
        for choice_map, mana_left in branches:
            decline = dict(choice_map)
            decline[spec_id] = False
            next_branches.append((decline, mana_left))

            if mana_left >= mana_cost:
                pay = dict(choice_map)
                pay[spec_id] = True
                next_branches.append((pay, mana_left - mana_cost))
        branches = next_branches

    return [choice_map for choice_map, _ in branches]

def _has_targeted_genesis(card: Card) -> bool:
    """True if this card has an on_enter effect that requires choosing a target site."""
    for spec in card.effects_for_trigger("on_enter"):
        if spec.get("target") in {"chosen_site", "chosen_position"}:
            return True
    return False


def _has_targeted_unit_genesis(card: Card) -> Optional[str]:
    """Return the target type if card has on_enter that targets a unit, else None."""
    for spec in card.effects_for_trigger("on_enter"):
        t = spec.get("target")
        if t in {"chosen_adjacent_unit", "chosen_nearby_unit", "chosen_here_minion",
                 "chosen_adjacent_allied_unit"}:
            return t
    return None


def _enumerate_nearby_site_positions(state: GameState, position: Position) -> List[Position]:
    """Return positions of all sites nearby to `position` (not including `position` itself)."""
    result = []
    for pos, square in state.board.squares.items():
        if square is None or pos == position:
            continue
        if position.is_nearby(pos):
            result.append(pos)
    return result


def _enumerate_play_site_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal play_site actions.
    
    Uses engine validation: validate_avatar_play_site()
    """
    actions = []
    
    # Check avatar can activate ability
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    if avatar.card.tapped:
        return actions
    
    # Get sites in hand
    zones = state.p1_zones if player == "p1" else state.p2_zones
    sites_in_hand = [card for card in zones.hand if card.type == CardType.SITE]
    
    if not sites_in_hand:
        return actions
    
    # Get candidate positions (from existing helper)
    controlled_sites = [
        sq for sq in state.board.squares.values()
        if sq is not None and sq.owner == player
    ]
    
    if not controlled_sites:
        # First site: closest to avatar
        candidate_positions = find_closest_void_to_avatar(state, player)
    else:
        # Subsequent sites: adjacent to controlled site
        candidate_positions = []
        for pos, square in state.board.squares.items():
            if square is not None:
                continue  # Not void
            
            # Check if adjacent to any controlled site
            for ctrl_sq in controlled_sites:
                if pos.is_adjacent(ctrl_sq.position):
                    candidate_positions.append(pos)
                    break
    
    # Enumerate: site × position (× optional choices × target site)
    available_mana = state.p1_mana if player == "p1" else state.p2_mana
    for site_card in sites_in_hand:
        choice_maps = _enumerate_on_enter_optional_choices(site_card, available_mana)
        has_target = _has_targeted_genesis(site_card)
        for position in candidate_positions:
            if not validate_avatar_play_site(state, site_card, position, player).valid:
                continue

            # Build base metadata from optional choices
            base_metadatas: list[dict] = []
            if choice_maps:
                for choice_map in choice_maps:
                    base_metadatas.append({"on_enter_optional_choices": choice_map})
            else:
                base_metadatas.append({})

            if has_target:
                # Targeted genesis: one action per nearby site target.
                # We use the FUTURE board state — after this site is placed at `position`,
                # there will be a site at `position` itself, plus existing sites nearby.
                # The target can be any site nearby to `position` (including pre-existing ones).
                nearby_targets = _enumerate_nearby_site_positions(state, position)
                # The newly placed site is at `position`; it's nearby to itself? No — exclude self.
                # But other existing sites nearby to `position` are valid targets.
                # If no nearby sites exist, the genesis has no valid targets, but the site can
                # still be played (genesis just won't deal any damage).
                if nearby_targets:
                    for base_meta in base_metadatas:
                        for target_pos in nearby_targets:
                            meta = dict(base_meta)
                            meta["on_enter_target_position"] = [target_pos.x, target_pos.y]
                            actions.append(make_play_site_action(player, site_card, position, metadata=meta))
                else:
                    # No nearby sites — play site without target (genesis does nothing)
                    for base_meta in base_metadatas:
                        actions.append(make_play_site_action(
                            player, site_card, position,
                            metadata=base_meta if base_meta else None,
                        ))
            else:
                for base_meta in base_metadatas:
                    actions.append(make_play_site_action(
                        player, site_card, position,
                        metadata=base_meta if base_meta else None,
                    ))

    return actions

def _enumerate_adjacent_units(state: GameState, position: Position, region: Region) -> List[str]:
    """Return instance IDs of all units (minions/artifacts/avatars) adjacent to position in the same region."""
    result = []
    for pos, square in state.board.squares.items():
        if square is None or not position.is_adjacent(pos):
            continue
        if region == Region.SURFACE:
            result.extend(square.units_on_surface)
        elif region == Region.UNDERGROUND:
            result.extend(square.units_underground)
        elif region == Region.UNDERWATER:
            result.extend(square.units_underwater)
    # Also check avatars (surface only)
    if region == Region.SURFACE:
        for avatar in (state.p1_avatar, state.p2_avatar):
            if avatar is not None and avatar.position is not None and position.is_adjacent(avatar.position):
                result.append(avatar.card.instance_id)
    return result


def _enumerate_adjacent_allied_units(state: GameState, position: Position, region: Region, controller: str) -> List[str]:
    """Return instance IDs of allied units (minions/artifacts/avatars) adjacent to position."""
    all_adjacent = _enumerate_adjacent_units(state, position, region)
    result = []
    for uid in all_adjacent:
        card = state.get_card(uid)
        if card is not None and card.owner == controller:
            result.append(uid)
    return result


def _enumerate_nearby_units(state: GameState, position: Position, region: Region) -> List[str]:
    """Return instance IDs of all units nearby to position in the same region."""
    result = []
    for pos, square in state.board.squares.items():
        if square is None or not position.is_nearby(pos):
            continue
        if region == Region.SURFACE:
            result.extend(square.units_on_surface)
        elif region == Region.UNDERGROUND:
            result.extend(square.units_underground)
        elif region == Region.UNDERWATER:
            result.extend(square.units_underwater)
    # Also check avatars (surface only)
    if region == Region.SURFACE:
        for avatar in (state.p1_avatar, state.p2_avatar):
            if avatar is not None and avatar.position is not None and position.is_nearby(avatar.position):
                result.append(avatar.card.instance_id)
    return result


def _enumerate_here_minions(state: GameState, position: Position, region: Region, exclude_id: Optional[str] = None) -> List[str]:
    """Return instance IDs of all minions at the given position in the same region, excluding exclude_id."""
    square = state.board.squares.get(position)
    if square is None:
        return []
    if region == Region.SURFACE:
        unit_ids = square.units_on_surface
    elif region == Region.UNDERGROUND:
        unit_ids = square.units_underground
    elif region == Region.UNDERWATER:
        unit_ids = square.units_underwater
    else:
        return []
    result = []
    for uid in unit_ids:
        if uid == exclude_id:
            continue
        card = state.get_card(uid)
        if card is not None and card.type == CardType.MINION:
            result.append(uid)
    return result


def _enumerate_adjacent_enemy_minions(state: GameState, position: Position, region: Region, controller: str) -> List[str]:
    """Return instance IDs of enemy minions adjacent to position (excludes avatars and artifacts)."""
    all_adjacent = _enumerate_adjacent_units(state, position, region)
    result = []
    for uid in all_adjacent:
        card = state.get_card(uid)
        if card is not None and card.owner != controller and card.type == CardType.MINION:
            result.append(uid)
    return result


def _enumerate_cast_minion_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal cast_minion actions.

    Uses engine validation: validate_minion_summon()
    Supports targeted unit genesis (e.g. "May deal 2 damage to target adjacent unit").
    """
    actions = []

    # Get minions in hand (and castable from graveyard)
    zones = state.p1_zones if player == "p1" else state.p2_zones
    minions_in_hand = [card for card in zones.hand if card.type == CardType.MINION]
    from models import Keyword
    minions_in_hand.extend([card for card in zones.graveyard if card.type == CardType.MINION and Keyword.CAST_FROM_GRAVEYARD in card.keywords])
    minions_in_hand.extend([card for card in zones.collection if card.type == CardType.MINION and Keyword.CAST_FROM_COLLECTION in card.keywords])

    if not minions_in_hand:
        return actions

    # Get controlled sites
    controlled_sites = [
        sq for sq in state.board.squares.values()
        if sq is not None and sq.owner == player
    ]

    if not controlled_sites:
        return actions

    # Enumerate: minion × site (× region × genesis target)
    for minion_card in minions_in_hand:
        # Quick check: can afford?
        if not can_afford_spell(state, minion_card, player):
            continue

        target_type = _has_targeted_unit_genesis(minion_card)

        for site_square in controlled_sites:
            for target_region in (Region.SURFACE, Region.UNDERGROUND, Region.UNDERWATER):
                if not validate_minion_summon(
                    state, minion_card, site_square.position, player,
                    target_region=target_region,
                ).valid:
                    continue

                if target_type is not None:
                    # Targeted unit genesis: enumerate valid unit targets
                    if target_type == "chosen_adjacent_unit":
                        unit_ids = _enumerate_adjacent_units(state, site_square.position, target_region)
                    elif target_type == "chosen_adjacent_allied_unit":
                        unit_ids = _enumerate_adjacent_allied_units(state, site_square.position, target_region, player)
                    elif target_type == "chosen_here_minion":
                        unit_ids = _enumerate_here_minions(state, site_square.position, target_region)
                    else:  # chosen_nearby_unit
                        unit_ids = _enumerate_nearby_units(state, site_square.position, target_region)

                    # One action per valid target
                    for uid in unit_ids:
                        actions.append(make_cast_minion_action(
                            player, minion_card, site_square.position,
                            target_region=target_region,
                            metadata={"on_enter_target_card_id": uid},
                        ))
                    # "May" — always include a decline action (no target)
                    actions.append(make_cast_minion_action(
                        player, minion_card, site_square.position,
                        target_region=target_region,
                    ))
                else:
                    actions.append(make_cast_minion_action(
                        player, minion_card, site_square.position,
                        target_region=target_region,
                    ))

    return actions

def _enumerate_cast_magic_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal cast_magic actions WITH EXPLICIT TARGETS.
    
    CRITICAL: Each target creates a distinct Action.
    NO "pick target later". Enumerate NOW.
    
    Uses:
    - can_cast_magic_spell() to check if implemented
    - get_valid_spell_targets() to enumerate targets
    - can_afford_spell() to check resources
    """
    actions = []
    
    # Get magic spells in hand (and castable from graveyard)
    zones = state.p1_zones if player == "p1" else state.p2_zones
    magics_in_hand = [card for card in zones.hand if card.type == CardType.MAGIC]
    from models import Keyword
    magics_in_hand.extend([card for card in zones.graveyard if card.type == CardType.MAGIC and Keyword.CAST_FROM_GRAVEYARD in card.keywords])
    magics_in_hand.extend([card for card in zones.collection if card.type == CardType.MAGIC and Keyword.CAST_FROM_COLLECTION in card.keywords])
    
    if not magics_in_hand:
        return actions
    
    # Enumerate each magic spell with explicit caster choice.
    for magic_card in magics_in_hand:
        if not magic_card.effects_for_trigger("on_cast"):
            continue
        spellcasters = get_valid_spellcasters(state, magic_card, player)
        if not spellcasters:
            continue

        targeting_info = magic_card.targeting_info
        if not targeting_info:
            continue
        for caster_id in spellcasters:
            if not validate_spell_cast(state, magic_card, player, caster_id=caster_id).valid:
                continue
            caster_location = get_card_location(state, caster_id)
            if caster_location is None:
                continue

            if targeting_info.get("requires_target"):
                target_type = targeting_info.get("target_type", "")

                if target_type == "site":
                    # Site-targeting spell (e.g. Four Fat Frogs, Riptide)
                    valid_positions = get_valid_spell_target_sites(
                        state,
                        magic_card,
                        player,
                        caster_id=caster_id,
                    )
                    effect_target_type = targeting_info.get("effect_target_type")
                    if effect_target_type == "adjacent_surface_unit":
                        # Compound target: site + adjacent surface unit (e.g. Riptide)
                        for pos in valid_positions:
                            adj_units = _enumerate_adjacent_units(state, pos, Region.SURFACE)
                            for unit_id in adj_units:
                                actions.append(
                                    make_cast_magic_action(
                                        player,
                                        magic_card,
                                        target_id=unit_id,
                                        caster_id=caster_id,
                                        casting_region=caster_location.region,
                                        target_position=pos,
                                    )
                                )
                    else:
                        for pos in valid_positions:
                            actions.append(
                                make_cast_magic_action(
                                    player,
                                    magic_card,
                                    caster_id=caster_id,
                                    casting_region=caster_location.region,
                                    target_position=pos,
                                )
                            )
                else:
                    # Card-targeting spell (unit, minion, artifact, etc.)
                    valid_targets = get_valid_spell_targets(
                        state,
                        magic_card,
                        player,
                        caster_id=caster_id,
                    )
                    for target_id in valid_targets:
                        actions.append(
                            make_cast_magic_action(
                                player,
                                magic_card,
                                target_id,
                                caster_id=caster_id,
                                casting_region=caster_location.region,
                            )
                        )
            else:
                actions.append(
                    make_cast_magic_action(
                        player,
                        magic_card,
                        None,
                        caster_id=caster_id,
                        casting_region=caster_location.region,
                    )
                )
    return actions

def _enumerate_cast_artifact_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal cast_artifact actions.
    
    Artifacts can be:
    - Placed at controlled site
    - Equipped to unit (if equippable)
    - Some artifacts (Monuments) have restrictions
    
    Artifacts are cast to controlled sites.
    - Automaton enters as a unit.
    - Monument/other artifacts enter as artifact permanents.
    """
    actions = []
    
    # Get artifacts in hand (and castable from graveyard)
    zones = state.p1_zones if player == "p1" else state.p2_zones
    artifacts_in_hand = [card for card in zones.hand if card.type == CardType.ARTIFACT]
    from models import Keyword
    artifacts_in_hand.extend([card for card in zones.graveyard if card.type == CardType.ARTIFACT and Keyword.CAST_FROM_GRAVEYARD in card.keywords])
    artifacts_in_hand.extend([card for card in zones.collection if card.type == CardType.ARTIFACT and Keyword.CAST_FROM_COLLECTION in card.keywords])
    
    if not artifacts_in_hand:
        return actions
    
    # Get controlled sites
    controlled_sites = [
        sq for sq in state.board.squares.values()
        if sq is not None and sq.owner == player
    ]
    
    if not controlled_sites:
        return actions
    
    # Enumerate: artifact × site
    for artifact_card in artifacts_in_hand:
        # Check affordability
        if not can_afford_spell(state, artifact_card, player):
            continue
        
        for site_square in controlled_sites:
            if validate_cast_artifact(state, artifact_card, site_square.position, player).valid:
                actions.append(make_cast_artifact_action(
                    player, artifact_card, site_square.position
                ))
    
    return actions

def _enumerate_cast_aura_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal cast_aura actions.
    
    Auras are played on controlled sites.
    """
    actions = []
    
    zones = state.p1_zones if player == "p1" else state.p2_zones
    auras_in_hand = [card for card in zones.hand if card.type == CardType.AURA]
    from models import Keyword
    auras_in_hand.extend([card for card in zones.graveyard if card.type == CardType.AURA and Keyword.CAST_FROM_GRAVEYARD in card.keywords])
    auras_in_hand.extend([card for card in zones.collection if card.type == CardType.AURA and Keyword.CAST_FROM_COLLECTION in card.keywords])
    
    if not auras_in_hand:
        return actions
        
    controlled_sites = [
        sq for sq in state.board.squares.values()
        if sq is not None and sq.owner == player
    ]
    
    if not controlled_sites:
        return actions
        
    from action_types import ActionType
    
    for aura_card in auras_in_hand:
        if not can_afford_spell(state, aura_card, player):
            continue
            
        for site_square in controlled_sites:
            # For auras, we just check affordability and target site ownership
            actions.append(Action(
                type=ActionType.CAST_AURA,
                player=player,
                source_card=aura_card,
                target_position=site_square.position
            ))
            
    return actions

# ============================================================================
# ENUMERATION: MOVE_AND_ATTACK (unified single-tap action)
# ============================================================================

def _attack_candidates_from(
    state: GameState,
    unit: Card,
    from_pos: Position,
    from_region: Region,
    player: str,
    opponent: str,
) -> list[dict]:
    """
    Enumerate raw attack candidates reachable from a given position+region
    without calling validate_attack (which uses the unit's actual board state).

    Returns a list of dicts:
      {"type": "unit", "target_id": str, "target_position": None}
      {"type": "site", "target_id": None, "target_position": Position}
    """
    square = state.board.get_square(from_pos)
    if from_region != Region.VOID and square is None:
        return []

    unit_candidate_ids: set[str] = set()

    if from_region == Region.SURFACE:
        if square:
            unit_candidate_ids.update(square.units_on_surface)
            for art_id in square.artifacts_on_surface:
                art = state.get_card(art_id)
                if art and art.owner != player and is_monument_artifact(art):
                    unit_candidate_ids.add(art_id)
        enemy_avatar = state.p2_avatar if player == "p1" else state.p1_avatar
        if get_avatar_position(state, opponent) == from_pos:
            unit_candidate_ids.add(enemy_avatar.card.instance_id)

    elif from_region == Region.UNDERGROUND:
        if square:
            unit_candidate_ids.update(square.units_underground)
        if has_burrowing(unit):
            for pos, other_sq in state.board.squares.items():
                if other_sq is None or pos == from_pos:
                    continue
                if from_pos.is_adjacent(pos):
                    unit_candidate_ids.update(other_sq.units_underground)

    elif from_region == Region.UNDERWATER:
        if square:
            unit_candidate_ids.update(square.units_underwater)
        if has_submerge(unit):
            for pos, other_sq in state.board.squares.items():
                if other_sq is None or pos == from_pos:
                    continue
                if from_pos.is_adjacent(pos):
                    unit_candidate_ids.update(other_sq.units_underwater)

    elif from_region == Region.VOID:
        unit_candidate_ids.update(state.void_units.get(from_pos, []))
        if has_voidwalk(unit):
            for pos, void_ids in state.void_units.items():
                if pos == from_pos:
                    continue
                if from_pos.is_adjacent(pos):
                    unit_candidate_ids.update(void_ids)

    candidates = []

    for target_id in unit_candidate_ids:
        target = state.get_card(target_id)
        if target is None:
            for av in (state.p1_avatar, state.p2_avatar):
                if av is not None and av.card.instance_id == target_id:
                    target = av.card
                    break
        if target is None or target.owner == player:
            continue
        if not can_be_targeted_by_attack(target, unit):
            continue
        candidates.append({"type": "unit", "target_id": target_id, "target_position": None})

    # Site attack (surface only — attacker must be at the site's square)
    if from_region == Region.SURFACE and square is not None:
        if square.owner and square.owner != player:
            candidates.append({"type": "site", "target_id": None, "target_position": from_pos})

    return candidates


def _enumerate_move_and_attack_actions(
    state: GameState, player: Literal["p1", "p2"]
) -> List[Action]:
    """
    Enumerate all MOVE_AND_ATTACK composite actions (single tap per unit).

    For each untapped unit we enumerate:
      - attack only  (move_to=None, attack_type=...)
      - move only    (move_to=Location, attack_type=None)
      - move + attack (move_to=Location, attack_type=...)

    Avatars are included for attack-only options (they don't move in the engine).
    Immobile units are included for attack-only options.
    """
    if state.phase != Phase.MAIN or state.active_player != player:
        return []

    opponent = "p2" if player == "p1" else "p1"
    actions: List[Action] = []
    seen: set = set()

    def _add(unit_id, move_to, attack_type, attack_target_id, attack_target_pos):
        key = (
            unit_id,
            (move_to.position.x, move_to.position.y, move_to.region.value) if move_to else None,
            attack_type,
            attack_target_id,
            (attack_target_pos.x, attack_target_pos.y) if attack_target_pos else None,
        )
        if key in seen:
            return
        seen.add(key)
        actions.append(make_move_and_attack_action(
            player=player,
            unit_id=unit_id,
            move_to=move_to,
            attack_type=attack_type,
            attack_target_id=attack_target_id,
            attack_target_position=attack_target_pos,
        ))

    # --- Board units (minions + automaton artifacts) ---
    unit_entries: list[tuple[str, Position, Region]] = []
    for square in state.board.squares.values():
        if square is None:
            continue
        for region, unit_ids in [
            (Region.SURFACE, square.units_on_surface),
            (Region.UNDERGROUND, square.units_underground),
            (Region.UNDERWATER, square.units_underwater),
        ]:
            for unit_id in unit_ids:
                unit = state.get_card(unit_id)
                if not unit or unit.owner != player or unit.tapped:
                    continue
                if unit.summoning_sick and not has_charge(unit):
                    continue
                if unit.type not in {CardType.MINION, CardType.ARTIFACT}:
                    continue
                if unit.type == CardType.ARTIFACT and not is_automaton_artifact(unit):
                    continue
                if is_monument_artifact(unit):
                    continue
                unit_entries.append((unit_id, square.position, region))

    for pos, void_unit_ids in state.void_units.items():
        for unit_id in void_unit_ids:
            unit = state.get_card(unit_id)
            if not unit or unit.owner != player or unit.tapped:
                continue
            if unit.summoning_sick and not has_charge(unit):
                continue
            if unit.type not in {CardType.MINION, CardType.ARTIFACT}:
                continue
            unit_entries.append((unit_id, pos, Region.VOID))

    for unit_id, cur_pos, cur_region in unit_entries:
        unit = state.get_card(unit_id)
        immobile = has_immobile(unit)

        # Attack-only options from current position.
        for cand in _attack_candidates_from(state, unit, cur_pos, cur_region, player, opponent):
            _add(unit_id, None, cand["type"], cand["target_id"], cand["target_position"])

        if immobile:
            continue  # Immobile units cannot move.

        # Vertical movement options (same square, different region).
        for target_region in (Region.SURFACE, Region.UNDERGROUND, Region.UNDERWATER):
            if target_region == cur_region:
                continue
            if not validate_move_vertical(state, unit_id, target_region, player).valid:
                continue
            move_to_v = Location(cur_pos, target_region)
            # Move only (vertical).
            _add(unit_id, move_to_v, None, None, None)
            # Move + attack from the new region.
            for cand in _attack_candidates_from(
                state, unit, cur_pos, target_region, player, opponent
            ):
                _add(unit_id, move_to_v, cand["type"], cand["target_id"], cand["target_position"])

        # Horizontal move-only and move+attack options.
        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                if dx == 0 and dy == 0:
                    continue
                try:
                    target_pos = Position(cur_pos.x + dx, cur_pos.y + dy)
                except ValueError:
                    continue

                for target_region in (
                    Region.SURFACE,
                    Region.UNDERGROUND,
                    Region.UNDERWATER,
                    Region.VOID,
                ):
                    if not validate_move(
                        state, unit_id, target_pos, player, target_region=target_region
                    ).valid:
                        continue

                    move_to = Location(target_pos, target_region)

                    # Move only.
                    _add(unit_id, move_to, None, None, None)

                    # Move + attack: enumerate attack candidates from the post-move position.
                    for cand in _attack_candidates_from(
                        state, unit, target_pos, target_region, player, opponent
                    ):
                        _add(unit_id, move_to, cand["type"], cand["target_id"], cand["target_position"])

    # --- Avatar (move and attack) ---
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    if not avatar.card.tapped and not (
        avatar.card.summoning_sick and not has_charge(avatar.card)
    ):
        avatar_id = avatar.card.instance_id
        avatar_pos = get_avatar_position(state, player)
        if avatar_pos:
            # Attack-only from current position.
            for cand in _attack_candidates_from(
                state, avatar.card, avatar_pos, Region.SURFACE, player, opponent
            ):
                _add(avatar_id, None, cand["type"], cand["target_id"], cand["target_position"])

            # Movement options (avatar stays on surface).
            for dx in [-1, 0, 1]:
                for dy in [-1, 0, 1]:
                    if dx == 0 and dy == 0:
                        continue
                    try:
                        target_pos = Position(avatar_pos.x + dx, avatar_pos.y + dy)
                    except ValueError:
                        continue
                    if not validate_move(state, avatar_id, target_pos, player).valid:
                        continue
                    move_to = Location(target_pos, Region.SURFACE)
                    # Move only.
                    _add(avatar_id, move_to, None, None, None)
                    # Move + attack.
                    for cand in _attack_candidates_from(
                        state, avatar.card, target_pos, Region.SURFACE, player, opponent
                    ):
                        _add(avatar_id, move_to, cand["type"], cand["target_id"], cand["target_position"])

    return actions


def _enumerate_use_ranged_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal use_ranged actions.
    """
    actions: List[Action] = []
    directions = ("up", "down", "left", "right")

    for square in state.board.squares.values():
        if square is None:
            continue
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if unit is None or unit.owner != player:
                continue
            if unit.type == CardType.ARTIFACT and not is_automaton_artifact(unit):
                continue

            for direction in directions:
                if validate_use_ranged(state, unit_id, direction, player).valid:
                    ranged_val = get_ranged_value(unit)
                    hit_target_id = get_ranged_hit_target_id(
                        state, unit_id, direction, ranged_val
                    )
                    actions.append(
                        make_use_ranged_action(
                            player,
                            unit_id,
                            direction,
                            hit_target_id=hit_target_id,
                        )
                    )

    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    ranged_val = get_ranged_value(avatar.card)
    if ranged_val > 0:
        for direction in directions:
            if validate_use_ranged(state, avatar.card.instance_id, direction, player).valid:
                hit_target_id = get_ranged_hit_target_id(
                    state,
                    avatar.card.instance_id,
                    direction,
                    ranged_val,
                )
                actions.append(
                    make_use_ranged_action(
                        player,
                        avatar.card.instance_id,
                        direction,
                        hit_target_id=hit_target_id,
                    )
                )

    return actions


def _enumerate_pick_up_artifact_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal pick_up_artifact actions.
    """
    actions: List[Action] = []

    # Minions on board.
    for square in state.board.squares.values():
        if square is None:
            continue
        if not square.artifacts_on_surface:
            continue

        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if unit is None or unit.owner != player:
                continue

            for artifact_id in square.artifacts_on_surface:
                if validate_pick_up_artifact(state, unit_id, artifact_id, player).valid:
                    actions.append(
                        make_pick_up_artifact_action(
                            player=player,
                            unit_id=unit_id,
                            artifact_id=artifact_id,
                        )
                    )

    # Avatar as unit at its current square.
    avatar_id = state.p1_avatar.card.instance_id if player == "p1" else state.p2_avatar.card.instance_id
    avatar_pos = get_avatar_position(state, player)
    avatar_square = state.board.get_square(avatar_pos) if avatar_pos else None
    if avatar_square is not None:
        for artifact_id in avatar_square.artifacts_on_surface:
            if validate_pick_up_artifact(state, avatar_id, artifact_id, player).valid:
                actions.append(
                    make_pick_up_artifact_action(
                        player=player,
                        unit_id=avatar_id,
                        artifact_id=artifact_id,
                    )
                )

    return actions


def _enumerate_drop_artifact_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal drop_artifact actions.
    """
    actions: List[Action] = []

    # Minions on board.
    for square in state.board.squares.values():
        if square is None:
            continue
        for unit_id in square.units_on_surface:
            unit = state.get_card(unit_id)
            if unit is None or unit.owner != player:
                continue
            for artifact_id in unit.carried_artifact_ids:
                if validate_drop_artifact(state, unit_id, artifact_id, player).valid:
                    actions.append(
                        make_drop_artifact_action(
                            player=player,
                            unit_id=unit_id,
                            artifact_id=artifact_id,
                        )
                    )

    # Avatar as unit.
    avatar_card = state.p1_avatar.card if player == "p1" else state.p2_avatar.card
    for artifact_id in avatar_card.carried_artifact_ids:
        if validate_drop_artifact(state, avatar_card.instance_id, artifact_id, player).valid:
            actions.append(
                make_drop_artifact_action(
                    player=player,
                    unit_id=avatar_card.instance_id,
                    artifact_id=artifact_id,
                )
            )

    return actions

def _enumerate_activate_ability_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate ACTIVATE_ABILITY actions for every card in play controlled by the active player.

    Cost validation is fully data-driven from each ability's "cost" descriptor:
      tap          → card must not be tapped
      mana         → player must have >= cost.mana in their mana pool
      once_per_turn→ ability_id must not be in card.abilities_used_this_turn
    """
    actions = []
    mana = state.p1_mana if player == "p1" else state.p2_mana

    # Collect all cards in play for this player: avatar + board units
    avatar = state.p1_avatar if player == "p1" else state.p2_avatar
    cards_in_play: List[Card] = [avatar.card]
    for square in state.board.squares.values():
        if square is None:
            continue
        for unit_id in (square.units_on_surface + square.units_underground + square.units_underwater):
            unit = state.get_card(unit_id)
            if unit and unit.owner == player:
                cards_in_play.append(unit)

    for card in cards_in_play:
        for ability in card.activated_abilities:
            cost = ability.get("cost", {})
            if cost.get("tap") and card.tapped:
                continue
            if cost.get("mana", 0) > mana:
                continue
            if cost.get("once_per_turn") and ability["id"] in card.abilities_used_this_turn:
                continue
            if cost.get("sacrifice_self") and card.type.value.lower() == "avatar":
                continue

            # Check if any effect in this ability requires a target
            target_type = None
            for eff_spec in ability.get("effects", []):
                t = eff_spec.get("target")
                if t in ("chosen_adjacent_location", "chosen_nearby_location",
                         "chosen_adjacent_enemy_minion", "chosen_adjacent_unit",
                         "chosen_adjacent_allied_unit", "chosen_nearby_unit"):
                    target_type = t
                    break

            if target_type in ("chosen_adjacent_location", "chosen_nearby_location"):
                # Location-targeted ability: enumerate one action per valid target position
                card_loc = get_card_location(state, card.instance_id)
                if card_loc is None:
                    continue
                card_pos = card_loc.position
                for pos in state.board.squares:
                    if pos == card_pos:
                        continue
                    if target_type == "chosen_adjacent_location" and not card_pos.is_adjacent(pos):
                        continue
                    if target_type == "chosen_nearby_location" and not card_pos.is_nearby(pos):
                        continue
                    actions.append(make_activate_ability_action(
                        player, card.instance_id, ability["id"],
                        target_position=pos,
                    ))
            elif target_type is not None:
                # Unit-targeted ability: enumerate one action per valid target unit
                card_loc = get_card_location(state, card.instance_id)
                if card_loc is None:
                    continue
                card_pos = card_loc.position
                region = card_loc.region
                if target_type == "chosen_adjacent_enemy_minion":
                    unit_ids = _enumerate_adjacent_enemy_minions(state, card_pos, region, player)
                elif target_type == "chosen_adjacent_unit":
                    unit_ids = _enumerate_adjacent_units(state, card_pos, region)
                elif target_type == "chosen_adjacent_allied_unit":
                    unit_ids = _enumerate_adjacent_allied_units(state, card_pos, region, player)
                elif target_type == "chosen_nearby_unit":
                    unit_ids = _enumerate_nearby_units(state, card_pos, region)
                else:
                    unit_ids = []
                for uid in unit_ids:
                    actions.append(make_activate_ability_action(
                        player, card.instance_id, ability["id"],
                        target_position=card_pos,
                        target_card_id=uid,
                    ))
            else:
                actions.append(make_activate_ability_action(player, card.instance_id, ability["id"]))

    return actions


# ============================================================================
# MAIN ENUMERATION FUNCTION
# ============================================================================

def enumerate_legal_actions(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate ALL legal actions for a player.
    
    COMPLETE REFACTOR:
    - Covers all action types engine supports
    - Explicit targeting for spells
    - Avatar attacks included
    - Movement with keywords (basic for now)
    - No implicit choices
    
    Returns:
        List of ALL legal actions (may be empty)
        Does NOT include pass (caller should add)
    
    Phase restrictions:
    - MAIN phase: all actions
    - Other phases: no actions (handled by advance_phase)
    """
    all_actions = []
    
    # Only active player
    if state.active_player != player:
        return all_actions

    # Game over check
    if state.is_game_over():
        return all_actions

    # START phase choices (draw source selection).
    if state.phase == Phase.START:
        all_actions.extend(_enumerate_choose_draw_source_actions(state, player))
        return all_actions

    # MAIN phase actions.
    if state.phase != Phase.MAIN:
        return all_actions
    
    # Enumerate each type
    all_actions.extend(_enumerate_play_site_actions(state, player))
    all_actions.extend(_enumerate_cast_minion_actions(state, player))
    all_actions.extend(_enumerate_cast_magic_actions(state, player))     # NEW
    all_actions.extend(_enumerate_cast_artifact_actions(state, player))
    all_actions.extend(_enumerate_cast_aura_actions(state, player))      # NEW
    all_actions.extend(_enumerate_move_and_attack_actions(state, player))
    all_actions.extend(_enumerate_use_ranged_actions(state, player))
    all_actions.extend(_enumerate_pick_up_artifact_actions(state, player))
    all_actions.extend(_enumerate_drop_artifact_actions(state, player))
    all_actions.extend(_enumerate_activate_ability_actions(state, player))

    # TODO: Add when implemented:
    # - _enumerate_defend_actions (reactive - needs trigger)
    # - _enumerate_intercept_actions (reactive)
    
    return all_actions


def enumerate_reactive_actions(
    state: GameState,
    player: Literal["p1", "p2"],
    context: Optional[dict] = None
) -> List[Action]:
    """
    Enumerate reactive actions for the given player in a reaction window.

    Supported now:
    - defend (when context provides an attack location)

    TODO:
    - intercept (no execution path in actions.py yet)
    """
    if context is None:
        return []

    reactive_actions: List[Action] = []

    attack_location = context.get("attack_location")
    if attack_location is not None:
        from defend import enumerate_defend_actions
        from action_types import make_defend_action

        incoming_action = context.get("incoming_action")
        attacker_id = incoming_action.source_id if incoming_action is not None else None

        defend_tuples = enumerate_defend_actions(
            state,
            attack_location,
            player,
            attacker_id=attacker_id,
        )
        for defender_id, location, remove_original in defend_tuples:
            reactive_actions.append(
                make_defend_action(
                    player=player,
                    defender_id=defender_id,
                    attack_location=location,
                    remove_original_target=remove_original,
                )
            )

    moving_unit_id = context.get("moving_unit_id")
    if moving_unit_id is not None:
        from intercept import enumerate_intercept_actions

        intercept_tuples = enumerate_intercept_actions(state, moving_unit_id, player)
        for interceptor_id, target_id in intercept_tuples:
            reactive_actions.append(
                make_intercept_action(
                    player=player,
                    interceptor_id=interceptor_id,
                    moving_unit_id=target_id,
                )
            )

    return reactive_actions

def enumerate_legal_actions_with_pass(state: GameState, player: Literal["p1", "p2"]) -> List[Action]:
    """
    Enumerate all legal actions including pass.
    Convenience wrapper.
    """
    actions = enumerate_legal_actions(state, player)
    if state.phase == Phase.MAIN and state.active_player == player:
        actions.append(make_pass_action(player))
    return actions


def enumerate_actions(state: GameState) -> List[Action]:
    """
    Canonical active-player action enumeration entrypoint.

    Includes pass when in MAIN phase.
    """
    if state.active_player not in {"p1", "p2"}:
        return []
    return enumerate_legal_actions_with_pass(state, state.active_player)

# ============================================================================
# DIAGNOSTICS
# ============================================================================

def enumerate_and_categorize(state: GameState, player: Literal["p1", "p2"]) -> dict:
    """
    Enumerate actions and categorize by type.
    Useful for debugging and analysis.
    
    Returns:
        Dict mapping action type to list of actions
    """
    actions = enumerate_legal_actions(state, player)
    
    categorized = {}
    for action in actions:
        action_type = action.type.value
        if action_type not in categorized:
            categorized[action_type] = []
        categorized[action_type].append(action)
    
    return categorized

def print_action_summary(state: GameState, player: Literal["p1", "p2"]):
    """Print summary of available actions (debugging)"""
    categorized = enumerate_and_categorize(state, player)
    
    print(f"\n=== Available Actions for {player} ===")
    print(f"Phase: {state.phase.value}, Turn: {state.turn}")
    
    total = 0
    for action_type, action_list in sorted(categorized.items()):
        print(f"  {action_type}: {len(action_list)}")
        total += len(action_list)
        
        # Show first few actions
        for action in action_list[:3]:
            print(f"    - {action}")
        if len(action_list) > 3:
            print(f"    ... and {len(action_list) - 3} more")
    
    print(f"Total: {total} actions")
    print()

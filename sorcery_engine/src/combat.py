"""
Advanced Combat System
Supports keyword abilities in combat.

Extends basic combat from actions.py with:
- Strike First mechanics
- Lethal damage
- Airborne targeting restrictions
- Defend triggered ability
- Multiple combatants (future)

TODO: DISABLED CONDITION (Landbound / Waterbound)
  Rulebook: a unit with Landbound on a water site, or Waterbound on a land site,
  becomes DISABLED: it cannot move, cannot attack/deal damage, and loses all
  keyword abilities for as long as it remains on the wrong terrain.

  What is NOT yet implemented:
  1. Card.disabled field — needs to be added to the Card dataclass in models.py
  2. Terrain check after any placement/movement — a post-move hook should call
     `apply_terrain_disabled(state)` that iterates surface units and sets
     card.disabled = True if terrain mismatches their Landbound/Waterbound keyword
  3. Combat guard (see `if False` stub below) — once card.disabled exists, replace
     the stub with `if striker.disabled`
  4. Movement guard in movement.py / action_enumeration.py — disabled units must
     be excluded from legal move actions
  5. Spellcaster guard — disabled units cannot cast spells

  Current workaround: movement.py `validate_horizontal_step` blocks the unit from
  voluntarily moving to the wrong terrain, so the case only arises via forced
  movement effects (none currently implemented). Safe to leave as-is for now.
"""

from typing import List, Tuple, Optional

from models import GameState, Card, CardType, Avatar, effective_attack
from actions import ValidationResult
from effects import Effect, EffectType, resolve_effect
from events import fire_event
from abilities import (
    should_strike_first,
    is_lethal_damage,
    can_be_targeted_by_attack,
    can_intercept,
    has_airborne
)

# ============================================================================
# COMBAT VALIDATION WITH KEYWORDS
# ============================================================================

def validate_attack_with_keywords(
    state: GameState,
    attacker_id: str,
    defender_id: Optional[str],
    player: str,
    ignore_turn_restrictions: bool = False,
) -> ValidationResult:
    """
    Validate an attack with keyword support.
    
    Adds to basic validation:
    - Airborne targeting restrictions
    - Stealth protection (future)
    
    Args:
        state: Current game state
        attacker_id: Attacking unit
        defender_id: Defending unit (or None for site attack)
        player: Player making the attack
    
    Returns:
        ValidationResult
    """
    from actions import validate_attack

    base_validation = validate_attack(
        state=state,
        attacker_id=attacker_id,
        target_id=defender_id,
        target_position=None,
        player=player,
        ignore_turn_restrictions=ignore_turn_restrictions,
    )
    if not base_validation.valid:
        return base_validation

    # Get attacker
    attacker = state.get_card(attacker_id)
    if not attacker:
        return ValidationResult.fail("Attacker not found")
    
    if attacker.owner != player:
        return ValidationResult.fail("Not your unit")
    
    # If attacking a unit, check targeting restrictions
    if defender_id:
        defender = state.get_card(defender_id)
        if not defender:
            # Maybe it's an avatar
            if defender_id == state.p1_avatar.card.instance_id:
                defender = state.p1_avatar.card
            elif defender_id == state.p2_avatar.card.instance_id:
                defender = state.p2_avatar.card
            else:
                return ValidationResult.fail("Defender not found")
        
        # Check if can target this unit
        if not can_be_targeted_by_attack(defender, attacker):
            if has_airborne(defender):
                return ValidationResult.fail(
                    "Cannot attack Airborne unit (need Airborne or Ranged)"
                )
            return ValidationResult.fail("Cannot target this unit with this attacker")
    
    return ValidationResult.ok()

# ============================================================================
# STRIKE ORDER RESOLUTION
# ============================================================================

def resolve_combat(
    state: GameState,
    attacker_id: str,
    defender_id: str
) -> Tuple[GameState, List[str]]:
    """
    Resolve combat between two units.
    
    Handles:
    - Strike First mechanics
    - Lethal damage
    - Death checking
    
    IMPORTANT: This function assumes it receives an already-isolated state copy
    (from bot simulation or runner). It mutates the state directly without deepcopy.
    
    Args:
        state: Current game state (already copied if needed)
        attacker_id: Attacking unit
        defender_id: Defending unit
    
    Returns:
        (updated_state, combat_log)
        - updated_state: The same state object, mutated
        - combat_log: List of combat events for logging
    """
    log = []
    
    # Get combatants
    attacker = state.get_card(attacker_id)
    defender = state.get_card(defender_id)
    
    if not attacker or not defender:
        return state, ["Combat failed: combatant not found"]
    
    # Check strike order
    attacker_first, defender_first = should_strike_first(attacker, defender)
    
    if attacker_first and not defender_first:
        # Attacker strikes first alone
        log.append(f"{attacker.name} strikes first")
        state = apply_strike(state, attacker, defender, log)
        
        # Check if defender died
        if not _is_alive(state, defender):
            log.append(f"{defender.name} dies before striking")
            return state, log
        
        # Defender strikes
        state = apply_strike(state, defender, attacker, log)
    
    elif defender_first and not attacker_first:
        # Defender strikes first alone
        log.append(f"{defender.name} strikes first")
        state = apply_strike(state, defender, attacker, log)
        
        # Check if attacker died
        if not _is_alive(state, attacker):
            log.append(f"{attacker.name} dies before striking")
            return state, log
        
        # Attacker strikes
        state = apply_strike(state, attacker, defender, log)
    
    else:
        # Simultaneous strikes (both or neither have strike first)
        if attacker_first:
            log.append("Both units strike first (simultaneous)")
        else:
            log.append("Units strike simultaneously")
        
        state = apply_strike(state, attacker, defender, log)
        state = apply_strike(state, defender, attacker, log)
    
    return state, log

def apply_strike(
    state: GameState,
    striker: Card,
    target: Card,
    log: List[str]
) -> GameState:
    """
    Apply a strike from striker to target.
    
    Modifies state in place.
    Adds to log.
    """
    base_attack = effective_attack(striker, state)

    # Fire on_strike_unit event (collects from source + carried artifacts)
    context = {"strike_damage_mod": 0}
    if target.type in {CardType.MINION, CardType.ARTIFACT, CardType.AVATAR}:
        state, event_logs = fire_event(
            state,
            trigger="on_strike_unit",
            source=striker,
            target=target,
            effect_context=context,
        )
        log.extend(event_logs)

    damage = base_attack + int(context["strike_damage_mod"])
    if damage <= 0:
        log.append(f"{striker.name} has 0 power, no damage dealt")
        return state

    # Check if disabled (disabled units don't strike)
    # TODO: Check if disabled
    if False:
        log.append(f"{striker.name} is disabled, cannot strike")
        return state
    
    # Pre-Strike: allow defenders or modifiers to intercept/prevent damage
    pre_strike_context = {"damage_prevented": 0}
    if target.type in {CardType.MINION, CardType.ARTIFACT, CardType.AVATAR}:
        state, pre_logs = fire_event(
            state,
            trigger="on_pre_strike",
            source=target,
            target=striker,
            effect_context=pre_strike_context,
        )
        log.extend(pre_logs)

    # Check for damage reduction and immunity
    from abilities import apply_damage_reduction
    reduced_damage, is_immune = apply_damage_reduction(target, damage, striker)
    reduction = damage - reduced_damage

    if is_immune:
        log.append(f"{target.name} is immune to damage from {striker.name}")
        return state

    prevented = int(pre_strike_context.get("damage_prevented", 0)) + reduction
    if prevented > 0:
        damage = max(0, damage - prevented)
        log.append(f"{prevented} damage from {striker.name} was prevented")
        
    if damage <= 0:
        log.append(f"{striker.name} deals no damage (prevented or 0 power)")
        return state

    # Check for lethal
    if is_lethal_damage(striker, damage):
        log.append(f"{striker.name} deals {damage} LETHAL damage to {target.name}")
    else:
        log.append(f"{striker.name} deals {damage} damage to {target.name}")

    new_state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.DEAL_DAMAGE,
            amount=damage,
            target_card_id=target.instance_id,
            source_card_id=striker.instance_id,
            metadata={"check_destruction": False},
        ),
        striker.owner,
    )
    target = new_state.get_card(target.instance_id) or target
    
    # Fire on_after_strike_unit event (e.g. lifelink: "strike damage heals you")
    # Only for unit targets (minions/artifacts), not avatars — per rulebook "units" definition.
    if target.type in {CardType.MINION, CardType.ARTIFACT}:
        post_context = {"strike_damage": damage}
        new_state, post_logs = fire_event(
            new_state,
            trigger="on_after_strike_unit",
            source=striker,
            target=target,
            effect_context=post_context,
        )
        log.extend(post_logs)

    # Check if target died
    if target.type in {CardType.MINION, CardType.ARTIFACT} and target.defence is not None:
        is_dead = (
            (target.defence == 0 and target.damage > 0)
            or (target.defence > 0 and target.damage >= target.defence)
        )
        if is_dead:
            log.append(f"{target.name} has {target.damage}/{target.defence} damage and dies")
    return new_state

def _is_alive(state: GameState, card: Card) -> bool:
    """Check if a card is still alive"""
    if card.type not in {CardType.MINION, CardType.ARTIFACT}:
        return True  # Avatars handled separately
    
    if card.defence is None:
        return True

    if card.defence == 0:
        return card.damage <= 0

    return card.damage < card.defence

# ============================================================================
# ATTACK EXECUTION WITH KEYWORDS
# ============================================================================

def execute_attack_with_keywords(
    state: GameState,
    attacker_id: str,
    defender_id: str,
    player: str,
    ignore_turn_restrictions: bool = False,
    skip_tap: bool = False,
) -> Tuple[GameState, ValidationResult, List[str]]:
    """
    Execute an attack between two units with keyword support.
    
    IMPORTANT: This function assumes it receives an already-isolated state copy.
    It mutates the state directly without deepcopy.
    
    Args:
        state: Current game state (already copied if needed)
        attacker_id: Attacking unit
        defender_id: Defending unit
        player: Player making the attack
    
    Returns:
        (updated_state, validation, combat_log)
    """
    # Validate
    validation = validate_attack_with_keywords(
        state,
        attacker_id,
        defender_id,
        player,
        ignore_turn_restrictions=ignore_turn_restrictions,
    )
    if not validation.valid:
        return state, validation, []
    
    # Tap attacker (skip when called from execute_move_and_attack which taps once)
    if not skip_tap:
        state, _ = resolve_effect(
            state,
            Effect(
                effect_type=EffectType.TAP_CARD,
                target_card_id=attacker_id,
            ),
            player,
        )

    # Remove stealth on attack
    from abilities import has_stealth
    from models import Keyword
    attacker = state.get_card(attacker_id)
    if attacker and has_stealth(attacker):
        attacker.keywords.discard(Keyword.STEALTH)

    # Resolve combat
    state, combat_log = resolve_combat(state, attacker_id, defender_id)
    
    # Check for deaths
    from actions import check_minion_deaths
    state = check_minion_deaths(state)
    
    # Check win conditions
    state.check_win_conditions()
    
    return state, ValidationResult.ok(), combat_log

# ============================================================================
# DEFEND MECHANICS (FUTURE)
# ============================================================================

def can_defend_attack(
    state: GameState,
    defender_id: str,
    attack_location,  # Location of the attack
    attacker_id: str
) -> ValidationResult:
    """
    Check if a unit can defend an attack.
    
    Requirements:
    - Unit not tapped
    - Can reach attack location
    - If attacker is Airborne, defender needs Airborne or Ranged
    
    TODO: This requires full movement system integration
    
    Args:
        state: Current game state
        defender_id: Unit attempting to defend
        attack_location: Where the attack is happening
        attacker_id: The attacking unit
    
    Returns:
        ValidationResult
    """
    defender = state.get_card(defender_id)
    if not defender:
        return ValidationResult.fail("Defender not found")
    
    if defender.tapped:
        return ValidationResult.fail("Defender is tapped")
    
    attacker = state.get_card(attacker_id)
    if not attacker:
        return ValidationResult.fail("Attacker not found")
    
    # Check if can intercept (same as defend restrictions)
    if not can_intercept(defender, attacker):
        return ValidationResult.fail(
            "Cannot defend Airborne attacker (need Airborne or Ranged)"
        )
    
    # TODO: Check if defender can reach attack location
    # This requires movement system integration
    
    return ValidationResult.ok()

# ============================================================================
# INTERCEPT MECHANICS (FUTURE)
# ============================================================================

def can_intercept_movement(
    state: GameState,
    interceptor_id: str,
    moving_unit_id: str
) -> ValidationResult:
    """
    Check if a unit can intercept a moving unit.
    
    Requirements:
    - Interceptor at same location as moving unit
    - Interceptor not tapped
    - If moving unit is Airborne, interceptor needs Airborne or Ranged
    - Moving unit chose not to attack
    
    Args:
        state: Current game state
        interceptor_id: Unit attempting to intercept
        moving_unit_id: Unit that moved
    
    Returns:
        ValidationResult
    """
    interceptor = state.get_card(interceptor_id)
    if not interceptor:
        return ValidationResult.fail("Interceptor not found")
    
    if interceptor.tapped:
        return ValidationResult.fail("Interceptor is tapped")
    
    moving_unit = state.get_card(moving_unit_id)
    if not moving_unit:
        return ValidationResult.fail("Moving unit not found")
    
    # Check if can intercept
    if not can_intercept(interceptor, moving_unit):
        return ValidationResult.fail(
            "Cannot intercept Airborne unit (need Airborne or Ranged)"
        )
    
    # TODO: Check they're at same location
    
    return ValidationResult.ok()

# ============================================================================
# DAMAGE HELPERS
# ============================================================================

def deal_damage_to_card(
    state: GameState,
    card_id: str,
    damage: int,
    source_card_id: Optional[str] = None
) -> GameState:
    """
    Deal damage to a card.
    
    IMPORTANT: This function assumes it receives an already-isolated state copy.
    It mutates the state directly without deepcopy.
    
    Handles:
    - Avatar life loss
    - Minion damage accumulation
    - Lethal damage
    - Death checking
    
    Args:
        state: Current game state (already copied if needed)
        card_id: Card receiving damage
        damage: Amount of damage
        source_card_id: Card dealing damage (for lethal check)
    
    Returns:
        Updated game state (same object, mutated)
    """
    controller = state.active_player
    if source_card_id is not None:
        source = state.get_card(source_card_id)
        if source is not None:
            controller = source.owner

    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.DEAL_DAMAGE,
            amount=damage,
            target_card_id=card_id,
            source_card_id=source_card_id,
            metadata={"check_destruction": False},
        ),
        controller,
    )
    
    # Check for deaths
    from actions import check_minion_deaths
    state = check_minion_deaths(state)
    
    return state

# ============================================================================
# NOTES
# ============================================================================

"""
TODO - Future Combat Features:

1. Multiple Combatants
   - Damage allocation
   - Strike order with multiple units
   - All combatants strike (not just first to die)

2. Ward
   - Prevent damage/destruction
   - Break ward instead
   - Can't have multiple wards

3. Ranged Combat
   - Projectile shooting
   - Hit first enemy in path
   - Damage friend and foe

4. Combat Triggers
   - Genesis (when enters realm)
   - Deathrite (when dies)
   - Strike triggers
   - Damage triggers
"""

# ============================================================================
# DEFEND INTEGRATION
# ============================================================================

def create_defend_window(
    state: GameState,
    attacker_id: str,
    target_id: Optional[str],
    attack_location,
    defending_player: str
) -> dict:
    """
    Create a defend window for opponent to respond to attack.
    
    This is called BEFORE combat resolution to allow defenders.
    Returns a defend opportunity that the game runner can use
    to prompt for defend decisions.
    
    Args:
        state: Current game state
        attacker_id: Unit attacking
        target_id: Target unit/site (None for site)
        attack_location: Location of attack
        defending_player: Player who can defend
    
    Returns:
        Dict with defend window data
    """
    try:
        from defend import create_defend_opportunity, get_defenders_in_range
        
        opportunity = create_defend_opportunity(
            state,
            attack_location,
            target_id,
            defending_player,
            attacker_id=attacker_id,
        )
        
        return {
            "has_defenders": len(opportunity["available_defenders"]) > 0,
            "opportunity": opportunity,
            "attacker_id": attacker_id
        }
    except ImportError:
        # Defend module not available yet
        return {
            "has_defenders": False,
            "opportunity": None,
            "attacker_id": attacker_id
        }

def execute_attack_with_defenders(
    state: GameState,
    attacker_id: str,
    original_target_id: Optional[str],
    defender_ids: List[str],
    remove_original_target: bool,
    player: str
) -> Tuple[GameState, ValidationResult, List[str]]:
    """
    Execute an attack after defenders have been chosen.
    
    Steps:
    1. Move all defenders to attack location
    2. Remove original target if chosen
    3. Resolve combat with all participants
    
    Args:
        state: Current game state
        attacker_id: Attacking unit
        original_target_id: Original target (may be removed)
        defender_ids: List of defending units
        remove_original_target: Whether to remove original target
        player: Attacking player
    
    Returns:
        (new_state, validation_result, log_messages)
    """
    new_state = state
    all_logs = []
    
    # Apply defenders
    if defender_ids:
        try:
            from defend import apply_defenders_to_combat
            import movement
            
            attacker_loc = movement.get_card_location(state, attacker_id)
            
            new_state, defend_logs = apply_defenders_to_combat(
                new_state,
                attacker_id,
                defender_ids,
                attacker_loc,
                remove_original_target
            )
            all_logs.extend(defend_logs)
        except ImportError:
            all_logs.append("Defend system not available")
    
    # Build combatants list
    combatants = [attacker_id] + defender_ids
    if original_target_id and not remove_original_target:
        combatants.append(original_target_id)
    
    # Execute combat
    if len(combatants) == 2:
        # Simple 1v1
        new_state, result, combat_logs = execute_attack_with_keywords(
            new_state,
            attacker_id,
            combatants[1],
            player
        )
        all_logs.extend(combat_logs)
        return new_state, result, all_logs
    else:
        # Multiple combatants
        all_logs.append(f"Multi-combat with {len(combatants)} units")
        
        # 1. Identify all units
        attacker = new_state.get_card(attacker_id)
        if not attacker:
            return new_state, ValidationResult.fail("Attacker not found"), all_logs
            
        defenders = []
        for d_id in combatants[1:]:
            d_card = new_state.get_card(d_id)
            if d_card:
                defenders.append(d_card)

        # 2. Strike First step
        # Any unit with Strike First deals damage now.
        from abilities import has_strike_first
        strike_first_attackers = [attacker] if has_strike_first(attacker) else []
        strike_first_defenders = [d for d in defenders if has_strike_first(d)]
        
        if strike_first_attackers or strike_first_defenders:
            all_logs.append("Resolving Strike First step...")
            # Attacker with Strike First damages ALL defenders (or distributed in the future)
            # For now, attacker damages all defenders.
            for sf_a in strike_first_attackers:
                if _is_alive(new_state, sf_a):
                    for d in defenders:
                        if _is_alive(new_state, d):
                            new_state = apply_strike(new_state, sf_a, d, all_logs)
                            
            # Defenders with Strike First damage the attacker
            for sf_d in strike_first_defenders:
                if _is_alive(new_state, sf_d) and _is_alive(new_state, attacker):
                    new_state = apply_strike(new_state, sf_d, attacker, all_logs)
                    
            # Check deaths before normal combat
            from actions import check_minion_deaths
            new_state = check_minion_deaths(new_state)

        # 3. Normal step
        # Any unit without Strike First (or who survived) deals damage now.
        normal_attackers = [attacker] if not has_strike_first(attacker) else []
        normal_defenders = [d for d in defenders if not has_strike_first(d)]
        
        if normal_attackers or normal_defenders:
            all_logs.append("Resolving Simultaneous damage step...")
            for n_a in normal_attackers:
                if _is_alive(new_state, n_a):
                    for d in defenders:
                        if _is_alive(new_state, d):
                            new_state = apply_strike(new_state, n_a, d, all_logs)
                            
            for n_d in normal_defenders:
                if _is_alive(new_state, n_d) and _is_alive(new_state, attacker):
                    new_state = apply_strike(new_state, n_d, attacker, all_logs)
                    
            from actions import check_minion_deaths
            new_state = check_minion_deaths(new_state)

        new_state.check_win_conditions()
        return new_state, ValidationResult.ok(), all_logs


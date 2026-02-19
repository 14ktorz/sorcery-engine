"""
Magic spell execution for currently validated effects only.

Golden rule for this module:
- Do not invent cards, keywords, or effects.
- If an effect cannot be implemented faithfully yet, keep it disabled.
"""

from typing import Callable, Literal, Optional, Tuple

from actions import ValidationResult
from combat import deal_damage_to_card
from models import Card, CardType, GameState, Position
from setup import get_avatar_starting_position
from targeting import Target, TargetKind, TargetSpec, validate_target

SpellEffect = Callable[..., Tuple[GameState, ValidationResult]]

# name -> (effect_function, canonical_rules_text)
IMPLEMENTED_SPELLS: dict[str, tuple[SpellEffect, str]] = {}

# name -> targeting metadata for action enumeration
SPELL_TARGETING_INFO: dict[str, dict] = {}

# Canonical cards present in cards_database.json but intentionally disabled.
# Reason: implementing them now would simulate incorrect behavior.
DISABLED_SPELLS_TODO: dict[str, str] = {
    "Disintegrate": "Needs nearby banish + carried artifacts handling.",
    "Gift of the Raven": "Needs allied-minion choice + delayed heal trigger + draw spell.",
    "Riptide": "Needs water-site target + pull + draw card.",
    "Begone!": "Needs non-targeting selection of Evil minion anywhere in realm.",
}

def register_spell(name: str, rules_text: str, targeting_info: dict):
    """Decorator to register a canonical spell implementation."""

    def decorator(func: SpellEffect):
        IMPLEMENTED_SPELLS[name] = (func, rules_text)
        SPELL_TARGETING_INFO[name] = targeting_info
        return func

    return decorator

def _get_caster_surface_position(state: GameState, caster_id: str) -> Optional[Position]:
    """Resolve a surface position for the current caster model."""
    if caster_id == state.p1_avatar.card.instance_id:
        return get_avatar_starting_position("p1")
    if caster_id == state.p2_avatar.card.instance_id:
        return get_avatar_starting_position("p2")
    return state.board.find_minion_position(caster_id)

def _get_target_surface_position(state: GameState, target_id: str) -> Optional[Position]:
    """Resolve surface position for a unit target."""
    if target_id == state.p1_avatar.card.instance_id:
        return get_avatar_starting_position("p1")
    if target_id == state.p2_avatar.card.instance_id:
        return get_avatar_starting_position("p2")
    return state.board.find_minion_position(target_id)

def _validate_target_minion_on_surface(
    state: GameState, target_minion_id: str
) -> Tuple[Optional[Card], Optional[str]]:
    """Validate a minion target that must currently be in the realm (surface model)."""
    target_ok, target_error, target, _ = validate_target(
        state,
        player="p1",
        source_id=None,
        target=Target(card_id=target_minion_id),
        spec=TargetSpec(
            kind=TargetKind.CARD,
            allow_avatar=False,
            allowed_card_types=(CardType.MINION,),
        ),
    )
    if not target_ok or target is None:
        return None, target_error or "Target minion not found"
    if state.board.find_minion_position(target_minion_id) is None:
        return None, "Target minion is not in the realm"
    return target, None

@register_spell(
    "Zap!",
    "Deal 1 damage to target unit.",
    {"requires_target": True, "target_type": "unit", "range": "any"},
)
def spell_zap(
    state: GameState,
    caster_id: str,
    target_unit_id: str,
) -> Tuple[GameState, ValidationResult]:
    """Zap!: Deal 1 damage to target unit."""
    target_ok, target_error, _, _ = validate_target(
        state,
        player="p1",
        source_id=None,
        target=Target(card_id=target_unit_id),
        spec=TargetSpec(
            kind=TargetKind.CARD,
            allow_avatar=True,
            allowed_card_types=(CardType.MINION, CardType.ARTIFACT, CardType.AVATAR),
        ),
    )
    if not target_ok:
        return state, ValidationResult.fail(target_error or "Target unit not found")

    new_state = deal_damage_to_card(state, target_unit_id, 1, caster_id)
    return new_state, ValidationResult.ok()

def _spell_nearby_minion_damage(
    state: GameState,
    caster_id: str,
    target_minion_id: str,
    damage: int,
) -> Tuple[GameState, ValidationResult]:
    """Shared validator/executor for nearby minion damage spells."""
    _, error = _validate_target_minion_on_surface(state, target_minion_id)
    if error is not None:
        return state, ValidationResult.fail(error)

    caster_pos = _get_caster_surface_position(state, caster_id)
    if caster_pos is None:
        return state, ValidationResult.fail("Caster position not found")

    target_pos = state.board.find_minion_position(target_minion_id)
    if target_pos is None:
        return state, ValidationResult.fail("Target minion is not in the realm")

    if not caster_pos.is_nearby(target_pos):
        return state, ValidationResult.fail("Target minion must be nearby caster")

    new_state = deal_damage_to_card(state, target_minion_id, damage, caster_id)
    return new_state, ValidationResult.ok()

@register_spell(
    "Trial by Fire",
    "May be cast by any ally.\n\nDeal 3 damage to target minion nearby.",
    {"requires_target": True, "target_type": "minion", "range": "nearby"},
)
def spell_trial_by_fire(
    state: GameState,
    caster_id: str,
    target_minion_id: str,
) -> Tuple[GameState, ValidationResult]:
    """Trial by Fire: Deal 3 damage to target nearby minion."""
    return _spell_nearby_minion_damage(state, caster_id, target_minion_id, 3)

@register_spell(
    "Immolation",
    "Deal 7 damage to target minion nearby.",
    {"requires_target": True, "target_type": "minion", "range": "nearby"},
)
def spell_immolation(
    state: GameState,
    caster_id: str,
    target_minion_id: str,
) -> Tuple[GameState, ValidationResult]:
    """Immolation: Deal 7 damage to target nearby minion."""
    return _spell_nearby_minion_damage(state, caster_id, target_minion_id, 7)

def _spell_nearby_unit_damage(
    state: GameState,
    caster_id: str,
    target_unit_id: str,
    damage: int,
) -> Tuple[GameState, ValidationResult]:
    """Shared validator/executor for nearby unit damage spells (targets minions AND avatars)."""
    # Validate target is a unit (minion or avatar) on the surface
    target_ok, target_error, _, _ = validate_target(
        state,
        player="p1",
        source_id=None,
        target=Target(card_id=target_unit_id),
        spec=TargetSpec(
            kind=TargetKind.CARD,
            allow_avatar=True,
            allowed_card_types=(CardType.MINION, CardType.AVATAR),
        ),
    )
    if not target_ok:
        return state, ValidationResult.fail(target_error or "Target unit not found")

    caster_pos = _get_caster_surface_position(state, caster_id)
    if caster_pos is None:
        return state, ValidationResult.fail("Caster position not found")

    target_pos = _get_target_surface_position(state, target_unit_id)
    if target_pos is None:
        return state, ValidationResult.fail("Target unit is not in the realm")

    if not caster_pos.is_nearby(target_pos):
        return state, ValidationResult.fail("Target unit must be nearby caster")

    new_state = deal_damage_to_card(state, target_unit_id, damage, caster_id)
    return new_state, ValidationResult.ok()


@register_spell(
    "Arc Lightning",
    "Deal 4 damage to target nearby unit.",
    {"requires_target": True, "target_type": "unit", "range": "nearby"},
)
def spell_arc_lightning(
    state: GameState,
    caster_id: str,
    target_unit_id: str,
) -> Tuple[GameState, ValidationResult]:
    """Arc Lightning: Deal 4 damage to target nearby unit."""
    return _spell_nearby_unit_damage(state, caster_id, target_unit_id, 4)


@register_spell(
    "Divine Healing",
    "You gain 7 life.",
    {"requires_target": False, "target_type": None, "range": None},
)
def spell_divine_healing(
    state: GameState,
    caster_id: str,
) -> Tuple[GameState, ValidationResult]:
    """Divine Healing: You gain 7 life."""
    # Determine caster's owner
    if caster_id == state.p1_avatar.card.instance_id:
        avatar = state.p1_avatar
    elif caster_id == state.p2_avatar.card.instance_id:
        avatar = state.p2_avatar
    else:
        return state, ValidationResult.fail("Caster not recognized")

    # Codex: "You heal" and "Gain life" are synonymous.
    # Death's Door: cannot gain life (pg 14).
    if avatar.life <= 0:
        return state, ValidationResult.fail("Cannot gain life at Death's Door")

    before = avatar.life
    avatar.life = min(avatar.max_life, avatar.life + 7)
    gained = avatar.life - before
    return state, ValidationResult.ok()


@register_spell(
    "Fatality",
    "Kill target wounded minion.",
    {"requires_target": True, "target_type": "wounded_minion", "range": "any"},
)
def spell_fatality(
    state: GameState,
    caster_id: str,
    target_unit_id: str,
) -> Tuple[GameState, ValidationResult]:
    """Fatality: Kill target wounded minion. Codex: Kill = Destroy."""
    # Validate target is a minion on the surface
    _, error = _validate_target_minion_on_surface(state, target_unit_id)
    if error is not None:
        return state, ValidationResult.fail(error)

    target = state.get_card(target_unit_id)
    if target is None:
        return state, ValidationResult.fail("Target minion not found")

    # Codex: "A wounded minion is one that has damage (from this turn)."
    if target.damage <= 0:
        return state, ValidationResult.fail("Target minion is not wounded")

    # Codex: "Kill simply means destroy; they are synonyms."
    # Use the DESTROY_CARD effect to handle full lifecycle (artifacts, graveyard, etc.)
    from effects import Effect, EffectType, resolve_effect
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.DESTROY_CARD,
            target_card_id=target_unit_id,
        ),
        target.owner,
    )
    return state, ValidationResult.ok()


def can_cast_magic(magic_name: str) -> bool:
    """Backward-compatible availability check."""
    return magic_name in IMPLEMENTED_SPELLS

def can_cast_magic_spell(spell_name: str) -> bool:
    """Check if a spell is currently implemented and enabled."""
    return spell_name in IMPLEMENTED_SPELLS

def get_implemented_spells() -> dict[str, str]:
    """Return implemented spell name -> canonical rules text."""
    return {name: rules for name, (_, rules) in IMPLEMENTED_SPELLS.items()}

def execute_magic_effect(
    state: GameState,
    magic_card: Card,
    caster_id: str,
    **targets,
) -> Tuple[GameState, ValidationResult]:
    """Execute an implemented magic effect."""
    if magic_card.name not in IMPLEMENTED_SPELLS:
        return state, ValidationResult.fail(
            f"Magic spell '{magic_card.name}' is disabled or not implemented"
        )

    effect_func, _ = IMPLEMENTED_SPELLS[magic_card.name]
    try:
        return effect_func(state, caster_id, **targets)
    except TypeError as exc:
        return state, ValidationResult.fail(
            f"Invalid targets for {magic_card.name}: {exc}"
        )

def get_spell_targeting_info(spell_name: str) -> Optional[dict]:
    """Return targeting metadata for implemented spells only."""
    return SPELL_TARGETING_INFO.get(spell_name)

def get_valid_spell_targets(
    state: GameState,
    spell_card: Card,
    caster_player: Literal["p1", "p2"],
) -> list[str]:
    """
    Enumerate legal targets for the current simplified target model.

    Current scope:
    - Caster is treated as player's avatar for action enumeration.
    - Targets are surface units only.
    """
    info = get_spell_targeting_info(spell_card.name)
    if info is None:
        return []

    if not info["requires_target"]:
        return []

    target_type = info["target_type"]
    targets: list[str] = []

    if target_type in {"unit", "minion", "wounded_minion"}:
        for square in state.board.squares.values():
            if square is None:
                continue
            for unit_id in square.units_on_surface:
                unit = state.get_card(unit_id)
                if unit is None or unit.type != CardType.MINION:
                    continue
                # Fatality: only wounded minions (damage > 0)
                if target_type == "wounded_minion" and unit.damage <= 0:
                    continue
                targets.append(unit_id)

        if target_type == "unit":
            targets.append(state.p1_avatar.card.instance_id)
            targets.append(state.p2_avatar.card.instance_id)

    if info.get("range") == "nearby":
        caster_avatar_id = (
            state.p1_avatar.card.instance_id
            if caster_player == "p1"
            else state.p2_avatar.card.instance_id
        )
        caster_pos = _get_caster_surface_position(state, caster_avatar_id)
        if caster_pos is None:
            return []

        filtered_targets = []
        for target_id in targets:
            target_pos = _get_target_surface_position(state, target_id)
            if target_pos is None:
                continue
            if caster_pos.is_nearby(target_pos):
                filtered_targets.append(target_id)
        targets = filtered_targets

    return targets

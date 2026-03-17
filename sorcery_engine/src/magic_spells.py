"""
Magic spell execution — data-driven.

Spells declare their effects in implemented_cards.json as triggered_effects
entries with trigger "on_cast", alongside targeting_info.  The engine executes
them generically via execute_effect_specs() — no per-spell Python functions,
no card-name checks.

Golden rule: never invent cards, keywords, or effects.
If an effect cannot be faithfully implemented, keep it in DISABLED_SPELLS_TODO.
"""

from typing import Literal, Optional, Tuple

from actions import ValidationResult
from effects import execute_effect_specs
from location_helpers import are_locations_nearby, get_card_location
from models import Card, CardType, GameState, Keyword, Location, Position, Region

# Canonical cards present in cards_database.json but intentionally disabled.
# Reason: implementing them now would simulate incorrect behavior.
DISABLED_SPELLS_TODO: dict[str, str] = {
    "Disintegrate": "Needs nearby banish + carried artifacts handling.",
    "Gift of the Raven": "Needs allied-minion choice + delayed heal trigger + draw spell.",
    "Begone!": "Needs non-targeting selection of Evil minion anywhere in realm.",
}

def execute_magic_effect(
    state: GameState,
    magic_card: Card,
    caster_id: str,
    **targets,
) -> Tuple[GameState, ValidationResult]:
    """
    Execute a magic spell's on_cast triggered effects.

    Reads magic_card.triggered_effects entries with trigger "on_cast"
    (populated from implemented_cards.json).
    target_unit_id or target_minion_id in **targets provides the chosen target.
    Proximity constraints from targeting_info are enforced here.
    """
    cast_effects = magic_card.effects_for_trigger("on_cast")
    if not cast_effects:
        return state, ValidationResult.fail(
            f"Magic spell '{magic_card.name}' has no effects defined (not implemented)"
        )

    info = magic_card.targeting_info
    controller = magic_card.owner
    target_card_id: Optional[str] = (
        targets.get("target_card_id")
        or targets.get("target_unit_id")
        or targets.get("target_minion_id")
        or targets.get("target_artifact_id")
    )
    target_position = targets.get("target_position")
    caster_location = get_card_location(state, caster_id)
    if caster_location is None:
        return state, ValidationResult.fail("Caster position not found")

    if target_card_id:
        target_location = get_card_location(state, target_card_id)
        if target_location is None:
            return state, ValidationResult.fail("Target position not found")
        if target_location.region != caster_location.region:
            return state, ValidationResult.fail("Target must be in the same region as caster")

    if info.get("range") == "nearby" and target_card_id:
        target_location = get_card_location(state, target_card_id)
        if target_location is None:
            return state, ValidationResult.fail("Target position not found")
        if not are_locations_nearby(caster_location, target_location, require_same_region=True):
            return state, ValidationResult.fail("Target must be nearby caster")

    if info.get("target_type") == "wounded_minion" and target_card_id:
        target_card = state.get_card(target_card_id)
        if target_card is None or target_card.damage <= 0:
            return state, ValidationResult.fail("Target minion is not wounded")

    state, _ = execute_effect_specs(
        state,
        cast_effects,
        controller,
        target_card_id=target_card_id,
        source_card_id=caster_id,
        target_position=target_position,
    )
    return state, ValidationResult.ok()


def get_valid_spell_targets(
    state: GameState,
    spell_card: Card,
    caster_player: Literal["p1", "p2"],
    caster_id: Optional[str] = None,
) -> list[str]:
    """
    Enumerate legal targets for a spell from its targeting_info.

    Reads spell_card.targeting_info (populated from implemented_cards.json).
    Returns an empty list for no-target or non-targeting spells.
    """
    info = spell_card.targeting_info
    if not info or not info.get("requires_target"):
        return []

    target_type = info.get("target_type")
    targets: list[str] = []
    if caster_id is None:
        caster_id = (
            state.p1_avatar.card.instance_id
            if caster_player == "p1"
            else state.p2_avatar.card.instance_id
        )
    caster_location = get_card_location(state, caster_id)
    if caster_location is None:
        return []

    for card in state.all_cards.values():
        card_location = get_card_location(state, card.instance_id)
        if card_location is None:
            continue

        if target_type == "minion":
            if card.type == CardType.MINION:
                targets.append(card.instance_id)
            continue

        if target_type == "wounded_minion":
            if card.type == CardType.MINION and card.damage > 0:
                targets.append(card.instance_id)
            continue

        if target_type == "artifact":
            if card.type == CardType.ARTIFACT:
                targets.append(card.instance_id)
            continue

        if target_type == "unit":
            if card.type in {CardType.MINION, CardType.ARTIFACT, CardType.AVATAR}:
                targets.append(card.instance_id)
            continue

    same_region_targets: list[str] = []
    for target_id in targets:
        target_location = get_card_location(state, target_id)
        if target_location is None:
            continue
        if target_location.region == caster_location.region:
            same_region_targets.append(target_id)
    targets = same_region_targets

    target_filter = info.get("target_filter", "")
    if target_filter == "allied":
        targets = [t for t in targets if state.get_card(t) and state.get_card(t).owner == caster_player]
    elif target_filter == "enemy":
        targets = [t for t in targets if state.get_card(t) and state.get_card(t).owner != caster_player]

    if info.get("range") == "nearby":
        filtered: list[str] = []
        for target_id in targets:
            target_location = get_card_location(state, target_id)
            if target_location is not None and are_locations_nearby(
                caster_location,
                target_location,
                require_same_region=True,
            ):
                filtered.append(target_id)
        targets = filtered

    return targets


def get_valid_spell_target_sites(
    state: GameState,
    spell_card: Card,
    caster_player: Literal["p1", "p2"],
    caster_id: Optional[str] = None,
) -> list:
    """
    Enumerate valid target site positions for a site-targeting spell.

    Uses ``targeting_info.target_filter`` to narrow candidates:
      - ``"allied"``  — sites owned by ``caster_player``
      - ``"enemy"``   — sites owned by the opponent
      - (more filters can be added without new target_types)

    Region constraint: the caster can only target sites in the same region
    the caster occupies (surface caster → surface sites only).

    Returns a list of ``Position`` objects.
    """
    info = spell_card.targeting_info
    target_filter = info.get("target_filter", "")

    if caster_id is None:
        caster_id = (
            state.p1_avatar.card.instance_id
            if caster_player == "p1"
            else state.p2_avatar.card.instance_id
        )
    caster_location = get_card_location(state, caster_id)
    if caster_location is None:
        return []

    positions: list[Position] = []
    for square in state.board.squares.values():
        if square is None or square.site is None:
            continue

        # Region constraint: caster on surface can only target surface sites
        # (all sites exist on the surface, so this check ensures the caster is on surface)
        if caster_location.region != Region.SURFACE:
            continue

        # Apply filter
        if target_filter == "allied" and square.owner != caster_player:
            continue
        if target_filter == "enemy" and square.owner == caster_player:
            continue

        # Site type filter
        site_filter = info.get("site_filter", "")
        if site_filter == "water" and not square.is_water_site():
            continue
        if site_filter == "land" and not square.is_land_site():
            continue

        # Range constraint
        if info.get("range") == "nearby":
            site_location = Location(position=square.position, region=Region.SURFACE)
            if not are_locations_nearby(caster_location, site_location, require_same_region=True):
                continue

        positions.append(square.position)

    return positions


# Maps element name → element-specific spellcaster keyword.
_ELEMENT_SPELLCASTER: dict[str, Keyword] = {
    "air":   Keyword.AIR_SPELLCASTER,
    "earth": Keyword.EARTH_SPELLCASTER,
    "fire":  Keyword.FIRE_SPELLCASTER,
    "water": Keyword.WATER_SPELLCASTER,
}


def _spell_elements(spell_card: Card) -> set[str]:
    """Derive the element(s) of a spell from its threshold requirements."""
    t = spell_card.thresholds
    return {elem for elem, val in (("air", t.air), ("earth", t.earth), ("fire", t.fire), ("water", t.water)) if val > 0}


def _can_cast(card: Card, spell_elems: set[str]) -> bool:
    """Return True if card's spellcaster keyword(s) allow casting this spell."""
    if Keyword.SPELLCASTER in card.keywords:
        return True  # generic: any element
    return any(
        _ELEMENT_SPELLCASTER[elem] in card.keywords
        for elem in spell_elems
    )


def get_valid_spellcasters(
    state: GameState,
    spell_card: Card,
    caster_player: Literal["p1", "p2"],
) -> list[str]:
    """
    Enumerate legal spellcasters for this spell.

    - Avatar is always a spellcaster.
    - Non-avatar allied units/artifacts need a matching spellcaster keyword:
        - Keyword.SPELLCASTER  → can cast any element
        - Keyword.FIRE_SPELLCASTER → only fire spells (fire_threshold > 0)
        - Keyword.EARTH_SPELLCASTER → only earth spells, etc.
    - Overridden by spell's `ally_cast` targeting flag.
    """
    avatar_id = (
        state.p1_avatar.card.instance_id
        if caster_player == "p1"
        else state.p2_avatar.card.instance_id
    )
    casters: list[str] = [avatar_id]
    seen: set[str] = {avatar_id}

    allow_any_ally = bool(spell_card.targeting_info.get("ally_cast", False))
    spell_elems = _spell_elements(spell_card)

    for card in state.all_cards.values():
        if card.owner != caster_player:
            continue
        if card.instance_id in seen:
            continue
        if card.type not in {CardType.MINION, CardType.ARTIFACT}:
            continue
        if get_card_location(state, card.instance_id) is None:
            continue
        if not allow_any_ally and not _can_cast(card, spell_elems):
            continue
        casters.append(card.instance_id)
        seen.add(card.instance_id)

    return casters

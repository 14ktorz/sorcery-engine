"""
Tests for bearer artifact power bonus (Sword and Shield, card 1114).

The bearer_effects mechanic:
- Stored on the Artifact card (bearer_effects: list[dict])
- PICK_UP_ARTIFACT applies ActiveEffect(power_bonus) entries to the bearer unit
- DROP_ARTIFACT removes those ActiveEffect entries from the bearer unit
- effective_attack(unit, state) sums power_bonus from unit.active_effects
- The base card.attack is never mutated
- Bonus applies to all attack calculations: unit-vs-unit, unit-vs-site, ranged
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import pytest

from models import (
    ActiveEffect,
    Avatar,
    Board,
    Card,
    CardType,
    GameState,
    Keyword,
    PlayerZones,
    Position,
    Rarity,
    Region,
    SiteSquare,
    Thresholds,
    effective_attack,
)
from implemented_cards_loader import load_implemented_cards, _convert_card_data_to_instance
from effects import Effect, EffectType, resolve_effect


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_bare_state() -> GameState:
    p1_av = Card(
        instance_id="p1_avatar", card_id=1, name="P1 Avatar",
        type=CardType.AVATAR, owner="p1", rarity=Rarity.UNIQUE,
        slug="p1-avatar", variant_id=1,
    )
    p2_av = Card(
        instance_id="p2_avatar", card_id=2, name="P2 Avatar",
        type=CardType.AVATAR, owner="p2", rarity=Rarity.UNIQUE,
        slug="p2-avatar", variant_id=1,
    )
    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=Avatar(card=p1_av, life=20, max_life=20),
        p2_avatar=Avatar(card=p2_av, life=20, max_life=20),
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
    )
    state.register_card(p1_av)
    state.register_card(p2_av)
    return state


def _load_card(name: str, owner: str, iid: str | None = None) -> Card:
    data = load_implemented_cards()
    card_data = next((c for c in data["cards"] if c["name"] == name), None)
    assert card_data is not None, f"'{name}' not found in implemented_cards.json"
    instance_id = iid or f"{owner}_{name.replace(' ', '_').lower()}_1"
    return _convert_card_data_to_instance(card_data, owner, instance_id)


def _make_minion(owner: str, name: str, attack: int, defence: int, iid: str) -> Card:
    return Card(
        instance_id=iid, card_id=9900, name=name,
        type=CardType.MINION, owner=owner, rarity=Rarity.ORDINARY,
        slug=name.lower().replace(" ", "-"), variant_id=1,
        attack=attack, defence=defence,
    )


def _place_on_board(state: GameState, card: Card, pos: Position) -> GameState:
    sq = state.board.get_square(pos)
    if sq is None:
        site = Card(
            instance_id=f"site_{pos.x}_{pos.y}", card_id=9000 + pos.x * 10 + pos.y,
            name="Test Site", type=CardType.SITE, owner=card.owner,
            rarity=Rarity.ORDINARY, slug="test-site", variant_id=1,
        )
        state.register_card(site)
        sq = SiteSquare(position=pos, site=site, owner=card.owner)
        state.board.squares[pos] = sq
    if card.type == CardType.ARTIFACT:
        sq.artifacts_on_surface.append(card.instance_id)
    else:
        sq.units_on_surface.append(card.instance_id)
    state.register_card(card)
    return state


# ---------------------------------------------------------------------------
# 1. Card data — Sword and Shield loads with correct bearer_effects
# ---------------------------------------------------------------------------

def test_sword_and_shield_loads_with_bearer_effects():
    artifact = _load_card("Sword and Shield", "p1")
    assert artifact.type == CardType.ARTIFACT
    assert artifact.bearer_effects == [{"type": "power_bonus", "amount": 2}]
    assert artifact.cost == 3
    assert artifact.attack is None  # artifacts have no base attack


# ---------------------------------------------------------------------------
# 2. effective_attack — no active effects
# ---------------------------------------------------------------------------

def test_effective_attack_no_active_effects():
    state = _make_bare_state()
    unit = _make_minion("p1", "Soldier", attack=3, defence=3, iid="p1_soldier_1")
    state.register_card(unit)
    assert effective_attack(unit, state) == 3


def test_effective_attack_zero_base_no_active_effects():
    state = _make_bare_state()
    unit = _make_minion("p1", "Pacifist", attack=0, defence=2, iid="p1_pacifist_1")
    state.register_card(unit)
    assert effective_attack(unit, state) == 0


# ---------------------------------------------------------------------------
# 3. effective_attack — with a power_bonus ActiveEffect applied directly
# ---------------------------------------------------------------------------

def test_effective_attack_with_power_bonus_active_effect():
    state = _make_bare_state()
    unit = _make_minion("p1", "Soldier", attack=3, defence=3, iid="p1_soldier_1")
    state.register_card(unit)

    unit.active_effects.append(
        ActiveEffect(effect_type="power_bonus", amount=2, source_id="some_artifact")
    )

    assert effective_attack(unit, state) == 5  # 3 base + 2 bonus


def test_effective_attack_does_not_mutate_base_attack():
    state = _make_bare_state()
    unit = _make_minion("p1", "Soldier", attack=3, defence=3, iid="p1_soldier_1")
    state.register_card(unit)

    unit.active_effects.append(
        ActiveEffect(effect_type="power_bonus", amount=2, source_id="some_artifact")
    )

    _ = effective_attack(unit, state)
    assert unit.attack == 3  # base never mutated


# ---------------------------------------------------------------------------
# 4. effective_attack — expired active effect is ignored
# ---------------------------------------------------------------------------

def test_effective_attack_ignores_expired_effect():
    state = _make_bare_state()
    state.turn = 5
    unit = _make_minion("p1", "Soldier", attack=3, defence=3, iid="p1_soldier_1")
    state.register_card(unit)

    unit.active_effects.append(
        ActiveEffect(effect_type="power_bonus", amount=2, source_id="spell", expires_turn=4)
    )

    assert effective_attack(unit, state) == 3  # expired — not counted


def test_effective_attack_includes_non_expired_effect():
    state = _make_bare_state()
    state.turn = 5
    unit = _make_minion("p1", "Soldier", attack=3, defence=3, iid="p1_soldier_1")
    state.register_card(unit)

    unit.active_effects.append(
        ActiveEffect(effect_type="power_bonus", amount=2, source_id="spell", expires_turn=5)
    )

    assert effective_attack(unit, state) == 5  # expires_turn == current turn: still active


# ---------------------------------------------------------------------------
# 5. PICK_UP_ARTIFACT effect applies bearer_effects as ActiveEffects on the unit
# ---------------------------------------------------------------------------

def test_pick_up_artifact_effect_applies_active_effect():
    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Soldier", attack=3, defence=3, iid="p1_soldier_1")
    artifact = _load_card("Sword and Shield", "p1", iid="p1_sas_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    state, logs = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            target_card_id=artifact.instance_id,
            source_card_id=unit.instance_id,
        ),
        "p1",
    )

    unit_after = state.get_card(unit.instance_id)
    assert unit_after is not None
    assert any(
        e.effect_type == "power_bonus" and e.source_id == artifact.instance_id
        for e in unit_after.active_effects
    )
    assert effective_attack(unit_after, state) == 5  # 3 + 2


# ---------------------------------------------------------------------------
# 6. DROP_ARTIFACT effect removes the bearer active effects
# ---------------------------------------------------------------------------

def test_drop_artifact_effect_removes_active_effect():
    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Soldier", attack=3, defence=3, iid="p1_soldier_1")
    artifact = _load_card("Sword and Shield", "p1", iid="p1_sas_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    # Pick up first
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            target_card_id=artifact.instance_id,
            source_card_id=unit.instance_id,
        ),
        "p1",
    )
    assert effective_attack(state.get_card(unit.instance_id), state) == 5

    # Now drop
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.DROP_ARTIFACT,
            target_card_id=artifact.instance_id,
            source_card_id=unit.instance_id,
        ),
        "p1",
    )
    unit_after = state.get_card(unit.instance_id)
    assert unit_after is not None
    assert not any(e.source_id == artifact.instance_id for e in unit_after.active_effects)
    assert effective_attack(unit_after, state) == 3  # bonus gone


# ---------------------------------------------------------------------------
# 7. Mandrake Jars — loads with power_bonus + keyword_grant bearer_effects
# ---------------------------------------------------------------------------

def test_mandrake_jars_loads_with_bearer_effects():
    artifact = _load_card("Mandrake Jars", "p1")
    assert artifact.type == CardType.ARTIFACT
    assert artifact.cost == 1
    assert {"type": "power_bonus", "amount": 1} in artifact.bearer_effects
    assert {"type": "keyword_grant", "keyword": "earth_spellcaster"} in artifact.bearer_effects


def test_mandrake_jars_pick_up_grants_power_and_spellcaster():
    state = _make_bare_state()
    pos = Position(x=3, y=3)
    unit = _make_minion("p1", "Soldier", attack=2, defence=4, iid="p1_soldier_1")
    artifact = _load_card("Mandrake Jars", "p1", iid="p1_mj_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    assert Keyword.EARTH_SPELLCASTER not in unit.keywords  # no spellcaster before pickup

    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            target_card_id=artifact.instance_id,
            source_card_id=unit.instance_id,
        ),
        "p1",
    )

    unit_after = state.get_card(unit.instance_id)
    assert effective_attack(unit_after, state) == 3                  # 2 base + 1 bonus
    assert Keyword.EARTH_SPELLCASTER in unit_after.keywords          # keyword granted
    assert any(e.effect_type == "keyword_grant" for e in unit_after.active_effects)


def test_mandrake_jars_drop_revokes_power_and_spellcaster():
    state = _make_bare_state()
    pos = Position(x=3, y=3)
    unit = _make_minion("p1", "Soldier", attack=2, defence=4, iid="p1_soldier_1")
    artifact = _load_card("Mandrake Jars", "p1", iid="p1_mj_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            target_card_id=artifact.instance_id,
            source_card_id=unit.instance_id,
        ),
        "p1",
    )
    assert Keyword.EARTH_SPELLCASTER in state.get_card(unit.instance_id).keywords

    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.DROP_ARTIFACT,
            target_card_id=artifact.instance_id,
            source_card_id=unit.instance_id,
        ),
        "p1",
    )
    unit_after = state.get_card(unit.instance_id)
    assert effective_attack(unit_after, state) == 2                  # back to base
    assert Keyword.EARTH_SPELLCASTER not in unit_after.keywords      # keyword revoked
    assert not any(e.source_id == artifact.instance_id for e in unit_after.active_effects)


def test_mandrake_jars_does_not_revoke_native_spellcaster():
    """A unit that already has SPELLCASTER natively must keep it after dropping the artifact."""
    state = _make_bare_state()
    pos = Position(x=3, y=3)
    unit = _make_minion("p1", "Witch", attack=1, defence=2, iid="p1_witch_1")
    unit.keywords.add(Keyword.SPELLCASTER)  # native spellcaster
    artifact = _load_card("Mandrake Jars", "p1", iid="p1_mj_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            target_card_id=artifact.instance_id,
            source_card_id=unit.instance_id,
        ),
        "p1",
    )
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.DROP_ARTIFACT,
            target_card_id=artifact.instance_id,
            source_card_id=unit.instance_id,
        ),
        "p1",
    )
    # Native SPELLCASTER must survive the drop
    assert Keyword.SPELLCASTER in state.get_card(unit.instance_id).keywords


# ---------------------------------------------------------------------------
# 8. Element-specific spellcaster restriction in get_valid_spellcasters
# ---------------------------------------------------------------------------

def test_earth_spellcaster_can_cast_earth_spell():
    """A unit carrying Mandrake Jars (EARTH_SPELLCASTER) is a valid caster for an Earth spell."""
    from magic_spells import get_valid_spellcasters
    from models import Thresholds

    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Soldier", attack=2, defence=4, iid="p1_soldier_1")
    artifact = _load_card("Mandrake Jars", "p1", iid="p1_mj_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            target_card_id=artifact.instance_id,
            source_card_id=unit.instance_id,
        ),
        "p1",
    )

    # Build a mock Earth spell card (earth_threshold > 0)
    earth_spell = Card(
        instance_id="earth_spell_1", card_id=5001, name="Earth Bolt",
        type=CardType.MAGIC, owner="p1", rarity=Rarity.ORDINARY,
        slug="earth-bolt", variant_id=1,
        thresholds=Thresholds(earth=1),
    )
    state.register_card(earth_spell)

    casters = get_valid_spellcasters(state, earth_spell, "p1")
    assert unit.instance_id in casters


def test_earth_spellcaster_cannot_cast_fire_spell():
    """A unit carrying Mandrake Jars (EARTH_SPELLCASTER) is NOT valid for a Fire-only spell."""
    from magic_spells import get_valid_spellcasters
    from models import Thresholds

    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Soldier", attack=2, defence=4, iid="p1_soldier_1")
    artifact = _load_card("Mandrake Jars", "p1", iid="p1_mj_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            target_card_id=artifact.instance_id,
            source_card_id=unit.instance_id,
        ),
        "p1",
    )

    fire_spell = Card(
        instance_id="fire_spell_1", card_id=5002, name="Fireball",
        type=CardType.MAGIC, owner="p1", rarity=Rarity.ORDINARY,
        slug="fireball", variant_id=1,
        thresholds=Thresholds(fire=1),
    )
    state.register_card(fire_spell)

    casters = get_valid_spellcasters(state, fire_spell, "p1")
    assert unit.instance_id not in casters


def test_generic_spellcaster_can_cast_any_element():
    """A unit with generic SPELLCASTER keyword can cast spells of any element."""
    from magic_spells import get_valid_spellcasters
    from models import Thresholds

    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Witch", attack=1, defence=2, iid="p1_witch_1")
    unit.keywords.add(Keyword.SPELLCASTER)
    state = _place_on_board(state, unit, pos)

    for thresh in [Thresholds(air=1), Thresholds(earth=1), Thresholds(fire=1), Thresholds(water=1)]:
        spell = Card(
            instance_id=f"spell_{id(thresh)}", card_id=5003, name="Spell",
            type=CardType.MAGIC, owner="p1", rarity=Rarity.ORDINARY,
            slug="spell", variant_id=1, thresholds=thresh,
        )
        state.register_card(spell)
        casters = get_valid_spellcasters(state, spell, "p1")
        assert unit.instance_id in casters


# ---------------------------------------------------------------------------
# 9. Remaining relic artifacts — Sensu of the Fang, Eerie Coral, Hand of Glory
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("card_name,kw,spell_elem", [
    ("Sensu of the Fang", Keyword.AIR_SPELLCASTER,   "air"),
    ("Eerie Coral",       Keyword.WATER_SPELLCASTER, "water"),
    ("Hand of Glory",     Keyword.FIRE_SPELLCASTER,  "fire"),
])
def test_relic_artifact_grants_element_spellcaster(card_name, kw, spell_elem):
    """Each relic grants +1 power and the correct element-specific spellcaster keyword."""
    from magic_spells import get_valid_spellcasters
    from models import Thresholds

    # --- card data ---
    artifact = _load_card(card_name, "p1")
    assert artifact.type == CardType.ARTIFACT
    assert artifact.cost == 1
    assert {"type": "power_bonus", "amount": 1} in artifact.bearer_effects
    assert {"type": "keyword_grant", "keyword": kw.value} in artifact.bearer_effects

    # --- bearer bonus + keyword via PICK_UP ---
    state = _make_bare_state()
    pos = Position(x=1, y=1)
    unit = _make_minion("p1", "Warrior", attack=2, defence=3, iid="p1_warrior_1")
    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            target_card_id=artifact.instance_id,
            source_card_id=unit.instance_id,
        ),
        "p1",
    )

    unit_after = state.get_card(unit.instance_id)
    assert effective_attack(unit_after, state) == 3   # 2 + 1
    assert kw in unit_after.keywords

    # --- element restriction: can cast matching spell, not others ---
    matching_spell = Card(
        instance_id="match_spell", card_id=6001, name="Match",
        type=CardType.MAGIC, owner="p1", rarity=Rarity.ORDINARY,
        slug="match", variant_id=1,
        thresholds=Thresholds(**{spell_elem: 1}),
    )
    other_elem = next(e for e in ("air", "earth", "fire", "water") if e != spell_elem)
    other_spell = Card(
        instance_id="other_spell", card_id=6002, name="Other",
        type=CardType.MAGIC, owner="p1", rarity=Rarity.ORDINARY,
        slug="other", variant_id=1,
        thresholds=Thresholds(**{other_elem: 1}),
    )
    state.register_card(matching_spell)
    state.register_card(other_spell)

    assert unit_after.instance_id in get_valid_spellcasters(state, matching_spell, "p1")
    assert unit_after.instance_id not in get_valid_spellcasters(state, other_spell, "p1")

    # --- DROP revokes keyword and bonus ---
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.DROP_ARTIFACT,
            target_card_id=artifact.instance_id,
            source_card_id=unit.instance_id,
        ),
        "p1",
    )
    unit_final = state.get_card(unit.instance_id)
    assert effective_attack(unit_final, state) == 2
    assert kw not in unit_final.keywords

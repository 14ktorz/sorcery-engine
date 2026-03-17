"""
Tests for Fail-not Bow (card 1169).

Artifact (Weapon), cost 4, no element, Unique rarity.
Rules text: "Bearer has Ranged 3."

Bearer effects:
- ranged_grant: amount 3

Bearer should gain Ranged 3 on pickup, lose it on drop,
and be able to use ranged attacks when equipped.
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
)
from implemented_cards_loader import load_implemented_cards, _convert_card_data_to_instance
from action_types import ActionType
from effects import Effect, EffectType, resolve_effect
from abilities import get_ranged_value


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


def _pick_up(state: GameState, unit_id: str, artifact_id: str, controller: str = "p1") -> tuple[GameState, list[str]]:
    return resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            target_card_id=artifact_id,
            source_card_id=unit_id,
        ),
        controller,
    )


def _drop(state: GameState, unit_id: str, artifact_id: str, controller: str = "p1") -> tuple[GameState, list[str]]:
    return resolve_effect(
        state,
        Effect(
            effect_type=EffectType.DROP_ARTIFACT,
            target_card_id=artifact_id,
            source_card_id=unit_id,
        ),
        controller,
    )


# ---------------------------------------------------------------------------
# 1. Card data loads correctly
# ---------------------------------------------------------------------------

def test_loads_with_correct_card_data():
    bow = _load_card("Fail-not Bow", "p1")
    assert bow.type == CardType.ARTIFACT
    assert bow.cost == 4
    assert bow.attack is None
    assert bow.defence is None
    assert "Weapon" in bow.sub_types
    assert bow.rarity == Rarity.UNIQUE


def test_loads_with_ranged_grant_bearer_effect():
    bow = _load_card("Fail-not Bow", "p1")
    assert {"type": "ranged_grant", "amount": 3} in bow.bearer_effects
    assert len(bow.bearer_effects) == 1


# ---------------------------------------------------------------------------
# 2. Pick up grants Ranged 3
# ---------------------------------------------------------------------------

def test_pick_up_grants_ranged_3():
    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Soldier", attack=2, defence=3, iid="p1_soldier_1")
    bow = _load_card("Fail-not Bow", "p1", iid="p1_bow_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, bow, pos)

    assert get_ranged_value(unit) == 0

    state, logs = _pick_up(state, unit.instance_id, bow.instance_id)

    unit_after = state.get_card(unit.instance_id)
    assert get_ranged_value(unit_after) == 3


def test_pick_up_creates_ranged_grant_active_effect():
    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Soldier", attack=2, defence=3, iid="p1_soldier_1")
    bow = _load_card("Fail-not Bow", "p1", iid="p1_bow_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, bow, pos)

    state, _ = _pick_up(state, unit.instance_id, bow.instance_id)

    unit_after = state.get_card(unit.instance_id)
    ranged_effects = [
        e for e in unit_after.active_effects
        if e.effect_type == "ranged_grant" and e.source_id == bow.instance_id
    ]
    assert len(ranged_effects) == 1
    assert ranged_effects[0].amount == 3


# ---------------------------------------------------------------------------
# 3. Drop revokes Ranged
# ---------------------------------------------------------------------------

def test_drop_revokes_ranged():
    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Soldier", attack=2, defence=3, iid="p1_soldier_1")
    bow = _load_card("Fail-not Bow", "p1", iid="p1_bow_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, bow, pos)

    state, _ = _pick_up(state, unit.instance_id, bow.instance_id)
    assert get_ranged_value(state.get_card(unit.instance_id)) == 3

    state, _ = _drop(state, unit.instance_id, bow.instance_id)

    unit_after = state.get_card(unit.instance_id)
    assert get_ranged_value(unit_after) == 0
    assert not any(e.source_id == bow.instance_id for e in unit_after.active_effects)


def test_drop_preserves_native_ranged():
    """A unit that already has ranged natively keeps its value after dropping the bow."""
    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Archer", attack=2, defence=2, iid="p1_archer_1")
    unit.ranged_value = 2  # native ranged
    bow = _load_card("Fail-not Bow", "p1", iid="p1_bow_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, bow, pos)

    state, _ = _pick_up(state, unit.instance_id, bow.instance_id)
    assert get_ranged_value(state.get_card(unit.instance_id)) == 5  # 2 + 3

    state, _ = _drop(state, unit.instance_id, bow.instance_id)

    unit_after = state.get_card(unit.instance_id)
    assert get_ranged_value(unit_after) == 2  # back to native


# ---------------------------------------------------------------------------
# 4. Ranged action enumeration with bow
# ---------------------------------------------------------------------------

def test_bearer_has_ranged_actions():
    """Bearer with Fail-not Bow should have USE_RANGED actions available."""
    from action_enumeration import enumerate_legal_actions_with_pass
    from models import Phase

    state = _make_bare_state()
    state.phase = Phase.MAIN
    state.active_player = "p1"
    pos_unit = Position(x=0, y=0)
    pos_enemy = Position(x=0, y=2)  # 2 squares away (within ranged 3)
    unit = _make_minion("p1", "Soldier", attack=2, defence=3, iid="p1_soldier_1")
    unit.summoning_sick = False
    bow = _load_card("Fail-not Bow", "p1", iid="p1_bow_1")
    enemy = _make_minion("p2", "Orc", attack=3, defence=3, iid="p2_orc_1")

    state = _place_on_board(state, unit, pos_unit)
    state = _place_on_board(state, bow, pos_unit)
    state = _place_on_board(state, enemy, pos_enemy)

    state, _ = _pick_up(state, unit.instance_id, bow.instance_id)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    ranged_actions = [a for a in actions if a.type == ActionType.USE_RANGED]
    assert len(ranged_actions) > 0, "Bearer with Ranged 3 should have USE_RANGED actions"


def test_bearer_without_bow_has_no_ranged_actions():
    """A unit without ranged should not have USE_RANGED actions."""
    from action_enumeration import enumerate_legal_actions_with_pass
    from models import Phase

    state = _make_bare_state()
    state.phase = Phase.MAIN
    state.active_player = "p1"
    pos_unit = Position(x=0, y=0)
    pos_enemy = Position(x=0, y=2)
    unit = _make_minion("p1", "Soldier", attack=2, defence=3, iid="p1_soldier_1")
    unit.summoning_sick = False
    enemy = _make_minion("p2", "Orc", attack=3, defence=3, iid="p2_orc_1")

    state = _place_on_board(state, unit, pos_unit)
    state = _place_on_board(state, enemy, pos_enemy)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    ranged_actions = [a for a in actions if a.type == ActionType.USE_RANGED]
    assert len(ranged_actions) == 0, "Unit without Ranged should not have USE_RANGED actions"


def test_ranged_respects_distance_limit():
    """Ranged 3 should not hit targets 4 squares away."""
    from action_enumeration import enumerate_legal_actions_with_pass
    from models import Phase

    state = _make_bare_state()
    state.phase = Phase.MAIN
    state.active_player = "p1"
    pos_unit = Position(x=0, y=0)
    pos_far_enemy = Position(x=4, y=0)  # 4 squares away (right), beyond ranged 3
    unit = _make_minion("p1", "Soldier", attack=2, defence=3, iid="p1_soldier_1")
    unit.summoning_sick = False
    bow = _load_card("Fail-not Bow", "p1", iid="p1_bow_1")
    enemy = _make_minion("p2", "Orc", attack=3, defence=3, iid="p2_orc_1")

    state = _place_on_board(state, unit, pos_unit)
    state = _place_on_board(state, bow, pos_unit)
    state = _place_on_board(state, enemy, pos_far_enemy)

    state, _ = _pick_up(state, unit.instance_id, bow.instance_id)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    ranged_actions = [a for a in actions if a.type == ActionType.USE_RANGED]
    # Only enemy is 4 away — with ranged 3 the projectile can't reach
    assert len(ranged_actions) == 0, "Ranged 3 should not reach targets 4 squares away"


# ---------------------------------------------------------------------------
# 5. Integration: card in deck builder
# ---------------------------------------------------------------------------

def test_bow_included_in_deck():
    """Fail-not Bow (no element) should appear in spellbooks as neutral artifact."""
    from implemented_cards_loader import create_implemented_deck
    _, _, _, spellbook = create_implemented_deck("fire", "p1", seed=42)
    bows = [c for c in spellbook if c.name == "Fail-not Bow"]
    assert len(bows) > 0, "Fail-not Bow should be included in spellbook as neutral artifact"

"""
Tests for All-terrain Vestments (card 1150).

Artifact (Armor), cost 3, no element, Elite rarity.
Rules text: "Bearer has Burrowing, Submerge, and Voidwalk, if it's a minion."

Bearer effects:
- keyword_grant: burrowing
- keyword_grant: submerge
- keyword_grant: voidwalk

These keywords enable vertical movement (surface <-> underground/underwater/void).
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
from abilities import has_burrowing, has_submerge, has_voidwalk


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


def _pick_up(state: GameState, unit_id: str, artifact_id: str) -> tuple[GameState, list[str]]:
    return resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            target_card_id=artifact_id,
            source_card_id=unit_id,
        ),
        "p1",
    )


def _drop(state: GameState, unit_id: str, artifact_id: str) -> tuple[GameState, list[str]]:
    return resolve_effect(
        state,
        Effect(
            effect_type=EffectType.DROP_ARTIFACT,
            target_card_id=artifact_id,
            source_card_id=unit_id,
        ),
        "p1",
    )


# ---------------------------------------------------------------------------
# 1. Card data loads correctly
# ---------------------------------------------------------------------------

def test_loads_with_correct_card_data():
    artifact = _load_card("All-terrain Vestments", "p1")
    assert artifact.type == CardType.ARTIFACT
    assert artifact.cost == 3
    assert artifact.attack is None
    assert artifact.defence is None
    assert "Armor" in artifact.sub_types


def test_loads_with_three_keyword_grant_bearer_effects():
    artifact = _load_card("All-terrain Vestments", "p1")
    assert {"type": "keyword_grant", "keyword": "burrowing"} in artifact.bearer_effects
    assert {"type": "keyword_grant", "keyword": "submerge"} in artifact.bearer_effects
    assert {"type": "keyword_grant", "keyword": "voidwalk"} in artifact.bearer_effects
    assert len(artifact.bearer_effects) == 3


# ---------------------------------------------------------------------------
# 2. Pick up grants all three keywords
# ---------------------------------------------------------------------------

def test_pick_up_grants_burrowing_submerge_voidwalk():
    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Soldier", attack=2, defence=3, iid="p1_soldier_1")
    artifact = _load_card("All-terrain Vestments", "p1", iid="p1_atv_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    # Before pickup: no movement keywords
    assert not has_burrowing(unit)
    assert not has_submerge(unit)
    assert not has_voidwalk(unit)

    state, logs = _pick_up(state, unit.instance_id, artifact.instance_id)

    unit_after = state.get_card(unit.instance_id)
    assert has_burrowing(unit_after)
    assert has_submerge(unit_after)
    assert has_voidwalk(unit_after)


def test_pick_up_creates_active_effects_for_each_keyword():
    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Soldier", attack=2, defence=3, iid="p1_soldier_1")
    artifact = _load_card("All-terrain Vestments", "p1", iid="p1_atv_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    state, _ = _pick_up(state, unit.instance_id, artifact.instance_id)

    unit_after = state.get_card(unit.instance_id)
    kw_effects = [
        e for e in unit_after.active_effects
        if e.effect_type == "keyword_grant" and e.source_id == artifact.instance_id
    ]
    granted_keywords = {e.keyword for e in kw_effects}
    assert granted_keywords == {Keyword.BURROWING, Keyword.SUBMERGE, Keyword.VOIDWALK}


# ---------------------------------------------------------------------------
# 3. Drop revokes all three keywords
# ---------------------------------------------------------------------------

def test_drop_revokes_all_three_keywords():
    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Soldier", attack=2, defence=3, iid="p1_soldier_1")
    artifact = _load_card("All-terrain Vestments", "p1", iid="p1_atv_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    state, _ = _pick_up(state, unit.instance_id, artifact.instance_id)
    assert has_burrowing(state.get_card(unit.instance_id))

    state, _ = _drop(state, unit.instance_id, artifact.instance_id)

    unit_after = state.get_card(unit.instance_id)
    assert not has_burrowing(unit_after)
    assert not has_submerge(unit_after)
    assert not has_voidwalk(unit_after)
    assert not any(e.source_id == artifact.instance_id for e in unit_after.active_effects)


# ---------------------------------------------------------------------------
# 4. Does not revoke native keywords
# ---------------------------------------------------------------------------

def test_drop_does_not_revoke_native_burrowing():
    """A unit that already has BURROWING natively keeps it after dropping the artifact."""
    state = _make_bare_state()
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Burrower", attack=2, defence=3, iid="p1_burrower_1")
    unit.keywords.add(Keyword.BURROWING)  # native keyword
    artifact = _load_card("All-terrain Vestments", "p1", iid="p1_atv_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    state, _ = _pick_up(state, unit.instance_id, artifact.instance_id)
    state, _ = _drop(state, unit.instance_id, artifact.instance_id)

    unit_after = state.get_card(unit.instance_id)
    # Native burrowing preserved; granted submerge/voidwalk revoked
    assert has_burrowing(unit_after)
    assert not has_submerge(unit_after)
    assert not has_voidwalk(unit_after)


# ---------------------------------------------------------------------------
# 5. Vertical movement enumeration with artifact keywords
# ---------------------------------------------------------------------------

def test_bearer_can_burrow_with_vestments():
    """After picking up the vestments, a unit should have burrowing actions available."""
    from action_enumeration import enumerate_legal_actions_with_pass
    from models import Phase

    state = _make_bare_state()
    state.phase = Phase.MAIN
    state.active_player = "p1"
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Soldier", attack=2, defence=3, iid="p1_soldier_1")
    unit.summoning_sick = False
    artifact = _load_card("All-terrain Vestments", "p1", iid="p1_atv_1")

    state = _place_on_board(state, unit, pos)
    state = _place_on_board(state, artifact, pos)

    state, _ = _pick_up(state, unit.instance_id, artifact.instance_id)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    burrow_actions = [
        a for a in actions
        if a.type == ActionType.MOVE_AND_ATTACK
        and a.metadata.get("move_to") is not None
        and a.metadata["move_to"].region == Region.UNDERGROUND
        and a.metadata["move_to"].position == pos
    ]
    assert len(burrow_actions) > 0, "Bearer with Burrowing should have burrow actions available"


def test_bearer_without_vestments_cannot_burrow():
    """Without the vestments, a regular unit should not have burrow actions."""
    from action_enumeration import enumerate_legal_actions_with_pass
    from models import Phase

    state = _make_bare_state()
    state.phase = Phase.MAIN
    state.active_player = "p1"
    pos = Position(x=2, y=2)
    unit = _make_minion("p1", "Soldier", attack=2, defence=3, iid="p1_soldier_1")
    unit.summoning_sick = False

    state = _place_on_board(state, unit, pos)

    actions = enumerate_legal_actions_with_pass(state, "p1")
    burrow_actions = [
        a for a in actions
        if a.type == ActionType.MOVE_AND_ATTACK
        and a.metadata.get("move_to") is not None
        and a.metadata["move_to"].region == Region.UNDERGROUND
        and a.metadata["move_to"].position == pos
    ]
    assert len(burrow_actions) == 0, "Unit without Burrowing should not have burrow actions"


# ---------------------------------------------------------------------------
# 6. Integration: card appears in deck builder
# ---------------------------------------------------------------------------

def test_vestments_included_in_deck():
    """All-terrain Vestments (no element) should appear in every deck as a neutral artifact."""
    from implemented_cards_loader import create_implemented_deck
    _, _, _, spellbook = create_implemented_deck("fire", "p1", seed=42)
    vestments = [c for c in spellbook if c.name == "All-terrain Vestments"]
    assert len(vestments) > 0, "All-terrain Vestments should be included in spellbook as neutral artifact"

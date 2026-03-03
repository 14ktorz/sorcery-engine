"""
Tests for Angel's Egg (1119) and Devil's Egg (1120) — Artifact Relics
with "At the end of each turn" triggers.

Key rules verified:
  - Effect fires at the end of BOTH players' turns (not just the owner's).
  - Controller for the effect is the site's current owner (whoever controls
    the square where the egg sits), NOT the egg card's owner.
  - Angel's Egg: site controller gains 1 life each turn.
  - Devil's Egg: site controller loses 1 life each turn.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import pytest

from models import (
    Avatar,
    Board,
    Card,
    CardType,
    GameState,
    PlayerZones,
    Position,
    Rarity,
    SiteSquare,
)
from implemented_cards_loader import load_implemented_cards, _convert_card_data_to_instance
from triggers import trigger_on_end_of_turn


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
    assert card_data is not None, f"Card '{name}' not found"
    instance_id = iid or f"{owner}_{name.replace(' ', '_').lower()}_1"
    return _convert_card_data_to_instance(card_data, owner, instance_id)


def _make_square(state: GameState, pos: Position, owner: str) -> SiteSquare:
    """Create a test site square and add it to the board."""
    site_card = Card(
        instance_id=f"site_{pos.x}_{pos.y}",
        card_id=9000 + pos.x * 10 + pos.y,
        name=f"Test Site {pos.x},{pos.y}",
        type=CardType.SITE,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="test-site",
        variant_id=1,
    )
    state.register_card(site_card)
    sq = SiteSquare(position=pos, site=site_card, owner=owner)
    state.board.squares[pos] = sq
    return sq


def _place_artifact_on_surface(
    state: GameState, artifact: Card, pos: Position, site_owner: str
) -> SiteSquare:
    """Place an artifact relic on the surface of a square (creates square if needed)."""
    sq = state.board.get_square(pos)
    if sq is None:
        sq = _make_square(state, pos, site_owner)
    sq.artifacts_on_surface.append(artifact.instance_id)
    state.register_card(artifact)
    return sq


# ---------------------------------------------------------------------------
# Angel's Egg — card data
# ---------------------------------------------------------------------------

def test_angels_egg_card_data():
    card = _load_card("Angel's Egg", "p1")
    assert card.type == CardType.ARTIFACT
    assert "Relic" in (card.sub_types or "")
    assert card.cost == 3
    assert card.has_trigger("on_end_of_turn")
    specs = card.effects_for_trigger("on_end_of_turn")
    assert len(specs) == 1
    assert specs[0]["type"] == "gain_life"
    assert specs[0]["amount"] == 1
    assert specs[0]["target"] == "controller"


# ---------------------------------------------------------------------------
# Devil's Egg — card data
# ---------------------------------------------------------------------------

def test_devils_egg_card_data():
    card = _load_card("Devil's Egg", "p1")
    assert card.type == CardType.ARTIFACT
    assert "Relic" in (card.sub_types or "")
    assert card.cost == 3
    assert card.has_trigger("on_end_of_turn")
    specs = card.effects_for_trigger("on_end_of_turn")
    assert len(specs) == 1
    assert specs[0]["type"] == "lose_life"
    assert specs[0]["amount"] == 1
    assert specs[0]["target"] == "controller"


# ---------------------------------------------------------------------------
# Angel's Egg — trigger fires at end of active player's turn
# ---------------------------------------------------------------------------

def test_angels_egg_fires_at_end_of_p1_turn():
    """Angel's Egg on a P1 site heals P1 at end of P1's turn."""
    state = _make_bare_state()
    state.p1_avatar.life = 15
    state.active_player = "p1"

    egg = _load_card("Angel's Egg", "p1", "egg_1")
    _place_artifact_on_surface(state, egg, Position(0, 0), "p1")

    state, logs = trigger_on_end_of_turn(state, "p1")

    assert state.p1_avatar.life == 16
    assert any("Angel's Egg" in log for log in logs)


# ---------------------------------------------------------------------------
# Angel's Egg — trigger also fires at end of opponent's turn ("each" turn)
# ---------------------------------------------------------------------------

def test_angels_egg_fires_at_end_of_p2_turn():
    """Angel's Egg on a P1 site ALSO heals P1 at end of P2's turn."""
    state = _make_bare_state()
    state.p1_avatar.life = 15
    state.active_player = "p2"

    egg = _load_card("Angel's Egg", "p1", "egg_1")
    _place_artifact_on_surface(state, egg, Position(0, 0), "p1")

    state, logs = trigger_on_end_of_turn(state, "p2")

    assert state.p1_avatar.life == 16, (
        "Egg should fire at end of every turn, not just the owner's turn"
    )
    assert any("Angel's Egg" in log for log in logs)


# ---------------------------------------------------------------------------
# Angel's Egg — controller is site owner, not card owner
# ---------------------------------------------------------------------------

def test_angels_egg_controller_is_site_owner():
    """
    If the egg was cast by P1 but P2 now controls the site,
    P2 (the site owner) should gain the life — not P1 (the card owner).
    """
    state = _make_bare_state()
    state.p1_avatar.life = 10
    state.p2_avatar.life = 10
    state.active_player = "p1"

    # Egg owned by p1 but sitting on a p2-controlled site
    egg = _load_card("Angel's Egg", "p1", "egg_1")
    _place_artifact_on_surface(state, egg, Position(0, 0), site_owner="p2")

    state, logs = trigger_on_end_of_turn(state, "p1")

    assert state.p1_avatar.life == 10, "P1 (card owner) should NOT gain life"
    assert state.p2_avatar.life == 11, "P2 (site owner) SHOULD gain life"


# ---------------------------------------------------------------------------
# Devil's Egg — fires at end of each turn, site controller loses life
# ---------------------------------------------------------------------------

def test_devils_egg_fires_at_end_of_p1_turn():
    """Devil's Egg on a P1 site deals 1 life loss to P1 at end of P1's turn."""
    state = _make_bare_state()
    state.p1_avatar.life = 15
    state.active_player = "p1"

    egg = _load_card("Devil's Egg", "p1", "egg_1")
    _place_artifact_on_surface(state, egg, Position(0, 0), "p1")

    state, logs = trigger_on_end_of_turn(state, "p1")

    assert state.p1_avatar.life == 14
    assert any("Devil's Egg" in log for log in logs)


def test_devils_egg_fires_at_end_of_p2_turn():
    """Devil's Egg on a P1 site ALSO costs P1 1 life at end of P2's turn."""
    state = _make_bare_state()
    state.p1_avatar.life = 15
    state.active_player = "p2"

    egg = _load_card("Devil's Egg", "p1", "egg_1")
    _place_artifact_on_surface(state, egg, Position(0, 0), "p1")

    state, logs = trigger_on_end_of_turn(state, "p2")

    assert state.p1_avatar.life == 14
    assert any("Devil's Egg" in log for log in logs)


def test_devils_egg_controller_is_site_owner():
    """Devil's Egg on a P2 site harms P2 (site controller), not P1 (card owner)."""
    state = _make_bare_state()
    state.p1_avatar.life = 10
    state.p2_avatar.life = 10
    state.active_player = "p1"

    egg = _load_card("Devil's Egg", "p1", "egg_1")
    _place_artifact_on_surface(state, egg, Position(0, 0), site_owner="p2")

    state, logs = trigger_on_end_of_turn(state, "p1")

    assert state.p1_avatar.life == 10, "P1 (card owner) should NOT lose life"
    assert state.p2_avatar.life == 9, "P2 (site owner) SHOULD lose life"


# ---------------------------------------------------------------------------
# Both eggs accumulate correctly over multiple turns
# ---------------------------------------------------------------------------

def test_angels_egg_accumulates_over_two_turns():
    """Two end-of-turn triggers → P1 gains 2 total."""
    state = _make_bare_state()
    state.p1_avatar.life = 10
    egg = _load_card("Angel's Egg", "p1", "egg_1")
    _place_artifact_on_surface(state, egg, Position(0, 0), "p1")

    state, _ = trigger_on_end_of_turn(state, "p1")  # P1's turn ends
    state, _ = trigger_on_end_of_turn(state, "p2")  # P2's turn ends

    assert state.p1_avatar.life == 12


def test_minion_and_egg_triggers_coexist():
    """Angel's Egg and a minion with on_end_of_turn both fire correctly."""
    from implemented_cards_loader import _convert_card_data_to_instance, load_implemented_cards

    state = _make_bare_state()
    state.p1_avatar.life = 10

    # Place Angel's Egg on P1 site
    egg = _load_card("Angel's Egg", "p1", "egg_1")
    _place_artifact_on_surface(state, egg, Position(0, 0), "p1")

    # Also place Redbreast Robin (on_end_of_turn: deal 1 damage to each other unit here)
    robin_data = next(c for c in load_implemented_cards()["cards"] if c["name"] == "Redbreast Robin")
    robin = _convert_card_data_to_instance(robin_data, "p1", "robin_1")
    sq = state.board.get_square(Position(0, 0))
    sq.units_on_surface.append(robin.instance_id)
    state.register_card(robin)

    state, logs = trigger_on_end_of_turn(state, "p1")

    # Egg fires (gain 1 life) + Robin fires (no other units on square → 0 damage)
    assert state.p1_avatar.life == 11
    trigger_names = [log for log in logs if "trigger" in log]
    assert any("Angel's Egg" in t for t in trigger_names)
    assert any("Redbreast Robin" in t for t in trigger_names)

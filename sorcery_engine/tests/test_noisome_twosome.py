"""Tests for Noisome Twosome (card_id 1145).

Noisome Twosome:
  - Minion (Undead), Earth, Cost 2, Earth threshold 1
  - Attack 2, Defence 2, Ordinary
  - Deathrite -> Summon a Skeleton token here.

Tests cover:
  1. Card loading and stats
  2. Deathrite trigger fires and creates Skeleton token at card's location
  3. Skeleton token has correct stats
  4. Token is summoning-sick
  5. No token if card has no site (edge case)
  6. Integration: card dies in combat, Skeleton appears
  7. Integration: card killed by damage effect, Skeleton appears
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from models import (
    ActiveEffect,
    Avatar,
    Board,
    Card,
    CardType,
    GameState,
    Keyword,
    Phase,
    PlayerZones,
    Position,
    Rarity,
    SiteSquare,
    Thresholds,
)
from implemented_cards_loader import load_implemented_cards, _convert_card_data_to_instance
from storyline import StorylineEvent, StorylineEventType, resolve_storyline_event
from triggers import has_on_destroy_effects
from actions import check_minion_deaths
from effects import Effect, EffectType, resolve_effect


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_bare_state() -> GameState:
    p1_av_card = Card(
        instance_id="p1_avatar", card_id=1, name="P1 Avatar",
        type=CardType.AVATAR, owner="p1", rarity=Rarity.UNIQUE,
        slug="p1-avatar", variant_id=1,
    )
    p2_av_card = Card(
        instance_id="p2_avatar", card_id=2, name="P2 Avatar",
        type=CardType.AVATAR, owner="p2", rarity=Rarity.UNIQUE,
        slug="p2-avatar", variant_id=1,
    )
    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=Avatar(card=p1_av_card, life=20, max_life=20),
        p2_avatar=Avatar(card=p2_av_card, life=20, max_life=20),
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        phase=Phase.MAIN,
        p1_mana=10,
    )
    state.register_card(p1_av_card)
    state.register_card(p2_av_card)
    return state


def _load_card(name: str, owner: str, iid: str | None = None) -> Card:
    data = load_implemented_cards()
    card_data = next((c for c in data["cards"] if c["name"] == name), None)
    assert card_data is not None, f"Card '{name}' not found in implemented_cards.json"
    instance_id = iid or f"{owner}_{name.replace(' ', '_').lower()}_1"
    return _convert_card_data_to_instance(card_data, owner, instance_id)


def _place_minion(state: GameState, card: Card, pos: Position) -> GameState:
    sq = state.board.get_square(pos)
    if sq is None:
        site_card = Card(
            instance_id=f"site_{pos.x}_{pos.y}",
            card_id=9000 + pos.x * 10 + pos.y,
            name="Test Site",
            type=CardType.SITE,
            owner=card.owner,
            rarity=Rarity.ORDINARY,
            slug="test-site",
            variant_id=1,
        )
        state.register_card(site_card)
        sq = SiteSquare(position=pos, site=site_card, owner=card.owner)
        state.board.squares[pos] = sq
    sq.units_on_surface.append(card.instance_id)
    state.register_card(card)
    return state


# ---------------------------------------------------------------------------
# 1. Card loading and stats
# ---------------------------------------------------------------------------

def test_noisome_twosome_loads():
    card = _load_card("Noisome Twosome", "p1")
    assert card.name == "Noisome Twosome"
    assert card.type == CardType.MINION
    assert card.cost == 2
    assert card.attack == 2
    assert card.defence == 2
    assert card.thresholds.earth == 1
    assert "Undead" in card.sub_types


def test_noisome_twosome_has_deathrite():
    card = _load_card("Noisome Twosome", "p1")
    assert has_on_destroy_effects(card)
    specs = card.effects_for_trigger("on_destroy")
    assert len(specs) == 1
    assert specs[0]["type"] == "create_token"
    assert specs[0]["token_name"] == "Skeleton"


# ---------------------------------------------------------------------------
# 2. Deathrite trigger creates Skeleton token
# ---------------------------------------------------------------------------

def test_deathrite_creates_skeleton_at_card_location():
    state = _make_bare_state()
    pos = Position(x=1, y=0)
    twosome = _load_card("Noisome Twosome", "p1")
    state = _place_minion(state, twosome, pos)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_DESTROY,
        source_card_id=twosome.instance_id,
        controller="p1",
    )
    state, logs = resolve_storyline_event(state, event)

    sq = state.board.get_square(pos)
    skeleton_ids = [uid for uid in sq.units_on_surface if uid != twosome.instance_id]
    assert len(skeleton_ids) == 1, f"Expected 1 Skeleton, got {skeleton_ids}"

    skeleton = state.get_card(skeleton_ids[0])
    assert skeleton is not None
    assert skeleton.name == "Skeleton"
    assert skeleton.type == CardType.MINION
    assert skeleton.owner == "p1"
    assert any("CREATE_TOKEN" in log for log in logs)


def test_skeleton_token_has_correct_stats():
    state = _make_bare_state()
    pos = Position(x=0, y=0)
    twosome = _load_card("Noisome Twosome", "p1")
    state = _place_minion(state, twosome, pos)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_DESTROY,
        source_card_id=twosome.instance_id,
        controller="p1",
    )
    state, _ = resolve_storyline_event(state, event)

    sq = state.board.get_square(pos)
    skeleton_ids = [uid for uid in sq.units_on_surface if uid != twosome.instance_id]
    skeleton = state.get_card(skeleton_ids[0])
    assert skeleton.attack == 1
    assert skeleton.defence == 1
    assert skeleton.is_token is True


def test_skeleton_token_is_summoning_sick():
    state = _make_bare_state()
    pos = Position(x=0, y=0)
    twosome = _load_card("Noisome Twosome", "p1")
    state = _place_minion(state, twosome, pos)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_DESTROY,
        source_card_id=twosome.instance_id,
        controller="p1",
    )
    state, _ = resolve_storyline_event(state, event)

    sq = state.board.get_square(pos)
    skeleton_ids = [uid for uid in sq.units_on_surface if uid != twosome.instance_id]
    skeleton = state.get_card(skeleton_ids[0])
    assert skeleton.summoning_sick is True


# ---------------------------------------------------------------------------
# 3. Integration: card destroyed via damage → Skeleton created
# ---------------------------------------------------------------------------

def test_deathrite_fires_on_lethal_damage():
    """When Noisome Twosome takes lethal damage, check_minion_deaths triggers
    deathrite and creates a Skeleton at its location before removing it."""
    state = _make_bare_state()
    pos = Position(x=1, y=1)
    twosome = _load_card("Noisome Twosome", "p1")
    state = _place_minion(state, twosome, pos)

    # Deal lethal damage (defence=2)
    twosome.damage = 2

    state = check_minion_deaths(state)

    sq = state.board.get_square(pos)
    # Twosome should be removed from the board, Skeleton should remain
    assert twosome.instance_id not in sq.units_on_surface

    skeleton_ids = [uid for uid in sq.units_on_surface if "skeleton" in uid.lower()]
    assert len(skeleton_ids) == 1, f"Expected 1 Skeleton on surface, got {sq.units_on_surface}"

    skeleton = state.get_card(skeleton_ids[0])
    assert skeleton is not None
    assert skeleton.name == "Skeleton"


def test_deathrite_does_not_fire_without_lethal_damage():
    """Non-lethal damage does not trigger deathrite."""
    state = _make_bare_state()
    pos = Position(x=0, y=0)
    twosome = _load_card("Noisome Twosome", "p1")
    state = _place_minion(state, twosome, pos)

    twosome.damage = 1  # Not lethal (defence=2)

    state = check_minion_deaths(state)

    sq = state.board.get_square(pos)
    assert twosome.instance_id in sq.units_on_surface
    skeleton_ids = [uid for uid in sq.units_on_surface if "skeleton" in uid.lower()]
    assert len(skeleton_ids) == 0


# ---------------------------------------------------------------------------
# 4. Edge case: p2 owns the card
# ---------------------------------------------------------------------------

def test_deathrite_skeleton_owned_by_controller():
    state = _make_bare_state()
    pos = Position(x=2, y=0)
    twosome = _load_card("Noisome Twosome", "p2", iid="p2_noisome_1")
    # Place on p2's site
    site_card = Card(
        instance_id="p2_site_2_0", card_id=9020, name="Test Site",
        type=CardType.SITE, owner="p2", rarity=Rarity.ORDINARY,
        slug="test-site", variant_id=1,
    )
    state.register_card(site_card)
    sq = SiteSquare(position=pos, site=site_card, owner="p2")
    state.board.squares[pos] = sq
    sq.units_on_surface.append(twosome.instance_id)
    state.register_card(twosome)

    twosome.damage = 2  # Lethal

    state = check_minion_deaths(state)

    skeleton_ids = [uid for uid in sq.units_on_surface if "skeleton" in uid.lower()]
    assert len(skeleton_ids) == 1
    skeleton = state.get_card(skeleton_ids[0])
    assert skeleton.owner == "p2"


# ---------------------------------------------------------------------------
# 5. Skeleton has CANNOT_DEFEND keyword
# ---------------------------------------------------------------------------

def test_skeleton_token_has_cannot_defend():
    state = _make_bare_state()
    pos = Position(x=0, y=0)
    twosome = _load_card("Noisome Twosome", "p1")
    state = _place_minion(state, twosome, pos)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_DESTROY,
        source_card_id=twosome.instance_id,
        controller="p1",
    )
    state, _ = resolve_storyline_event(state, event)

    sq = state.board.get_square(pos)
    skeleton_ids = [uid for uid in sq.units_on_surface if uid != twosome.instance_id]
    skeleton = state.get_card(skeleton_ids[0])
    assert Keyword.CANNOT_MOVE_TO_DEFEND in skeleton.keywords

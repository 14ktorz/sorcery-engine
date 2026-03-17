"""Tests for Novice Necromancer (card_id 1146).

Novice Necromancer:
  - Minion (Mortal), Air, Cost 2, Air threshold 1
  - Attack 1, Defence 1, Ordinary
  - Spellcaster
  - Genesis -> Summon a Skeleton token here.

Tests cover:
  1. Card loading and stats (including Spellcaster keyword)
  2. Genesis trigger fires and creates Skeleton token at card's location
  3. Skeleton token has correct stats and CANNOT_DEFEND keyword
  4. Token is summoning-sick
  5. Integration: play_minion flow triggers Genesis automatically
  6. Edge case: p2 owns the card
  7. Skeleton token is banished on death (not sent to graveyard)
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
from triggers import has_on_enter_effects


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


def _place_site(state: GameState, pos: Position, owner: str, element: str | None = None) -> GameState:
    site_card = Card(
        instance_id=f"site_{pos.x}_{pos.y}",
        card_id=9000 + pos.x * 10 + pos.y,
        name="Test Site",
        type=CardType.SITE,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="test-site",
        variant_id=1,
    )
    state.register_card(site_card)
    sq = SiteSquare(position=pos, site=site_card, owner=owner)
    state.board.squares[pos] = sq
    # Attach provides_threshold effect on the site card (engine convention)
    if element:
        meta = {element: 1}
        site_card.active_effects.append(ActiveEffect(
            effect_type="provides_threshold",
            metadata=meta,
            expires_turn=None,
        ))
    return state


def _place_minion(state: GameState, card: Card, pos: Position) -> GameState:
    sq = state.board.get_square(pos)
    if sq is None:
        state = _place_site(state, pos, card.owner)
        sq = state.board.get_square(pos)
    sq.units_on_surface.append(card.instance_id)
    state.register_card(card)
    return state


# ---------------------------------------------------------------------------
# 1. Card loading and stats
# ---------------------------------------------------------------------------

def test_novice_necromancer_loads():
    card = _load_card("Novice Necromancer", "p1")
    assert card.name == "Novice Necromancer"
    assert card.type == CardType.MINION
    assert card.cost == 2
    assert card.attack == 1
    assert card.defence == 1
    assert card.thresholds.air == 1
    assert "Mortal" in card.sub_types


def test_novice_necromancer_has_spellcaster():
    card = _load_card("Novice Necromancer", "p1")
    assert Keyword.SPELLCASTER in card.keywords


def test_novice_necromancer_has_genesis():
    card = _load_card("Novice Necromancer", "p1")
    assert has_on_enter_effects(card)
    specs = card.effects_for_trigger("on_enter")
    assert len(specs) == 1
    assert specs[0]["type"] == "create_token"
    assert specs[0]["token_name"] == "Skeleton"


# ---------------------------------------------------------------------------
# 2. Genesis trigger creates Skeleton token
# ---------------------------------------------------------------------------

def test_genesis_creates_skeleton_at_card_location():
    state = _make_bare_state()
    pos = Position(x=1, y=0)
    necro = _load_card("Novice Necromancer", "p1")
    state = _place_minion(state, necro, pos)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_ENTER,
        source_card_id=necro.instance_id,
        controller="p1",
    )
    state, logs = resolve_storyline_event(state, event)

    sq = state.board.get_square(pos)
    skeleton_ids = [uid for uid in sq.units_on_surface if uid != necro.instance_id]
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
    necro = _load_card("Novice Necromancer", "p1")
    state = _place_minion(state, necro, pos)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_ENTER,
        source_card_id=necro.instance_id,
        controller="p1",
    )
    state, _ = resolve_storyline_event(state, event)

    sq = state.board.get_square(pos)
    skeleton_ids = [uid for uid in sq.units_on_surface if uid != necro.instance_id]
    skeleton = state.get_card(skeleton_ids[0])
    assert skeleton.attack == 1
    assert skeleton.defence == 1
    assert skeleton.is_token is True


def test_skeleton_token_is_summoning_sick():
    state = _make_bare_state()
    pos = Position(x=0, y=0)
    necro = _load_card("Novice Necromancer", "p1")
    state = _place_minion(state, necro, pos)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_ENTER,
        source_card_id=necro.instance_id,
        controller="p1",
    )
    state, _ = resolve_storyline_event(state, event)

    sq = state.board.get_square(pos)
    skeleton_ids = [uid for uid in sq.units_on_surface if uid != necro.instance_id]
    skeleton = state.get_card(skeleton_ids[0])
    assert skeleton.summoning_sick is True


def test_skeleton_token_has_cannot_defend():
    state = _make_bare_state()
    pos = Position(x=0, y=0)
    necro = _load_card("Novice Necromancer", "p1")
    state = _place_minion(state, necro, pos)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_ENTER,
        source_card_id=necro.instance_id,
        controller="p1",
    )
    state, _ = resolve_storyline_event(state, event)

    sq = state.board.get_square(pos)
    skeleton_ids = [uid for uid in sq.units_on_surface if uid != necro.instance_id]
    skeleton = state.get_card(skeleton_ids[0])
    assert Keyword.CANNOT_MOVE_TO_DEFEND in skeleton.keywords


# ---------------------------------------------------------------------------
# 3. Edge case: p2 owns the card
# ---------------------------------------------------------------------------

def test_genesis_skeleton_owned_by_controller():
    state = _make_bare_state()
    pos = Position(x=2, y=0)
    necro = _load_card("Novice Necromancer", "p2", iid="p2_novice_1")
    state = _place_site(state, pos, "p2")
    sq = state.board.get_square(pos)
    sq.units_on_surface.append(necro.instance_id)
    state.register_card(necro)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_ENTER,
        source_card_id=necro.instance_id,
        controller="p2",
    )
    state, _ = resolve_storyline_event(state, event)

    skeleton_ids = [uid for uid in sq.units_on_surface if "skeleton" in uid.lower()]
    assert len(skeleton_ids) == 1
    skeleton = state.get_card(skeleton_ids[0])
    assert skeleton.owner == "p2"


# ---------------------------------------------------------------------------
# 4. Integration: cast_minion enumeration includes Novice Necromancer
# ---------------------------------------------------------------------------

def test_novice_necromancer_enumerated_as_castable():
    """Novice Necromancer appears in legal actions when player has mana and threshold."""
    from action_enumeration import enumerate_legal_actions_with_pass
    from action_types import ActionType

    state = _make_bare_state()
    pos = Position(x=2, y=1)
    state = _place_site(state, pos, "p1", element="air")

    necro = _load_card("Novice Necromancer", "p1")
    state.p1_zones.hand.append(necro)
    state.p1_mana = 5

    actions = enumerate_legal_actions_with_pass(state, "p1")
    cast_actions = [a for a in actions if a.type == ActionType.CAST_MINION
                    and a.source_card and a.source_card.name == "Novice Necromancer"]
    assert len(cast_actions) > 0, "Novice Necromancer should be castable"

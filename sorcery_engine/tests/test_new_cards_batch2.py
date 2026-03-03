"""
Tests for the 7 new cards added in batch 2:
  1107 - Broomstick Witch  (Airborne, Spellcaster)
  1108 - Flaming Skull     (Airborne, Fire Spellcaster)
  1109 - Sea Witch         (Spellcaster, Submerge)
  1110 - Muddy Pigs        (Deathrite → Gain 3 life)
  1111 - Kettletop Leprechaun (Deathrite → Draw a site)
  1112 - Ignited           (Charge + Dies at end of turn)
  1113 - Infernal Legion   (End of turn: deal 3 damage to each adjacent unit)
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import pytest

from models import (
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
)
from implemented_cards_loader import load_implemented_cards, _convert_card_data_to_instance
from storyline import StorylineEvent, StorylineEventType, resolve_storyline_event
from combat import deal_damage_to_card
from decision_engine import resolve_state_based_effects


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
    """Put a minion on the board at a surface square (creates square if needed)."""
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
# 1. Broomstick Witch — Airborne + Spellcaster
# ---------------------------------------------------------------------------

def test_broomstick_witch_has_airborne_and_spellcaster():
    card = _load_card("Broomstick Witch", "p1")
    assert Keyword.AIRBORNE in card.keywords
    assert Keyword.SPELLCASTER in card.keywords
    assert card.cost == 2
    assert card.attack == 2
    assert card.defence == 2


# ---------------------------------------------------------------------------
# 2. Flaming Skull — Airborne + Spellcaster (fire)
# ---------------------------------------------------------------------------

def test_flaming_skull_has_airborne_and_fire_spellcaster():
    card = _load_card("Flaming Skull", "p1")
    assert Keyword.AIRBORNE in card.keywords
    assert Keyword.FIRE_SPELLCASTER in card.keywords
    assert Keyword.SPELLCASTER not in card.keywords  # element-restricted, not generic
    assert card.cost == 2
    assert card.thresholds.fire == 1


# ---------------------------------------------------------------------------
# 3. Sea Witch — Spellcaster + Submerge
# ---------------------------------------------------------------------------

def test_sea_witch_has_spellcaster_and_submerge():
    card = _load_card("Sea Witch", "p1")
    assert Keyword.SPELLCASTER in card.keywords
    assert Keyword.SUBMERGE in card.keywords
    assert card.cost == 2
    assert card.thresholds.water == 1


# ---------------------------------------------------------------------------
# 4. Muddy Pigs — Deathrite → Gain 3 life
# ---------------------------------------------------------------------------

def test_muddy_pigs_deathrite_heals_controller():
    state = _make_bare_state()
    state.p1_avatar.life = 10
    pigs = _load_card("Muddy Pigs", "p1")
    state.register_card(pigs)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_DESTROY,
        source_card_id=pigs.instance_id,
        controller="p1",
    )
    new_state, logs = resolve_storyline_event(state, event)

    assert new_state.p1_avatar.life == 13
    assert any("gain_life" in log or "on_destroy trigger" in log for log in logs)


def test_muddy_pigs_does_not_exceed_max_life():
    state = _make_bare_state()
    state.p1_avatar.life = 19
    state.p1_avatar.max_life = 20
    pigs = _load_card("Muddy Pigs", "p1")
    state.register_card(pigs)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_DESTROY,
        source_card_id=pigs.instance_id,
        controller="p1",
    )
    resolve_storyline_event(state, event)
    assert state.p1_avatar.life == 20  # capped at max


# ---------------------------------------------------------------------------
# 5. Kettletop Leprechaun — Deathrite → Draw a site
# ---------------------------------------------------------------------------

def test_kettletop_leprechaun_deathrite_draws_site():
    state = _make_bare_state()
    lepr = _load_card("Kettletop Leprechaun", "p1")
    state.register_card(lepr)

    # Give p1 a site card in atlas
    site_card = Card(
        instance_id="atlas_site_1", card_id=1003, name="Fertile Earth",
        type=CardType.SITE, owner="p1", rarity=Rarity.ORDINARY,
        slug="fertile-earth", variant_id=1,
    )
    state.p1_zones.atlas.append(site_card)

    hand_before = len(state.p1_zones.hand)
    atlas_before = len(state.p1_zones.atlas)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_DESTROY,
        source_card_id=lepr.instance_id,
        controller="p1",
    )
    new_state, logs = resolve_storyline_event(state, event)

    assert len(new_state.p1_zones.hand) == hand_before + 1
    assert len(new_state.p1_zones.atlas) == atlas_before - 1


def test_kettletop_leprechaun_no_crash_when_atlas_empty():
    state = _make_bare_state()
    lepr = _load_card("Kettletop Leprechaun", "p1")
    state.register_card(lepr)
    # Atlas is empty — should not crash

    event = StorylineEvent(
        event_type=StorylineEventType.ON_DESTROY,
        source_card_id=lepr.instance_id,
        controller="p1",
    )
    new_state, logs = resolve_storyline_event(state, event)
    assert len(new_state.p1_zones.hand) == 0


# ---------------------------------------------------------------------------
# 6. Ignited — Charge (Summoning Sickness removed on enter) + dies at end of turn
# ---------------------------------------------------------------------------

def test_ignited_has_charge_on_enter():
    state = _make_bare_state()
    ignited = _load_card("Ignited", "p1")
    # Simulate summoning sickness (normally set when cast)
    ignited.summoning_sick = True
    state.register_card(ignited)

    event = StorylineEvent(
        event_type=StorylineEventType.ON_ENTER,
        source_card_id=ignited.instance_id,
        controller="p1",
    )
    resolve_storyline_event(state, event)
    assert not ignited.summoning_sick


def test_ignited_dies_at_end_of_turn():
    state = _make_bare_state()
    ignited = _load_card("Ignited", "p1")
    pos = Position(x=0, y=0)
    state = _place_minion(state, ignited, pos)

    # Verify it's on the board
    sq = state.board.get_square(pos)
    assert ignited.instance_id in sq.units_on_surface

    event = StorylineEvent(
        event_type=StorylineEventType.ON_END_OF_TURN,
        source_card_id=ignited.instance_id,
        controller="p1",
    )
    new_state, logs = resolve_storyline_event(state, event)

    # Ignited should now be in graveyard
    assert any(c.instance_id == ignited.instance_id for c in new_state.p1_zones.graveyard)
    # And removed from the board
    sq = new_state.board.get_square(pos)
    assert ignited.instance_id not in sq.units_on_surface


# ---------------------------------------------------------------------------
# 7. Infernal Legion — End of turn: deal 3 damage to each adjacent unit
# ---------------------------------------------------------------------------

def test_infernal_legion_eot_damages_nearby_enemies():
    state = _make_bare_state()
    legion = _load_card("Infernal Legion", "p1")
    pos_legion = Position(x=1, y=0)
    state = _place_minion(state, legion, pos_legion)

    # Place an enemy at an adjacent position
    enemy = Card(
        instance_id="p2_enemy_1", card_id=9999, name="Enemy",
        type=CardType.MINION, owner="p2", rarity=Rarity.ORDINARY,
        slug="enemy", variant_id=1, attack=2, defence=5,
    )
    pos_enemy = Position(x=1, y=1)  # adjacent
    state = _place_minion(state, enemy, pos_enemy)
    enemy.damage = 0

    event = StorylineEvent(
        event_type=StorylineEventType.ON_END_OF_TURN,
        source_card_id=legion.instance_id,
        controller="p1",
    )
    new_state, logs = resolve_storyline_event(state, event)

    assert enemy.damage == 3


def test_infernal_legion_eot_does_not_damage_self():
    state = _make_bare_state()
    legion = _load_card("Infernal Legion", "p1")
    pos_legion = Position(x=1, y=0)
    state = _place_minion(state, legion, pos_legion)
    legion.damage = 0

    event = StorylineEvent(
        event_type=StorylineEventType.ON_END_OF_TURN,
        source_card_id=legion.instance_id,
        controller="p1",
    )
    resolve_storyline_event(state, event)

    assert legion.damage == 0  # exclude_self=True


def test_infernal_legion_eot_does_not_damage_non_adjacent():
    state = _make_bare_state()
    legion = _load_card("Infernal Legion", "p1")
    pos_legion = Position(x=0, y=0)
    state = _place_minion(state, legion, pos_legion)

    distant_enemy = Card(
        instance_id="p2_distant_1", card_id=9998, name="Distant Enemy",
        type=CardType.MINION, owner="p2", rarity=Rarity.ORDINARY,
        slug="distant-enemy", variant_id=1, attack=2, defence=5,
    )
    pos_far = Position(x=3, y=3)  # not adjacent
    state = _place_minion(state, distant_enemy, pos_far)
    distant_enemy.damage = 0

    event = StorylineEvent(
        event_type=StorylineEventType.ON_END_OF_TURN,
        source_card_id=legion.instance_id,
        controller="p1",
    )
    resolve_storyline_event(state, event)

    assert distant_enemy.damage == 0

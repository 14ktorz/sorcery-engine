"""Tests for the token system and Four Fat Frogs spell."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import pytest
from models import (
    Card, CardType, GameState, Keyword, Phase, Position, Rarity,
    Region, SiteSquare, Thresholds, ActiveEffect, Location,
)
from effects import Effect, EffectType, resolve_effect, execute_effect_specs
from implemented_cards_loader import create_token_card, create_implemented_deck
from setup import create_initial_game_state
from action_enumeration import enumerate_legal_actions
from magic_spells import get_valid_spell_target_sites
from location_helpers import get_card_location


# ---------------------------------------------------------------------------
# Helpers (same patterns as other test files)
# ---------------------------------------------------------------------------

def _create_test_avatar(owner):
    return Card(
        instance_id=f"{owner}_avatar_1", card_id=1, name="Test Avatar",
        type=CardType.AVATAR, owner=owner, rarity=Rarity.UNIQUE,
        slug="test-avatar", variant_id=1, cost=None, attack=3, defence=3,
    )


def _create_test_decks(owner):
    atlas = []
    for i in range(30):
        th = Thresholds(water=1) if i % 2 == 0 else Thresholds(fire=1)
        atlas.append(Card(
            instance_id=f"{owner}_site_{i}", card_id=100 + i, name=f"Site_{i}",
            type=CardType.SITE, owner=owner, rarity=Rarity.ORDINARY,
            slug="test-site", variant_id=100 + i, thresholds=th,
        ))
    spellbook = []
    for i in range(60):
        spellbook.append(Card(
            instance_id=f"{owner}_minion_{i}", card_id=200 + i, name=f"Minion_{i}",
            type=CardType.MINION, owner=owner, rarity=Rarity.ORDINARY,
            slug="test-minion", variant_id=200 + i, cost=2, attack=2, defence=2,
            thresholds=Thresholds(water=1),
        ))
    return atlas, spellbook


def _setup_main_phase_state():
    p1_atlas, p1_spellbook = _create_test_decks("p1")
    p2_atlas, p2_spellbook = _create_test_decks("p2")
    state = create_initial_game_state(
        p1_id="p1", p2_id="p2",
        p1_avatar_card=_create_test_avatar("p1"),
        p2_avatar_card=_create_test_avatar("p2"),
        p1_atlas=p1_atlas, p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
    )
    state.phase = Phase.MAIN
    state.active_player = "p1"
    return state


def _attach_threshold_effect(site: Card) -> None:
    t = site.thresholds
    meta = {k: getattr(t, k) for k in ("air", "earth", "fire", "water") if getattr(t, k, 0) > 0}
    if meta:
        site.active_effects.append(
            ActiveEffect(effect_type="provides_threshold", metadata=meta, expires_turn=None)
        )


def _place_site(state, pos, owner, thresholds=None, idx=99):
    site = Card(
        instance_id=f"{owner}_site_placed_{idx}", card_id=900 + idx,
        name=f"Site_placed_{idx}", type=CardType.SITE, owner=owner,
        rarity=Rarity.ORDINARY, slug="test-site", variant_id=900 + idx,
        thresholds=thresholds or Thresholds(water=1),
    )
    state.all_cards[site.instance_id] = site
    sq = SiteSquare(position=pos, site=site, owner=owner)
    state.board.place_site(pos, sq)
    _attach_threshold_effect(site)
    return site


# ---------------------------------------------------------------------------
# Token creation tests
# ---------------------------------------------------------------------------

class TestTokenCreation:
    def test_create_token_card_frog(self):
        """create_token_card produces a Frog with correct attributes."""
        frog = create_token_card("Frog", "p1", "p1_frog_token_1")
        assert frog.is_token is True
        assert frog.name == "Frog"
        assert frog.type == CardType.MINION
        assert frog.owner == "p1"
        assert frog.attack == 0
        assert frog.defence == 1
        assert frog.cost == 0
        assert Keyword.SUBMERGE in frog.keywords

    def test_create_token_unknown_name_raises(self):
        with pytest.raises(ValueError, match="No token template"):
            create_token_card("Nonexistent", "p1", "p1_bad_1")

    def test_token_not_in_deck(self):
        """Tokens should not appear in decks built by create_implemented_deck."""
        _, _, atlas, spellbook = create_implemented_deck("water", "p1", seed=42)
        all_cards = atlas + spellbook
        assert not any(c.is_token for c in all_cards), "Tokens should not be in decks"
        assert not any(c.name == "Frog" for c in all_cards), "Frog token should not be in deck"


# ---------------------------------------------------------------------------
# CREATE_TOKEN effect tests
# ---------------------------------------------------------------------------

class TestCreateTokenEffect:
    def test_create_token_effect_places_tokens(self):
        """CREATE_TOKEN effect creates tokens on the target site."""
        state = _setup_main_phase_state()
        pos = Position(2, 1)
        _place_site(state, pos, "p1", Thresholds(water=1))

        effect = Effect(
            effect_type=EffectType.CREATE_TOKEN,
            count=4,
            target_position=pos,
            metadata={"token_name": "Frog"},
        )
        state, logs = resolve_effect(state, effect, "p1")

        square = state.board.get_square(pos)
        frog_ids = [uid for uid in square.units_on_surface if "frog" in uid]
        assert len(frog_ids) == 4, f"Expected 4 frogs, got {len(frog_ids)}: {frog_ids}"

        # Verify each token is properly set up
        for fid in frog_ids:
            card = state.get_card(fid)
            assert card is not None
            assert card.is_token is True
            assert card.name == "Frog"
            assert card.owner == "p1"
            assert card.summoning_sick is True
            assert card.attack == 0
            assert card.defence == 1
            assert Keyword.SUBMERGE in card.keywords

    def test_create_token_missing_position(self):
        state = _setup_main_phase_state()
        effect = Effect(
            effect_type=EffectType.CREATE_TOKEN,
            count=1,
            metadata={"token_name": "Frog"},
        )
        state, logs = resolve_effect(state, effect, "p1")
        assert any("missing target_position" in l for l in logs)

    def test_create_token_missing_name(self):
        state = _setup_main_phase_state()
        pos = Position(2, 1)
        _place_site(state, pos, "p1")
        effect = Effect(
            effect_type=EffectType.CREATE_TOKEN,
            count=1,
            target_position=pos,
            metadata={},
        )
        state, logs = resolve_effect(state, effect, "p1")
        assert any("missing token_name" in l for l in logs)


# ---------------------------------------------------------------------------
# Token destruction (banish) tests
# ---------------------------------------------------------------------------

class TestTokenBanish:
    def test_destroyed_token_is_banished(self):
        """When a token is destroyed, it's removed from game, not sent to graveyard."""
        state = _setup_main_phase_state()
        pos = Position(2, 1)
        _place_site(state, pos, "p1", Thresholds(water=1))

        # Create a token
        effect = Effect(
            effect_type=EffectType.CREATE_TOKEN,
            count=1,
            target_position=pos,
            metadata={"token_name": "Frog"},
        )
        state, _ = resolve_effect(state, effect, "p1")

        square = state.board.get_square(pos)
        frog_id = [uid for uid in square.units_on_surface if "frog" in uid][0]
        assert state.get_card(frog_id) is not None

        # Destroy the token
        destroy = Effect(
            effect_type=EffectType.DESTROY_CARD,
            target_card_id=frog_id,
        )
        state, logs = resolve_effect(state, destroy, "p1")

        # Token should be banished: not in graveyard, not in all_cards
        assert state.get_card(frog_id) is None, "Token should be removed from all_cards"
        assert frog_id not in square.units_on_surface, "Token should be removed from board"
        p1_grave_ids = [c.instance_id for c in state.p1_zones.graveyard]
        assert frog_id not in p1_grave_ids, "Token should NOT be in graveyard"
        assert any("banished" in l for l in logs)

    def test_normal_card_still_goes_to_graveyard(self):
        """Non-token cards should still go to graveyard on destroy."""
        state = _setup_main_phase_state()
        pos = Position(2, 1)
        _place_site(state, pos, "p1", Thresholds(fire=1))

        minion = Card(
            instance_id="p1_test_minion_99", card_id=999, name="Test Minion",
            type=CardType.MINION, owner="p1", rarity=Rarity.ORDINARY,
            slug="test", variant_id=999, cost=1, attack=2, defence=2,
        )
        state.register_card(minion)
        square = state.board.get_square(pos)
        square.units_on_surface.append(minion.instance_id)

        destroy = Effect(
            effect_type=EffectType.DESTROY_CARD,
            target_card_id=minion.instance_id,
        )
        state, logs = resolve_effect(state, destroy, "p1")

        p1_grave_ids = [c.instance_id for c in state.p1_zones.graveyard]
        assert minion.instance_id in p1_grave_ids, "Normal minion should be in graveyard"
        assert any("graveyard" in l for l in logs)


# ---------------------------------------------------------------------------
# Site targeting tests
# ---------------------------------------------------------------------------

class TestSiteTargeting:
    def test_allied_site_targeting(self):
        """get_valid_spell_target_sites returns only allied sites."""
        state = _setup_main_phase_state()
        p1_pos = Position(2, 1)
        p2_pos = Position(2, 3)
        _place_site(state, p1_pos, "p1", Thresholds(water=2), idx=1)
        _place_site(state, p2_pos, "p2", Thresholds(water=2), idx=2)

        spell = Card(
            instance_id="p1_magic_test", card_id=500, name="Test Spell",
            type=CardType.MAGIC, owner="p1", rarity=Rarity.ORDINARY,
            slug="test-spell", variant_id=500, cost=4,
            thresholds=Thresholds(water=2),
            targeting_info={"requires_target": True, "target_type": "site", "target_filter": "allied"},
        )

        avatar_id = state.p1_avatar.card.instance_id
        positions = get_valid_spell_target_sites(state, spell, "p1", caster_id=avatar_id)
        assert p1_pos in positions, "Allied site should be valid target"
        assert p2_pos not in positions, "Enemy site should NOT be valid target"


# ---------------------------------------------------------------------------
# Four Fat Frogs integration test
# ---------------------------------------------------------------------------

class TestFourFatFrogs:
    def test_four_fat_frogs_full_cast(self):
        """Cast Four Fat Frogs and verify 4 frog tokens appear on the target site."""
        state = _setup_main_phase_state()

        # Place water sites for threshold
        for i in range(3):
            _place_site(state, Position(i, 0), "p1", Thresholds(water=1), idx=10 + i)

        target_pos = Position(2, 1)
        _place_site(state, target_pos, "p1", Thresholds(water=1), idx=20)

        # Give p1 enough mana
        state.set_active_mana(10)

        # Load Four Fat Frogs from implemented_cards.json
        from implemented_cards_loader import load_implemented_cards, _convert_card_data_to_instance
        data = load_implemented_cards()
        fff_data = next(c for c in data["cards"] if c["name"] == "Four Fat Frogs")
        fff_card = _convert_card_data_to_instance(fff_data, "p1", "p1_magic_fff_1")

        # Add to hand
        state.p1_zones.hand.append(fff_card)
        state.register_card(fff_card)

        # Cast via actions.py
        from actions import cast_magic
        state, result = cast_magic(
            state,
            fff_card,
            "p1",
            target_position=target_pos,
        )
        assert result.valid, f"Cast should succeed: {result.message if hasattr(result, 'message') else result}"

        # Verify 4 frogs on the target site
        square = state.board.get_square(target_pos)
        frog_ids = [uid for uid in square.units_on_surface if "frog" in uid]
        assert len(frog_ids) == 4, f"Expected 4 frogs, got {len(frog_ids)}"

        # Verify spell went to graveyard
        p1_grave_names = [c.name for c in state.p1_zones.graveyard]
        assert "Four Fat Frogs" in p1_grave_names

        # Verify mana was spent
        assert state.get_active_mana() == 6  # 10 - 4 cost

    def test_four_fat_frogs_action_enumeration(self):
        """Four Fat Frogs should appear in legal actions when castable."""
        state = _setup_main_phase_state()

        # Place water sites for threshold
        for i in range(3):
            _place_site(state, Position(i, 0), "p1", Thresholds(water=1), idx=30 + i)

        target_pos = Position(2, 1)
        _place_site(state, target_pos, "p1", Thresholds(water=1), idx=40)

        state.set_active_mana(10)

        from implemented_cards_loader import load_implemented_cards, _convert_card_data_to_instance
        data = load_implemented_cards()
        fff_data = next(c for c in data["cards"] if c["name"] == "Four Fat Frogs")
        fff_card = _convert_card_data_to_instance(fff_data, "p1", "p1_magic_fff_2")

        state.p1_zones.hand.append(fff_card)
        state.register_card(fff_card)

        actions = enumerate_legal_actions(state, "p1")
        fff_actions = [a for a in actions if a.source_card and a.source_card.name == "Four Fat Frogs"]
        assert len(fff_actions) > 0, "Four Fat Frogs should be in legal actions"

        # Each action should target a site position
        for a in fff_actions:
            assert a.target_position is not None, "Should target a site position"
            assert a.target_id is None, "Should not target a card"


# ---------------------------------------------------------------------------
# execute_effect_specs integration for create_token
# ---------------------------------------------------------------------------

class TestEffectSpecsCreateToken:
    def test_create_token_via_effect_specs(self):
        """create_token effect spec is correctly parsed and executed."""
        state = _setup_main_phase_state()
        pos = Position(2, 1)
        _place_site(state, pos, "p1", Thresholds(water=1))

        specs = [
            {"type": "create_token", "token_name": "Frog", "count": 2, "target": "chosen_site"}
        ]
        state, logs = execute_effect_specs(state, specs, "p1", target_position=pos)

        square = state.board.get_square(pos)
        frog_ids = [uid for uid in square.units_on_surface if "frog" in uid]
        assert len(frog_ids) == 2

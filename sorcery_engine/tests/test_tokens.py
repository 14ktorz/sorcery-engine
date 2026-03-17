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
from implemented_cards_loader import (
    create_token_card,
    create_implemented_deck,
    load_implemented_cards,
    _convert_card_data_to_instance,
)
from setup import create_initial_game_state
from action_enumeration import enumerate_legal_actions
from action_types import ActionType
from magic_spells import get_valid_spell_target_sites
from location_helpers import get_card_location
from triggers import check_and_trigger_on_enter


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


class TestOptionalPayManaEffects:
    def test_forge_play_site_enumerates_pay_and_decline(self):
        state = _setup_main_phase_state()
        state.p1_mana = 1

        forge_data = next(c for c in load_implemented_cards()["cards"] if c["name"] == "Forge")
        forge = _convert_card_data_to_instance(forge_data, "p1", "p1_site_forge_enum_1")
        state.p1_zones.hand.append(forge)
        state.register_card(forge)

        actions = enumerate_legal_actions(state, "p1")
        forge_actions = [
            a for a in actions
            if a.type == ActionType.PLAY_SITE
            and a.source_card is not None
            and a.source_card.instance_id == forge.instance_id
        ]
        assert len(forge_actions) > 0

        by_pos: dict[Position, list] = {}
        for action in forge_actions:
            by_pos.setdefault(action.target_position, []).append(action)

        for pos, pos_actions in by_pos.items():
            _ = pos
            choice_values = [
                bool((a.metadata or {}).get("on_enter_optional_choices", {}).get("forge_genesis_lance"))
                for a in pos_actions
            ]
            assert sorted(choice_values) == [False, True]

    def test_forge_play_site_enumerates_only_decline_without_mana(self):
        state = _setup_main_phase_state()
        state.p1_mana = 0

        forge_data = next(c for c in load_implemented_cards()["cards"] if c["name"] == "Forge")
        forge = _convert_card_data_to_instance(forge_data, "p1", "p1_site_forge_enum_2")
        state.p1_zones.hand.append(forge)
        state.register_card(forge)

        actions = enumerate_legal_actions(state, "p1")
        forge_actions = [
            a for a in actions
            if a.type == ActionType.PLAY_SITE
            and a.source_card is not None
            and a.source_card.instance_id == forge.instance_id
        ]
        assert len(forge_actions) > 0
        for action in forge_actions:
            choices = (action.metadata or {}).get("on_enter_optional_choices", {})
            assert choices.get("forge_genesis_lance") is False

    def test_optional_pay_mana_declined_via_context(self):
        state = _setup_main_phase_state()
        pos = Position(2, 1)
        site = _place_site(state, pos, "p1", Thresholds(fire=1), idx=501)
        state.p1_mana = 2

        specs = [
            {
                "id": "forge_genesis_lance",
                "type": "optional_pay_mana",
                "optional": True,
                "mana": 1,
                "effects": [
                    {
                        "type": "create_token",
                        "token_name": "Lance",
                        "target": "self",
                        "carry_to_source": False,
                    }
                ],
            }
        ]

        state, logs = execute_effect_specs(
            state,
            specs,
            "p1",
            source_card_id=site.instance_id,
            effect_context={"optional_choices": {"forge_genesis_lance": False}},
        )

        square = state.board.get_square(pos)
        assert state.p1_mana == 2
        assert len(square.artifacts_on_surface) == 0
        assert any("declined" in entry.lower() for entry in logs)

    def test_optional_pay_mana_insufficient_mana(self):
        state = _setup_main_phase_state()
        pos = Position(2, 1)
        site = _place_site(state, pos, "p1", Thresholds(fire=1), idx=502)
        state.p1_mana = 0

        specs = [
            {
                "id": "forge_genesis_lance",
                "type": "optional_pay_mana",
                "optional": True,
                "mana": 1,
                "effects": [
                    {
                        "type": "create_token",
                        "token_name": "Lance",
                        "target": "self",
                        "carry_to_source": False,
                    }
                ],
            }
        ]

        state, logs = execute_effect_specs(state, specs, "p1", source_card_id=site.instance_id)

        square = state.board.get_square(pos)
        assert state.p1_mana == 0
        assert len(square.artifacts_on_surface) == 0
        assert any("insufficient mana" in entry.lower() for entry in logs)

    def test_forge_on_enter_pays_mana_and_conjures_lance(self):
        state = _setup_main_phase_state()
        pos = Position(2, 1)

        forge_data = next(c for c in load_implemented_cards()["cards"] if c["name"] == "Forge")
        forge = _convert_card_data_to_instance(forge_data, "p1", "p1_site_forge_1")
        state.register_card(forge)
        state.board.place_site(pos, SiteSquare(position=pos, site=forge, owner="p1"))
        state.p1_mana = 1

        state, _ = check_and_trigger_on_enter(state, forge.instance_id, "p1")

        square = state.board.get_square(pos)
        lance_ids = [aid for aid in square.artifacts_on_surface if "lance" in aid]
        assert state.p1_mana == 0
        assert len(lance_ids) == 1
        lance = state.get_card(lance_ids[0])
        assert lance is not None
        assert lance.name == "Lance"
        assert lance.bearer_id is None

    def test_create_token_card_skeleton(self):
        """create_token_card produces a Skeleton with correct attributes."""
        skeleton = create_token_card("Skeleton", "p1", "p1_skeleton_token_1")
        assert skeleton.is_token is True
        assert skeleton.name == "Skeleton"
        assert skeleton.type == CardType.MINION
        assert skeleton.owner == "p1"
        assert skeleton.attack == 1
        assert skeleton.defence == 1
        assert skeleton.cost == 0

    def test_open_grave_play_site_enumerates_pay_and_decline(self):
        """Open Grave genesis creates two action branches: pay mana or decline."""
        state = _setup_main_phase_state()
        state.p1_mana = 1

        og_data = next(c for c in load_implemented_cards()["cards"] if c["name"] == "Open Grave")
        og = _convert_card_data_to_instance(og_data, "p1", "p1_site_open_grave_enum_1")
        state.p1_zones.hand.append(og)
        state.register_card(og)

        actions = enumerate_legal_actions(state, "p1")
        og_actions = [
            a for a in actions
            if a.type == ActionType.PLAY_SITE
            and a.source_card is not None
            and a.source_card.instance_id == og.instance_id
        ]
        assert len(og_actions) > 0

        by_pos: dict[Position, list] = {}
        for action in og_actions:
            by_pos.setdefault(action.target_position, []).append(action)

        for pos, pos_actions in by_pos.items():
            _ = pos
            choice_values = [
                bool((a.metadata or {}).get("on_enter_optional_choices", {}).get("open_grave_genesis_skeleton"))
                for a in pos_actions
            ]
            assert sorted(choice_values) == [False, True]

    def test_open_grave_play_site_enumerates_only_decline_without_mana(self):
        """Open Grave with 0 mana only has the decline option."""
        state = _setup_main_phase_state()
        state.p1_mana = 0

        og_data = next(c for c in load_implemented_cards()["cards"] if c["name"] == "Open Grave")
        og = _convert_card_data_to_instance(og_data, "p1", "p1_site_open_grave_enum_2")
        state.p1_zones.hand.append(og)
        state.register_card(og)

        actions = enumerate_legal_actions(state, "p1")
        og_actions = [
            a for a in actions
            if a.type == ActionType.PLAY_SITE
            and a.source_card is not None
            and a.source_card.instance_id == og.instance_id
        ]
        assert len(og_actions) > 0
        for action in og_actions:
            choices = (action.metadata or {}).get("on_enter_optional_choices", {})
            assert choices.get("open_grave_genesis_skeleton") is False

    def test_open_grave_on_enter_pays_mana_and_summons_skeleton(self):
        """Open Grave genesis pays 1 mana and creates a Skeleton token at its position."""
        state = _setup_main_phase_state()
        pos = Position(2, 1)

        og_data = next(c for c in load_implemented_cards()["cards"] if c["name"] == "Open Grave")
        og = _convert_card_data_to_instance(og_data, "p1", "p1_site_open_grave_1")
        state.register_card(og)
        state.board.place_site(pos, SiteSquare(position=pos, site=og, owner="p1"))
        state.p1_mana = 1

        state, _ = check_and_trigger_on_enter(state, og.instance_id, "p1")

        square = state.board.get_square(pos)
        skeleton_ids = [uid for uid in square.units_on_surface if "skeleton" in uid]
        assert state.p1_mana == 0
        assert len(skeleton_ids) == 1
        skeleton = state.get_card(skeleton_ids[0])
        assert skeleton is not None
        assert skeleton.name == "Skeleton"
        assert skeleton.is_token is True
        assert skeleton.attack == 1
        assert skeleton.defence == 1

    def test_skeleton_has_cannot_move_to_defend_keyword(self):
        """Skeleton token has the CANNOT_MOVE_TO_DEFEND keyword."""
        skeleton = create_token_card("Skeleton", "p1", "p1_skeleton_kw_1")
        assert Keyword.CANNOT_MOVE_TO_DEFEND in skeleton.keywords

    def test_skeleton_cannot_move_to_defend_at_other_site(self):
        """Skeleton at site A cannot move to site B to defend."""
        from defend import can_defend

        state = _setup_main_phase_state()
        pos_a = Position(2, 1)
        pos_b = Position(3, 1)

        _place_site(state, pos_a, "p1", Thresholds())
        _place_site(state, pos_b, "p1", Thresholds())

        skeleton = create_token_card("Skeleton", "p1", "p1_skeleton_def_1")
        skeleton.summoning_sick = False
        state.register_card(skeleton)
        state.board.squares[pos_a].units_on_surface.append(skeleton.instance_id)

        attack_loc = Location(position=pos_b, region=Region.SURFACE)
        result = can_defend(state, skeleton.instance_id, attack_loc, "p1")
        assert not result.valid
        assert "can't move to defend" in result.error.lower()

    def test_open_mausoleum_on_enter_pays_mana_and_summons_skeleton(self):
        """Open Mausoleum genesis pays 1 mana and creates a Skeleton token at its position."""
        state = _setup_main_phase_state()
        pos = Position(2, 1)

        om_data = next(c for c in load_implemented_cards()["cards"] if c["name"] == "Open Mausoleum")
        om = _convert_card_data_to_instance(om_data, "p1", "p1_site_open_mausoleum_1")
        state.register_card(om)
        state.board.place_site(pos, SiteSquare(position=pos, site=om, owner="p1"))
        state.p1_mana = 1

        state, _ = check_and_trigger_on_enter(state, om.instance_id, "p1")

        square = state.board.get_square(pos)
        skeleton_ids = [uid for uid in square.units_on_surface if "skeleton" in uid]
        assert state.p1_mana == 0
        assert len(skeleton_ids) == 1
        skeleton = state.get_card(skeleton_ids[0])
        assert skeleton is not None
        assert skeleton.name == "Skeleton"
        assert skeleton.is_token is True

    def test_open_mausoleum_has_air_threshold(self):
        """Open Mausoleum provides air threshold."""
        om_data = next(c for c in load_implemented_cards()["cards"] if c["name"] == "Open Mausoleum")
        assert om_data["air_threshold"] == 1
        assert om_data["elements"] == ["air"]

    def test_skeleton_can_defend_at_own_site(self):
        """Skeleton can defend attacks happening at its own location."""
        from defend import can_defend

        state = _setup_main_phase_state()
        pos = Position(2, 1)
        _place_site(state, pos, "p1", Thresholds())

        skeleton = create_token_card("Skeleton", "p1", "p1_skeleton_def_2")
        skeleton.summoning_sick = False
        state.register_card(skeleton)
        state.board.squares[pos].units_on_surface.append(skeleton.instance_id)

        attack_loc = Location(position=pos, region=Region.SURFACE)
        result = can_defend(state, skeleton.instance_id, attack_loc, "p1")
        assert result.valid


# ---------------------------------------------------------------------------
# Necromancer Avatar — activated ability: summon_skeleton
# ---------------------------------------------------------------------------

def _create_necromancer_avatar(owner):
    """Create a Necromancer avatar card with the summon_skeleton activated ability."""
    necro_data = next(c for c in load_implemented_cards()["cards"] if c["name"] == "Necromancer")
    return _convert_card_data_to_instance(necro_data, owner, f"{owner}_avatar_necro")


def _setup_necromancer_state():
    """Set up a game state with Necromancer as p1 avatar and a site at the avatar position."""
    p1_atlas, p1_spellbook = _create_test_decks("p1")
    p2_atlas, p2_spellbook = _create_test_decks("p2")
    state = create_initial_game_state(
        p1_id="p1", p2_id="p2",
        p1_avatar_card=_create_necromancer_avatar("p1"),
        p2_avatar_card=_create_test_avatar("p2"),
        p1_atlas=p1_atlas, p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
    )
    state.phase = Phase.MAIN
    state.active_player = "p1"

    # Place a site at the avatar position so tokens can be summoned there
    avatar_pos = state.p1_avatar.position
    _place_site(state, avatar_pos, "p1", Thresholds())
    return state


class TestNecromancerActivatedAbility:
    def test_summon_skeleton_enumerated_with_mana(self):
        """Necromancer's summon_skeleton ability appears when player has mana."""
        state = _setup_necromancer_state()
        state.p1_mana = 1

        actions = enumerate_legal_actions(state, "p1")
        ability_actions = [
            a for a in actions
            if a.type == ActionType.ACTIVATE_ABILITY
            and (a.metadata or {}).get("ability_id") == "summon_skeleton"
        ]
        assert len(ability_actions) == 1

    def test_summon_skeleton_not_enumerated_without_mana(self):
        """Necromancer's summon_skeleton ability is NOT available with 0 mana."""
        state = _setup_necromancer_state()
        state.p1_mana = 0

        actions = enumerate_legal_actions(state, "p1")
        ability_actions = [
            a for a in actions
            if a.type == ActionType.ACTIVATE_ABILITY
            and (a.metadata or {}).get("ability_id") == "summon_skeleton"
        ]
        assert len(ability_actions) == 0

    def test_summon_skeleton_not_enumerated_if_used_this_turn(self):
        """Once-per-turn: summon_skeleton not available after being used."""
        state = _setup_necromancer_state()
        state.p1_mana = 2
        state.p1_avatar.card.abilities_used_this_turn.add("summon_skeleton")

        actions = enumerate_legal_actions(state, "p1")
        ability_actions = [
            a for a in actions
            if a.type == ActionType.ACTIVATE_ABILITY
            and (a.metadata or {}).get("ability_id") == "summon_skeleton"
        ]
        assert len(ability_actions) == 0

    def test_summon_skeleton_execution_creates_token(self):
        """Executing summon_skeleton creates a Skeleton token at the avatar's site."""
        from decision_engine import execute_action

        state = _setup_necromancer_state()
        state.p1_mana = 2
        avatar_pos = state.p1_avatar.position

        actions = enumerate_legal_actions(state, "p1")
        ability_action = next(
            a for a in actions
            if a.type == ActionType.ACTIVATE_ABILITY
            and (a.metadata or {}).get("ability_id") == "summon_skeleton"
        )

        state, result = execute_action(state, ability_action)
        assert result.valid

        # Mana deducted
        assert state.p1_mana == 1

        # Skeleton token created at avatar position
        square = state.board.get_square(avatar_pos)
        skeleton_ids = [uid for uid in square.units_on_surface if "skeleton" in uid.lower()]
        assert len(skeleton_ids) == 1
        skeleton = state.get_card(skeleton_ids[0])
        assert skeleton.name == "Skeleton"
        assert skeleton.is_token is True
        assert skeleton.attack == 1
        assert skeleton.defence == 1

    def test_summon_skeleton_does_not_tap_avatar(self):
        """Necromancer's skeleton ability does NOT require tapping."""
        from decision_engine import execute_action

        state = _setup_necromancer_state()
        state.p1_mana = 1

        actions = enumerate_legal_actions(state, "p1")
        ability_action = next(
            a for a in actions
            if a.type == ActionType.ACTIVATE_ABILITY
            and (a.metadata or {}).get("ability_id") == "summon_skeleton"
        )

        state, result = execute_action(state, ability_action)
        assert result.valid
        assert not state.p1_avatar.card.tapped

    def test_summon_skeleton_marks_ability_as_used(self):
        """After execution, the ability is recorded in abilities_used_this_turn."""
        from decision_engine import execute_action

        state = _setup_necromancer_state()
        state.p1_mana = 1

        actions = enumerate_legal_actions(state, "p1")
        ability_action = next(
            a for a in actions
            if a.type == ActionType.ACTIVATE_ABILITY
            and (a.metadata or {}).get("ability_id") == "summon_skeleton"
        )

        state, _ = execute_action(state, ability_action)
        assert "summon_skeleton" in state.p1_avatar.card.abilities_used_this_turn

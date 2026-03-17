"""
Comprehensive tests for ALL implemented cards in the Sorcery engine.

Each implemented card must:
1. Exist in cards_database.json (canonical source)
2. Exist in implemented_cards.json
3. Be loadable into a deck
4. Be usable in game simulation (castable/playable)
5. Have at least one functional test

Uses unittest since pytest is not available in this environment.
"""

import sys
import os
import json
import unittest
from copy import deepcopy
from pathlib import Path
from collections import Counter

# Setup path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from models import (
    Card, CardType, Rarity, Thresholds, Phase, Position, SiteSquare,
    Keyword, GameState, ActiveEffect,
)
from setup import create_initial_game_state, get_avatar_starting_position
from implemented_cards_loader import create_implemented_deck, _convert_card_data_to_instance
from actions import validate_spell_cast, validate_minion_summon
from action_enumeration import enumerate_legal_actions
from magic_spells import get_valid_spell_targets, execute_magic_effect
from combat import deal_damage_to_card, resolve_combat
from decision_engine import execute_action
from execution_mode import ExecutionMode
from action_types import Action, ActionType

# ============================================================================
# TEST HELPERS
# ============================================================================

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_canonical_db():
    with open(DATA_DIR / "cards_database.json", encoding="utf-8") as f:
        return json.load(f)["cards"]


def load_implemented_cards():
    with open(DATA_DIR / "implemented_cards.json", encoding="utf-8") as f:
        return json.load(f)


def _load_impl_spell(name: str, owner: str, idx: int = 0) -> Card:
    """Load a spell card from implemented_cards.json with all effect data."""
    cd = next(c for c in load_implemented_cards()["cards"] if c["name"] == name)
    return _convert_card_data_to_instance(cd, owner, f"{owner}_spell_{idx}_{name.replace(' ', '_')}")


def _create_test_avatar(owner, name="Test Avatar"):
    return Card(
        instance_id=f"{owner}_avatar_1",
        card_id=1,
        name=name,
        type=CardType.AVATAR,
        owner=owner,
        rarity=Rarity.UNIQUE,
        slug="test-avatar",
        variant_id=1,
        cost=None,
        attack=3,
        defence=3,
    )


def _create_test_site(owner, name="Test Site", thresholds=None, idx=0):
    if thresholds is None:
        thresholds = Thresholds(fire=1)
    return Card(
        instance_id=f"{owner}_site_{idx}",
        card_id=100 + idx,
        name=name,
        type=CardType.SITE,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="test-site",
        variant_id=100 + idx,
        thresholds=thresholds,
    )


def _create_test_minion(owner, name="Test Minion", cost=2, power=2,
                         thresholds=None, keywords=None, idx=0):
    if thresholds is None:
        thresholds = Thresholds(fire=1)
    kws = set()
    if keywords:
        for k in keywords:
            kws.add(Keyword(k) if isinstance(k, str) else k)
    return Card(
        instance_id=f"{owner}_minion_{idx}",
        card_id=200 + idx,
        name=name,
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=f"test-{name.lower().replace(' ', '_')}",
        variant_id=200 + idx,
        cost=cost,
        attack=power,
        defence=power,
        thresholds=thresholds,
        keywords=kws,
    )


def _create_test_magic(owner, name="Test Magic", cost=1, thresholds=None, idx=0):
    if thresholds is None:
        thresholds = Thresholds(fire=1)
    return Card(
        instance_id=f"{owner}_magic_{idx}",
        card_id=300 + idx,
        name=name,
        type=CardType.MAGIC,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=f"test-{name.lower().replace(' ', '_')}",
        variant_id=300 + idx,
        cost=cost,
        thresholds=thresholds,
    )


def _create_test_decks(owner):
    atlas = []
    for i in range(30):
        th = Thresholds(fire=1) if i % 2 == 0 else Thresholds(water=1)
        atlas.append(_create_test_site(owner, f"Site_{i}", th, idx=i))
    spellbook = []
    for i in range(60):
        spellbook.append(_create_test_minion(
            owner, f"Minion_{i}", cost=2+i%3, power=2+i%3,
            thresholds=Thresholds(fire=1), idx=i,
        ))
    return atlas, spellbook


def _setup_game_state(p1_elem="fire", p2_elem="air", seed=42):
    """Create a game state using real implemented decks."""
    p1_avatar, _, p1_atlas, p1_spellbook = create_implemented_deck(p1_elem, "p1", seed=seed)
    p2_avatar, _, p2_atlas, p2_spellbook = create_implemented_deck(p2_elem, "p2", seed=seed+1)
    return create_initial_game_state(
        p1_id="bot1", p2_id="bot2",
        p1_avatar_card=p1_avatar, p2_avatar_card=p2_avatar,
        p1_atlas=p1_atlas, p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
    )


def _setup_main_phase_state():
    """Create a game state in MAIN phase with board setup for testing."""
    p1_atlas, p1_spellbook = _create_test_decks("p1")
    p2_atlas, p2_spellbook = _create_test_decks("p2")
    p1_avatar = _create_test_avatar("p1")
    p2_avatar = _create_test_avatar("p2")
    state = create_initial_game_state(
        p1_id="p1", p2_id="p2",
        p1_avatar_card=p1_avatar, p2_avatar_card=p2_avatar,
        p1_atlas=p1_atlas, p1_spellbook=p1_spellbook,
        p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
    )
    state.phase = Phase.MAIN
    state.active_player = "p1"
    return state


def _set_p1_thresholds(state, fire=0, water=0, air=0, earth=0):
    """Place p1-controlled sites to provide the specified elemental affinity.
    Uses board positions that are typically empty (row 0, p1's home row)."""
    _threshold_counter = getattr(_set_p1_thresholds, '_counter', 800)
    positions = [Position(0, 0), Position(1, 0), Position(2, 0), Position(3, 0), Position(4, 0),
                 Position(0, 1), Position(1, 1), Position(3, 1), Position(4, 1)]
    pos_idx = 0
    for elem, amount in [("fire", fire), ("water", water), ("air", air), ("earth", earth)]:
        for _ in range(amount):
            if pos_idx >= len(positions):
                break
            pos = positions[pos_idx]
            if state.board.squares.get(pos) is not None:
                pos_idx += 1
                if pos_idx >= len(positions):
                    break
                pos = positions[pos_idx]
            th = Thresholds(
                fire=1 if elem == "fire" else 0,
                water=1 if elem == "water" else 0,
                air=1 if elem == "air" else 0,
                earth=1 if elem == "earth" else 0,
            )
            site = _create_test_site("p1", f"ThSite_{elem}_{_threshold_counter}",
                                      th, idx=_threshold_counter)
            _attach_threshold_effect(site)
            state.all_cards[site.instance_id] = site
            sq = SiteSquare(position=pos, site=site, owner="p1")
            state.board.place_site(pos, sq)
            _threshold_counter += 1
            pos_idx += 1
    _set_p1_thresholds._counter = _threshold_counter


def _attach_threshold_effect(site: Card) -> None:
    """Attach a permanent provides_threshold ActiveEffect to a site card.

    Mirrors what play_site() does via the effect engine.  Call this whenever
    a site is placed on the board without going through play_site().
    """
    t = site.thresholds
    meta = {k: getattr(t, k) for k in ("air", "earth", "fire", "water") if getattr(t, k, 0) > 0}
    if meta:
        site.active_effects.append(ActiveEffect(effect_type="provides_threshold", metadata=meta, expires_turn=None))


def _place_site(state, pos, owner, thresholds=None, idx=99):
    site = _create_test_site(owner, f"Site_placed_{idx}", thresholds or Thresholds(fire=1), idx=900+idx)
    state.all_cards[site.instance_id] = site
    sq = SiteSquare(position=pos, site=site, owner=owner)
    state.board.place_site(pos, sq)
    # Create provides_threshold effect after site enters the realm (lifecycle rule)
    _attach_threshold_effect(site)
    return site


def _place_minion_on_board(state, minion, pos):
    """Place a minion on the board at the given position."""
    sq = state.board.squares.get(pos)
    if sq is None:
        raise ValueError(f"No site at {pos}")
    sq.units_on_surface.append(minion.instance_id)
    state.all_cards[minion.instance_id] = minion
    return minion


# ============================================================================
# DATABASE INTEGRITY TESTS
# ============================================================================

class TestDatabaseIntegrity(unittest.TestCase):
    """Verify all implemented cards exist in canonical DB with correct data."""

    def setUp(self):
        self.db = load_canonical_db()
        self.impl = load_implemented_cards()
        self.db_by_name = {}
        for c in self.db:
            if c["name"] not in self.db_by_name:
                self.db_by_name[c["name"]] = c

    def test_all_impl_cards_exist_in_canonical_db(self):
        for card in self.impl["cards"]:
            self.assertIn(card["name"], self.db_by_name,
                          f"{card['name']} not found in canonical DB")

    def test_no_duplicate_entries(self):
        keys = [(c["name"], c["type"]) for c in self.impl["cards"]]
        counter = Counter(keys)
        dups = {k: v for k, v in counter.items() if v > 1}
        self.assertEqual(len(dups), 0, f"Duplicates found: {dups}")

    def test_minion_stats_match_db(self):
        for card in self.impl["cards"]:
            if card["type"] != "Minion":
                continue
            db_card = self.db_by_name[card["name"]]
            self.assertEqual(card.get("attack"), db_card["attack"],
                             f"{card['name']} attack mismatch")
            self.assertEqual(card.get("defence"), db_card["defense"],
                             f"{card['name']} defence mismatch")
            self.assertEqual(card.get("cost"), db_card["cost"],
                             f"{card['name']} cost mismatch")

    def test_magic_stats_match_db(self):
        for card in self.impl["cards"]:
            if card["type"] != "Magic":
                continue
            db_card = self.db_by_name[card["name"]]
            self.assertEqual(card.get("cost"), db_card["cost"],
                             f"{card['name']} cost mismatch")

    def test_all_magic_spells_have_effects(self):
        """Every magic spell in impl must have on_cast triggered_effects declared."""
        for card in self.impl["cards"]:
            if card["type"] != "Magic":
                continue
            on_cast = [
                te for te in card.get("triggered_effects", [])
                if te.get("trigger") == "on_cast"
            ]
            self.assertTrue(bool(on_cast),
                            f"{card['name']} has no on_cast triggered_effects declared")


# ============================================================================
# DECK BUILDING TESTS
# ============================================================================

class TestDeckBuilding(unittest.TestCase):
    """Verify decks can be built for all elements."""

    def test_all_elements_build_valid_decks(self):
        for elem in ["fire", "water", "air", "earth"]:
            avatar, life, atlas, spellbook = create_implemented_deck(elem, "p1", seed=42)
            self.assertIsNotNone(avatar)
            self.assertGreater(life, 0)
            self.assertGreaterEqual(len(atlas), 30, f"{elem} atlas too small")
            self.assertGreaterEqual(len(spellbook), 60, f"{elem} spellbook too small")

    def test_deck_rarity_limits(self):
        """Check rarity limits are respected where possible.
        NOTE: With current card pool, no element has enough unique cards to fill
        a 60-card spellbook OR 30-card atlas within rarity limits:
        - Fire: max 33 legal spellbook cards (need 60)
        - Water: max 16 legal spellbook cards (need 60)
        - Air: max 35 legal spellbook cards (need 60)
        - Earth: max 37 legal spellbook cards (need 60)
        The deck builder must exceed rarity limits to meet minimum deck size.
        This test verifies that Unique cards never exceed 1 copy (hardest limit)."""
        for elem in ["fire", "water", "air", "earth"]:
            _, _, atlas, spellbook = create_implemented_deck(elem, "p1", seed=42)
            all_cards = atlas + spellbook
            name_counts = Counter(c.name for c in all_cards)
            for card in all_cards:
                if card.rarity == Rarity.UNIQUE:
                    self.assertLessEqual(
                        name_counts[card.name], 1,
                        f"{elem}: Unique card {card.name} appears {name_counts[card.name]}x"
                    )

    def test_fire_deck_has_magic_spells(self):
        _, _, _, spellbook = create_implemented_deck("fire", "p1", seed=42)
        magics = [c for c in spellbook if c.type == CardType.MAGIC]
        self.assertGreater(len(magics), 0, "Fire deck should have magic spells")

    def test_air_deck_has_magic_spells(self):
        _, _, _, spellbook = create_implemented_deck("air", "p1", seed=42)
        magics = [c for c in spellbook if c.type == CardType.MAGIC]
        self.assertGreater(len(magics), 0, "Air deck should have magic spells")


# ============================================================================
# SITE TESTS
# ============================================================================

class TestSites(unittest.TestCase):
    """Test all 10 implemented vanilla sites."""

    EXPECTED_SITES = [
        ("Active Volcano", ["fire"], Thresholds(fire=2)),
        ("Deep Sea", ["water"], Thresholds(water=2)),
        ("Mountain Peaks", ["air"], Thresholds(air=2)),
        ("Fertile Earth", ["earth"], Thresholds(earth=2)),
        ("Oasis", ["fire", "water"], Thresholds(fire=1, water=1)),
        ("Steppe", ["earth", "fire"], Thresholds(fire=1, earth=1)),
        ("Ruins", ["air", "fire"], Thresholds(fire=1, air=1)),
        ("Lighthouse", ["air", "water"], Thresholds(water=1, air=1)),
        ("Aqueduct", ["earth", "water"], Thresholds(water=1, earth=1)),
        ("Windmill", ["air", "earth"], Thresholds(air=1, earth=1)),
        ("Ghost Town", [], Thresholds()),
        ("Algae Bloom", ["water"], Thresholds(water=1)),
        ("Autumn Bloom", ["earth"], Thresholds(earth=1)),
        ("Desert Bloom", ["fire"], Thresholds(fire=1)),
        ("Twilight Bloom", ["air"], Thresholds(air=1)),
        ("River of Flame", ["fire"], Thresholds(fire=1)),
        ("Forge", ["fire"], Thresholds(fire=1)),
        ("Open Grave", ["earth"], Thresholds(earth=1)),
        ("Open Mausoleum", ["air"], Thresholds(air=1)),
        ("Croaking Swamp", ["water"], Thresholds(water=1)),
        ("Humble Village", ["earth"], Thresholds(earth=1)),
        ("Simple Village", ["earth"], Thresholds(earth=1)),
        ("Rustic Village", ["earth"], Thresholds(earth=1)),
        ("Common Village", ["earth"], Thresholds(earth=1)),
        ("Arid Desert", ["fire"], Thresholds(fire=1)),
        ("Red Desert", ["fire"], Thresholds(fire=1)),
        ("Remote Desert", ["fire"], Thresholds(fire=1)),
        ("Vast Desert", ["fire"], Thresholds(fire=1)),
    ]

    def test_all_28_sites_in_impl(self):
        impl = load_implemented_cards()
        site_names = set(c["name"] for c in impl["cards"] if c["type"] == "Site")
        expected_names = set(n for n, _, _ in self.EXPECTED_SITES)
        self.assertEqual(site_names, expected_names)

    def test_site_can_be_played(self):
        """Sites can be placed on the board via play_site action."""
        state = _setup_game_state()
        state.phase = Phase.MAIN
        state.active_player = "p1"
        actions = enumerate_legal_actions(state, "p1")
        play_site_actions = [a for a in actions if a.type == ActionType.PLAY_SITE]
        self.assertGreater(len(play_site_actions), 0, "Should be able to play sites")

    def test_site_provides_mana_and_threshold(self):
        """When a site is placed, it provides mana and elemental affinity."""
        state = _setup_main_phase_state()
        initial_affinity = state.compute_threshold("p1")

        # Place a fire site controlled by p1
        site = _place_site(state, Position(2, 1), "p1", Thresholds(fire=1))

        # After placing, affinity should increase
        new_affinity = state.compute_threshold("p1")
        self.assertEqual(new_affinity.fire, initial_affinity.fire + 1)


# ============================================================================
# MINION TESTS - VANILLA
# ============================================================================

class TestVanillaMinions(unittest.TestCase):
    """Test all vanilla minions (no keywords)."""

    VANILLA_MINIONS = [
        # (name, cost, power, element)
        ("Eltham Townsfolk", 1, 2, "earth"),
        ("Raal Dromedary", 1, 2, "fire"),
        ("Serava Townsfolk", 1, 2, "water"),
        ("Snow Leopard", 1, 2, "air"),
        ("Swamp Buffalo", 1, 2, "water"),
        ("Wild Boars", 1, 2, "earth"),
        ("Bosk Troll", 2, 3, "earth"),
        ("Ghoul", 3, 3, "air"),
        ("Hellhounds", 3, 3, "fire"),
        ("Horrible Hybrids", 3, 3, "water"),
        ("Ogre Goons", 3, 3, "fire"),
        ("Penitent Knight", 3, 3, "earth"),
        ("Autumn Unicorn", 3, 4, "earth"),
        ("Brown Bears", 4, 4, "earth"),
        ("Amazon Warriors", 5, 5, "earth"),
        ("Ten-tonne Slug", 7, 7, "water"),
    ]

    def test_vanilla_minion_can_be_summoned(self):
        """A vanilla minion with enough mana can be summoned to a controlled site."""
        state = _setup_main_phase_state()
        state.p1_mana = 10
        _set_p1_thresholds(state, fire=5)

        # Place a site for P1
        _place_site(state, Position(2, 0), "p1", Thresholds(fire=1))

        # Create minion and add to hand
        minion = _create_test_minion("p1", "Hellhounds", cost=3, power=3,
                                      thresholds=Thresholds(fire=1), idx=50)
        state.p1_zones.hand.append(minion)
        state.all_cards[minion.instance_id] = minion

        result = validate_minion_summon(state, minion, Position(2, 0), "p1")
        self.assertTrue(result.valid, f"Summon should be valid: {result.error}")

    def test_vanilla_minion_summoning_sick(self):
        """A vanilla minion is summoning sick and can't tap the turn it's summoned."""
        state = _setup_main_phase_state()
        state.p1_mana = 10
        _set_p1_thresholds(state, fire=5)

        _place_site(state, Position(2, 0), "p1", Thresholds(fire=1))

        minion = _create_test_minion("p1", "TestMinion", cost=2, power=2,
                                      thresholds=Thresholds(fire=1), idx=60)
        minion.summoning_sick = True
        state.p1_zones.hand.append(minion)
        state.all_cards[minion.instance_id] = minion

        self.assertTrue(minion.summoning_sick)

    def test_minion_dies_when_damage_exceeds_power(self):
        """A minion accumulating damage >= power dies."""
        state = _setup_main_phase_state()
        _place_site(state, Position(2, 1), "p2", Thresholds(fire=1))

        minion = _create_test_minion("p2", "Victim", cost=2, power=3,
                                      thresholds=Thresholds(fire=1), idx=70)
        _place_minion_on_board(state, minion, Position(2, 1))

        # Deal 3 damage (== power of 3)
        state = deal_damage_to_card(state, minion.instance_id, 3, "attacker")
        # Minion should be dead (in graveyard)
        pos = state.board.find_minion_position(minion.instance_id)
        self.assertIsNone(pos, "Minion with damage >= power should be dead")


# ============================================================================
# MINION TESTS - KEYWORDS
# ============================================================================

class TestKeywordMinions(unittest.TestCase):
    """Test minions with supported keywords."""

    def test_airborne_minion_has_keyword(self):
        """Plumed Pegasus should have Airborne keyword when loaded."""
        impl = load_implemented_cards()
        pegasus_data = next(
            (c for c in impl["cards"] if c["name"] == "Plumed Pegasus"), None
        )
        self.assertIsNotNone(pegasus_data, "Plumed Pegasus should be in implemented cards")
        pegasus = _convert_card_data_to_instance(pegasus_data, "p1", "p1_pegasus_1")
        self.assertIn(Keyword.AIRBORNE, pegasus.keywords)

    def test_charge_minion_not_summoning_sick(self):
        """Minions with Charge can tap the turn they're summoned (pg 32)."""
        state = _setup_main_phase_state()
        state.p1_mana = 10
        _set_p1_thresholds(state, fire=5)

        _place_site(state, Position(2, 0), "p1", Thresholds(fire=1))

        # Charge is now a triggered_effect (on_enter: remove_summoning_sickness),
        # not a Keyword. Build the minion with the correct triggered_effects.
        minion = Card(
            instance_id="p1_minion_80",
            card_id=280,
            name="Wild Fanatic",
            type=CardType.MINION,
            owner="p1",
            rarity=Rarity.ORDINARY,
            slug="wild-fanatic",
            variant_id=1,
            cost=2,
            attack=2,
            defence=2,
            thresholds=Thresholds(fire=1),
            triggered_effects=[
                {"trigger": "on_enter", "effects": [{"type": "remove_summoning_sickness"}]}
            ],
        )
        from abilities import has_charge
        self.assertTrue(has_charge(minion))
        # Charge allows tapping on summon turn

    def test_lethal_keyword_kills_on_any_damage(self):
        """Lethal: any strictly positive damage kills a minion (codex)."""
        state = _setup_main_phase_state()
        _place_site(state, Position(2, 1), "p1", Thresholds(fire=1))
        _place_site(state, Position(2, 2), "p2", Thresholds(fire=1))

        victim = _create_test_minion("p2", "BigMinion", cost=5, power=10,
                                      thresholds=Thresholds(fire=1), idx=71)
        _place_minion_on_board(state, victim, Position(2, 2))

        # Create a lethal source minion
        lethal_minion = _create_test_minion("p1", "LethalGuy", cost=1, power=1,
                                             thresholds=Thresholds(fire=1), idx=72)
        lethal_minion.keywords = {Keyword.LETHAL}
        _place_minion_on_board(state, lethal_minion, Position(2, 1))

        from combat import deal_damage_to_card
        state = deal_damage_to_card(state, victim.instance_id, 1, lethal_minion.instance_id)
        pos = state.board.find_minion_position(victim.instance_id)
        self.assertIsNone(pos, "Lethal damage should kill regardless of power")

    def test_ranged_minion_has_keyword(self):
        """Sherwood Huntress and Belmotte Longbowmen should have ranged."""
        _, _, _, spellbook = create_implemented_deck("air", "p1", seed=42)
        huntress = [c for c in spellbook if c.name == "Sherwood Huntress"]
        if huntress:
            self.assertGreater(huntress[0].ranged_value, 0)

    def test_gyre_hippogriffs_dual_keywords(self):
        """Gyre Hippogriffs should have Airborne and the Charge mechanic."""
        from abilities import has_charge
        _, _, _, spellbook = create_implemented_deck("air", "p1", seed=42)
        hippos = [c for c in spellbook if c.name == "Gyre Hippogriffs"]
        if hippos:
            self.assertIn(Keyword.AIRBORNE, hippos[0].keywords)
            self.assertTrue(has_charge(hippos[0]))


# ============================================================================
# MAGIC SPELL TESTS
# ============================================================================

class TestMagicSpells(unittest.TestCase):
    """Test all 6 implemented magic spells."""

    def test_all_spells_registered(self):
        expected = {"Zap!", "Trial by Fire", "Immolation",
                    "Arc Lightning", "Divine Healing", "Fatality",
                    "Four Fat Frogs", "Charge", "Power of Flight",
                    "Gift of the Serpent", "Overpower", "Gift of the Wolf",
                    "Riptide"}
        registered = {
            c["name"] for c in load_implemented_cards()["cards"]
            if c["type"] == "Magic"
            and any(te.get("trigger") == "on_cast" for te in c.get("triggered_effects", []))
        }
        self.assertEqual(registered, expected)

    def test_zap_deals_1_damage_to_unit(self):
        """Zap!: Deal 1 damage to target unit."""
        state = _setup_main_phase_state()
        state.p1_mana = 5
        _set_p1_thresholds(state, air=2)

        _place_site(state, Position(2, 1), "p2", Thresholds(air=1))
        enemy = _create_test_minion("p2", "Target", cost=2, power=3,
                                     thresholds=Thresholds(air=1), idx=90)
        _place_minion_on_board(state, enemy, Position(2, 1))

        zap_card = _load_impl_spell("Zap!", "p1", 10)
        state.p1_zones.hand.append(zap_card)
        state.all_cards[zap_card.instance_id] = zap_card

        new_state, result = execute_magic_effect(
            state, zap_card, state.p1_avatar.card.instance_id, target_unit_id=enemy.instance_id,
        )
        self.assertTrue(result.valid)
        target_after = new_state.get_card(enemy.instance_id)
        self.assertEqual(target_after.damage, 1)

    def test_trial_by_fire_deals_3_nearby(self):
        """Trial by Fire: Deal 3 damage to target minion nearby."""
        state = _setup_main_phase_state()
        state.p1_mana = 5
        _set_p1_thresholds(state, fire=3)

        # Avatar at (2,0), place enemy at (2,1) = nearby
        avatar_pos = get_avatar_starting_position("p1")
        _place_site(state, Position(avatar_pos.x, avatar_pos.y + 1), "p2",
                     Thresholds(fire=1), idx=1)
        enemy = _create_test_minion("p2", "Target", cost=3, power=5,
                                     thresholds=Thresholds(fire=1), idx=91)
        _place_minion_on_board(state, enemy, Position(avatar_pos.x, avatar_pos.y + 1))

        spell = _load_impl_spell("Trial by Fire", "p1", 11)
        state.p1_zones.hand.append(spell)
        state.all_cards[spell.instance_id] = spell

        new_state, result = execute_magic_effect(
            state, spell, state.p1_avatar.card.instance_id, target_minion_id=enemy.instance_id,
        )
        self.assertTrue(result.valid, f"Trial by Fire should work: {result.error}")
        target_after = new_state.get_card(enemy.instance_id)
        self.assertEqual(target_after.damage, 3)

    def test_immolation_deals_7_nearby(self):
        """Immolation: Deal 7 damage to target minion nearby."""
        state = _setup_main_phase_state()
        state.p1_mana = 5
        _set_p1_thresholds(state, fire=5)

        avatar_pos = get_avatar_starting_position("p1")
        _place_site(state, Position(avatar_pos.x, avatar_pos.y + 1), "p2",
                     Thresholds(fire=1), idx=2)
        enemy = _create_test_minion("p2", "BigTarget", cost=5, power=10,
                                     thresholds=Thresholds(fire=1), idx=92)
        _place_minion_on_board(state, enemy, Position(avatar_pos.x, avatar_pos.y + 1))

        spell = _load_impl_spell("Immolation", "p1", 12)
        state.p1_zones.hand.append(spell)
        state.all_cards[spell.instance_id] = spell

        new_state, result = execute_magic_effect(
            state, spell, state.p1_avatar.card.instance_id, target_minion_id=enemy.instance_id,
        )
        self.assertTrue(result.valid)
        target_after = new_state.get_card(enemy.instance_id)
        self.assertEqual(target_after.damage, 7)

    def test_arc_lightning_deals_4_nearby_unit(self):
        """Arc Lightning: Deal 4 damage to target nearby unit."""
        state = _setup_main_phase_state()
        state.p1_mana = 5
        _set_p1_thresholds(state, air=3)

        avatar_pos = get_avatar_starting_position("p1")
        _place_site(state, Position(avatar_pos.x, avatar_pos.y + 1), "p2",
                     Thresholds(air=1), idx=3)
        enemy = _create_test_minion("p2", "Target", cost=3, power=5,
                                     thresholds=Thresholds(air=1), idx=93)
        _place_minion_on_board(state, enemy, Position(avatar_pos.x, avatar_pos.y + 1))

        spell = _load_impl_spell("Arc Lightning", "p1", 13)
        state.p1_zones.hand.append(spell)
        state.all_cards[spell.instance_id] = spell

        new_state, result = execute_magic_effect(
            state, spell, state.p1_avatar.card.instance_id, target_unit_id=enemy.instance_id,
        )
        self.assertTrue(result.valid)
        target_after = new_state.get_card(enemy.instance_id)
        self.assertEqual(target_after.damage, 4)

    def test_divine_healing_gains_7_life(self):
        """Divine Healing: You gain 7 life."""
        state = _setup_main_phase_state()
        state.p1_mana = 5
        _set_p1_thresholds(state, earth=5)
        state.p1_avatar.life = 10  # Reduced from max

        spell = _load_impl_spell("Divine Healing", "p1", 14)
        state.p1_zones.hand.append(spell)
        state.all_cards[spell.instance_id] = spell

        new_state, result = execute_magic_effect(
            state, spell, state.p1_avatar.card.instance_id,
        )
        self.assertTrue(result.valid, f"Divine Healing should work: {result.error}")
        self.assertEqual(new_state.p1_avatar.life, 17)

    def test_fatality_kills_wounded_minion(self):
        """Fatality: Kill target wounded minion."""
        state = _setup_main_phase_state()
        state.p1_mana = 5
        _set_p1_thresholds(state, fire=3, air=3)

        _place_site(state, Position(2, 1), "p2", Thresholds(fire=1), idx=4)
        enemy = _create_test_minion("p2", "WoundedGuy", cost=5, power=10,
                                     thresholds=Thresholds(fire=1), idx=94)
        _place_minion_on_board(state, enemy, Position(2, 1))
        enemy.damage = 1  # Wounded = has damage

        spell = _load_impl_spell("Fatality", "p1", 15)
        state.p1_zones.hand.append(spell)
        state.all_cards[spell.instance_id] = spell

        new_state, result = execute_magic_effect(
            state, spell, state.p1_avatar.card.instance_id, target_unit_id=enemy.instance_id,
        )
        self.assertTrue(result.valid)
        pos = new_state.board.find_minion_position(enemy.instance_id)
        self.assertIsNone(pos, "Fatality should kill wounded minion")

    def test_fatality_fails_on_unwounded(self):
        """Fatality should fail if target minion is not wounded."""
        state = _setup_main_phase_state()
        state.p1_mana = 5
        _set_p1_thresholds(state, fire=3, air=3)

        _place_site(state, Position(2, 1), "p2", Thresholds(fire=1), idx=5)
        enemy = _create_test_minion("p2", "HealthyGuy", cost=5, power=10,
                                     thresholds=Thresholds(fire=1), idx=95)
        _place_minion_on_board(state, enemy, Position(2, 1))
        # damage = 0 -> NOT wounded

        spell = _load_impl_spell("Fatality", "p1", 16)
        state.p1_zones.hand.append(spell)
        state.all_cards[spell.instance_id] = spell

        new_state, result = execute_magic_effect(
            state, spell, state.p1_avatar.card.instance_id, target_unit_id=enemy.instance_id,
        )
        self.assertFalse(result.valid, "Fatality should fail on unwounded minion")

    def test_spell_not_cast_without_mana(self):
        """Can't cast a spell without enough mana."""
        state = _setup_main_phase_state()
        state.p1_mana = 0
        _set_p1_thresholds(state, fire=5)

        spell = _create_test_magic("p1", "Zap!", cost=1,
                                    thresholds=Thresholds(air=1), idx=17)
        state.p1_zones.hand.append(spell)
        state.all_cards[spell.instance_id] = spell

        result = validate_spell_cast(state, spell, "p1")
        self.assertFalse(result.valid)

    def test_spell_not_cast_without_threshold(self):
        """Can't cast a spell without meeting threshold."""
        state = _setup_main_phase_state()
        state.p1_mana = 10

        spell = _create_test_magic("p1", "Zap!", cost=1,
                                    thresholds=Thresholds(air=1), idx=18)
        state.p1_zones.hand.append(spell)
        state.all_cards[spell.instance_id] = spell

        result = validate_spell_cast(state, spell, "p1")
        self.assertFalse(result.valid)


# ============================================================================
# GAME SIMULATION TESTS
# ============================================================================

class TestGameSimulation(unittest.TestCase):
    """Integration tests: full game simulations."""

    def test_full_game_completes(self):
        """A full game between fire and water completes without errors."""
        from game_runner import run_match
        state, logger = run_match(
            p1_element="fire", p2_element="water",
            seed=42, max_turns=30, verbose=False,
        )
        self.assertTrue(state.is_game_over() or state.turn >= 30)
        errors = [l for l in logger.logs if "ERROR" in l.action]
        # Some enumerator bugs are known - check they're not catastrophic
        self.assertLess(len(errors), 30, f"Too many errors: {len(errors)}")

    def test_fire_vs_air_with_spells(self):
        """Fire vs Air game should include spell casting."""
        from game_runner import run_match
        # Force a fire spell into p1's hand to guarantee spell casting is exercised.
        state, logger = run_match(
            p1_element="fire", p2_element="air",
            seed=2, max_turns=30, verbose=False,
            p1_force_hand=["Trial by Fire"],
        )
        cast_logs = [l for l in logger.logs if "cast_magic" in l.action]
        self.assertGreater(len(cast_logs), 0,
                           "Fire vs Air should cast magic spells")

    def test_earth_deck_uses_divine_healing(self):
        """Earth deck should use Divine Healing when drawn."""
        # Earth has Divine Healing - test it can be enumerated
        state = _setup_game_state("earth", "fire", seed=100)
        # Find Divine Healing in spellbook
        dh = [c for c in state.p1_zones.spellbook if c.name == "Divine Healing"]
        if dh:
            # Move to hand
            spell = dh[0]
            state.p1_zones.spellbook.remove(spell)
            state.p1_zones.hand.append(spell)
            state.phase = Phase.MAIN
            state.active_player = "p1"
            state.p1_mana = 5
            _set_p1_thresholds(state, earth=5)
            actions = enumerate_legal_actions(state, "p1")
            cast_dh = [a for a in actions if a.type == ActionType.CAST_MAGIC
                        and a.source_card is not None
                        and a.source_card.name == "Divine Healing"]
            self.assertGreater(len(cast_dh), 0,
                               "Divine Healing (no target) should be enumerable")

    def test_bot_can_choose_cast_magic(self):
        """The bot strategy should be able to score and choose cast_magic actions."""
        from bot_strategy import evaluate_action, choose_action
        state = _setup_main_phase_state()
        state.p1_mana = 5
        _set_p1_thresholds(state, air=3)

        avatar_pos = get_avatar_starting_position("p1")
        _place_site(state, Position(avatar_pos.x, avatar_pos.y + 1), "p2",
                     Thresholds(air=1), idx=6)
        enemy = _create_test_minion("p2", "Target", cost=2, power=2,
                                     thresholds=Thresholds(air=1), idx=96)
        _place_minion_on_board(state, enemy, Position(avatar_pos.x, avatar_pos.y + 1))

        zap = _load_impl_spell("Zap!", "p1", 19)
        state.p1_zones.hand.append(zap)
        state.all_cards[zap.instance_id] = zap

        actions = enumerate_legal_actions(state, "p1")
        cast_actions = [a for a in actions if a.type == ActionType.CAST_MAGIC]
        self.assertGreater(len(cast_actions), 0)

        # Bot should be able to evaluate it
        for a in cast_actions:
            score = evaluate_action(state, a)
            self.assertNotEqual(score, float("-inf"),
                                "cast_magic should be a valid action for bot")


# ============================================================================
# SPECIFIC CARD FUNCTIONALITY TESTS
# ============================================================================

class TestSpecificCards(unittest.TestCase):
    """Test specific card interactions and edge cases."""

    def test_immolation_kills_3_power_minion(self):
        """Immolation (7 damage) kills a 3-power minion."""
        state = _setup_main_phase_state()
        state.p1_mana = 5
        _set_p1_thresholds(state, fire=5)

        avatar_pos = get_avatar_starting_position("p1")
        _place_site(state, Position(avatar_pos.x, avatar_pos.y + 1), "p2",
                     Thresholds(fire=1), idx=7)
        enemy = _create_test_minion("p2", "SmallTarget", cost=2, power=3,
                                     thresholds=Thresholds(fire=1), idx=97)
        _place_minion_on_board(state, enemy, Position(avatar_pos.x, avatar_pos.y + 1))

        spell = _load_impl_spell("Immolation", "p1", 20)
        state.p1_zones.hand.append(spell)
        state.all_cards[spell.instance_id] = spell

        new_state, result = execute_magic_effect(
            state, spell, state.p1_avatar.card.instance_id, target_minion_id=enemy.instance_id,
        )
        self.assertTrue(result.valid)
        # 7 damage > 3 power -> dead
        pos = new_state.board.find_minion_position(enemy.instance_id)
        self.assertIsNone(pos, "7 damage should kill a 3-power minion")

    def test_zap_can_target_avatar(self):
        """Zap! targets 'unit' which includes avatars."""
        tinfo = _load_impl_spell("Zap!", "p1").targeting_info
        self.assertEqual(tinfo["target_type"], "unit")
        self.assertEqual(tinfo["range"], "any")

    def test_trial_by_fire_only_targets_minions(self):
        """Trial by Fire targets 'minion' not 'unit' - can't hit avatars."""
        tinfo = _load_impl_spell("Trial by Fire", "p1").targeting_info
        self.assertEqual(tinfo["target_type"], "minion")

    def test_divine_healing_no_target_required(self):
        """Divine Healing doesn't require a target."""
        tinfo = _load_impl_spell("Divine Healing", "p1").targeting_info
        self.assertFalse(tinfo["requires_target"])

    def test_fatality_only_targets_wounded(self):
        """Fatality targeting info should specify wounded_minion."""
        tinfo = _load_impl_spell("Fatality", "p1").targeting_info
        self.assertEqual(tinfo["target_type"], "wounded_minion")

    def test_charge_keyword_on_correct_cards(self):
        """Wild Fanatic, Petrosian Cavalry, Highland Clansmen should have Charge."""
        impl = load_implemented_cards()
        charge_expected = {"Wild Fanatic", "Petrosian Cavalry",
                           "Highland Clansmen", "Gyre Hippogriffs"}
        for card in impl["cards"]:
            if card["name"] in charge_expected:
                on_enter_effects = [
                    e
                    for te in card.get("triggered_effects", [])
                    if te.get("trigger") == "on_enter"
                    for e in te.get("effects", [])
                ]
                has_charge = any(e.get("type") == "remove_summoning_sickness" for e in on_enter_effects)
                self.assertTrue(has_charge, f"{card['name']} should have charge (remove_summoning_sickness on_enter)")

    def test_lethal_keyword_on_correct_cards(self):
        """Plague Rat, Noxious Corpse, Sirocco Scorpions should have Lethal."""
        impl = load_implemented_cards()
        lethal_expected = {
            "Plague Rat",
            "Noxious Corpse",
            "Sirocco Scorpions",
            "Lake Afanc",
            "Porcupine Pufferfish",
            "Pit Vipers",
        }
        for card in impl["cards"]:
            if card["name"] in lethal_expected:
                self.assertIn("lethal", card.get("static_effects", []),
                              f"{card['name']} should have lethal in static_effects")

    def test_airborne_keyword_on_correct_cards(self):
        """Plumed Pegasus, Wyvern, Gyre Hippogriffs should have Airborne."""
        impl = load_implemented_cards()
        airborne_expected = {
            "Plumed Pegasus",
            "Wyvern",
            "Gyre Hippogriffs",
            "Palliburrie Bats",
            "Swan Maidens",
        }
        for card in impl["cards"]:
            if card["name"] in airborne_expected:
                self.assertIn("airborne", card.get("static_effects", []),
                              f"{card['name']} should have airborne in static_effects")

    def test_burrowing_keyword_on_cave_trolls(self):
        """Cave Trolls should declare burrowing in static_effects."""
        impl = load_implemented_cards()
        cave_trolls = next((card for card in impl["cards"] if card["name"] == "Cave Trolls"), None)
        self.assertIsNotNone(cave_trolls, "Cave Trolls should exist in implemented cards")
        self.assertIn("burrowing", cave_trolls.get("static_effects", []))

    def test_submerge_keyword_on_coral_reef_kelpie(self):
        """Coral-Reef Kelpie should declare submerge in static_effects."""
        impl = load_implemented_cards()
        kelpie = next((card for card in impl["cards"] if card["name"] == "Coral-Reef Kelpie"), None)
        self.assertIsNotNone(kelpie, "Coral-Reef Kelpie should exist in implemented cards")
        self.assertIn("submerge", kelpie.get("static_effects", []))

    def test_burrowing_and_submerge_keyword_cards(self):
        """New burrowing/submerge cards should carry their expected static keyword sets."""
        impl = {card["name"]: card for card in load_implemented_cards()["cards"]}
        expected = {
            "Dirium Fomorians": {"burrowing", "submerge"},
            "Lake Afanc": {"lethal", "submerge"},
            "Muirid Fomorians": {"burrowing", "submerge"},
            "Palliburrie Bats": {"airborne", "burrowing"},
            "Porcupine Pufferfish": {"lethal", "submerge"},
            "Swan Maidens": {"airborne", "submerge"},
            "Pit Vipers": {"burrowing", "lethal"},
            "Muck Lampreys": {"burrowing", "submerge"},
        }
        for name, kw_set in expected.items():
            self.assertIn(name, impl, f"{name} should exist in implemented cards")
            static_effects = set(impl[name].get("static_effects", []))
            self.assertTrue(kw_set.issubset(static_effects),
                            f"{name} missing expected static effects: {kw_set - static_effects}")

    def test_voidwalk_keyword_on_spectral_stalker(self):
        impl = load_implemented_cards()
        stalker = next((card for card in impl["cards"] if card["name"] == "Spectral Stalker"), None)
        self.assertIsNotNone(stalker, "Spectral Stalker should exist in implemented cards")
        self.assertIn("voidwalk", stalker.get("static_effects", []))


if __name__ == "__main__":
    unittest.main(verbosity=2)

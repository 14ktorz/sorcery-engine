"""
Comprehensive tests for ALL implemented cards.

Run with: python -m unittest tests.test_implemented_cards -v
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT))

from models import (
    Card, CardType, Keyword, Phase, Position, Rarity, Region, Thresholds, GameState,
    SiteSquare, ActiveEffect,
)
from implemented_cards_loader import (
    load_implemented_cards, _convert_card_data_to_instance, create_implemented_deck,
)
from setup import create_initial_game_state, get_avatar_starting_position
from actions import advance_phase
from action_enumeration import enumerate_legal_actions_with_pass
from magic_spells import execute_magic_effect, get_valid_spell_targets
from combat import deal_damage_to_card
from bot_strategy import choose_action


def _make_state(p1_element="fire", p2_element="water", seed=42):
    p1_av, p1_life, p1_at, p1_sp = create_implemented_deck(p1_element, "p1", seed=seed)
    p2_av, p2_life, p2_at, p2_sp = create_implemented_deck(p2_element, "p2", seed=seed+1)
    state = create_initial_game_state(
        p1_id="p1", p2_id="p2", p1_avatar_card=p1_av, p2_avatar_card=p2_av,
        p1_atlas=p1_at, p1_spellbook=p1_sp, p2_atlas=p2_at, p2_spellbook=p2_sp,
        first_player="p1", shuffle_seed=seed,
    )
    state.p1_avatar.life = p1_life
    state.p1_avatar.max_life = p1_life
    state.p2_avatar.life = p2_life
    state.p2_avatar.max_life = p2_life
    return state


def _to_main(state):
    return advance_phase(state)


def _card(name, ctype, owner, cost=2, atk=2, defn=2, kws=None, thresh=None, sfx="",
          triggered_effects=None, targeting_info=None):
    if thresh is None:
        thresh = Thresholds(fire=1)
    return Card(
        instance_id=f"{owner}_{ctype.value}_{name.replace(' ','_')}{sfx}",
        card_id=9999, name=name, type=ctype, owner=owner, rarity=Rarity.ORDINARY,
        slug=name.lower().replace(" ","-"), variant_id=1,
        cost=cost, attack=atk, defence=defn, thresholds=thresh, keywords=kws or set(),
        triggered_effects=triggered_effects or [],
        targeting_info=targeting_info or {},
    )


def _load_spell(name: str, owner: str) -> Card:
    """Load a spell card from implemented_cards.json with all effect data."""
    data = load_implemented_cards()
    card_data = next((c for c in data["cards"] if c["name"] == name), None)
    assert card_data is not None, f"Spell '{name}' not found in implemented_cards.json"
    return _convert_card_data_to_instance(
        card_data, owner, f"{owner}_spell_{name.replace(' ', '_')}"
    )


def _put_minion(state, minion, pos):
    sq = state.board.get_square(pos)
    if sq is None:
        # Create a dummy site square so the minion can exist on the board
        dummy_site = _card("_DummySite", CardType.SITE, minion.owner, cost=0, atk=None, defn=None,
                           thresh=Thresholds(), sfx=f"_{pos.x}_{pos.y}")
        state.all_cards[dummy_site.instance_id] = dummy_site
        sq = SiteSquare(position=pos, site=dummy_site, owner=minion.owner)
        state.board.squares[pos] = sq
    sq.units_on_surface.append(minion.instance_id)
    state.all_cards[minion.instance_id] = minion


def _place_site(state, owner, pos, thresh=None):
    """Place a site at position to provide threshold/mana."""
    if thresh is None:
        thresh = Thresholds(fire=1, water=1, air=1, earth=1)
    site = _card(f"_Site_{pos.x}_{pos.y}", CardType.SITE, owner, cost=0, atk=None, defn=None,
                 thresh=thresh, sfx=f"_{pos.x}_{pos.y}")
    state.all_cards[site.instance_id] = site
    sq = SiteSquare(position=pos, site=site, owner=owner)
    state.board.squares[pos] = sq
    # Create provides_threshold effect after site enters the realm (mirrors play_site()).
    threshold_meta = {k: getattr(thresh, k) for k in ("air", "earth", "fire", "water") if getattr(thresh, k, 0) > 0}
    if threshold_meta:
        site.active_effects.append(ActiveEffect(effect_type="provides_threshold", metadata=threshold_meta, expires_turn=None))
    return sq


# ─── Database Integrity ─────────────────────────────────────────────────────

class TestDatabaseIntegrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_implemented_cards()
        cls.cards = cls.data["cards"]

    def test_metadata_count(self):
        self.assertEqual(self.data["total_cards"], len(self.cards))

    def test_by_type(self):
        actual = {}
        for c in self.cards:
            actual[c["type"]] = actual.get(c["type"], 0) + 1
        self.assertEqual(self.data["cards_by_type"], actual)

    def test_no_duplicates(self):
        seen = set()
        for c in self.cards:
            key = (c["name"], c["type"])
            self.assertNotIn(key, seen)
            seen.add(key)

    def test_required_fields(self):
        for c in self.cards:
            for f in ["name", "type", "elements", "rarity"]:
                self.assertIn(f, c, f"{c['name']} missing {f}")

    def test_minion_stats(self):
        for c in self.cards:
            if c["type"] == "Minion":
                self.assertIsNotNone(c.get("attack"), f"{c['name']} missing attack")
                self.assertIsNotNone(c.get("defence"), f"{c['name']} missing defence")

    def test_magic_cost(self):
        for c in self.cards:
            if c["type"] == "Magic":
                self.assertIsNotNone(c.get("cost"), f"{c['name']} missing cost")


# ─── Card Loading ───────────────────────────────────────────────────────────

class TestCardLoading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = load_implemented_cards()["cards"]

    def test_all_convert(self):
        for i, cd in enumerate(self.cards):
            with self.subTest(card=cd["name"]):
                card = _convert_card_data_to_instance(cd, "p1", f"t{i}")
                self.assertIsInstance(card, Card)
                self.assertEqual(card.name, cd["name"])

    def test_types(self):
        type_map = {"Site": CardType.SITE, "Minion": CardType.MINION, "Magic": CardType.MAGIC}
        for cd in self.cards:
            card = _convert_card_data_to_instance(cd, "p1", "t")
            if cd["type"] in type_map:
                self.assertEqual(card.type, type_map[cd["type"]])


# ─── Sites ──────────────────────────────────────────────────────────────────

class TestSites(unittest.TestCase):
    SITES = [
        ("Active Volcano", Thresholds(fire=2)),
        ("Deep Sea", Thresholds(water=2)),
        ("Fertile Earth", Thresholds(earth=2)),
        ("Mountain Peaks", Thresholds(air=2)),
        ("Aqueduct", Thresholds(water=1, earth=1)),
        ("Lighthouse", Thresholds(water=1, air=1)),
        ("Oasis", Thresholds(fire=1, water=1)),
        ("Ruins", Thresholds(fire=1, air=1)),
        ("Steppe", Thresholds(fire=1, earth=1)),
        ("Windmill", Thresholds(air=1, earth=1)),
    ]

    @classmethod
    def setUpClass(cls):
        cls.site_data = {c["name"]: c for c in load_implemented_cards()["cards"] if c["type"] == "Site"}

    def test_thresholds(self):
        for name, exp in self.SITES:
            with self.subTest(site=name):
                card = _convert_card_data_to_instance(self.site_data[name], "p1", f"t_{name}")
                self.assertEqual(card.thresholds.fire, exp.fire)
                self.assertEqual(card.thresholds.water, exp.water)
                self.assertEqual(card.thresholds.air, exp.air)
                self.assertEqual(card.thresholds.earth, exp.earth)

    def test_site_actions_exist(self):
        state = _to_main(_make_state())
        actions = enumerate_legal_actions_with_pass(state, "p1")
        site_acts = [a for a in actions if a.type.value == "play_site"]
        self.assertGreater(len(site_acts), 0)


# ─── Minions ────────────────────────────────────────────────────────────────

class TestMinions(unittest.TestCase):
    EXPECTED = {
        "Eltham Townsfolk": (1, 2, 2, set()),
        "Ghoul": (3, 3, 3, set()),
        "Hellhounds": (3, 3, 3, set()),
        "Horrible Hybrids": (3, 3, 3, set()),
        "Penitent Knight": (3, 3, 3, set()),
        "Serava Townsfolk": (1, 2, 2, set()),
        "Ten-tonne Slug": (7, 7, 7, set()),
        "Brown Bears": (4, 4, 4, set()),
        "Snow Leopard": (1, 2, 2, set()),
        "Amazon Warriors": (5, 5, 5, set()),
        "Autumn Unicorn": (3, 4, 4, set()),
        "Bosk Troll": (2, 3, 3, set()),
        "Cave Trolls": (3, 3, 3, {Keyword.BURROWING}),
        "Coral-Reef Kelpie": (3, 3, 3, {Keyword.SUBMERGE}),
        "Dirium Fomorians": (7, 6, 6, {Keyword.BURROWING, Keyword.SUBMERGE}),
        "Lake Afanc": (4, 3, 3, {Keyword.LETHAL, Keyword.SUBMERGE}),
        "Muirid Fomorians": (7, 6, 6, {Keyword.BURROWING, Keyword.SUBMERGE}),
        "Palliburrie Bats": (2, 2, 2, {Keyword.AIRBORNE, Keyword.BURROWING}),
        "Porcupine Pufferfish": (1, 1, 1, {Keyword.LETHAL, Keyword.SUBMERGE}),
        "Swan Maidens": (2, 2, 2, {Keyword.AIRBORNE, Keyword.SUBMERGE}),
        "Pit Vipers": (1, 1, 1, {Keyword.BURROWING, Keyword.LETHAL}),
        "Muck Lampreys": (2, 2, 2, {Keyword.BURROWING, Keyword.SUBMERGE}),
        "Spectral Stalker": (2, 2, 2, {Keyword.VOIDWALK}),
        "Swamp Buffalo": (1, 2, 2, set()),
        "Wild Boars": (1, 2, 2, set()),
        "Ogre Goons": (3, 3, 3, set()),
        "Raal Dromedary": (1, 2, 2, set()),
        "Noxious Corpse": (2, 2, 2, {Keyword.LETHAL}),
        "Plague Rat": (1, 1, 1, {Keyword.LETHAL}),
        "Sirocco Scorpions": (2, 2, 2, {Keyword.LETHAL}),
        "Wild Fanatic": (2, 2, 2, set()),       # Charge via on_enter triggered_effect
        "Highland Clansmen": (7, 5, 5, set()),  # Charge via on_enter triggered_effect
        "Petrosian Cavalry": (4, 3, 3, set()),  # Charge via on_enter triggered_effect
        "Wyvern": (6, 5, 5, {Keyword.AIRBORNE}),
        "Plumed Pegasus": (3, 3, 3, {Keyword.AIRBORNE}),
        "Gyre Hippogriffs": (4, 3, 3, {Keyword.AIRBORNE}),  # Charge via on_enter triggered_effect
        "Sherwood Huntress": (2, 2, 2, {Keyword.RANGED}),
        "Belmotte Longbowmen": (3, 3, 3, {Keyword.RANGED}),
    }

    @classmethod
    def setUpClass(cls):
        cls.minion_data = {c["name"]: c for c in load_implemented_cards()["cards"] if c["type"] == "Minion"}

    def test_stats(self):
        for name, (cost, atk, defn, kws) in self.EXPECTED.items():
            with self.subTest(minion=name):
                card = _convert_card_data_to_instance(self.minion_data[name], "p1", f"t_{name}")
                self.assertEqual(card.cost, cost, f"{name} cost")
                self.assertEqual(card.attack, atk, f"{name} atk")
                self.assertEqual(card.defence, defn, f"{name} def")
                self.assertEqual(card.keywords, kws, f"{name} kw")

    def test_board_placement(self):
        state = _make_state()
        m = _card("X", CardType.MINION, "p1")
        _put_minion(state, m, Position(2, 2))
        self.assertEqual(state.board.find_minion_position(m.instance_id), Position(2, 2))

    def test_airborne(self):
        for n in ["Wyvern", "Plumed Pegasus", "Gyre Hippogriffs"]:
            c = _convert_card_data_to_instance(self.minion_data[n], "p1", f"t_{n}")
            self.assertIn(Keyword.AIRBORNE, c.keywords, n)

    def test_charge(self):
        """Charge is implemented as an on_enter: remove_summoning_sickness triggered_effect."""
        from abilities import has_charge
        for n in ["Wild Fanatic", "Highland Clansmen", "Petrosian Cavalry", "Gyre Hippogriffs"]:
            c = _convert_card_data_to_instance(self.minion_data[n], "p1", f"t_{n}")
            self.assertTrue(has_charge(c), f"{n} should have charge mechanic")

    def test_lethal(self):
        for n in ["Noxious Corpse", "Plague Rat", "Sirocco Scorpions"]:
            c = _convert_card_data_to_instance(self.minion_data[n], "p1", f"t_{n}")
            self.assertIn(Keyword.LETHAL, c.keywords, n)

    def test_ranged(self):
        for n in ["Sherwood Huntress", "Belmotte Longbowmen"]:
            c = _convert_card_data_to_instance(self.minion_data[n], "p1", f"t_{n}")
            self.assertIn(Keyword.RANGED, c.keywords, n)

    def test_voidwalk(self):
        c = _convert_card_data_to_instance(self.minion_data["Spectral Stalker"], "p1", "t_Spectral_Stalker")
        self.assertIn(Keyword.VOIDWALK, c.keywords)


# ─── Magic Spells ───────────────────────────────────────────────────────────

class TestMagicSpells(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.magic_data = {c["name"]: c for c in load_implemented_cards()["cards"] if c["type"] == "Magic"}

    def test_all_have_on_cast_triggered_effects(self):
        for n, data in self.magic_data.items():
            on_cast = [te for te in data.get("triggered_effects", []) if te.get("trigger") == "on_cast"]
            self.assertTrue(bool(on_cast), f"{n} missing on_cast triggered_effects")

    def test_all_have_targeting_info(self):
        for n, data in self.magic_data.items():
            self.assertTrue(bool(data.get("targeting_info")), f"{n} missing targeting_info")

    # Zap!
    def test_zap_damage(self):
        state = _to_main(_make_state())
        e = _card("T", CardType.MINION, "p2", atk=3, defn=3)
        _put_minion(state, e, Position(2, 2))
        zap = _load_spell("Zap!", "p1")
        _, r = execute_magic_effect(state, zap, state.p1_avatar.card.instance_id, target_unit_id=e.instance_id)
        self.assertTrue(r.valid)
        self.assertEqual(e.damage, 1)

    def test_zap_avatar(self):
        state = _to_main(_make_state())
        before = state.p2_avatar.life
        zap = _load_spell("Zap!", "p1")
        _, r = execute_magic_effect(state, zap, state.p1_avatar.card.instance_id, target_unit_id=state.p2_avatar.card.instance_id)
        self.assertTrue(r.valid)
        self.assertEqual(state.p2_avatar.life, before - 1)

    # Trial by Fire
    def test_trial_nearby(self):
        state = _to_main(_make_state())
        e = _card("T", CardType.MINION, "p2", atk=5, defn=5)
        _put_minion(state, e, Position(2, 1))  # nearby (2,0)
        tbf = _load_spell("Trial by Fire", "p1")
        _, r = execute_magic_effect(state, tbf, state.p1_avatar.card.instance_id, target_minion_id=e.instance_id)
        self.assertTrue(r.valid)
        self.assertEqual(e.damage, 3)

    def test_trial_not_nearby(self):
        state = _to_main(_make_state())
        e = _card("T", CardType.MINION, "p2", atk=5, defn=5)
        _put_minion(state, e, Position(2, 3))  # NOT nearby (2,0)
        tbf = _load_spell("Trial by Fire", "p1")
        _, r = execute_magic_effect(state, tbf, state.p1_avatar.card.instance_id, target_minion_id=e.instance_id)
        self.assertFalse(r.valid)

    # Immolation
    def test_immolation(self):
        state = _to_main(_make_state())
        e = _card("T", CardType.MINION, "p2", atk=8, defn=8)
        _put_minion(state, e, Position(1, 0))  # nearby
        immo = _load_spell("Immolation", "p1")
        _, r = execute_magic_effect(state, immo, state.p1_avatar.card.instance_id, target_minion_id=e.instance_id)
        self.assertTrue(r.valid)
        self.assertEqual(e.damage, 7)

    # Arc Lightning
    def test_arc_nearby(self):
        state = _to_main(_make_state())
        e = _card("T", CardType.MINION, "p2", atk=5, defn=5)
        _put_minion(state, e, Position(3, 1))  # nearby (2,0)
        arc = _load_spell("Arc Lightning", "p1")
        _, r = execute_magic_effect(state, arc, state.p1_avatar.card.instance_id, target_unit_id=e.instance_id)
        self.assertTrue(r.valid)
        self.assertEqual(e.damage, 4)

    def test_arc_not_nearby(self):
        state = _to_main(_make_state())
        e = _card("T", CardType.MINION, "p2", atk=5, defn=5)
        _put_minion(state, e, Position(0, 3))  # far
        arc = _load_spell("Arc Lightning", "p1")
        _, r = execute_magic_effect(state, arc, state.p1_avatar.card.instance_id, target_unit_id=e.instance_id)
        self.assertFalse(r.valid)

    # Divine Healing
    def test_heal_7(self):
        state = _to_main(_make_state(p1_element="earth"))
        state.p1_avatar.life = 10
        dh = _load_spell("Divine Healing", "p1")
        _, r = execute_magic_effect(state, dh, state.p1_avatar.card.instance_id)
        self.assertTrue(r.valid)
        self.assertEqual(state.p1_avatar.life, 17)

    def test_heal_cap(self):
        state = _to_main(_make_state(p1_element="earth"))
        state.p1_avatar.life = 15  # healing +7 would overshoot max_life (20)
        dh = _load_spell("Divine Healing", "p1")
        _, r = execute_magic_effect(state, dh, state.p1_avatar.card.instance_id)
        self.assertTrue(r.valid)
        self.assertEqual(state.p1_avatar.life, 20)  # capped at max_life

    def test_heal_deaths_door(self):
        state = _to_main(_make_state(p1_element="earth"))
        state.p1_avatar.life = 0
        state.p1_avatar.at_deaths_door = True
        dh = _load_spell("Divine Healing", "p1")
        _, r = execute_magic_effect(state, dh, state.p1_avatar.card.instance_id)
        self.assertTrue(r.valid)
        self.assertEqual(state.p1_avatar.life, 0)

    def test_heal_no_target(self):
        info = _load_spell("Divine Healing", "p1").targeting_info
        self.assertFalse(info["requires_target"])

    def test_heal_p2(self):
        state = _make_state(p2_element="earth")
        state.p2_avatar.life = 10
        dh = _load_spell("Divine Healing", "p2")
        _, r = execute_magic_effect(state, dh, state.p2_avatar.card.instance_id)
        self.assertTrue(r.valid)
        self.assertEqual(state.p2_avatar.life, 17)

    # Fatality
    def test_fatality_kills(self):
        state = _to_main(_make_state())
        e = _card("Doomed", CardType.MINION, "p2", atk=5, defn=5)
        _put_minion(state, e, Position(2, 2))
        e.damage = 1
        fat = _load_spell("Fatality", "p1")
        _, r = execute_magic_effect(state, fat, state.p1_avatar.card.instance_id, target_unit_id=e.instance_id)
        self.assertTrue(r.valid)
        self.assertIsNone(state.board.find_minion_position(e.instance_id))

    def test_fatality_fails_unwounded(self):
        state = _to_main(_make_state())
        e = _card("Healthy", CardType.MINION, "p2", atk=5, defn=5)
        _put_minion(state, e, Position(2, 2))
        e.damage = 0
        fat = _load_spell("Fatality", "p1")
        _, r = execute_magic_effect(state, fat, state.p1_avatar.card.instance_id, target_unit_id=e.instance_id)
        self.assertFalse(r.valid)

    def test_fatality_targets_wounded_only(self):
        state = _to_main(_make_state())
        w = _card("W", CardType.MINION, "p2", sfx="_w")
        h = _card("H", CardType.MINION, "p2", sfx="_h")
        _put_minion(state, w, Position(2, 2))
        _put_minion(state, h, Position(3, 2))
        w.damage = 2
        h.damage = 0
        fc = _load_spell("Fatality", "p1")
        targets = get_valid_spell_targets(state, fc, "p1")
        self.assertIn(w.instance_id, targets)
        self.assertNotIn(h.instance_id, targets)

    def test_fatality_to_graveyard(self):
        state = _to_main(_make_state())
        e = _card("Doomed", CardType.MINION, "p2", atk=3, defn=3)
        e.owner = "p2"
        _put_minion(state, e, Position(2, 2))
        e.damage = 1
        fat = _load_spell("Fatality", "p1")
        _, r = execute_magic_effect(state, fat, state.p1_avatar.card.instance_id, target_unit_id=e.instance_id)
        self.assertTrue(r.valid)
        grave_ids = [c.instance_id for c in state.p2_zones.graveyard]
        self.assertIn(e.instance_id, grave_ids)


# ─── Deck Building ──────────────────────────────────────────────────────────

class TestDeckBuilding(unittest.TestCase):
    def test_fire(self):
        _, life, atlas, sp = create_implemented_deck("fire", "p1", seed=42)
        self.assertEqual(life, 20); self.assertEqual(len(atlas), 30); self.assertGreaterEqual(len(sp), 60)

    def test_water(self):
        _, life, atlas, sp = create_implemented_deck("water", "p1", seed=42)
        self.assertEqual(life, 20); self.assertEqual(len(atlas), 30); self.assertGreaterEqual(len(sp), 60)

    def test_air(self):
        _, life, atlas, sp = create_implemented_deck("air", "p1", seed=42)
        self.assertEqual(life, 20); self.assertEqual(len(atlas), 30); self.assertGreaterEqual(len(sp), 60)

    def test_earth(self):
        _, life, atlas, sp = create_implemented_deck("earth", "p1", seed=42)
        self.assertEqual(life, 20); self.assertEqual(len(atlas), 30); self.assertGreaterEqual(len(sp), 60)

    def test_earth_has_divine_healing(self):
        _, _, _, sp = create_implemented_deck("earth", "p1", seed=42)
        self.assertIn("Divine Healing", {c.name for c in sp if c.type == CardType.MAGIC})

    def test_fire_has_spells(self):
        _, _, _, sp = create_implemented_deck("fire", "p1", seed=42)
        magic = {c.name for c in sp if c.type == CardType.MAGIC}
        self.assertTrue(magic & {"Trial by Fire", "Immolation", "Fatality"})

    def test_air_has_spells(self):
        _, _, _, sp = create_implemented_deck("air", "p1", seed=42)
        magic = {c.name for c in sp if c.type == CardType.MAGIC}
        self.assertTrue(magic & {"Zap!", "Arc Lightning", "Fatality"})


# ─── Game Simulation ────────────────────────────────────────────────────────

class TestGameSimulation(unittest.TestCase):
    def _run(self, p1, p2, turns=5):
        from game_runner import run_match
        state, _ = run_match(max_turns=turns, seed=42, verbose=False, p1_element=p1, p2_element=p2, debug_validate=True)
        return state

    def test_fire_vs_water(self):
        self.assertGreater(self._run("fire", "water").turn, 0)

    def test_earth_vs_air(self):
        self.assertGreater(self._run("earth", "air").turn, 0)

    def test_fire_vs_earth(self):
        self.assertGreater(self._run("fire", "earth").turn, 0)

    def test_water_vs_air(self):
        self.assertGreater(self._run("water", "air").turn, 0)

    def test_actions_exist(self):
        state = _to_main(_make_state())
        actions = enumerate_legal_actions_with_pass(state, "p1")
        self.assertGreater(len(actions), 0)


# ─── Bot Integration ────────────────────────────────────────────────────────

class TestBotIntegration(unittest.TestCase):
    def test_selects(self):
        state = _to_main(_make_state())
        actions = enumerate_legal_actions_with_pass(state, "p1")
        if actions:
            self.assertIsNotNone(choose_action(state, actions))

    def test_magic_enumeration(self):
        state = _to_main(_make_state("air", "water"))
        state.p1_mana = 10
        # Place sites for p1 to gain elemental affinity
        _place_site(state, "p1", Position(1, 0), Thresholds(air=2))
        _place_site(state, "p1", Position(3, 0), Thresholds(air=2, fire=1))
        e = _card("T", CardType.MINION, "p2", atk=3, defn=3)
        _put_minion(state, e, Position(2, 1))
        zap = _load_spell("Zap!", "p1")
        state.p1_zones.hand.append(zap)
        state.all_cards[zap.instance_id] = zap
        actions = enumerate_legal_actions_with_pass(state, "p1")
        magic_acts = [a for a in actions if a.type.value == "cast_magic"]
        self.assertGreater(len(magic_acts), 0)


# ─── Spell System Completeness ──────────────────────────────────────────────

class TestSpellCompleteness(unittest.TestCase):
    def test_all_spells_have_on_cast_triggered_effects(self):
        for c in load_implemented_cards()["cards"]:
            if c["type"] == "Magic":
                on_cast = [te for te in c.get("triggered_effects", []) if te.get("trigger") == "on_cast"]
                self.assertTrue(bool(on_cast), f"{c['name']} missing on_cast triggered_effects")

    def test_all_spells_have_targeting_info(self):
        for c in load_implemented_cards()["cards"]:
            if c["type"] == "Magic":
                self.assertTrue(bool(c.get("targeting_info")), f"{c['name']} missing targeting_info")


if __name__ == "__main__":
    unittest.main(verbosity=2)

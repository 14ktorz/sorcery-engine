"""
Data-driven effects system tests.

Verifies that:
1. Genesis effects are declared in JSON and loaded into card.genesis_effects (no text parsing)
2. Spells declare cast_effects in JSON and execute generically (no per-card Python)
3. The deleted text-parsing files are not imported anywhere in src/
4. Adding a new spell requires only a JSON change — no Python code
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from models import Card, CardType, Keyword, Rarity, Thresholds, Position, SiteSquare
from implemented_cards_loader import load_implemented_cards, _convert_card_data_to_instance
from magic_spells import execute_magic_effect, get_valid_spell_targets
from triggers import has_genesis, has_deathrite
from effects import execute_effect_specs


def _load_card(name: str, owner: str = "p1") -> Card:
    data = load_implemented_cards()
    cd = next((c for c in data["cards"] if c["name"] == name), None)
    assert cd is not None, f"Card '{name}' not found in implemented_cards.json"
    return _convert_card_data_to_instance(cd, owner, f"{owner}_dd_{name.replace(' ', '_')}")


def _make_minion(name, owner, instance_id=None, **kwargs):
    return Card(
        instance_id=instance_id or f"{owner}_{name}",
        card_id=9000,
        name=name,
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=name.lower(),
        variant_id=1,
        attack=kwargs.get("attack", 2),
        defence=kwargs.get("defence", 2),
        cost=kwargs.get("cost", 2),
        thresholds=kwargs.get("thresholds", Thresholds()),
        keywords=kwargs.get("keywords", set()),
    )


class TestGenesisDataDriven(unittest.TestCase):
    """Genesis effects are loaded from card.genesis_effects — no text parsing."""

    def test_apprentice_wizard_has_genesis_keyword(self):
        card = _load_card("Apprentice Wizard")
        self.assertIn(Keyword.GENESIS, card.keywords)

    def test_apprentice_wizard_has_genesis_effects(self):
        card = _load_card("Apprentice Wizard")
        self.assertEqual(
            card.genesis_effects,
            [{"type": "draw_spell", "count": 1, "target": "controller"}],
        )

    def test_has_genesis_uses_keyword_enum(self):
        """triggers.has_genesis() uses set membership, not text matching."""
        with_genesis = _make_minion("X", "p1", keywords={Keyword.GENESIS})
        without_genesis = _make_minion("Y", "p1", keywords={Keyword.CHARGE})
        self.assertTrue(has_genesis(with_genesis))
        self.assertFalse(has_genesis(without_genesis))

    def test_has_deathrite_uses_keyword_enum(self):
        with_dr = _make_minion("A", "p1", keywords={Keyword.DEATHRITE})
        without_dr = _make_minion("B", "p1", keywords=set())
        self.assertTrue(has_deathrite(with_dr))
        self.assertFalse(has_deathrite(without_dr))

    def test_all_genesis_cards_have_genesis_effects(self):
        """Every card in implemented_cards.json with 'genesis' keyword has genesis_effects."""
        data = load_implemented_cards()
        for cd in data["cards"]:
            if "genesis" in cd.get("keywords", []):
                self.assertTrue(
                    bool(cd.get("genesis_effects")),
                    f"{cd['name']} has genesis keyword but no genesis_effects",
                )


class TestSpellDataDriven(unittest.TestCase):
    """Spells execute via cast_effects — no per-card Python functions."""

    def test_every_magic_card_has_cast_effects(self):
        data = load_implemented_cards()
        for cd in data["cards"]:
            if cd["type"] == "Magic":
                self.assertTrue(
                    bool(cd.get("cast_effects")),
                    f"{cd['name']} missing cast_effects in JSON",
                )

    def test_every_magic_card_has_targeting_info(self):
        data = load_implemented_cards()
        for cd in data["types"] if "types" in data else []:
            pass  # not relevant
        for cd in data["cards"]:
            if cd["type"] == "Magic":
                self.assertTrue(
                    bool(cd.get("targeting_info")),
                    f"{cd['name']} missing targeting_info in JSON",
                )

    def test_zap_cast_effects_schema(self):
        card = _load_card("Zap!")
        self.assertEqual(len(card.cast_effects), 1)
        fx = card.cast_effects[0]
        self.assertEqual(fx["type"], "deal_damage")
        self.assertEqual(fx["amount"], 1)
        self.assertEqual(fx["target"], "chosen_unit")

    def test_divine_healing_cast_effects_schema(self):
        card = _load_card("Divine Healing")
        self.assertEqual(len(card.cast_effects), 1)
        fx = card.cast_effects[0]
        self.assertEqual(fx["type"], "gain_life")
        self.assertEqual(fx["amount"], 7)
        self.assertEqual(fx["target"], "controller")

    def test_fatality_cast_effects_schema(self):
        card = _load_card("Fatality")
        self.assertEqual(len(card.cast_effects), 1)
        fx = card.cast_effects[0]
        self.assertEqual(fx["type"], "destroy_card")
        self.assertEqual(fx["target"], "chosen_unit")

    def test_spell_without_cast_effects_is_rejected(self):
        """execute_magic_effect fails if card has no cast_effects."""
        dummy = Card(
            instance_id="p1_dummy",
            card_id=9999,
            name="NoCastEffects",
            type=CardType.MAGIC,
            owner="p1",
            rarity=Rarity.ORDINARY,
            slug="no-cast-effects",
            variant_id=1,
        )
        from setup import create_initial_game_state
        from implemented_cards_loader import create_implemented_deck
        av, life, at, sp = create_implemented_deck("fire", "p1", seed=1)
        av2, life2, at2, sp2 = create_implemented_deck("water", "p2", seed=2)
        state = create_initial_game_state(
            p1_id="p1", p2_id="p2",
            p1_avatar_card=av, p2_avatar_card=av2,
            p1_atlas=at, p1_spellbook=sp,
            p2_atlas=at2, p2_spellbook=sp2,
        )
        _, r = execute_magic_effect(state, dummy, av.instance_id)
        self.assertFalse(r.valid)
        self.assertIn("no effects defined", r.error)


class TestNoTextParsingInSrc(unittest.TestCase):
    """Verify deleted text-parsing files are gone from src/."""

    def test_genesis_effect_parser_deleted(self):
        src = ROOT / "src"
        parsers = list(src.glob("genesis_effect_parser.py"))
        self.assertEqual(parsers, [], "genesis_effect_parser.py must be deleted")

    def test_storyline_keywords_deleted(self):
        src = ROOT / "src"
        kws = list(src.glob("storyline_keywords.py"))
        self.assertEqual(kws, [], "storyline_keywords.py must be deleted")

    def test_no_import_of_genesis_effect_parser(self):
        src = ROOT / "src"
        for py in src.glob("*.py"):
            text = py.read_text(encoding="utf-8")
            self.assertNotIn(
                "genesis_effect_parser",
                text,
                f"{py.name} still imports genesis_effect_parser",
            )

    def test_no_import_of_storyline_keywords(self):
        src = ROOT / "src"
        for py in src.glob("*.py"):
            text = py.read_text(encoding="utf-8")
            self.assertNotIn(
                "storyline_keywords",
                text,
                f"{py.name} still imports storyline_keywords",
            )

    def test_no_card_text_parsing_in_src(self):
        """No src module reads card.text at runtime for logic (only in comments/docs)."""
        src = ROOT / "src"
        # Only the model definition and ability-documentation files may mention card.text
        allowed = {"models.py", "abilities.py"}
        for py in src.glob("*.py"):
            if py.name in allowed:
                continue
            # Check only non-comment, non-docstring lines
            code_lines = []
            in_triple_quote = False
            for line in py.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                # Simple triple-quote tracking (not perfect but sufficient for well-formed code)
                if '"""' in stripped or "'''" in stripped:
                    count = stripped.count('"""') + stripped.count("'''")
                    if count % 2 == 1:
                        in_triple_quote = not in_triple_quote
                if in_triple_quote:
                    continue
                if stripped.startswith("#"):
                    continue
                code_lines.append(line)
            code = "\n".join(code_lines)
            self.assertNotIn(
                "card.text",
                code,
                f"{py.name} accesses card.text in executable code (text parsing not allowed)",
            )


class TestNewSpellDataOnly(unittest.TestCase):
    """A new spell declared only in JSON executes correctly without Python changes."""

    def test_hypothetical_new_spell_via_execute_effect_specs(self):
        """
        Simulate adding a new spell by calling execute_effect_specs directly
        with a cast_effects list — no new Python function needed.
        """
        from setup import create_initial_game_state
        from implemented_cards_loader import create_implemented_deck

        av, life, at, sp = create_implemented_deck("fire", "p1", seed=1)
        av2, life2, at2, sp2 = create_implemented_deck("water", "p2", seed=2)
        state = create_initial_game_state(
            p1_id="p1", p2_id="p2",
            p1_avatar_card=av, p2_avatar_card=av2,
            p1_atlas=at, p1_spellbook=sp,
            p2_atlas=at2, p2_spellbook=sp2,
        )

        # A "new" spell declared only as JSON data
        new_spell_effects = [{"type": "gain_life", "amount": 5, "target": "controller"}]
        before_life = state.p1_avatar.life

        state, logs = execute_effect_specs(state, new_spell_effects, "p1")

        self.assertEqual(state.p1_avatar.life, min(state.p1_avatar.max_life, before_life + 5))
        self.assertTrue(any("GAIN_LIFE" in log for log in logs))


if __name__ == "__main__":
    unittest.main(verbosity=2)

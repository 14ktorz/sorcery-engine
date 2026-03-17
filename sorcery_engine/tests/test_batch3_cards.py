"""Tests for batch 3 implemented cards.

Cards tested:
  - Reckless Squire (Charge + Lance)
  - Weightless Squire (Airborne + Lance)
  - Purple Knight (Lance, air+fire)
  - Verdant Knight (Lance, earth+water)
  - Yellow Knight (Lance, earth+fire)
  - Gneissgnath Gnomes (Burrowing + end-of-turn self-burrow)
  - River of Flame (Fire Spellcaster site)
  - Poisonous Dagger (Bearer has Lethal)
  - Wings of Invention (Bearer has Airborne + Movement +1)
  - Seven-League Boots (Bearer has Movement +7)
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from actions import cast_minion, resolve_attack_unit
from effects import Effect, EffectType, resolve_effect
from implemented_cards_loader import _convert_card_data_to_instance, load_implemented_cards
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
    Region,
    SiteSquare,
    Thresholds,
)
from triggers import trigger_on_end_of_turn


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_state() -> GameState:
    p1_avatar = Card(
        instance_id="p1_avatar", card_id=1, name="P1 Avatar",
        type=CardType.AVATAR, owner="p1", rarity=Rarity.UNIQUE,
        slug="p1-avatar", variant_id=1,
    )
    p2_avatar = Card(
        instance_id="p2_avatar", card_id=2, name="P2 Avatar",
        type=CardType.AVATAR, owner="p2", rarity=Rarity.UNIQUE,
        slug="p2-avatar", variant_id=1,
    )
    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=Avatar(card=p1_avatar, life=20, max_life=20),
        p2_avatar=Avatar(card=p2_avatar, life=20, max_life=20),
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        phase=Phase.MAIN,
        p1_mana=10,
    )
    state.register_card(p1_avatar)
    state.register_card(p2_avatar)
    return state


def _place_site(state: GameState, pos: Position, owner: str, thresholds: Thresholds) -> None:
    site = Card(
        instance_id=f"{owner}_site_{pos.x}_{pos.y}", card_id=9000 + (pos.x * 10) + pos.y,
        name="Test Site", type=CardType.SITE, owner=owner,
        rarity=Rarity.ORDINARY, slug="test-site", variant_id=1,
        thresholds=thresholds,
    )
    state.register_card(site)
    square = SiteSquare(position=pos, site=site, owner=owner)
    state.board.squares[pos] = square
    threshold_meta = {
        k: getattr(thresholds, k) for k in ("air", "earth", "fire", "water")
        if getattr(thresholds, k, 0) > 0
    }
    if threshold_meta:
        site.active_effects.append(
            ActiveEffect(effect_type="provides_threshold", metadata=threshold_meta, expires_turn=None)
        )


def _load_impl_card(name: str, owner: str, instance_id: str) -> Card:
    data = load_implemented_cards()
    card_data = next((c for c in data["cards"] if c["name"] == name), None)
    assert card_data is not None, f"{name} missing from implemented cards"
    return _convert_card_data_to_instance(card_data, owner, instance_id)


def _make_minion(owner: str, iid: str, attack: int, defence: int) -> Card:
    return Card(
        instance_id=iid, card_id=9900, name=iid,
        type=CardType.MINION, owner=owner,
        rarity=Rarity.ORDINARY, slug=iid, variant_id=1,
        attack=attack, defence=defence, summoning_sick=False,
    )


# ---------------------------------------------------------------------------
# Reckless Squire — Charge + Lance
# ---------------------------------------------------------------------------

def test_reckless_squire_loads():
    card = _load_impl_card("Reckless Squire", "p1", "p1_rs")
    assert Keyword.LANCE in card.keywords
    assert card.has_trigger("on_enter")
    assert card.attack == 1
    assert card.defence == 1


def test_reckless_squire_enters_with_charge_and_lance():
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(fire=1))

    rs = _load_impl_card("Reckless Squire", "p1", "p1_rs")
    state.p1_zones.hand.append(rs)
    state.register_card(rs)

    state, result = cast_minion(state, rs, pos, "p1")
    assert result.valid, result.error

    unit = state.get_card("p1_rs")
    assert unit is not None
    # Charge: no summoning sickness
    assert unit.summoning_sick is False
    # Lance: has attached lance token
    assert len(unit.carried_artifact_ids) == 1
    lance = state.get_card(unit.carried_artifact_ids[0])
    assert lance is not None
    assert lance.name == "Lance"


# ---------------------------------------------------------------------------
# Weightless Squire — Airborne + Lance
# ---------------------------------------------------------------------------

def test_weightless_squire_loads():
    card = _load_impl_card("Weightless Squire", "p1", "p1_ws")
    assert Keyword.AIRBORNE in card.keywords
    assert Keyword.LANCE in card.keywords
    assert card.has_trigger("on_enter")


def test_weightless_squire_enters_with_lance():
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(air=1))

    ws = _load_impl_card("Weightless Squire", "p1", "p1_ws")
    state.p1_zones.hand.append(ws)
    state.register_card(ws)

    state, result = cast_minion(state, ws, pos, "p1")
    assert result.valid, result.error

    unit = state.get_card("p1_ws")
    assert unit is not None
    assert Keyword.AIRBORNE in unit.keywords
    # Weightless Squire does NOT have Charge, so it should have summoning sickness
    assert unit.summoning_sick is True
    # Has Lance token
    assert len(unit.carried_artifact_ids) == 1


# ---------------------------------------------------------------------------
# Purple, Verdant, Yellow Knights — Lance (various dual elements)
# ---------------------------------------------------------------------------

def test_purple_knight_loads():
    card = _load_impl_card("Purple Knight", "p1", "p1_pk")
    assert Keyword.LANCE in card.keywords
    assert card.attack == 3
    assert card.defence == 2
    assert card.thresholds.fire == 1
    assert card.thresholds.air == 1


def test_verdant_knight_loads():
    card = _load_impl_card("Verdant Knight", "p1", "p1_vk")
    assert Keyword.LANCE in card.keywords
    assert card.thresholds.earth == 1
    assert card.thresholds.water == 1


def test_yellow_knight_loads():
    card = _load_impl_card("Yellow Knight", "p1", "p1_yk")
    assert Keyword.LANCE in card.keywords
    assert card.thresholds.earth == 1
    assert card.thresholds.fire == 1


def test_knight_enters_with_lance_token():
    """All knights should get a Lance token on enter."""
    for name, thresh in [
        ("Purple Knight", Thresholds(air=1, fire=1)),
        ("Verdant Knight", Thresholds(earth=1, water=1)),
        ("Yellow Knight", Thresholds(earth=1, fire=1)),
    ]:
        state = _make_state()
        pos = Position(2, 1)
        _place_site(state, pos, "p1", thresh)

        knight = _load_impl_card(name, "p1", f"p1_{name.lower().replace(' ', '_')}")
        state.p1_zones.hand.append(knight)
        state.register_card(knight)

        state, result = cast_minion(state, knight, pos, "p1")
        assert result.valid, f"{name}: {result.error}"

        unit = state.get_card(knight.instance_id)
        assert len(unit.carried_artifact_ids) == 1, f"{name} should have lance"
        lance = state.get_card(unit.carried_artifact_ids[0])
        assert lance.name == "Lance"


# ---------------------------------------------------------------------------
# Gneissgnath Gnomes — Burrowing + end-of-turn self-burrow
# ---------------------------------------------------------------------------

def test_gneissgnath_gnomes_loads():
    card = _load_impl_card("Gneissgnath Gnomes", "p1", "p1_gnomes")
    assert Keyword.BURROWING in card.keywords
    assert card.has_trigger("on_end_of_turn")
    assert card.attack == 1
    assert card.defence == 1
    assert card.cost == 1


def test_gneissgnath_gnomes_burrow_at_end_of_turn():
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds(earth=1))

    gnomes = _load_impl_card("Gneissgnath Gnomes", "p1", "p1_gnomes")
    state.register_card(gnomes)
    gnomes.summoning_sick = False
    state.board.squares[pos].units_on_surface.append(gnomes.instance_id)

    # Trigger end of turn
    state, logs = trigger_on_end_of_turn(state, "p1")

    # Gnomes should now be underground
    square = state.board.get_square(pos)
    assert gnomes.instance_id not in square.units_on_surface
    assert gnomes.instance_id in square.units_underground


# ---------------------------------------------------------------------------
# River of Flame — Fire Spellcaster site
# ---------------------------------------------------------------------------

def test_river_of_flame_loads():
    card = _load_impl_card("River of Flame", "p1", "p1_rof")
    assert card.type == CardType.SITE
    assert Keyword.FIRE_SPELLCASTER in card.keywords
    assert card.thresholds.fire == 1


# ---------------------------------------------------------------------------
# Poisonous Dagger — Bearer has Lethal
# ---------------------------------------------------------------------------

def test_poisonous_dagger_loads():
    card = _load_impl_card("Poisonous Dagger", "p1", "p1_dagger")
    assert card.type == CardType.ARTIFACT
    assert card.bearer_effects == [{"type": "keyword_grant", "keyword": "lethal"}]


def test_poisonous_dagger_grants_lethal():
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds())

    dagger = _load_impl_card("Poisonous Dagger", "p1", "p1_dagger")
    minion = _make_minion("p1", "p1_fighter", attack=1, defence=3)

    state.register_card(dagger)
    state.register_card(minion)
    state.board.squares[pos].units_on_surface.append(minion.instance_id)
    state.board.squares[pos].artifacts_on_surface.append(dagger.instance_id)

    # Pick up
    state, logs = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            source_card_id=minion.instance_id,
            target_card_id=dagger.instance_id,
            metadata={"track_turn": False},
        ),
        "p1",
    )

    unit = state.get_card(minion.instance_id)
    assert Keyword.LETHAL in unit.keywords
    assert dagger.instance_id in unit.carried_artifact_ids


def test_poisonous_dagger_lethal_kill():
    """Dagger bearer dealing 1 damage should kill any minion via Lethal."""
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds())

    dagger = _load_impl_card("Poisonous Dagger", "p1", "p1_dagger")
    attacker = _make_minion("p1", "p1_attacker", attack=1, defence=5)
    defender = _make_minion("p2", "p2_defender", attack=1, defence=10)

    state.register_card(dagger)
    state.register_card(attacker)
    state.register_card(defender)
    state.board.squares[pos].units_on_surface.extend([attacker.instance_id, defender.instance_id])
    state.board.squares[pos].artifacts_on_surface.append(dagger.instance_id)

    # Pick up dagger
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            source_card_id=attacker.instance_id,
            target_card_id=dagger.instance_id,
            metadata={"track_turn": False},
        ),
        "p1",
    )

    # Attack
    state, result = resolve_attack_unit(state, attacker.instance_id, defender.instance_id, "p1")
    assert result.valid, result.error

    # Defender should be dead (lethal: any damage kills)
    square = state.board.get_square(pos)
    assert defender.instance_id not in square.units_on_surface


# ---------------------------------------------------------------------------
# Wings of Invention — Bearer has Airborne + Movement +1
# ---------------------------------------------------------------------------

def test_wings_of_invention_loads():
    card = _load_impl_card("Wings of Invention", "p1", "p1_wings")
    assert card.type == CardType.ARTIFACT
    assert len(card.bearer_effects) == 2
    kw_grants = [e["keyword"] for e in card.bearer_effects if e["type"] == "keyword_grant"]
    assert "airborne" in kw_grants
    assert "movement_plus" in kw_grants


def test_wings_of_invention_grants_keywords():
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds())

    wings = _load_impl_card("Wings of Invention", "p1", "p1_wings")
    minion = _make_minion("p1", "p1_flyer", attack=2, defence=2)

    state.register_card(wings)
    state.register_card(minion)
    state.board.squares[pos].units_on_surface.append(minion.instance_id)
    state.board.squares[pos].artifacts_on_surface.append(wings.instance_id)

    # Pick up
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            source_card_id=minion.instance_id,
            target_card_id=wings.instance_id,
            metadata={"track_turn": False},
        ),
        "p1",
    )

    unit = state.get_card(minion.instance_id)
    assert Keyword.AIRBORNE in unit.keywords
    assert Keyword.MOVEMENT_PLUS in unit.keywords

    # Drop removes keywords
    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.DROP_ARTIFACT,
            source_card_id=minion.instance_id,
            target_card_id=wings.instance_id,
        ),
        "p1",
    )

    unit = state.get_card(minion.instance_id)
    assert Keyword.AIRBORNE not in unit.keywords
    assert Keyword.MOVEMENT_PLUS not in unit.keywords


# ---------------------------------------------------------------------------
# Seven-League Boots — Bearer has Movement +7
# ---------------------------------------------------------------------------

def test_seven_league_boots_loads():
    card = _load_impl_card("Seven-League Boots", "p1", "p1_boots")
    assert card.type == CardType.ARTIFACT
    assert card.bearer_effects == [{"type": "keyword_grant", "keyword": "movement_plus"}]


def test_seven_league_boots_grants_movement_plus():
    state = _make_state()
    pos = Position(2, 1)
    _place_site(state, pos, "p1", Thresholds())

    boots = _load_impl_card("Seven-League Boots", "p1", "p1_boots")
    minion = _make_minion("p1", "p1_runner", attack=1, defence=1)

    state.register_card(boots)
    state.register_card(minion)
    state.board.squares[pos].units_on_surface.append(minion.instance_id)
    state.board.squares[pos].artifacts_on_surface.append(boots.instance_id)

    state, _ = resolve_effect(
        state,
        Effect(
            effect_type=EffectType.PICK_UP_ARTIFACT,
            source_card_id=minion.instance_id,
            target_card_id=boots.instance_id,
            metadata={"track_turn": False},
        ),
        "p1",
    )

    unit = state.get_card(minion.instance_id)
    assert Keyword.MOVEMENT_PLUS in unit.keywords

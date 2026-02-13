"""
Attack resolver + bot simulation integration tests.
"""

from __future__ import annotations

import actions as actions_module

from action_types import ActionType, make_attack_site_action, make_attack_unit_action
from bot_strategy import choose_action
from effects import resolve_effects
from models import (
    Avatar,
    Board,
    Card,
    CardType,
    GameState,
    Phase,
    PlayerZones,
    Position,
    Rarity,
    SiteSquare,
)
from storyline import StorylineEventType


def _build_state() -> tuple[GameState, Position]:
    p1_avatar_card = Card(
        instance_id="p1_avatar",
        card_id=1,
        name="P1 Avatar",
        type=CardType.AVATAR,
        owner="p1",
        rarity=Rarity.UNIQUE,
        slug="p1-avatar",
        variant_id=1,
    )
    p2_avatar_card = Card(
        instance_id="p2_avatar",
        card_id=2,
        name="P2 Avatar",
        type=CardType.AVATAR,
        owner="p2",
        rarity=Rarity.UNIQUE,
        slug="p2-avatar",
        variant_id=1,
    )

    state = GameState(
        player_ids=["p1", "p2"],
        p1_avatar=Avatar(card=p1_avatar_card, life=20, max_life=20),
        p2_avatar=Avatar(card=p2_avatar_card, life=20, max_life=20),
        board=Board(),
        p1_zones=PlayerZones(),
        p2_zones=PlayerZones(),
        active_player="p1",
        phase=Phase.MAIN,
        turn=5,
    )
    state.register_card(p1_avatar_card)
    state.register_card(p2_avatar_card)

    combat_pos = Position(2, 1)
    site_card = Card(
        instance_id="enemy_site_2_1",
        card_id=10,
        name="Enemy Site",
        type=CardType.SITE,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="enemy-site",
        variant_id=1,
    )
    state.register_card(site_card)
    state.board.squares[combat_pos] = SiteSquare(position=combat_pos, site=site_card, owner="p2")

    return state, combat_pos


def test_attack_site_causes_lifeloss_not_attacker_damage():
    state, combat_pos = _build_state()
    attacker = Card(
        instance_id="p1_attacker_site",
        card_id=20,
        name="Site Raider",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="site-raider",
        variant_id=1,
        attack=3,
        defence=3,
        summoning_sick=False,
    )
    state.register_card(attacker)
    state.board.squares[combat_pos].units_on_surface.append(attacker.instance_id)

    new_state, result = actions_module.resolve_attack_site(
        state,
        attacker.instance_id,
        combat_pos,
        "p1",
    )

    assert result.valid
    assert new_state.p2_avatar.life == 17
    assert new_state.get_card(attacker.instance_id).damage == 0
    assert new_state.get_card(attacker.instance_id).tapped is True


def test_attack_unit_applies_combat_and_may_kill_attacker():
    state, combat_pos = _build_state()
    attacker = Card(
        instance_id="p1_attacker_unit",
        card_id=21,
        name="Glass Cannon",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="glass-cannon",
        variant_id=1,
        attack=2,
        defence=2,
        summoning_sick=False,
    )
    defender = Card(
        instance_id="p2_defender_unit",
        card_id=22,
        name="Big Defender",
        type=CardType.MINION,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="big-defender",
        variant_id=1,
        attack=3,
        defence=3,
        summoning_sick=False,
    )
    state.register_card(attacker)
    state.register_card(defender)
    state.board.squares[combat_pos].units_on_surface.extend([attacker.instance_id, defender.instance_id])

    new_state, result = actions_module.resolve_attack_unit(
        state,
        attacker.instance_id,
        defender.instance_id,
        "p1",
    )

    assert result.valid
    assert any(card.instance_id == attacker.instance_id for card in new_state.p1_zones.graveyard)
    assert all(card.instance_id != defender.instance_id for card in new_state.p2_zones.graveyard)


def test_simulation_prefers_site_attack_if_attacker_would_die_attacking_avatar_but_site_attack_safe():
    state, combat_pos = _build_state()
    attacker = Card(
        instance_id="p1_sim_attacker",
        card_id=23,
        name="Risky Attacker",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="risky-attacker",
        variant_id=1,
        attack=2,
        defence=2,
        summoning_sick=False,
    )
    dangerous_blocker = Card(
        instance_id="p2_sim_blocker",
        card_id=24,
        name="Dangerous Blocker",
        type=CardType.MINION,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="dangerous-blocker",
        variant_id=1,
        attack=4,
        defence=4,
        summoning_sick=False,
    )
    state.register_card(attacker)
    state.register_card(dangerous_blocker)
    state.board.squares[combat_pos].units_on_surface.extend([attacker.instance_id, dangerous_blocker.instance_id])

    attack_unit = make_attack_unit_action("p1", attacker.instance_id, dangerous_blocker.instance_id)
    attack_site = make_attack_site_action("p1", attacker.instance_id, combat_pos)
    chosen = choose_action(state, [attack_unit, attack_site])

    assert chosen.type == ActionType.ATTACK_SITE


def test_deathsd_and_immunity_behavior():
    state, _ = _build_state()
    state.p2_avatar.life = 1
    state.turn = 9

    state = actions_module.apply_damage_to_avatar(state, "p2", 1)
    assert state.p2_avatar.at_deaths_door is True
    assert state.p2_avatar.deaths_door_immunity_turn == 9
    assert state.game_over is False

    state = actions_module.apply_damage_to_avatar(state, "p2", 5)
    assert state.game_over is False

    state.turn = 10
    state = actions_module.apply_damage_to_avatar(state, "p2", 1)
    assert state.game_over is True
    assert state.winner == "p1"


def test_attack_resolvers_dispatch_storyline_events(monkeypatch):
    state, combat_pos = _build_state()
    attacker = Card(
        instance_id="p1_trigger_attacker",
        card_id=25,
        name="Trigger Attacker",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="trigger-attacker",
        variant_id=1,
        attack=2,
        defence=2,
        summoning_sick=False,
    )
    defender = Card(
        instance_id="p2_trigger_defender",
        card_id=26,
        name="Trigger Defender",
        type=CardType.MINION,
        owner="p2",
        rarity=Rarity.ORDINARY,
        slug="trigger-defender",
        variant_id=1,
        attack=1,
        defence=3,
        summoning_sick=False,
    )
    state.register_card(attacker)
    state.register_card(defender)
    state.board.squares[combat_pos].units_on_surface.extend([attacker.instance_id, defender.instance_id])

    captured_event_types: list[StorylineEventType] = []

    def _fake_enqueue(event):
        return [event]

    def _fake_resolve_storyline_events(current_state, events):
        logs = []
        for event in events:
            captured_event_types.append(event.event_type)
            if event.effects:
                current_state, effect_logs = resolve_effects(
                    current_state,
                    event.effects,
                    event.controller,
                )
                logs.extend(effect_logs)
        return current_state, logs

    monkeypatch.setattr(actions_module, "enqueue_storyline_event", _fake_enqueue)
    monkeypatch.setattr(actions_module, "resolve_storyline_events", _fake_resolve_storyline_events)

    new_state, unit_result = actions_module.resolve_attack_unit(
        state,
        attacker.instance_id,
        defender.instance_id,
        "p1",
    )
    assert unit_result.valid
    new_state.get_card(attacker.instance_id).tapped = False

    site_result_state, site_result = actions_module.resolve_attack_site(
        new_state,
        attacker.instance_id,
        combat_pos,
        "p1",
    )
    assert site_result.valid
    assert site_result_state.p2_avatar.life < new_state.p2_avatar.life
    assert StorylineEventType.ATTACK_UNIT in captured_event_types
    assert StorylineEventType.ATTACK_SITE in captured_event_types

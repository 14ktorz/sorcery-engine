from models import Card, CardType, GameState, Position, Keyword, Region, Rarity
from effects import resolve_effect, Effect, EffectType
from tests.helpers import create_test_minion, create_test_site, create_test_avatar, create_test_decks
from setup import create_initial_game_state
from models import Phase, SiteSquare, Thresholds, ActiveEffect

def _setup_main_state():
    p1_avatar = create_test_avatar("p1", "P1 Avatar")
    p2_avatar = create_test_avatar("p2", "P2 Avatar")
    p1_atlas, p1_spellbook = create_test_decks("p1")
    p2_atlas, p2_spellbook = create_test_decks("p2")
    state = create_initial_game_state(
        p1_id="p1", p2_id="p2", p1_avatar_card=p1_avatar, p2_avatar_card=p2_avatar,
        p1_atlas=p1_atlas, p1_spellbook=p1_spellbook, p2_atlas=p2_atlas, p2_spellbook=p2_spellbook,
        first_player="p1", shuffle_seed=7
    )
    state.active_player = "p1"
    state.phase = Phase.MAIN
    state.p1_mana = 20
    state.p2_mana = 20
    state.p1_zones.hand = []
    state.p2_zones.hand = []
    return state

def _place_site(state, pos: Position, owner: str, thresholds: Thresholds = None) -> SiteSquare:
    if thresholds is None:
        thresholds = Thresholds()
    site = create_test_site(owner, f"site_{owner}_{pos.x}_{pos.y}", thresholds)
    state.register_card(site)
    square = SiteSquare(position=pos, site=site, owner=owner)
    state.board.place_site(pos, square)
    return square

def test_ward_mechanic_prevents_hostile_effect():
    """Test 2.1: Ward prevents a hostile targeted effect and is removed."""
    state = _setup_main_state()
    target = create_test_minion("p2", "Ward Minion", power=2)
    target.keywords.add(Keyword.WARD)
    state.register_card(target)
    
    # P1 tries to deal 2 damage (hostile)
    effect = Effect(effect_type=EffectType.DEAL_DAMAGE, amount=2, target_card_id=target.instance_id, source_card_id="p1_avatar")
    state, logs = resolve_effect(state, effect, "p1")
    
    # Ward should intercept
    assert target.damage == 0
    assert Keyword.WARD not in target.keywords

def test_stealth_mechanic_removed_on_attack():
    """Test 2.2: Stealth is removed when unit attacks."""
    state = _setup_main_state()
    striker = create_test_minion("p1", "Stealth Assassin", power=2)
    striker.keywords.add(Keyword.STEALTH)
    state.register_card(striker)
    
    target = create_test_minion("p2", "Target", power=1)
    state.register_card(target)
    
    # Simulate attack by just applying strike
    from combat import apply_strike
    state = apply_strike(state, striker, target, [])
    
    # In full game, stealth is removed via execute_attack. 
    from decision_engine import execute_action
    from action_types import make_move_and_attack_action
    
    # Set up board so attack is valid
    pos = Position(0, 0)
    _place_site(state, pos, "p1")
    state.board.get_square(pos).units_on_surface.extend([striker.instance_id, target.instance_id])
    striker.summoning_sick = False
    
    action = make_move_and_attack_action(
        player="p1",
        unit_id=striker.instance_id,
        attack_type="unit",
        attack_target_id=target.instance_id,
    )
    execute_action(state, action)
    
    assert Keyword.STEALTH not in striker.keywords

def test_forced_movement_primitive():
    """Test 2.3: Forced movement (closer) moves unit toward source."""
    state = _setup_main_state()
    source_pos = Position(0, 0)
    target_pos = Position(2, 0)
    
    _place_site(state, source_pos, "p1")
    _place_site(state, Position(1, 0), "p1")
    _place_site(state, target_pos, "p1")
    
    source = create_test_minion("p1", "Source", power=1)
    state.register_card(source)
    state.board.get_square(source_pos).units_on_surface.append(source.instance_id)
    
    target = create_test_minion("p2", "Target", power=1)
    state.register_card(target)
    state.board.get_square(target_pos).units_on_surface.append(target.instance_id)
    
    effect = Effect(
        effect_type=EffectType.FORCE_STEP, 
        target_card_id=target.instance_id, 
        source_card_id=source.instance_id,
        metadata={"direction": "closer"}
    )
    state, _ = resolve_effect(state, effect, "p1")
    
    from location_helpers import get_card_location
    loc = get_card_location(state, target.instance_id)
    assert loc.position == Position(1, 0)

def test_site_level_keyword_grant():
    """Test 2.5: Site-level keyword grant evaluation."""
    state = _setup_main_state()
    pos = Position(0, 0)
    _place_site(state, pos, "p1")
    site = state.get_card(state.board.get_square(pos).site.instance_id)
    
    # Add a static ability to the site that grants Spellcaster
    site.static_abilities.append({
        "type": "grant_keyword_here",
        "keyword": "spellcaster",
        "target_filter": "minion"
    })
    
    unit = create_test_minion("p1", "Wizard", power=1)
    state.register_card(unit)
    state.board.get_square(pos).units_on_surface.append(unit.instance_id)
    
    from abilities import _has_keyword_from_site
    assert _has_keyword_from_site(unit, state, Keyword.SPELLCASTER) is True

def test_damage_reduction_combat():
    """Test 2.6: Damage reduction modifier."""
    state = _setup_main_state()
    striker = create_test_minion("p1", "Striker", power=3)
    target = create_test_minion("p2", "Tank", power=1)
    
    # Target has -1 damage taken
    target.static_abilities.append({"type": "damage_reduction", "amount": 1})
    state.register_card(striker)
    state.register_card(target)
    
    from combat import apply_strike
    log = []
    state = apply_strike(state, striker, target, log)
    
    # 3 attack - 1 reduction = 2 damage
    assert target.damage == 2

def test_counting_based_multiplier():
    """Test 2.7: Counting-based effect multipliers."""
    state = _setup_main_state()
    
    # Create 2 spellcasters
    m1 = create_test_minion("p1", "Wizard 1", power=1)
    m1.keywords.add(Keyword.SPELLCASTER)
    m2 = create_test_minion("p1", "Wizard 2", power=1)
    m2.keywords.add(Keyword.SPELLCASTER)
    
    pos = Position(0, 0)
    _place_site(state, pos, "p1")
    state.register_card(m1)
    state.register_card(m2)
    state.board.get_square(pos).units_on_surface.extend([m1.instance_id, m2.instance_id])
    
    # Gain 2 mana per allied spellcaster (2 * 2 = 4)
    state.p1_mana = 0
    from effects import execute_effect_specs
    specs = [
        {
            "type": "gain_mana",
            "amount": {"per": "allied_spellcaster", "multiplier": 2}
        }
    ]
    state, logs = execute_effect_specs(state, specs, "p1")
    assert state.p1_mana == 4

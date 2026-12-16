from models import GameState, Card, CardType, Position, Region, Rarity, Board, SiteSquare
from effects import Effect, EffectType, resolve_effect, execute_effect_specs
from targeting import TargetSpec, TargetKind, Target, validate_target
from tests.helpers import create_test_minion, create_test_site

def _setup_square(state: GameState, pos: Position):
    if pos not in state.board.squares or state.board.squares[pos] is None:
        site = create_test_site("p1", name=f"Site {pos.x},{pos.y}")
        site.instance_id = f"site_{pos.x}_{pos.y}"
        state.register_card(site)
        state.board.squares[pos] = SiteSquare(position=pos, site=site, owner="p1")


def test_targeting_filters(game_state_start):
    """Test 1.2: subtype_filter and rarity_filter in TargetSpec."""
    state = game_state_start
    _setup_square(state, Position(1,1))
    
    # Create test cards
    c1 = create_test_minion("p1", name="Elite Demon")
    c1.sub_types = "demon"
    c1.rarity = Rarity.ELITE
    c1.instance_id = "c1"

    c2 = create_test_minion("p1", name="Ordinary Mortal")
    c2.sub_types = "mortal"
    c2.rarity = Rarity.ORDINARY
    c2.instance_id = "c2"
    
    state.register_card(c1)
    state.register_card(c2)
    state.board.get_square(Position(1,1)).units_on_surface.extend(["c1", "c2"])

    # Test subtype filter
    spec1 = TargetSpec(kind=TargetKind.CARD, allowed_subtypes=("demon",))
    is_valid, _, _, _ = validate_target(state, player="p1", source_id=None, target=Target(card_id="c1"), spec=spec1)
    assert is_valid
    is_valid, _, _, _ = validate_target(state, player="p1", source_id=None, target=Target(card_id="c2"), spec=spec1)
    assert not is_valid

    # Test rarity filter
    spec2 = TargetSpec(kind=TargetKind.CARD, allowed_rarities=(Rarity.ELITE,))
    is_valid, _, _, _ = validate_target(state, player="p1", source_id=None, target=Target(card_id="c1"), spec=spec2)
    assert is_valid
    is_valid, _, _, _ = validate_target(state, player="p1", source_id=None, target=Target(card_id="c2"), spec=spec2)
    assert not is_valid


def test_create_token_each_adjacent(game_state_start):
    """Test 1.3: multi-position token creation scope: each_adjacent."""
    state = game_state_start
    _setup_square(state, Position(2,2))
    _setup_square(state, Position(2,1))
    _setup_square(state, Position(2,3))
    _setup_square(state, Position(1,2))
    _setup_square(state, Position(3,2))

    source = create_test_minion("p1", name="Source")
    source.instance_id = "source"
    state.register_card(source)
    state.board.get_square(Position(2,2)).units_on_surface.append("source")

    # Call _handle_create_token indirectly
    effect = Effect(
        effect_type=EffectType.CREATE_TOKEN,
        source_card_id="source",
        metadata={"token_name": "Skeleton", "scope": "each_adjacent"}
    )
    state, logs = resolve_effect(state, effect, "p1")

    # Tokens should be at adjacent squares (including center)
    adj_squares = state.board.get_adjacent_sites(Position(2,2))
    assert len(adj_squares) == 5 # 2,2; 2,1; 2,3; 1,2; 3,2
    
    tokens_created = 0
    for sq in adj_squares:
        for uid in sq.units_on_surface:
            c = state.get_card(uid)
            if c.name == "Skeleton":
                tokens_created += 1
            
    assert tokens_created == 5


def test_range_n_targeting(game_state_start):
    """Test 1.4: max_range target validation."""
    state = game_state_start
    _setup_square(state, Position(1,1))
    _setup_square(state, Position(1,3))

    source = create_test_minion("p1", name="Source")
    source.instance_id = "source"
    state.register_card(source)
    state.board.get_square(Position(1,1)).units_on_surface.append("source")

    target = create_test_minion("p2", name="Target")
    target.instance_id = "target"
    state.register_card(target)
    state.board.get_square(Position(1,3)).units_on_surface.append("target") # dist = 2

    # Test range 1
    spec_range1 = TargetSpec(kind=TargetKind.CARD, max_range=1)
    is_valid, err, _, _ = validate_target(state, player="p1", source_id="source", target=Target(card_id="target"), spec=spec_range1)
    assert not is_valid
    assert "out of range" in err

    # Test range 2
    spec_range2 = TargetSpec(kind=TargetKind.CARD, max_range=2)
    is_valid, _, _, _ = validate_target(state, player="p1", source_id="source", target=Target(card_id="target"), spec=spec_range2)
    assert is_valid


def test_random_targeting(game_state_start):
    """Test 1.5: random target execution logic."""
    state = game_state_start
    _setup_square(state, Position(1,1))
    
    m1 = create_test_minion("p1", name="M1")
    m1.instance_id = "m1"
    state.register_card(m1)
    state.board.get_square(Position(1,1)).units_on_surface.append("m1")

    specs = [{"type": "deal_damage", "amount": 1, "target": "random_minion"}]
    state, logs = execute_effect_specs(state, specs, "p1", source_card_id="m1")

    # M1 should take damage since it's the only minion
    assert m1.damage == 1


def test_destroy_each(game_state_start):
    """Test 1.6: destroy_each scope logic."""
    state = game_state_start
    _setup_square(state, Position(1,1))

    source = create_test_minion("p1", name="Spell")
    source.type = CardType.MAGIC
    source.instance_id = "source"
    state.register_card(source)

    m1 = create_test_minion("p1", name="M1")
    m1.instance_id = "m1"
    state.register_card(m1)
    state.board.get_square(Position(1,1)).units_on_surface.append("m1")

    a1 = create_test_minion("p2", name="A1")
    a1.type = CardType.ARTIFACT
    a1.instance_id = "a1"
    state.register_card(a1)
    state.board.get_square(Position(1,1)).artifacts_on_surface.append("a1")

    effect = Effect(
        effect_type=EffectType.DESTROY_EACH,
        source_card_id="source",
        target_position=Position(1,1),
        metadata={"scope": "target_site", "target_types": ["minion", "artifact"]}
    )
    state, logs = resolve_effect(state, effect, "p1")

    assert m1.instance_id in [c.instance_id for c in state.p1_zones.graveyard]
    assert a1.instance_id in [c.instance_id for c in state.p2_zones.graveyard]
    
    sq = state.board.get_square(Position(1,1))
    assert len(sq.units_on_surface) == 0
    assert len(sq.artifacts_on_surface) == 0


def test_untap_allies_scope(game_state_start):
    """Test 1.7: tap/untap allies_here/allies_nearby scope logic."""
    state = game_state_start
    _setup_square(state, Position(1,1))

    source = create_test_minion("p1", name="Source")
    source.instance_id = "source"
    state.register_card(source)
    state.board.get_square(Position(1,1)).units_on_surface.append("source")

    m1 = create_test_minion("p1", name="Ally")
    m1.instance_id = "m1"
    m1.tapped = True
    state.register_card(m1)
    state.board.get_square(Position(1,1)).units_on_surface.append("m1")

    m2 = create_test_minion("p2", name="Enemy")
    m2.instance_id = "m2"
    m2.tapped = True
    state.register_card(m2)
    state.board.get_square(Position(1,1)).units_on_surface.append("m2")

    effect = Effect(
        effect_type=EffectType.UNTAP_CARD,
        source_card_id="source",
        metadata={"scope": "allies_here"}
    )
    state, logs = resolve_effect(state, effect, "p1")

    assert not m1.tapped
    assert m2.tapped # Enemy remains tapped

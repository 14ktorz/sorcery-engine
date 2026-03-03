from location_helpers import (
    are_locations_adjacent,
    are_locations_nearby,
    get_card_location,
)
from models import (
    Avatar,
    Board,
    Card,
    CardType,
    GameState,
    Location,
    Phase,
    PlayerZones,
    Position,
    Rarity,
    Region,
    SiteSquare,
    Thresholds,
)


def _base_state() -> GameState:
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
    )
    state.register_card(p1_avatar_card)
    state.register_card(p2_avatar_card)
    return state


def _ensure_site(state: GameState, pos: Position, owner: str, thresholds: Thresholds):
    site = Card(
        instance_id=f"site_{pos.x}_{pos.y}",
        card_id=100 + (pos.x * 10) + pos.y,
        name=f"Site {pos.x},{pos.y}",
        type=CardType.SITE,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug="site",
        variant_id=1,
        thresholds=thresholds,
    )
    state.board.squares[pos] = SiteSquare(position=pos, site=site, owner=owner)
    state.register_card(site)


def test_get_card_location_resolves_all_regions():
    state = _base_state()
    land = Position(1, 1)
    water = Position(2, 1)
    _ensure_site(state, land, "p1", Thresholds(earth=1))
    _ensure_site(state, water, "p1", Thresholds(water=1))

    surface = Card(
        instance_id="surface_unit",
        card_id=10,
        name="Surface Unit",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="surface-unit",
        variant_id=1,
    )
    underground = Card(
        instance_id="underground_unit",
        card_id=11,
        name="Underground Unit",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="underground-unit",
        variant_id=1,
    )
    underwater = Card(
        instance_id="underwater_unit",
        card_id=12,
        name="Underwater Unit",
        type=CardType.MINION,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="underwater-unit",
        variant_id=1,
    )
    artifact = Card(
        instance_id="surface_artifact",
        card_id=13,
        name="Surface Artifact",
        type=CardType.ARTIFACT,
        owner="p1",
        rarity=Rarity.ORDINARY,
        slug="surface-artifact",
        variant_id=1,
    )
    for card in [surface, underground, underwater, artifact]:
        state.register_card(card)

    state.board.squares[land].units_on_surface.append(surface.instance_id)
    state.board.squares[land].units_underground.append(underground.instance_id)
    state.board.squares[water].units_underwater.append(underwater.instance_id)
    state.board.squares[land].artifacts_on_surface.append(artifact.instance_id)

    assert get_card_location(state, surface.instance_id) == Location(land, Region.SURFACE)
    assert get_card_location(state, underground.instance_id) == Location(land, Region.UNDERGROUND)
    assert get_card_location(state, underwater.instance_id) == Location(water, Region.UNDERWATER)
    assert get_card_location(state, artifact.instance_id) == Location(land, Region.SURFACE)


def test_location_adjacent_and_nearby_are_region_aware():
    surface = Location(Position(2, 1), Region.SURFACE)
    underground_same_square = Location(Position(2, 1), Region.UNDERGROUND)
    underground_adjacent = Location(Position(2, 2), Region.UNDERGROUND)

    assert not are_locations_adjacent(surface, underground_same_square, require_same_region=True)
    assert are_locations_adjacent(surface, underground_same_square, require_same_region=False)
    assert not are_locations_nearby(surface, underground_same_square, require_same_region=True)
    assert are_locations_nearby(surface, underground_same_square, require_same_region=False)

    assert are_locations_adjacent(
        underground_same_square,
        underground_adjacent,
        require_same_region=True,
    )
    assert are_locations_nearby(
        underground_same_square,
        underground_adjacent,
        require_same_region=True,
    )

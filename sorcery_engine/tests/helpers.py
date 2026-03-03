"""
Shared fixtures and helpers for engine tests.
"""

from models import Card, CardType, Rarity, Thresholds

def create_test_avatar(owner: str, name: str = "Test Avatar") -> Card:
    """Create an avatar card for testing."""
    return Card(
        instance_id=f"{owner}_avatar_1",
        card_id=1,
        name=name,
        type=CardType.AVATAR,
        owner=owner,
        rarity=Rarity.UNIQUE,
        slug=f"test-{name.lower().replace(' ', '_')}",
        variant_id=1,
        cost=None,
        attack=3,
    )

def create_test_site(
    owner: str,
    name: str = "Test Site",
    thresholds: Thresholds = None,
) -> Card:
    """Create a site card for testing. No threshold effects are attached here;
    the caller must attach them after placing the site on the board (lifecycle rule)."""
    if thresholds is None:
        thresholds = Thresholds(fire=1)
    return Card(
        instance_id=f"{owner}_site_{name.replace(' ', '_')}",
        card_id=100,
        name=name,
        type=CardType.SITE,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=f"test-{name.lower().replace(' ', '_')}",
        variant_id=100,
        cost=None,
        thresholds=thresholds,
        triggered_effects=[
            {"trigger": "on_enter", "effects": [{"type": "gain_mana", "amount": 1, "target": "controller"}]},
            {"trigger": "on_start_of_turn", "effects": [{"type": "gain_mana", "amount": 1, "target": "controller"}]},
        ],
    )

def create_test_minion(
    owner: str,
    name: str = "Test Minion",
    cost: int = 2,
    power: int = 2,
    thresholds: Thresholds = None,
) -> Card:
    """Create a minion card for testing."""
    if thresholds is None:
        thresholds = Thresholds(fire=1)
    return Card(
        instance_id=f"{owner}_minion_{name.replace(' ', '_')}",
        card_id=200,
        name=name,
        type=CardType.MINION,
        owner=owner,
        rarity=Rarity.ORDINARY,
        slug=f"test-{name.lower().replace(' ', '_')}",
        variant_id=200,
        cost=cost,
        attack=power,
        defence=power,
        thresholds=thresholds,
    )

def create_test_decks(owner: str):
    """Create minimal atlas and spellbook for testing."""
    atlas = []
    for i in range(30):
        if i % 3 == 0:
            thresh = Thresholds(fire=1)
        elif i % 3 == 1:
            thresh = Thresholds(water=1)
        else:
            thresh = Thresholds(air=1)
        atlas.append(create_test_site(owner, f"Site_{i}", thresh))

    spellbook = []
    for i in range(60):
        cost = 2 + (i % 4)
        if i % 3 == 0:
            thresh = Thresholds(fire=1)
        elif i % 3 == 1:
            thresh = Thresholds(water=1)
        else:
            thresh = Thresholds(air=1)
        spellbook.append(create_test_minion(owner, f"Minion_{i}", cost, cost, thresh))

    return atlas, spellbook

import json

with open('data/implemented_cards.json', 'r', encoding='utf-8') as f:
    impl_data = json.load(f)

with open('docs/card_analysis_cache.json', 'r', encoding='utf-8') as f:
    cache_data = json.load(f)

impl_cards = impl_data['cards']
impl_names = {c['name'] for c in impl_cards}

next_id = max((c.get('card_id', 0) for c in impl_cards), default=2000) + 1

added = 0
for name, data in cache_data['cards'].items():
    if data['can_implement'] and name not in impl_names:
        new_card = {
            "card_id": next_id,
            "name": name,
            "type": data.get("type", "Minion"),
            "sub_types": data.get("sub_types", []),
            "elements": data.get("elements", []),
            "rarity": data.get("rarity", "Ordinary"),
            "cost": data.get("cost"),
            "fire_threshold": data.get("fire_threshold", 0),
            "water_threshold": data.get("water_threshold", 0),
            "air_threshold": data.get("air_threshold", 0),
            "earth_threshold": data.get("earth_threshold", 0),
            "attack": data.get("attack"),
            "defence": data.get("defense"),
            "life": None,
            "static_effects": [],
            "triggered_effects": [],
            "text": data.get("text", ""),
            "_implementation_notes": "Auto-added from unblocked list."
        }
        impl_cards.append(new_card)
        next_id += 1
        added += 1

impl_data['cards'] = impl_cards
impl_data['total_cards'] = len(impl_cards)

with open('data/implemented_cards.json', 'w', encoding='utf-8') as f:
    json.dump(impl_data, f, indent=2, ensure_ascii=False)

print(f"Added {added} cards.")

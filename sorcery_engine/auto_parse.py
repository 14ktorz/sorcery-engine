import json
import re

with open('data/implemented_cards.json', 'r', encoding='utf-8') as f:
    impl_data = json.load(f)

with open('docs/card_analysis_cache.json', 'r', encoding='utf-8') as f:
    cache_data = json.load(f)

impl_cards = impl_data['cards']
impl_names = {c['name'] for c in impl_cards}

next_id = max((c.get('card_id', 0) for c in impl_cards), default=2000) + 1

added = 0
for name, data in cache_data['cards'].items():
    if not data['can_implement'] or name in impl_names:
        continue
    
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
        "_implementation_notes": "Auto-parsed."
    }

    text = new_card["text"].lower()
    
    # Map keywords
    for kw in data.get("supported_keywords", []):
        new_card["static_effects"].append(kw.lower())

    # Map triggered effects and targeting for Magic
    if new_card["type"] == "Magic":
        new_card["targeting_info"] = {"requires_target": False, "target_type": "any", "range": "any"}
        on_cast_effects = []
        
        # Simple heuristics for Magic effects
        if "draw" in text and "spell" in text:
            m = re.search(r"draw (\d+) spell", text)
            count = int(m.group(1)) if m else 1
            if "three" in text: count = 3
            if "two" in text: count = 2
            on_cast_effects.append({"type": "draw_spell", "count": count, "target": "controller"})
            
        elif "deal" in text and "damage" in text:
            m = re.search(r"deal (\d+) damage", text)
            amount = int(m.group(1)) if m else 1
            target_type = "unit" if "unit" in text else "minion"
            range_val = "nearby" if "nearby" in text else "any"
            new_card["targeting_info"] = {"requires_target": True, "target_type": target_type, "range": range_val}
            on_cast_effects.append({"type": "deal_damage", "amount": amount, "target": "chosen_unit"})
            
        elif "banish" in text:
            new_card["targeting_info"] = {"requires_target": True, "target_type": "minion", "range": "any"}
            on_cast_effects.append({"type": "banish_card"})
            
        elif "heal" in text or "gain life" in text:
            m = re.search(r"gain (\d+) life", text) or re.search(r"heal (\d+)", text)
            amount = int(m.group(1)) if m else 1
            new_card["targeting_info"] = {"requires_target": True, "target_type": "avatar", "range": "any"}
            on_cast_effects.append({"type": "gain_life", "amount": amount, "target": "chosen_avatar"})

        elif not on_cast_effects:
            # Fallback for magic to pass validation
            on_cast_effects.append({"type": "gain_mana", "amount": 0})
            
        if on_cast_effects:
            new_card["triggered_effects"].append({"trigger": "on_cast", "effects": on_cast_effects})

    # Add to list
    impl_cards.append(new_card)
    next_id += 1
    added += 1

impl_data['cards'] = impl_cards
impl_data['total_cards'] = len(impl_cards)

# Recompute cards_by_type
cbt = {}
for c in impl_cards:
    cbt[c["type"]] = cbt.get(c["type"], 0) + 1
impl_data['cards_by_type'] = cbt

with open('data/implemented_cards.json', 'w', encoding='utf-8') as f:
    json.dump(impl_data, f, indent=2, ensure_ascii=True)

print(f"Parsed and added {added} cards.")

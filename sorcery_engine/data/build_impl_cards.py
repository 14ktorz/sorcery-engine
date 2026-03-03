"""Script to regenerate implemented_cards.json with all 97 cards."""
import json
import sys
sys.stdout.reconfigure(encoding='utf-8')

data = {
    "version": "2.0",
    "description": "Implemented cards for Sorcery engine - audited and verified",
    "total_cards": 97,
    "cards_by_type": {
        "Site": 15,
        "Minion": 69,
        "Magic": 6,
        "Artifact": 7
    },
    "cards": []
}

# ===== SITES (15) =====

def vanilla_site_triggers():
    return [
        {"trigger": "on_enter", "effects": [{"type": "gain_mana", "amount": 1, "target": "controller"}]},
        {"trigger": "on_start_of_turn", "effects": [{"type": "gain_mana", "amount": 1, "target": "controller"}]},
    ]

def site(card_id, name, elements, rarity, thresholds, triggered_effects=None, notes="Vanilla site"):
    return {
        "card_id": card_id,
        "name": name,
        "type": "Site",
        "sub_types": [],
        "elements": elements,
        "rarity": rarity,
        "cost": None,
        "fire_threshold": thresholds.get("fire", 0),
        "water_threshold": thresholds.get("water", 0),
        "air_threshold": thresholds.get("air", 0),
        "earth_threshold": thresholds.get("earth", 0),
        "attack": None,
        "defence": None,
        "life": None,
        "static_effects": [],
        "triggered_effects": triggered_effects if triggered_effects else [],
        "ranged_value": 0,
        "text": "",
        "_implementation_notes": notes,
    }

data["cards"].extend([
    site(1000, "Active Volcano", ["fire"], "Exceptional", {"fire": 2}, vanilla_site_triggers()),
    site(1001, "Deep Sea", ["water"], "Exceptional", {"water": 2}, vanilla_site_triggers()),
    site(1003, "Fertile Earth", ["earth"], "Exceptional", {"earth": 2}, vanilla_site_triggers()),
    site(1009, "Mountain Peaks", ["air"], "Exceptional", {"air": 2}, vanilla_site_triggers()),
    site(1047, "Aqueduct", ["earth", "water"], "Exceptional", {"earth": 1, "water": 1}, vanilla_site_triggers()),
    site(1048, "Lighthouse", ["air", "water"], "Exceptional", {"air": 1, "water": 1}, vanilla_site_triggers()),
    site(1049, "Oasis", ["fire", "water"], "Exceptional", {"fire": 1, "water": 1}, vanilla_site_triggers()),
    site(1051, "Ruins", ["air", "fire"], "Exceptional", {"air": 1, "fire": 1}, vanilla_site_triggers()),
    site(1052, "Steppe", ["earth", "fire"], "Exceptional", {"earth": 1, "fire": 1}, vanilla_site_triggers()),
    site(1053, "Windmill", ["air", "earth"], "Exceptional", {"air": 1, "earth": 1}, vanilla_site_triggers()),
    # Ghost Town: neutral, no thresholds, gains mana
    site(1121, "Ghost Town", [], "Exceptional", {}, [
        {"trigger": "on_enter", "effects": [{"type": "gain_mana", "amount": 1}]},
        {"trigger": "on_start_of_turn", "effects": [{"type": "gain_mana", "amount": 1}]},
    ], "Neutral site: provides mana"),
    # Algae Bloom: water, on_enter gain mana + gain threshold air/earth/fire
    site(1122, "Algae Bloom", ["water"], "Ordinary", {"water": 1}, [
        {"trigger": "on_enter", "effects": [
            {"type": "gain_mana", "amount": 1},
            {"type": "gain_threshold", "air": 1, "earth": 1, "fire": 1}
        ]},
        {"trigger": "on_start_of_turn", "effects": [{"type": "gain_mana", "amount": 1}]},
    ], "Site: on_enter gain mana + gain air/earth/fire threshold"),
    # Autumn Bloom: earth, on_enter gain mana + gain threshold air/fire/water
    site(1123, "Autumn Bloom", ["earth"], "Ordinary", {"earth": 1}, [
        {"trigger": "on_enter", "effects": [
            {"type": "gain_mana", "amount": 1},
            {"type": "gain_threshold", "air": 1, "fire": 1, "water": 1}
        ]},
        {"trigger": "on_start_of_turn", "effects": [{"type": "gain_mana", "amount": 1}]},
    ], "Site: on_enter gain mana + gain air/fire/water threshold"),
    # Desert Bloom: fire, on_enter gain mana + gain threshold air/earth/water
    site(1124, "Desert Bloom", ["fire"], "Ordinary", {"fire": 1}, [
        {"trigger": "on_enter", "effects": [
            {"type": "gain_mana", "amount": 1},
            {"type": "gain_threshold", "air": 1, "earth": 1, "water": 1}
        ]},
        {"trigger": "on_start_of_turn", "effects": [{"type": "gain_mana", "amount": 1}]},
    ], "Site: on_enter gain mana + gain air/earth/water threshold"),
    # Twilight Bloom: air, on_enter gain mana + gain threshold earth/fire/water
    site(1125, "Twilight Bloom", ["air"], "Ordinary", {"air": 1}, [
        {"trigger": "on_enter", "effects": [
            {"type": "gain_mana", "amount": 1},
            {"type": "gain_threshold", "earth": 1, "fire": 1, "water": 1}
        ]},
        {"trigger": "on_start_of_turn", "effects": [{"type": "gain_mana", "amount": 1}]},
    ], "Site: on_enter gain mana + gain earth/fire/water threshold"),
])

# ===== MINIONS =====

def minion(card_id, name, elements, rarity, cost, air_th, earth_th, fire_th, water_th,
           attack, defence, sub_types, static_effects, triggered_effects,
           ranged_value=0, text="", notes=""):
    return {
        "card_id": card_id,
        "name": name,
        "type": "Minion",
        "sub_types": sub_types,
        "elements": elements,
        "rarity": rarity,
        "cost": cost,
        "fire_threshold": fire_th,
        "water_threshold": water_th,
        "air_threshold": air_th,
        "earth_threshold": earth_th,
        "attack": attack,
        "defence": defence,
        "life": None,
        "static_effects": static_effects,
        "triggered_effects": triggered_effects,
        "ranged_value": ranged_value,
        "text": text,
        "_implementation_notes": notes,
    }

charge_trigger = [{"trigger": "on_enter", "effects": [{"type": "remove_summoning_sickness"}]}]

# Vanilla and keyword minions from original head file
data["cards"].extend([
    minion(1002, "Eltham Townsfolk", ["earth"], "Ordinary", 1, 0, 1, 0, 0, 2, 2, ["Mortal"], [], [], notes="Vanilla minion"),
    minion(1004, "Ghoul", ["air"], "Ordinary", 3, 1, 0, 0, 0, 3, 3, ["Undead"], [], [], notes="Vanilla minion"),
    minion(1006, "Hellhounds", ["fire"], "Ordinary", 3, 0, 0, 1, 0, 3, 3, ["Demon"], [], [], notes="Vanilla minion"),
    minion(1007, "Horrible Hybrids", ["water"], "Ordinary", 3, 0, 0, 0, 1, 3, 3, ["Monster"], [], [], notes="Vanilla minion"),
    minion(1011, "Noxious Corpse", ["fire"], "Ordinary", 2, 0, 0, 1, 0, 2, 2, ["Undead"], ["lethal"], [], text="Lethal", notes="Keywords: lethal"),
    minion(1012, "Penitent Knight", ["earth"], "Ordinary", 3, 0, 1, 0, 0, 3, 3, ["Knight", "Mortal"], [], [], notes="Vanilla minion"),
    minion(1013, "Plague Rat", ["air"], "Ordinary", 1, 1, 0, 0, 0, 1, 1, ["Beast"], ["lethal"], [], text="Lethal", notes="Keywords: lethal"),
    minion(1015, "Serava Townsfolk", ["water"], "Ordinary", 1, 0, 0, 0, 1, 2, 2, ["Mortal"], [], [], notes="Vanilla minion"),
    minion(1016, "Ten-tonne Slug", ["water"], "Ordinary", 7, 0, 0, 0, 2, 7, 7, ["Monster"], [], [], notes="Vanilla minion"),
    minion(1019, "Wild Fanatic", ["fire"], "Ordinary", 2, 0, 0, 1, 0, 2, 2, ["Mortal"], [], charge_trigger, text="Charge", notes="Charge (remove_summoning_sickness on_enter)"),
    minion(1023, "Wyvern", ["earth"], "Exceptional", 6, 0, 2, 0, 0, 5, 5, ["Beast", "Dragon"], ["airborne"], [], text="Airborne", notes="Keywords: airborne"),
    minion(1024, "Sherwood Huntress", ["air"], "Ordinary", 2, 1, 0, 0, 0, 2, 2, ["Mortal"], ["ranged"], [], ranged_value=1, text="Ranged", notes="Keywords: ranged"),
    minion(1026, "Brown Bears", ["earth"], "Ordinary", 4, 0, 2, 0, 0, 4, 4, ["Beast"], [], [], notes="Vanilla minion"),
    minion(1028, "Plumed Pegasus", ["air"], "Ordinary", 3, 1, 0, 0, 0, 3, 3, ["Beast"], ["airborne"], [], text="Airborne", notes="Keywords: airborne"),
    minion(1029, "Snow Leopard", ["air"], "Ordinary", 1, 1, 0, 0, 0, 2, 2, ["Beast"], [], [], notes="Vanilla minion"),
    minion(1040, "Amazon Warriors", ["earth"], "Ordinary", 5, 0, 1, 0, 0, 5, 5, ["Mortal"], [], [], notes="Vanilla minion"),
    minion(1041, "Autumn Unicorn", ["earth"], "Exceptional", 3, 0, 2, 0, 0, 4, 4, ["Beast"], [], [], notes="Vanilla minion"),
    minion(1042, "Belmotte Longbowmen", ["earth"], "Ordinary", 3, 0, 1, 0, 0, 3, 3, ["Mortal"], ["ranged"], [], ranged_value=1, text="Ranged", notes="Keywords: ranged"),
    minion(1043, "Bosk Troll", ["earth"], "Ordinary", 2, 0, 1, 0, 0, 3, 3, ["Troll"], [], [], notes="Vanilla minion"),
    minion(1044, "Gyre Hippogriffs", ["air"], "Exceptional", 4, 2, 0, 0, 0, 3, 3, ["Beast"], ["airborne"], charge_trigger, text="Airborne, Charge", notes="Keywords: airborne, charge"),
    minion(1045, "Swamp Buffalo", ["water"], "Ordinary", 1, 0, 0, 0, 1, 2, 2, ["Beast"], [], [], notes="Vanilla minion"),
    minion(1046, "Wild Boars", ["earth"], "Ordinary", 1, 0, 1, 0, 0, 2, 2, ["Beast"], [], [], notes="Vanilla minion"),
    minion(1054, "Highland Clansmen", ["air"], "Ordinary", 7, 1, 0, 0, 0, 5, 5, ["Mortal"], [], charge_trigger, text="Charge", notes="Charge (remove_summoning_sickness on_enter)"),
    minion(1055, "Ogre Goons", ["fire"], "Ordinary", 3, 0, 0, 1, 0, 3, 3, ["Ogre"], [], [], notes="Vanilla minion"),
    minion(1056, "Petrosian Cavalry", ["fire"], "Ordinary", 4, 0, 0, 1, 0, 3, 3, ["Mortal"], [], charge_trigger, text="Charge", notes="Charge (remove_summoning_sickness on_enter)"),
    minion(1057, "Raal Dromedary", ["fire"], "Ordinary", 1, 0, 0, 1, 0, 2, 2, ["Beast"], [], [], notes="Vanilla minion"),
    minion(1058, "Sirocco Scorpions", ["fire"], "Ordinary", 2, 0, 0, 1, 0, 2, 2, ["Beast"], ["lethal"], [], text="Lethal", notes="Keywords: lethal"),
    # Apprentice Wizard
    minion(1064, "Apprentice Wizard", ["air"], "Ordinary", 3, 1, 0, 0, 0, 1, 1, ["Mortal"],
           ["spellcaster"],
           [{"trigger": "on_enter", "effects": [{"type": "draw_spell", "count": 1, "target": "controller"}]}],
           text="Spellcaster\n\nGenesis \u2192 Draw a spell.",
           notes="Spellcaster + Genesis: draw spell"),
    # Burrowing / Submerge / Voidwalk cards
    minion(1065, "Cave Trolls", ["earth"], "Ordinary", 3, 0, 1, 0, 0, 3, 3, [],
           ["burrowing"], [], text="Burrowing", notes="Keywords: burrowing"),
    minion(1066, "Palliburrie Bats", ["air"], "Ordinary", 2, 1, 0, 0, 0, 2, 2, [],
           ["airborne", "burrowing"], [], text="Airborne, Burrowing", notes="Keywords: airborne, burrowing"),
    minion(1067, "Swan Maidens", ["water"], "Ordinary", 2, 0, 0, 0, 1, 2, 2, [],
           ["airborne", "submerge"], [], text="Airborne, Submerge", notes="Keywords: airborne, submerge"),
    minion(1068, "Pit Vipers", ["fire"], "Ordinary", 1, 0, 0, 1, 0, 1, 1, [],
           ["burrowing", "lethal"], [], text="Burrowing, Lethal", notes="Keywords: burrowing, lethal"),
    minion(1069, "Muck Lampreys", ["water"], "Ordinary", 2, 0, 0, 0, 1, 2, 2, [],
           ["burrowing", "submerge"], [], text="Burrowing, Submerge", notes="Keywords: burrowing, submerge"),
    minion(1070, "Dirium Fomorians", ["earth"], "Exceptional", 7, 0, 2, 0, 0, 6, 6, [],
           ["burrowing", "submerge"], [], text="Burrowing, Submerge", notes="Keywords: burrowing, submerge"),
    minion(1071, "Muirid Fomorians", ["water"], "Exceptional", 7, 0, 0, 0, 2, 6, 6, [],
           ["burrowing", "submerge"], [], text="Burrowing, Submerge", notes="Keywords: burrowing, submerge"),
    minion(1072, "Coral-Reef Kelpie", ["water"], "Ordinary", 3, 0, 0, 0, 1, 3, 3, [],
           ["submerge"], [], text="Submerge", notes="Keywords: submerge"),
    minion(1073, "Lake Afanc", ["water"], "Ordinary", 4, 0, 0, 0, 1, 3, 3, [],
           ["lethal", "submerge"], [], text="Lethal, Submerge", notes="Keywords: lethal, submerge"),
    minion(1074, "Porcupine Pufferfish", ["water"], "Ordinary", 1, 0, 0, 0, 1, 1, 1, [],
           ["lethal", "submerge"], [], text="Lethal, Submerge", notes="Keywords: lethal, submerge"),
    minion(1075, "Spectral Stalker", ["air"], "Ordinary", 2, 1, 0, 0, 0, 2, 2, [],
           ["voidwalk"], [], text="Voidwalk", notes="Keywords: voidwalk"),
    # Batch 2 minions
    minion(1107, "Broomstick Witch", ["air"], "Ordinary", 2, 1, 0, 0, 0, 2, 2, [],
           ["airborne", "spellcaster"], [], text="Airborne, Spellcaster", notes="Keywords: airborne, spellcaster"),
    minion(1108, "Flaming Skull", ["fire"], "Ordinary", 2, 0, 0, 1, 0, 2, 2, [],
           ["airborne", "fire_spellcaster"], [], text="Airborne, Fire Spellcaster", notes="Keywords: airborne, fire_spellcaster"),
    minion(1109, "Sea Witch", ["water"], "Ordinary", 2, 0, 0, 0, 1, 2, 2, [],
           ["spellcaster", "submerge"], [], text="Spellcaster, Submerge", notes="Keywords: spellcaster, submerge"),
    minion(1110, "Muddy Pigs", ["water"], "Ordinary", 2, 0, 0, 0, 1, 2, 2, [],
           [],
           [{"trigger": "on_destroy", "effects": [{"type": "gain_life", "amount": 3, "target": "controller"}]}],
           text="Deathrite \u2192 You gain 3 life.",
           notes="Deathrite: gain 3 life on destroy"),
    minion(1111, "Kettletop Leprechaun", ["earth"], "Ordinary", 2, 0, 1, 0, 0, 2, 2, [],
           [],
           [{"trigger": "on_destroy", "effects": [{"type": "draw_site", "target": "controller"}]}],
           text="Deathrite \u2192 Draw a site.",
           notes="Deathrite: draw a site on destroy"),
    minion(1112, "Ignited", ["fire"], "Ordinary", 2, 0, 0, 1, 0, 3, 3, [],
           [],
           [
               {"trigger": "on_enter", "effects": [{"type": "remove_summoning_sickness"}]},
               {"trigger": "on_end_of_turn", "effects": [{"type": "destroy_self"}]},
           ],
           text="Charge\n\nDies at the end of your turn.",
           notes="Charge (on_enter) + dies at end of turn (on_end_of_turn)"),
    minion(1113, "Infernal Legion", ["fire"], "Elite", 6, 0, 0, 2, 0, 6, 6, [],
           [],
           [{"trigger": "on_end_of_turn", "effects": [{"type": "deal_damage_to_adjacent", "amount": 3, "exclude_self": True}]}],
           text="At the end of your turn, deal 3 damage to each other adjacent unit.",
           notes="EOT: deal 3 damage to each adjacent unit"),
    minion(1116, "Redbreast Robin", ["fire"], "Ordinary", 1, 0, 0, 1, 0, 1, 1, [],
           ["airborne"],
           [{"trigger": "on_end_of_turn", "effects": [{"type": "deal_damage_to_units_here", "amount": 1, "exclude_self": True}]}],
           text="Airborne\n\nAt the end of your turn, each other unit here takes 1 damage.",
           notes="Airborne + EOT deal 1 damage to each other unit here"),
    minion(1117, "Grandmaster Wizard", ["air"], "Elite", 6, 2, 0, 0, 0, 0, 0, [],
           ["spellcaster"],
           [{"trigger": "on_enter", "effects": [{"type": "draw_spell", "count": 3, "target": "controller"}]}],
           text="Spellcaster\n\nGenesis \u2192 Draw three spells.",
           notes="Spellcaster + Genesis: draw 3 spells"),
    # Alvalinne Dryads
    minion(1126, "\u00c4lvalinne Dryads", ["earth"], "Ordinary", 2, 0, 1, 0, 0, 1, 1, ["Spirit"],
           [],
           [{"trigger": "on_start_of_turn", "effects": [{"type": "gain_mana", "amount": 1, "target": "controller"}]}],
           text="\u00c4lvalinne Dryads provide \u2460.",
           notes="On start of turn: controller gains 1 mana"),
])

# ===== MAGIC SPELLS (6) =====

def spell(card_id, name, elements, rarity, cost, air_th, earth_th, fire_th, water_th,
          text, targeting_info, cast_effects, notes=""):
    return {
        "card_id": card_id,
        "name": name,
        "type": "Magic",
        "sub_types": [],
        "elements": elements,
        "rarity": rarity,
        "cost": cost,
        "fire_threshold": fire_th,
        "water_threshold": water_th,
        "air_threshold": air_th,
        "earth_threshold": earth_th,
        "attack": None,
        "defence": None,
        "life": None,
        "static_effects": [],
        "triggered_effects": [
            {"trigger": "on_cast", "effects": cast_effects}
        ],
        "ranged_value": 0,
        "text": text,
        "targeting_info": targeting_info,
        "_implementation_notes": notes,
    }

data["cards"].extend([
    spell(1017, "Trial by Fire", ["fire"], "Ordinary", 3, 0, 0, 1, 0,
          "May be cast by any ally.\n\nDeal 3 damage to target minion nearby.",
          {"requires_target": True, "target_type": "minion", "range": "nearby", "ally_cast": True},
          [{"type": "deal_damage", "amount": 3, "target": "chosen_unit"}],
          "Deal 3 damage to target nearby minion; may be cast by any ally"),
    spell(1020, "Zap!", ["air"], "Ordinary", 1, 1, 0, 0, 0,
          "Deal 1 damage to target unit.",
          {"requires_target": True, "target_type": "unit", "range": "any"},
          [{"type": "deal_damage", "amount": 1, "target": "chosen_unit"}],
          "Deal 1 damage to any target unit (any range)"),
    spell(1060, "Immolation", ["fire"], "Unique", 1, 0, 0, 3, 0,
          "Deal 7 damage to target minion nearby.",
          {"requires_target": True, "target_type": "minion", "range": "nearby"},
          [{"type": "deal_damage", "amount": 7, "target": "chosen_unit"}],
          "Deal 7 damage to target nearby minion"),
    spell(1061, "Arc Lightning", ["air"], "Ordinary", 4, 2, 0, 0, 0,
          "Deal 4 damage to target nearby unit.",
          {"requires_target": True, "target_type": "unit", "range": "nearby"},
          [{"type": "deal_damage", "amount": 4, "target": "chosen_unit"}],
          "Deal 4 damage to target nearby unit"),
    spell(1062, "Divine Healing", ["earth"], "Exceptional", 1, 0, 3, 0, 0,
          "You gain 7 life.",
          {"requires_target": False},
          [{"type": "gain_life", "amount": 7, "target": "controller"}],
          "Caster gains 7 life"),
    spell(1063, "Fatality", ["air", "fire"], "Exceptional", 3, 1, 0, 1, 0,
          "Kill target wounded minion.",
          {"requires_target": True, "target_type": "wounded_minion", "range": "any"},
          [{"type": "destroy_card", "target": "chosen_unit"}],
          "Kill (=destroy) target wounded minion"),
])

# ===== ARTIFACTS (7) =====

def artifact(card_id, name, elements, rarity, cost, sub_types, bearer_effects,
             triggered_effects=None, text="", notes=""):
    return {
        "card_id": card_id,
        "name": name,
        "type": "Artifact",
        "sub_types": sub_types,
        "elements": elements,
        "rarity": rarity,
        "cost": cost,
        "fire_threshold": 0,
        "water_threshold": 0,
        "air_threshold": 0,
        "earth_threshold": 0,
        "attack": None,
        "defence": None,
        "life": None,
        "static_effects": [],
        "triggered_effects": triggered_effects if triggered_effects else [],
        "bearer_effects": bearer_effects,
        "ranged_value": 0,
        "text": text,
        "_implementation_notes": notes,
    }

data["cards"].extend([
    artifact(1114, "Sword and Shield", [], "Exceptional", 3, ["Weapon"],
             [{"type": "power_bonus", "amount": 2}],
             text="Bearer has +2 power.",
             notes="Bearer: +2 power"),
    artifact(1115, "Mandrake Jars", [], "Exceptional", 1, ["Relic"],
             [{"type": "power_bonus", "amount": 1}, {"type": "keyword_grant", "keyword": "earth_spellcaster"}],
             text="Bearer has +1 power and gains Earth Spellcaster.",
             notes="Bearer: +1 power + earth_spellcaster"),
    artifact(1118, "Sensu of the Fang", [], "Exceptional", 1, ["Relic"],
             [{"type": "power_bonus", "amount": 1}, {"type": "keyword_grant", "keyword": "air_spellcaster"}],
             text="Bearer has +1 power and gains Air Spellcaster.",
             notes="Bearer: +1 power + air_spellcaster"),
    artifact(1127, "Eerie Coral", [], "Exceptional", 1, ["Relic"],
             [{"type": "power_bonus", "amount": 1}, {"type": "keyword_grant", "keyword": "water_spellcaster"}],
             text="Bearer has +1 power and gains Water Spellcaster.",
             notes="Bearer: +1 power + water_spellcaster"),
    artifact(1128, "Hand of Glory", [], "Exceptional", 1, ["Relic"],
             [{"type": "power_bonus", "amount": 1}, {"type": "keyword_grant", "keyword": "fire_spellcaster"}],
             text="Bearer has +1 power and gains Fire Spellcaster.",
             notes="Bearer: +1 power + fire_spellcaster"),
    artifact(1119, "Angel's Egg", [], "Elite", 3, ["Relic"],
             [],
             [{"trigger": "on_end_of_turn", "effects": [{"type": "gain_life", "amount": 1, "target": "controller"}]}],
             text="At the end of each turn, the controller of Angel's Egg's site heals 1 life.",
             notes="EOT: site controller gains 1 life"),
    artifact(1120, "Devil's Egg", [], "Elite", 3, ["Relic"],
             [],
             [{"trigger": "on_end_of_turn", "effects": [{"type": "lose_life", "amount": 1, "target": "controller"}]}],
             text="At the end of each turn, the controller of Devil's Egg's site loses 1 life.",
             notes="EOT: site controller loses 1 life"),
])

# Recount
data["total_cards"] = len(data["cards"])
site_count = sum(1 for c in data["cards"] if c["type"] == "Site")
minion_count = sum(1 for c in data["cards"] if c["type"] == "Minion")
magic_count = sum(1 for c in data["cards"] if c["type"] == "Magic")
artifact_count = sum(1 for c in data["cards"] if c["type"] == "Artifact")
data["cards_by_type"] = {
    "Site": site_count,
    "Minion": minion_count,
    "Magic": magic_count,
    "Artifact": artifact_count,
}

print(f"Total cards: {data['total_cards']}")
print(f"By type: {data['cards_by_type']}")

# Verify card IDs are unique
ids = [c["card_id"] for c in data["cards"]]
if len(ids) != len(set(ids)):
    from collections import Counter
    dups = {k: v for k, v in Counter(ids).items() if v > 1}
    print(f"WARNING: Duplicate card IDs: {dups}")

# Verify card names are unique
names = [(c["name"], c["type"]) for c in data["cards"]]
if len(names) != len(set(names)):
    from collections import Counter
    dups = {k: v for k, v in Counter(names).items() if v > 1}
    print(f"WARNING: Duplicate card names: {dups}")

output_path = "data/implemented_cards.json"
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2, ensure_ascii=True)
print(f"Written to {output_path}")

# Verify it loads back cleanly
with open(output_path, "r", encoding="utf-8") as f:
    check = json.load(f)
print(f"Verification: loaded {len(check['cards'])} cards OK")

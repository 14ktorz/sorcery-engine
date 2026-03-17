"""
Regenerate docs/card_analysis_cache.json.

Run after adding new effect types, keywords, or triggers to the engine:
    python docs/regenerate_card_cache.py

The cache maps every unimplemented card to its required features so future
implementation rounds don't require re-parsing the full 1400+ card database.

Update SUPPORTED_* constants below to reflect the engine's current capabilities
before regenerating.
"""

import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# UPDATE THESE WHEN THE ENGINE GAINS NEW CAPABILITIES
# ---------------------------------------------------------------------------

SUPPORTED_KEYWORDS = [
    "Airborne",
    "Burrowing",
    "Submerge",
    "Voidwalk",
    "Lethal",
    "Charge",
    "Spellcaster",
    "Strike First",
    "Immobile",
    "Landbound",
    "Waterbound",
    "Ranged",
    "Movement +",
]

SUPPORTED_TRIGGERS = [
    "Genesis",        # on_enter
    "Deathrite",      # on_destroy
    "end of your turn",   # on_end_of_turn
    "start of your turn", # on_start_of_turn
    "strikes a unit",     # on_strike_unit
]

# (effect_name, regex_pattern) — add new rows as engine effects are implemented
SUPPORTED_EFFECTS_PATTERNS: list[tuple[str, str]] = [
    ("gain_life",         r"heal \d+|gain \d+ life|you heal \d+"),
    ("lose_life",         r"lose \d+ life"),
    ("draw_spell",        r"draw a spell|draw \d+ spell"),
    ("draw_site",         r"draw a site|draw \d+ site"),
    ("deal_damage_here",  r"deal \d+ damage to each (other )?(unit|minion) here"),
    ("deal_damage_nearby",r"deal \d+ damage to each (other )?(unit|minion) (at |in )?nearby|deal \d+ damage to (each|all) adjacent"),
    ("destroy_self",      r"dies at the end|die at the end"),
    ("deal_damage_target",r"deal \d+ damage to (target|nearby) (unit|minion)"),
    ("create_token",      r"(create|summon) \d+ .* tokens?|put \d+ .* tokens?"),
    ("tap_ability",       r"tap →|taps? →"),
    ("gain_mana",         r"gain \d+ mana|gains? \d+ mana"),
]

# Features that block implementation — add/remove as engine evolves
# NOTE: "tap" removed — tap-activated abilities are fully supported
# NOTE: "token" removed — token creation (CREATE_TOKEN) is fully supported
UNSUPPORTED_PATTERNS: list[tuple[str, str]] = [
    ("banish",                r"\bbanish\b"),
    ("discard",               r"\bdiscard\b"),
    ("silence",               r"\bsilence\b"),
    ("transform",             r"transform|becomes?\s+a"),
    ("sacrifice",             r"\bsacrifice\b"),
    ("ward",                  r"\bward\b"),
    ("disabled",              r"\bdisabled\b|\bdisable\b"),
    ("stealth",               r"\bstealth\b"),
    ("search_deck",           r"from your (deck|collection|cemetery)"),
    ("gain_control",          r"gain control"),
    ("choose_target",         r"→ (kill|destroy|banish|deal) target"),
    ("conditional",           r"if (an ally|an enemy|there are|you control)"),
    ("conditional_keywords",  r"has (airborne|charge|lethal|ranged) if|while"),
    ("lure",                  r"must attack|can't retreat|forced"),
    ("aura_buff",             r"(allied|other) (minions?|units?) (have|get) [+-]\d+ power"),
    ("copy",                  r"\bcopy\b"),
    ("return_hand",           r"return (to|.*) hand"),
    ("site_damage",           r"damage to this site|damage to (a|the) site"),
    ("counting",              r"for each (minion|site|unit|faerie|giant|undead)"),
    ("carry",                 r"carry|carried by"),
    ("subtype_restriction",   r"target (undead|demon|giant|beast|angel|mortal|faerie|evil|unique|elite) minion"),
    ("phase_advance",         r"proceed to|advance (the )?(end|start)"),
    ("peek",                  r"reveal|look at"),
    ("shuffle",               r"shuffle"),
    ("phase_cost",            r"\(\d+\)\s+→"),
    ("summon_from_collection",r"from your collection|summon.*from your"),
    ("teleport",              r"teleport|anywhere in the realm"),
    ("movement_restriction",  r"can't attack sites|can't (move|retreat)|moves? freely"),
    ("site_restriction",      r"must be cast (to|at) (a|an|the) (outer|corner|adjacent|water|land)"),
    ("cast_restriction",      r"must be cast (burrowed|submerged|to a)"),
]

# ---------------------------------------------------------------------------


def detect_features(text: str) -> dict:
    tl = text.lower()
    features: dict = {
        "supported_keywords": [],
        "supported_triggers": [],
        "supported_effects": [],
        "unsupported_features": [],
        "can_implement": False,
        "notes": "",
    }

    for kw in SUPPORTED_KEYWORDS:
        if kw.lower() in tl:
            features["supported_keywords"].append(kw)

    for trig in SUPPORTED_TRIGGERS:
        if trig.lower() in tl:
            features["supported_triggers"].append(trig)

    for eff_name, pattern in SUPPORTED_EFFECTS_PATTERNS:
        if re.search(pattern, tl):
            features["supported_effects"].append(eff_name)

    for feat_name, pattern in UNSUPPORTED_PATTERNS:
        if re.search(pattern, tl):
            features["unsupported_features"].append(feat_name)

    if not text.strip():
        features["can_implement"] = True
        features["notes"] = "vanilla (no abilities)"
    elif features["unsupported_features"]:
        features["can_implement"] = False
        features["notes"] = "needs: " + ", ".join(features["unsupported_features"])
    elif features["supported_keywords"] or features["supported_effects"] or features["supported_triggers"]:
        features["can_implement"] = True
    else:
        # Has text but nothing matched — treat as unknown/unsupported
        features["can_implement"] = False
        features["notes"] = "text not recognised by pattern matcher — review manually"

    return features


def main() -> None:
    with open(ROOT / "data" / "cards_database.json", encoding="utf-8") as f:
        db = json.load(f)
    with open(ROOT / "data" / "implemented_cards.json", encoding="utf-8") as f:
        impl = json.load(f)

    impl_names = {c["name"] for c in impl["cards"]}
    all_cards = db if isinstance(db, list) else db.get("cards", [])

    result: dict = {
        "generated": str(date.today()),
        "description": (
            "Feature analysis cache for unimplemented cards. "
            "Regenerate with: python docs/regenerate_card_cache.py"
        ),
        "supported_keywords": SUPPORTED_KEYWORDS,
        "supported_triggers": SUPPORTED_TRIGGERS,
        "supported_effects": [e[0] for e in SUPPORTED_EFFECTS_PATTERNS],
        "cards": {},
    }

    seen: set[str] = set()
    for card in all_cards:
        name = card.get("name", "")
        if name in impl_names or name in seen:
            continue
        seen.add(name)

        ctype = card.get("type", "")
        if ctype not in ("Minion", "Magic", "Site", "Artifact", "Aura"):
            continue

        text = card.get("rulesText", "") or ""
        feats = detect_features(text)

        result["cards"][name] = {
            "type": ctype,
            "sub_types": card.get("subType", []),
            "elements": card.get("elements", []),
            "rarity": card.get("rarity", ""),
            "cost": card.get("cost"),
            "attack": card.get("attack"),
            "defense": card.get("defense"),
            "fire_threshold": card.get("fireThreshold", 0),
            "water_threshold": card.get("waterThreshold", 0),
            "air_threshold": card.get("airThreshold", 0),
            "earth_threshold": card.get("earthThreshold", 0),
            "text": text,
            **feats,
        }

    # Compute summary
    implementable = [n for n, v in result["cards"].items() if v["can_implement"]]
    by_blocker: dict[str, int] = {}
    for v in result["cards"].values():
        if not v["can_implement"]:
            for feat in v["unsupported_features"]:
                by_blocker[feat] = by_blocker.get(feat, 0) + 1

    result["summary"] = {
        "total_unimplemented": len(result["cards"]),
        "can_implement_now": len(implementable),
        "cannot_implement": len(result["cards"]) - len(implementable),
        "blockers": dict(sorted(by_blocker.items(), key=lambda x: -x[1])),
    }

    out_path = ROOT / "docs" / "card_analysis_cache.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"Cache written to {out_path}")
    print(f"  Total unimplemented:  {result['summary']['total_unimplemented']}")
    print(f"  Can implement now:    {result['summary']['can_implement_now']}")
    print(f"  Cannot implement yet: {result['summary']['cannot_implement']}")
    print("  Top blockers:")
    for feat, cnt in list(result["summary"]["blockers"].items())[:10]:
        print(f"    {feat}: {cnt} cards")


if __name__ == "__main__":
    main()

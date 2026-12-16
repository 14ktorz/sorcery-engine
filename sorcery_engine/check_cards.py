import json
with open('docs/card_analysis_cache.json', 'r', encoding='utf-8') as f:
    d = json.load(f)

cards = [c for c in d['cards'].values() if c['can_implement']]
print(f'Total: {len(cards)}')
print(f"Magic: {len([c for c in cards if c['type'] == 'Magic'])}")
print(f"Minion: {len([c for c in cards if c['type'] == 'Minion'])}")
print(f"Site: {len([c for c in cards if c['type'] == 'Site'])}")
print(f"Artifact: {len([c for c in cards if c['type'] == 'Artifact'])}")
print(f"Aura: {len([c for c in cards if c['type'] == 'Aura'])}")

no_text = [c for c in cards if not c.get('text')]
print(f'With NO text (Vanilla): {len(no_text)}')

simple = [c for c in cards if not c.get('supported_effects') and not c.get('supported_triggers')]
print(f'Simple (keywords only or none): {len(simple)}')

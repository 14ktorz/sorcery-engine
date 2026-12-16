import json
import os
from collections import defaultdict
from pathlib import Path

def generate_cards_md():
    base_dir = Path(__file__).parent
    cards_json_path = base_dir / 'data' / 'implemented_cards.json'
    cards_md_path = base_dir / 'CARDS.md'
    
    with open(cards_json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
        
    cards = data.get('cards', [])
    
    # Group by type
    cards_by_type = defaultdict(list)
    for card in cards:
        card_type = card.get('type', 'Unknown')
        name = card.get('name', 'Unknown')
        if card.get('is_token'):
            name += " *(token)*"
        cards_by_type[card_type].append(name)
        
    for type_list in cards_by_type.values():
        type_list.sort()
        
    total_cards = len(cards)
    
    # Standard order
    types_order = ['Avatar', 'Magic', 'Site', 'Minion', 'Artifact', 'Aura']
    
    lines = []
    lines.append('# Cartas Implementadas\n')
    lines.append(f'_Total: {total_cards} cartas — atualizado automaticamente via `generate_docs.py` usando `data/implemented_cards.json`_\n')
    
    for t in types_order:
        lines.append('---\n')
        if t in cards_by_type:
            ctype_cards = cards_by_type[t]
            lines.append(f'## {t} ({len(ctype_cards)})\n')
            for name in ctype_cards:
                lines.append(f'- {name}')
        else:
            lines.append(f'## {t} (0)\n')
            if t == 'Aura':
                lines.append('_(nenhuma implementada)_')
            elif t == 'Artifact':
                lines.append('_(nenhum implementado)_')
            else:
                lines.append('_(nenhum implementado)_')
        lines.append('')
        
    # Write to file
    with open(cards_md_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
        
    print(f"✅ Generated {cards_md_path} with {total_cards} cards.")

if __name__ == '__main__':
    generate_cards_md()

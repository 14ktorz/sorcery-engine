import os
import json 

print(f"Tamanho do PDF: {os.path.getsize(r'data\SorceryRulebook_compressed.pdf') / 1024:.2f} KB")
print(f"Tamanho do JSON: {os.path.getsize(r'data\cards_database.json') / 1024:.2f} KB")
print(f"Tamanho do txt: {os.path.getsize(r'data\manual_limpo.txt') / 1024:.2f} KB")
print(f"Tamanho do txt das cartas: {os.path.getsize(r'data\cards_compacto.txt') / 1024:.2f} KB")

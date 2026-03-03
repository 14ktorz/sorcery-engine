from google import genai
from google.genai import types
import json
from pypdf import PdfReader

api_key = "AIzaSyBO1srZt7tiyIPTnMVGxtTY_tzO0dmNDLI"
client = genai.Client(api_key=api_key)

rules_path = "manual_limpo.txt"
cards_database_path = "cards_compacto.txt"

def load_rules(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        return f.read()

def load_cards(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        return f.read()
    
rules = load_rules(rules_path)
cards_database = load_cards(cards_database_path)

instrucao_sistema = f"""
Você é um motor de regras estrito para um jogo de cartas. 
Sua única fonte de verdade é o CONTEXTO fornecido abaixo.

REGRAS CRÍTICAS:
1. Se o usuário narrar uma jogada que viola o PDF de regras, interrompa e explique o erro.
2. Se uma carta mencionada não estiver no JSON, diga que a carta é inválida.
3. NUNCA use conhecimentos externos de outros jogos.
4. Mantenha um log da partida (quais cartas foram jogadas e pontos acumulados).

--- CONTEXTO DO JOGO (PDF) ---
{rules}

--- BANCO DE DADOS DE CARTAS (JSON) ---
{json.dumps(cards_database, indent=2, ensure_ascii=False)}
"""

# --- 4. INICIANDO O CHAT ---
# No novo SDK, as instruções de sistema vão na criação do chat ou na config do modelo
chat = client.chats.create(
    model="gemini-3-flash-preview",
    config=types.GenerateContentConfig(
        system_instruction=instrucao_sistema,
        temperature=0.1, # Deixando mais determinístico (menos criativo)
    )
)

print("--- SORCERY ENGINE ATIVADA (SDK NOVO) ---")

while True:
    user_input = input("Você: ")
    if user_input.lower() in ["sair", "exit"]:
        break
        
    response = chat.send_message(user_input)
    usage = response.usage_metadata
    print(f"--- CUSTO DA RODADA ---")
    print(f"Prompt (Input): {usage.prompt_token_count} tokens")
    print(f"Resposta (Output): {usage.candidates_token_count} tokens")
    print(f"Total: {usage.total_token_count} tokens")

    print(f"\nJuiz: {response.text}\n")

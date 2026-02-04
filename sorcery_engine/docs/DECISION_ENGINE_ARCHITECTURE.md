# Decision Engine Architecture

## Visão Geral

Este documento descreve a nova arquitetura de decisão para a engine de Sorcery: Contested Realm. O sistema foi reestruturado para separar claramente:

1. **Representação de Ações** (dados puros)
2. **Enumeração de Ações** (geração de ações legais)
3. **Avaliação de Estados** (heurística de pontuação)
4. **Motor de Decisão** (orquestração)

## Motivação

### Problemas com a Abordagem Anterior

Os bots anteriores (`bot_basic.py`, `bot_improved.py`) tinham lógica hardcoded:

```python
# Prioridades fixas
if pode_jogar_site:
    joga_site()
elif pode_conjurar_minion:
    conjura_minion()
elif pode_mover_ou_atacar:
    move_ou_ataca()
else:
    pass
```

Problemas:
- Prioridades arbitrárias e inflexíveis
- Difícil adicionar novas ações
- Impossível comparar ações de tipos diferentes
- Lógica misturada com decisão estratégica

### Nova Abordagem

```python
# Enumera TODAS as ações possíveis
acoes = enumerate_legal_actions(estado)

# Avalia cada uma
for acao in acoes:
    novo_estado = simular(acao)
    pontuacao = avaliar(novo_estado)

# Escolhe a melhor
melhor_acao = max(acoes, key=pontuacao)
```

Vantagens:
- Separação clara de responsabilidades
- Fácil testar cada componente
- Fácil melhorar avaliação sem tocar enumeração
- Preparado para busca mais profunda no futuro

## Arquitetura

### 1. action_types.py - Representação de Ações

Define `Action` como uma dataclass imutável:

```python
@dataclass(frozen=True)
class Action:
    type: ActionType  # "play_site", "cast_minion", etc.
    player: Literal["p1", "p2"]
    card: Optional[Card] = None
    target_position: Optional[Position] = None
    minion_id: Optional[str] = None
    defender_id: Optional[str] = None
```

**Princípio**: Ações são apenas dados, sem lógica.

### 2. action_enumeration.py - Geração de Ações

Usa as funções de validação existentes da engine para gerar todas as ações legais:

```python
def enumerate_legal_actions(state: GameState, player: str) -> List[Action]:
    actions = []
    
    # Para cada tipo de ação, tenta todas as combinações
    actions.extend(_enumerate_play_site_actions(state, player))
    actions.extend(_enumerate_cast_minion_actions(state, player))
    actions.extend(_enumerate_move_actions(state, player))
    actions.extend(_enumerate_attack_unit_actions(state, player))
    actions.extend(_enumerate_attack_site_actions(state, player))
    
    return actions
```

**Princípio**: A engine é a única fonte de verdade. Usamos `validate_*` para verificar legalidade.

### 3. state_evaluation.py - Avaliação de Estados

Função simples e declaradamente imperfeita:

```python
def evaluate_state(state: GameState, perspective: str) -> float:
    score = 0.0
    
    # Recursos básicos
    score += avatar.life * 10.0
    score += num_sites * 5.0
    score += num_minions * 3.0
    score += total_power * 1.0
    
    # Retorna diferença com oponente
    return our_score - opponent_score
```

**Princípio**: Avaliação simples por design. Melhorias futuras devem ser incrementais e testadas.

### 4. decision_engine.py - Orquestração

Integra os componentes acima:

```python
def choose_action(state: GameState, player: str) -> Action:
    # 1. Enumera ações legais
    actions = enumerate_legal_actions_with_pass(state, player)
    
    # 2. Avalia cada uma (1 passo à frente)
    best_action = None
    best_score = float('-inf')
    
    for action in actions:
        new_state = execute_action(state, action)
        score = evaluate_state(new_state, player)
        
        if score > best_score:
            best_score = score
            best_action = action
    
    return best_action
```

**Princípio**: Busca rasa (1 passo) por enquanto. Arquitetura permite estender para busca profunda.

## Uso

### Bot Simples

```python
from bot_decision import choose_action

def bot_turn(state: GameState) -> Tuple[str, Any]:
    return choose_action(state)
```

### Integração com Game Runner

O `bot_decision.py` mantém compatibilidade com a interface existente:

```python
# game_runner.py pode usar bot_decision como drop-in replacement
from bot_decision import choose_action as bot_function
```

### Análise e Debugging

```python
from decision_engine import evaluate_all_actions, explain_choice

# Ver todas as ações avaliadas
evaluations = evaluate_all_actions(state, "p1")
for action, score, resulting_state in evaluations:
    print(f"{action}: {score:.2f}")

# Explicação legível
explanation = explain_choice(state, "p1", verbose=True)
print(explanation)
```

## Limitações Atuais (Por Design)

### O que NÃO está implementado

1. **Busca Profunda**
   - Apenas 1 passo de lookahead
   - TODO: Minimax, alpha-beta, MCTS

2. **Habilidades Especiais**
   - Texto de carta não é parseado
   - TODO: Sistema de habilidades

3. **Heurísticas Avançadas**
   - Avaliação muito simples
   - Não considera posicionamento, ameaças, etc.
   - TODO: Melhorias incrementais

4. **Modelagem de Oponente**
   - Não prevê ações do oponente
   - TODO: Adversarial search

### Por que essas limitações são OK agora

A arquitetura está preparada para essas melhorias. O importante é que:

- **Separação clara** permite melhorar cada parte independentemente
- **Engine como fonte de verdade** evita duplicação de lógica
- **Testes isolados** facilitam validação de melhorias
- **Interface estável** permite experimentos sem quebrar código

## Próximos Passos

### Curto Prazo (Manter arquitetura, melhorar qualidade)

1. **Testar o sistema**
   - Rodar partidas completas
   - Comparar com bots anteriores
   - Validar que não há regressões

2. **Adicionar ações faltantes**
   - Ataque a avatar (se ainda não coberto)
   - Outras ações quando implementadas

3. **Melhorar avaliação gradualmente**
   - Começar com posicionamento
   - Adicionar ameaças imediatas
   - Considerar mana efficiency

### Médio Prazo (Expandir capacidades)

4. **Adicionar busca de 2-3 passos**
   - Minimax simples
   - Alpha-beta pruning
   - Testar vs busca de 1 passo

5. **Sistema de habilidades**
   - Parser de texto de carta
   - Representação formal de efeitos
   - Integrar com enumeração

### Longo Prazo (IA avançada)

6. **Aprendizado**
   - MCTS com simulações
   - Neural network para avaliação
   - Reinforcement learning

## Exemplos de Código

### Exemplo 1: Enumerar e Listar Ações

```python
from models import GameState
from action_enumeration import enumerate_legal_actions_with_pass

def print_all_legal_actions(state: GameState, player: str):
    actions = enumerate_legal_actions_with_pass(state, player)
    print(f"Legal actions for {player}:")
    for i, action in enumerate(actions):
        print(f"  {i+1}. {action}")
```

### Exemplo 2: Comparar Avaliações

```python
from state_evaluation import evaluate_state

def compare_positions(state1: GameState, state2: GameState, player: str):
    eval1 = evaluate_state(state1, player)
    eval2 = evaluate_state(state2, player)
    
    print(f"State 1: {eval1:.2f}")
    print(f"State 2: {eval2:.2f}")
    print(f"Difference: {eval2 - eval1:.2f}")
    
    if eval2 > eval1:
        print("State 2 is better")
    elif eval2 < eval1:
        print("State 1 is better")
    else:
        print("States are equal")
```

### Exemplo 3: Simular Múltiplas Ações

```python
from decision_engine import execute_action
from action_enumeration import enumerate_legal_actions

def simulate_all_actions(state: GameState, player: str):
    actions = enumerate_legal_actions(state, player)
    
    results = []
    for action in actions:
        new_state, validation = execute_action(state, action)
        if validation.valid:
            results.append((action, new_state))
    
    return results
```

## Perguntas Frequentes

### P: Por que não usar a lógica de prioridade hardcoded?
**R**: Prioridades fixas são inflexíveis. A avaliação permite comparar ações de tipos diferentes objetivamente.

### P: A avaliação simples não é ruim?
**R**: Sim, por design! Começamos simples e melhoramos incrementalmente. A arquitetura facilita isso.

### P: Por que apenas 1 passo de lookahead?
**R**: Simplicidade primeiro. Busca profunda vem depois, quando validarmos que a arquitetura funciona.

### P: Como adiciono uma nova ação?
**R**: 
1. Adicione o tipo em `action_types.py`
2. Adicione função de enumeração em `action_enumeration.py`
3. Adicione execução em `decision_engine.py:execute_action`
4. Pronto! A avaliação já funciona automaticamente.

### P: Como melhoro a estratégia?
**R**: Comece melhorando `state_evaluation.py`. Adicione pesos melhores, considere posição, ameaças, etc. Teste contra versão anterior.

## Conclusão

Esta arquitetura fornece uma base sólida e extensível para IA no jogo. A separação clara de responsabilidades facilita testes, melhorias e manutenção.

A simplicidade atual é intencional - permite validar a arquitetura antes de adicionar complexidade.

O sistema está pronto para receber:
- Habilidades de cartas
- Busca mais profunda
- Avaliação mais sofisticada
- Modelagem de oponente
- Aprendizado de máquina

Tudo isso sem precisar reestruturar o código base.

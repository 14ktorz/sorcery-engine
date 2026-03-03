# Sorcery: Contested Realm — Game Engine

Engine de simulação para o jogo de cartas Sorcery: Contested Realm.

**Fontes canônicas**: `data/SorceryRulebook_compressed.pdf` (Rulebook December 2025), `data/codex.csv`, `data/faq.csv`.
**Base canônica de cartas**: `data/cards_database.json` (1474 cartas).
**Cartas implementadas**: `data/implemented_cards.json` (59 cartas jogáveis pela engine).

---

## Como rodar

```bash
cd sorcery_engine
PYTHONPATH=src python game_runner.py
```

Roda uma partida completa entre dois bots (configuração atual padrão: P1 Air vs P2 Air). O jogo termina por death blow ou limite de turnos.

---

## Estrutura do Projeto

```
sorcery_engine/
├── game_runner.py               # Orquestrador principal (pipeline: enumerate → choose → execute)
├── data/
│   ├── SorceryRulebook_compressed.pdf
│   ├── cards_database.json      # 1474 cartas (fonte canônica, não usado diretamente pela engine)
│   ├── implemented_cards.json   # 59 cartas prontas (fonte ativa da engine)
│   ├── codex.csv                # Regras complementares
│   └── faq.csv                  # FAQ oficial
├── src/
│   ├── models.py                # Estruturas de dados: GameState, Card, Board, Position, etc.
│   ├── actions.py               # Validação e execução de todas as ações do jogo
│   ├── action_types.py          # Enum ActionType + dataclass Action (imutável)
│   ├── action_enumeration.py    # Enumera todas ações legais para um jogador
│   ├── decision_engine.py       # Executa ações, simula lookahead
│   ├── bot_strategy.py          # Heurísticas dos bots (escolha de ação)
│   ├── abilities.py             # Verificação de keywords (Airborne, Lethal, etc.)
│   ├── combat.py                # Resolução de combate (Strike First, Lethal, múltiplos combatentes)
│   ├── defend.py                # Sistema de Defend (triggered ability)
│   ├── intercept.py             # Sistema de Intercept (triggered ability)
│   ├── effects.py               # Primitivas de efeito (draw, damage, tap, move, destroy, etc.)
│   ├── magic_spells.py          # Implementação de magics individuais
│   ├── movement.py              # Validação e execução de movimento
│   ├── setup.py                 # Criação do estado inicial, posição dos avatars
│   ├── implemented_cards_loader.py  # Carrega e constrói decks a partir de implemented_cards.json
│   ├── targeting.py             # Sistema de targeting para spells/abilities
│   ├── storyline.py             # Infraestrutura de Storyline (event queue)
│   ├── storyline_keywords.py    # Keywords canônicas para Storyline
│   ├── triggers.py              # Sistema de triggers (stub)
│   ├── state_consistency.py     # Validação de invariantes do estado
│   ├── state_evaluation.py      # Avaliação heurística do estado (para bots)
│   ├── effect_preview.py        # Preview de efeitos (para decisões do bot)
│   └── execution_mode.py        # Enum REAL vs SIMULATION
└── tests/                       # Testes unitários
```

---

## Estado da Engine — Auditoria vs. Rulebook (Fevereiro 2026)

### Legenda
- ✅ Implementado e funcional
- ⚠️ Parcialmente implementado
- ⬜ Não implementado

---

### 1. Estrutura do Jogo

| Regra | Status | Notas |
|-------|--------|-------|
| Turn sequence (Start → Main → End) | ✅ | |
| Start: untap all, provide mana, trigger start abilities, draw | ✅ | Triggers de start são stub |
| Main: cast spells, activate abilities, any order | ✅ | |
| End: trigger end abilities, heal minions, clear effects | ✅ | Triggers de end são stub |
| First player não draw no turn 1 | ✅ | |
| Win: death blow | ✅ | Death's Door completo |
| Win: empty deck → immediate loss | ✅ | |

### 2. Mana e Casting

| Regra | Status | Notas |
|-------|--------|-------|
| Mana: 1 por site controlado, refresh no start | ✅ | |
| Mana: site novo dá 1 mana ao entrar | ✅ | |
| Elemental threshold/affinity | ✅ | |
| Multi-element threshold (ex: 1 Air + 2 Water) | ✅ | Thresholds struct suporta |
| Mana perdida no end of turn | ✅ | |

### 3. Tipos de Carta

| Tipo | Status | Notas |
|------|--------|-------|
| Avatar | ✅ | Genérico (não usa cartas reais de Avatar do DB) |
| Sites | ✅ | 10 sites únicos implementados |
| Minions | ✅ | 43 minions únicos implementados |
| Artifacts | ⚠️ | Pick up/drop funcional, bearer effects NÃO implementados, 0 cartas |
| Auras | ⬜ | Sem implementação |
| Magics | ⚠️ | 6 spells funcionais (Zap!, Trial by Fire, Immolation, Arc Lightning, Divine Healing, Fatality). Resto ainda não implementado |

### 4. Basic Abilities (todas as units têm)

| Ability | Status | Notas |
|---------|--------|-------|
| Move and Attack | ✅ | Move 1 step + optional attack |
| Defend | ✅ | Triggered na vez do oponente, move to attack location |
| Intercept | ✅ | Triggered após move sem attack do oponente |
| Pick Up (artifacts) | ✅ | |
| Drop (artifacts) | ✅ | |

### 5. Board e Navegação

| Regra | Status | Notas |
|-------|--------|-------|
| Grid 5x4 | ✅ | |
| Void (quadrados sem site) | ✅ | |
| Surface | ✅ | Tudo acontece na surface atualmente |
| Underground/Underwater | ⚠️ | Slice V0 jogável de Burrowing/Submerge implementado (cast, movimento vertical/horizontal, ataque em mesma região); regras avançadas pendentes |
| Adjacent (ortogonal + mesmo quadrado) | ✅ | |
| Nearby (3x3 incluindo diagonais) | ✅ | |
| Steps | ✅ | |
| Rubble (site destruído → rubble) | ⬜ | Sites destruídos viram void |
| Site placement (void/rubble, adjacent to own site) | ✅ | Sem rubble |

### 6. Combate

| Regra | Status | Notas |
|-------|--------|-------|
| Fight: strikes simultâneos, damage = power | ✅ | |
| Strike First | ✅ | |
| Lethal (qualquer dano positivo mata) | ✅ | |
| Damage acumula em minions, ≥ power → morre | ✅ | |
| Damage em avatar → perde vida | ✅ | |
| Death's Door (vida=0 → immunity turn → death blow) | ✅ | |
| Attack site → life loss (não damage, não death blow) | ✅ | |
| Airborne targeting (só Airborne/Ranged atacam) | ✅ | |
| Multi-combatant damage allocation | ⚠️ | Fallback: resolve 1v1 com primeiro defensor |
| Split Power (attack/defense separados) | ⬜ | Campo existe no Card, não usado no combate |
| Projectile flight path (Ranged) | ⚠️ | Direção cardinal OK, flight path simplificado |

### 7. Keywords

| Keyword | Status | Notas |
|---------|--------|-------|
| Airborne | ✅ | Diagonal movement, attack restrictions, intercept rules |
| Burrowing | ⚠️ | Implementado para cast underground, movimento vertical/horizontal em terra e combate underground; cobertura de regra completa ainda pendente |
| Submerge | ⚠️ | Implementado para cast underwater, movimento vertical/horizontal em água e combate underwater; cobertura de regra completa ainda pendente |
| Voidwalk | ⚠️ | Modelado em abilities.py, sem uso real |
| Charge | ✅ | Ignora summoning sickness |
| Deathrite | ⬜ | |
| Genesis | ⚠️ | Implementação parcial via triggered effects (`on_enter`) para cartas suportadas; cobertura completa pendente |
| Immobile | ✅ | Previne steps |
| Lethal | ✅ | |
| Movement +X | ⚠️ | Valor guardado no Card, movement system não usa |
| Moves Freely | ⬜ | |
| Ranged X | ⚠️ | Ação USE_RANGED existe, projectile simplificado |
| Spellcaster | ⬜ | Só avatars castam spells atualmente |
| Stealth | ⬜ | Modelado, não enforced |
| Strike First | ✅ | |
| Ward | ⬜ | |
| Disable | ⬜ | Conceitual, não enforced |
| Lance | ⬜ | |
| [X]bound | ⬜ | (Waterbound, etc.) |

### 8. Mecânicas Avançadas

| Mecânica | Status | Notas |
|----------|--------|-------|
| Storyline (event ordering) | ⚠️ | Infraestrutura existe, resolução básica |
| Triggered abilities (beyond basic) | ⚠️ | Implementação parcial data-driven (`on_enter`, `on_cast`, `on_destroy`) |
| Passive abilities / static effects | ⚠️ | Parcial: keywords principais de combate/movimento suportadas |
| Activated abilities (beyond basic) | ⬜ | |
| Damage grids | ⬜ | |
| Oversized units (2x2) | ⬜ | |
| Carrying units | ⬜ | |
| Token minions | ⬜ | |
| Ownership vs. Control | ⬜ | |
| Transform | ⬜ | |
| Banish | ⬜ | |
| Summoning Sickness | ✅ | |
| Collection sideboard | ⬜ | |
| Rubble | ⬜ | |

### 9. Deck Building

| Regra | Status | Notas |
|-------|--------|-------|
| Atlas ≥ 30 sites | ✅ | |
| Spellbook ≥ 60 spells | ✅ | Atualmente só minions no spellbook |
| Rarity limits (Ord:4, Exc:3, Eli:2, Uniq:1) | ✅ | |
| Avatar de carta real do DB | ⬜ | Usa avatar genérico |

---

### Cartas Implementadas (59 total)

**Sites (10 únicos):** Active Volcano, Aqueduct, Deep Sea, Fertile Earth, Lighthouse, Mountain Peaks, Oasis, Ruins, Steppe, Windmill

**Minions (43 únicos):** Amazon Warriors, Apprentice Wizard, Autumn Unicorn, Belmotte Longbowmen, Bosk Troll, Brown Bears, Cave Trolls, Coral-Reef Kelpie, Dirium Fomorians, Eltham Townsfolk, Ghoul, Grain Sparrow, Grandmaster Wizard, Greater Blood Demon, Gyre Hippogriffs, Hellhounds, Highland Clansmen, Horrible Hybrids, Lake Afanc, Land Surveyor, Lesser Blood Demon, Muck Lampreys, Muirid Fomorians, Noxious Corpse, Ogre Goons, Palliburrie Bats, Penitent Knight, Petrosian Cavalry, Pit Vipers, Plague Rat, Plumed Pegasus, Porcupine Pufferfish, Raal Dromedary, Serava Townsfolk, Sherwood Huntress, Sirocco Scorpions, Snow Leopard, Swamp Buffalo, Swan Maidens, Ten-tonne Slug, Wild Boars, Wild Fanatic, Wyvern

**Magics com efeito implementado (6):** Zap!, Trial by Fire, Immolation, Arc Lightning, Divine Healing, Fatality

**Magics no DB mas sem efeito (24, escopo inicial):** Abyssal Assault, Blink, Chain Lightning, Fire Harpoons!, Flanking Maneuver, Geyser, Heat Ray, Hellfire, Lure, Metamorphosis, Overpower, Rain of Arrows, Rampage, Rattle, Rubble, Searing Light, Sinkhole, Stomp, Tidal Wave, Tremor, Updraft, Volcanic Eruption, Whirling Blades, Gift of the Raven

**Keywords usadas nas cartas:**
- airborne: 6 cartas
- burrowing: 6 cartas
- submerge: 7 cartas
- charge (via `on_enter`): 4 cartas
- lethal: 6 cartas
- ranged: 2 cartas

---

### Primitivas de Efeito (EffectType) — Todas ✅

DRAW_SITE, DRAW_SPELL, GAIN_LIFE, LIFE_LOSS, LOSE_LIFE, DEAL_DAMAGE, TAP_CARD, UNTAP_CARD, SET_SUMMONING_SICKNESS, MOVE_CARD_LOCATION, RESET_ARTIFACT_STATE, PICK_UP_ARTIFACT, DROP_ARTIFACT, DESTROY_CARD, SET_CARD_DAMAGE

---

### Notas Técnicas

**Keyword DEFENDER (deprecated):** O código contém um keyword `DEFENDER` no enum e `has_defender_or_guard()` em abilities.py. Isto NÃO é keyword do rulebook. No Sorcery, Defend é basic ability que TODAS as units possuem. O código usa como flag para limitar quais units podem defender em situações do bot. Nenhuma carta implementada usa este keyword. Deve ser revisado.

**Keywords FLYING e GUARD (deprecated):** No enum por compatibilidade. FLYING = AIRBORNE. GUARD não existe no rulebook.

**Spellcaster:** No rulebook, qualquer carta com keyword Spellcaster pode cast spells. Atualmente só Avatars podem.

**Avatars genéricos:** Engine usa avatars genéricos (Fire Avatar 3/30) ao invés de cartas reais do cards_database.json (que tem 34 avatars).

---

### Arquitetura

O fluxo principal:

```
game_runner.py
  └─ Loop: while !game_over && turn ≤ max_turns
       ├─ START: execute_bot_action → advance_phase
       ├─ MAIN:  enumerate_legal_actions → choose_bot_action → execute_action
       │         (com reactive windows para defend/intercept)
       └─ END:   advance_phase (heal minions, clear effects)
```

Pipeline por ação:
1. `action_enumeration.py` enumera TODAS as ações legais
2. `bot_strategy.py` escolhe uma ação (heurística)
3. `decision_engine.py` executa via `actions.py`
4. `state_consistency.py` valida invariantes
5. Reactive windows para Defend/Intercept após attacks/moves

---

### Limpeza realizada (2026-02-17)

**Removidos — scripts utilitários que não fazem parte da engine:**
analyze_cards.py, curated_game_runner.py, generate_playable_cards.py, generate_structured_db.py, identify_usable_cards.py, test_deaths_door_heuristic.py, analysis_results.json

**Removidos — módulos mortos (sem imports pela engine):**
src/card_loader.py (substituído por implemented_cards_loader), src/curated_cards.py, src/curated_deck_builder.py, src/playable_cards_loader.py, src/forced_movement.py, src/bot_strategy.py.bak

**Removidos — dados não utilizados:**
data/playable_cards.json

**Removidos — documentação fragmentada (consolidada neste README):**
ARCHITECTURAL_GUARDRAILS.md, ARCHITECTURE.md, AUDIT_COMPLETE.md, BOT_HEURISTIC_IMPROVEMENTS.md, CURRENT_STATE_REPORT.md, DEATHS_DOOR_IMPLEMENTATION.md, FINAL_REPORT.md, IMPLEMENTATION_STATUS.md, ROADMAP.md, RULEBOOK_COMPLIANCE_STATUS.md

**Removidos — testes quebrados/obsoletos:**
tests/test_curated_cards.py (testava módulo removido), tests/test_thresholds.py (importava card_loader removido), tests/test_defend_and_forced_movement.py (apenas stubs TODO)

**Correções no código:**
- Removida função duplicada `has_defender_or_guard()` em abilities.py (existia nas linhas 57 e 332)
- Removido `import re` não utilizado em abilities.py

---

*Última atualização: 2026-02-23*

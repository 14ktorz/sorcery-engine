# Sorcery: Contested Realm — Game Engine

Engine de simulação para o jogo de cartas Sorcery: Contested Realm.

**Fontes canônicas**: `data/SorceryRulebook_compressed.pdf` (Rulebook December 2025), `data/codex.csv`, `data/faq.csv`.
**Base canônica de cartas**: `data/cards_database.json` (1474 cartas).
**Cartas implementadas**: `data/implemented_cards.json` (151 cartas jogáveis pela engine, incluindo 4 tokens).

---

## Como rodar

```bash
cd sorcery_engine
PYTHONPATH=src python game_runner.py
```

Roda uma partida completa entre dois bots (configuração atual padrão: P1 Fire vs P2 Earth). O jogo termina por death blow ou limite de turnos.

---

## Estrutura do Projeto

```
sorcery_engine/
├── game_runner.py               # Orquestrador principal (pipeline: enumerate → choose → execute)
├── data/
│   ├── SorceryRulebook_compressed.pdf
│   ├── cards_database.json      # 1474 cartas (fonte canônica, não usado diretamente pela engine)
│   ├── implemented_cards.json   # 151 cartas prontas (fonte ativa da engine)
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
│   ├── combat.py                # Resolução de combate (Strike First, Lethal)
│   ├── defend.py                # Sistema de Defend (triggered ability)
│   ├── intercept.py             # Sistema de Intercept (triggered ability)
│   ├── effects.py               # Primitivas de efeito (draw, damage, tap, move, destroy, etc.)
│   ├── magic_spells.py          # Sistema data-driven de magics + targeting
│   ├── movement.py              # Validação e execução de movimento
│   ├── setup.py                 # Criação do estado inicial, posição dos avatars
│   ├── implemented_cards_loader.py  # Carrega e constrói decks a partir de implemented_cards.json
│   ├── targeting.py             # Sistema de targeting para spells/abilities
│   ├── storyline.py             # Infraestrutura de Storyline (event queue)
│   ├── storyline_keywords.py    # Keywords canônicas para Storyline
│   ├── triggers.py              # Sistema de triggers (resolve on_enter, on_destroy, etc.)
│   ├── events.py                # Dispatcher genérico de eventos (fire_event: source + artifacts → execute_effect_specs)
│   ├── state_consistency.py     # Validação de invariantes do estado
│   ├── state_evaluation.py      # Avaliação heurística do estado (para bots)
│   ├── effect_preview.py        # Preview de efeitos (para decisões do bot)
│   └── execution_mode.py        # Enum REAL vs SIMULATION
└── tests/                       # suíte de testes automatizados
```

---

## Estado da Engine — Auditoria vs. Rulebook (Março 2026)

### Legenda
- ✅ Implementado e funcional
- ⚠️ Parcialmente implementado
- ⬜ Não implementado

---

### 1. Estrutura do Jogo

| Regra | Status | Notas |
|-------|--------|-------|
| Turn sequence (Start → Main → End) | ✅ | |
| Start: untap all, provide mana, trigger start abilities, draw | ✅ | `on_start_of_turn` funcional (6 cartas usam) |
| Main: cast spells, activate abilities, any order | ✅ | |
| End: trigger end abilities, heal minions, clear effects | ✅ | `on_end_of_turn` funcional (6 cartas usam) |
| First player não draw no turn 1 | ✅ | |
| Win: death blow | ✅ | Death's Door completo |
| Win: empty deck → immediate loss | ✅ | |

### 2. Mana e Casting

| Regra | Status | Notas |
|-------|--------|-------|
| Mana: 1 por site controlado, refresh no start | ✅ | |
| Mana: site novo dá 1 mana ao entrar | ✅ | |
| Elemental threshold/affinity | ✅ | Effect-driven: `provides_threshold` ActiveEffect |
| Multi-element threshold (ex: 1 Air + 2 Water) | ✅ | |
| Mana perdida no end of turn | ✅ | |

### 3. Tipos de Carta

| Tipo | Status | Notas |
|------|--------|-------|
| Avatar | ✅ | 2 avatars: Sorcerer (tap → draw spell) e Necromancer (pay 1 → Skeleton token, once/turn) |
| Sites | ✅ | 20 sites únicos (10 vanilla + 10 especiais: Blooms, Ghost Town, River of Flame, Forge, Open Grave, Open Mausoleum, Croaking Swamp) |
| Minions | ✅ | 82 minions (79 regulares + 3 tokens: Frog, Skeleton) |
| Artifacts | ✅ | 16 artifacts (inclui bearer effects, cores, eggs e token Lance). Pick up/drop e keyword/power grants funcionais |
| Auras | ⬜ | `CAST_AURA` no enum, sem handler nem cartas |
| Magics | ⚠️ | 7 spells funcionais via sistema data-driven (inclui Four Fat Frogs com token summon). 4 spells desabilitados (Disintegrate, Gift of the Raven, Riptide, Begone!) |

### 4. Basic Abilities (todas as units têm)

| Ability | Status | Notas |
|---------|--------|-------|
| Move and Attack | ✅ | Move 1+ steps + optional attack |
| Defend | ✅ | Triggered na vez do oponente, move to attack location, tap |
| Intercept | ✅ | Triggered após move sem attack do oponente |
| Pick Up (artifacts) | ✅ | Minion pega relic artifact |
| Drop (artifacts) | ✅ | |

### 5. Board e Navegação

| Regra | Status | Notas |
|-------|--------|-------|
| Grid 5x4 | ✅ | 20 quadrados |
| Void (quadrados sem site) | ✅ | |
| Surface | ✅ | |
| Underground | ✅ | Burrowing cast, movimento vertical/horizontal, combate underground |
| Underwater | ✅ | Submerge cast, movimento vertical/horizontal, combate underwater |
| Void region | ✅ | Voidwalk units operam em void squares |
| Adjacent (ortogonal + mesmo quadrado) | ✅ | |
| Nearby (3x3 incluindo diagonais) | ✅ | |
| Steps | ✅ | Movement +X suportado em `get_max_steps()` |
| Rubble (site destruído → rubble) | ⬜ | Sites destruídos viram void |
| Site placement (void/rubble, adjacent to own site) | ✅ | Sem rubble |

### 6. Combate

| Regra | Status | Notas |
|-------|--------|-------|
| Fight: strikes simultâneos, damage = power | ✅ | |
| Strike First | ✅ | Sequential vs simultaneous strike order |
| Lethal (qualquer dano positivo mata) | ✅ | |
| Damage acumula em minions, ≥ defence → morre | ✅ | |
| Damage em avatar → perde vida | ✅ | |
| Death's Door (vida=0 → immunity turn → death blow) | ✅ | |
| Attack site → life loss (não damage, não death blow) | ✅ | |
| Airborne targeting (só Airborne/Ranged atacam) | ✅ | |
| Multi-combatant damage allocation | ⚠️ | Fallback: resolve 1v1 com primeiro defensor |
| Split Power (attack/defense separados) | ⬜ | |
| Projectile flight path (Ranged) | ✅ | 4 direções cardinais, acerta primeiro inimigo no caminho |

### 7. Keywords

| Keyword | Status | Notas |
|---------|--------|-------|
| Airborne | ✅ | Diagonal movement, attack restrictions, intercept rules (15 cartas) |
| Burrowing | ✅ | Cast underground, move vertical/horizontal, combate underground (9 cartas) |
| Submerge | ✅ | Cast underwater, move vertical/horizontal, combate underwater (12 cartas) |
| Voidwalk | ✅ | Move to/from void, attack from void, intercept in void (7 cartas) |
| Charge | ✅ | Via `on_enter` → `remove_summoning_sickness` (7 cartas) |
| Deathrite | ✅ | Via `on_destroy` triggered effects (3 cartas) |
| Genesis | ✅ | Via `on_enter` triggered effects (26 cartas com on_enter) |
| Immobile | ✅ | `get_max_steps()` retorna 0 (sem cartas implementadas com este keyword) |
| Lethal | ✅ | Qualquer dano positivo mata (6 cartas) |
| Movement +X | ✅ | `get_max_steps()` usa `movement_plus_value`; BFS multi-step pendente (5 cartas) |
| Ranged X | ✅ | `USE_RANGED` action, projectile cardinal, acerta primeiro inimigo (2 cartas) |
| Spellcaster | ✅ | Avatar + units com Spellcaster/element-Spellcaster podem castar (4 spellcaster + 2 fire_spellcaster) |
| Landbound | ✅ | Bloqueia movimento para water sites (1 carta) |
| Waterbound | ✅ | Bloqueia movimento para land sites (2 cartas) |
| Stealth | ⬜ | Definido no enum, não enforced |
| Strike First | ✅ | Enforced no combate (Lance token concede Strike First via bearer_effects) |
| Ward | ⬜ | Definido no enum, não enforced |
| Disable | ⬜ | Landbound/Waterbound DISABLED status não implementado |
| Lance | ✅ | 6 cartas com Lance criam token Lance (artifact weapon). Lance concede Strike First + on_strike_unit: +1 dano e auto-destrói |
| Moves Freely | ⬜ | Definido no enum, não enforced no movement |

### 8. Mecânicas Avançadas

| Mecânica | Status | Notas |
|----------|--------|-------|
| Storyline (event ordering) | ⚠️ | FIFO deque funcional; interrupt LIFO pendente |
| Triggered abilities | ✅ | Data-driven: `on_enter` (26), `on_cast` (7), `on_destroy` (3), `on_strike_unit` (1), `on_end_of_turn` (6), `on_start_of_turn` (6). Dispatch centralizado via `fire_event()` em events.py |
| Passive abilities / static effects | ✅ | Keywords carregadas de `static_effects` no JSON, enforced em combate/movimento |
| Bearer effects (artifacts) | ✅ | `power_bonus` e `keyword_grant` aplicados ao portador |
| Activated abilities | ✅ | Data-driven: cost descriptor (tap, mana, once_per_turn) + effect specs. Sorcerer: draw_spell (tap). Necromancer: summon_skeleton (1 mana, once/turn, no tap) |
| Summoning Sickness | ✅ | |
| Damage grids | ⬜ | |
| Oversized units (2x2) | ⬜ | |
| Carrying units | ⬜ | |
| Token minions/artifacts | ✅ | CREATE_TOKEN effect cria tokens no board. Tokens são banished (removidos do jogo) ao morrer. 3 tokens: Frog (minion, Four Fat Frogs/Croaking Swamp), Skeleton (minion, Open Grave/Open Mausoleum/Necromancer/Novice Necromancer/Noisome Twosome), Lance (artifact weapon, Blue Knight) |
| Ownership vs. Control | ⬜ | |
| Transform | ⬜ | |
| Banish | ⬜ | `PlayerZones.banished` existe, sem efeito `BANISH_CARD` |
| Collection sideboard | ⬜ | |
| Rubble | ⬜ | |
| Forced movement (push/pull) | ⬜ | |

### 9. Deck Building

| Regra | Status | Notas |
|-------|--------|-------|
| Atlas ≥ 30 sites | ✅ | |
| Spellbook ≥ 60 spells | ✅ | Minions, magics e artifacts no spellbook |
| Rarity limits (Ord:4, Exc:3, Eli:2, Uniq:1) | ✅ | |
| Avatar de carta real do DB | ⚠️ | 2 avatars implementados (Sorcerer, Necromancer); outros pendentes |

---

### Cartas Implementadas (128 total, incluindo 3 tokens)

**Avatars (2):** Sorcerer, Necromancer

**Sites (20 únicos):** Active Volcano, Algae Bloom, Aqueduct, Autumn Bloom, Croaking Swamp, Deep Sea, Desert Bloom, Fertile Earth, Forge, Ghost Town, Lighthouse, Mountain Peaks, Oasis, Open Grave, Open Mausoleum, River of Flame, Ruins, Steppe, Twilight Bloom, Windmill

**Minions (82):** Amazon Warriors, Apprentice Wizard, Autumn Unicorn, Barging Barghest, Belmotte Longbowmen, Blue Knight, Bosk Troll, Broomstick Witch, Brown Bears, Cave Trolls, Cloud Spirit, Coral-Reef Kelpie, Croll Morlocks, Dirium Fomorians, Eltham Townsfolk, Älvalinne Dryads, Field Laborers, Flaming Skull, Flayer, Frog *(token)*, Ghoul, Gibbous Nightgaunts, Gneissgnath Gnomes, Grain Sparrow, Grandmaster Wizard, Greater Blood Demon, Gyre Hippogriffs, Hellhounds, Highland Clansmen, Horrible Hybrids, Ignited, Infernal Legion, Kettletop Leprechaun, Lake Afanc, Land Surveyor, Lesser Blood Demon, Mázuj Ifrit, Muck Lampreys, Muddy Pigs, Muirid Fomorians, Noisome Twosome, Nommo Monitor, Novice Necromancer, Noxious Corpse, Ogre Goons, Palliburrie Bats, Penitent Knight, Peregrine Apparition, Petrosian Cavalry, Pirate Ship, Pit Vipers, Plague Rat, Plumed Pegasus, Porcupine Pufferfish, Purple Knight, Raal Dromedary, Ravenous Werewolf, Reckless Squire, Redbreast Robin, Sacred Scarabs, Sand Worm, Sea Serpent, Sea Witch, Serava Townsfolk, Sherwood Huntress, Shoggoth, Sir Gaheris, Sirocco Scorpions, Skeleton *(token)*, Snallygaster, Snow Leopard, Spectral Stalker, Static Servant, Swamp Buffalo, Swan Maidens, Ten-tonne Slug, Verdant Knight, Weightless Squire, Wild Boars, Wild Fanatic, Wyvern, Yellow Knight

**Artifacts (16):**
- Relics/gear com bearer effects (9): All-terrain Vestments, Eerie Coral, Hand of Glory, Mandrake Jars, Poisonous Dagger, Sensu of the Fang, Seven-League Boots, Sword and Shield, Wings of Invention
- Cores com `on_start_of_turn` (4): Amethyst Core, Aquamarine Core, Onyx Core, Ruby Core
- Eggs com `on_end_of_turn` (2): Angel's Egg, Devil's Egg
- Token weapon (1): Lance *(token — concede Strike First + on_strike_unit: +1 dano, auto-destrói)*

**Magics (7):** Arc Lightning, Divine Healing, Fatality, Four Fat Frogs, Immolation, Trial by Fire, Zap!

**Magics desabilitados (4, em `DISABLED_SPELLS_TODO`):** Begone!, Disintegrate, Gift of the Raven, Riptide

**Keywords usadas nas cartas implementadas:**
- airborne: 15 cartas
- submerge: 12 cartas
- burrowing: 9 cartas
- voidwalk: 7 cartas
- lethal: 6 cartas
- spellcaster: 4 cartas
- ranged: 2 cartas
- waterbound: 2 cartas
- movement+: 5 cartas (Snallygaster +1, Cloud Spirit +2, Ravenous Werewolf +1, Barging Barghest +1, Peregrine Apparition +3)
- lance: 6 cartas (Blue Knight, Reckless Squire, Weightless Squire, Purple Knight, Verdant Knight, Yellow Knight)
- landbound: 1 carta
- fire_spellcaster: 2 cartas
- strike_first: concedido via Lance token (bearer_effects keyword_grant)
- charge (via `on_enter`): 7 cartas

---

### Primitivas de Efeito (EffectType) — 26 tipos, todos ✅

DRAW_SITE, DRAW_SPELL, GAIN_LIFE, LIFE_LOSS, LOSE_LIFE, DEAL_DAMAGE, DEAL_DAMAGE_EACH, TAP_CARD, UNTAP_CARD, SET_SUMMONING_SICKNESS, REMOVE_SUMMONING_SICKNESS, MOVE_CARD_LOCATION, RESET_ARTIFACT_STATE, PICK_UP_ARTIFACT, DROP_ARTIFACT, BURROW_CARD, UNBURROW_CARD, BURROW_SITE, UNBURROW_SITE, DESTROY_CARD, SET_CARD_DAMAGE, GAIN_MANA, GAIN_THRESHOLD, PROVIDE_THRESHOLD, CREATE_TOKEN, MODIFY_STRIKE_DAMAGE

---

### Notas Técnicas

**Sistema data-driven de spells:** Não há funções Python por spell. Todos os efeitos são declarados em `implemented_cards.json` como `triggered_effects` com trigger `on_cast` e executados genericamente por `execute_magic_effect()` → `execute_effect_specs()`.

**Sistema de triggers:** Totalmente data-driven. Efeitos declarados em JSON (`on_enter`, `on_cast`, `on_destroy`, `on_end_of_turn`, `on_start_of_turn`) são resolvidos via Storyline event queue.

**Escolhas opcionais em Genesis:** `optional_pay_mana` é suportado em `on_enter` com branch explícito na enumeração de ações (ex.: Forge gera duas ações legais por posição quando há mana: pagar ou declinar).

**Bearer effects:** Artifacts com campo `bearer_effects` aplicam `power_bonus` e `keyword_grant` como ActiveEffects ao minion portador.

**Token system:** Tokens são criados pelo efeito CREATE_TOKEN e marcados com `is_token=True`. Tokens são banished (removidos do jogo via `state.all_cards.pop()`) ao serem destruídos, em vez de ir para o graveyard. Tokens suportados: Frog (minion, criado por Four Fat Frogs), Lance (artifact weapon, criado por cards com Lance). Artefatos usam semântica de **carregar** (`carry_to_source`), não "attach".

**Event dispatcher (events.py):** `fire_event(state, trigger, source, target, effect_context)` centraliza a resolução de triggered_effects. Coleta specs da source card e de todos os carried artifacts, executa via `execute_effect_specs()`. Combat emite `on_strike_unit` sem inspecionar artifacts ou trigger names — dispatch é genérico e reutilizável para qualquer trigger.

**MODIFY_STRIKE_DAMAGE:** Efeito genérico que modifica dano de strike em combate via `effect_context["strike_damage_mod"]`. Usado pelo Lance token (+1 dano). Combat lê o modificador após `fire_event()` e aplica ao dano base. Zero acoplamento entre combat e cards específicos.

**Keyword DEFENDER (deprecated):** No enum por compatibilidade. Não é keyword do rulebook (Defend é basic ability de todas as units).

**Keywords FLYING e GUARD (deprecated):** No enum por compatibilidade. FLYING = AIRBORNE. GUARD não existe no rulebook.

**Avatars genéricos:** Engine usa avatar genérico "Sorcerer" ao invés de cartas reais do cards_database.json (que tem 34 avatars).

---

### Arquitetura

O fluxo principal:

```
game_runner.py
  └─ Loop: while !game_over && turn ≤ max_turns
       ├─ START: choose draw source → untap → provide mana → trigger on_start_of_turn → draw
       ├─ MAIN:  enumerate_legal_actions → choose_bot_action → execute_action
       │         (com reactive windows para defend/intercept)
       └─ END:   trigger on_end_of_turn → heal minions → clear effects → advance_phase
```

Pipeline por ação:
1. `action_enumeration.py` enumera TODAS as ações legais
2. `bot_strategy.py` escolhe uma ação (heurística com deepcopy simulation)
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

*Última atualização: 2026-03-11*

## Context

Currently, the Sorcery engine functions entirely as a server, and bots run externally as clients, connecting via network protocols. This architecture limits the speed and scale of bot simulations, as each action and state update involves network overhead, serialization, and server-side connection management. To optimize training and extensive game tree enumeration, we need a way to run bot logic natively within the same process as the engine, bypassing the networking layer while reusing all engine logic.

## Goals / Non-Goals

**Goals:**
- Create an internal bot module within the engine's environment.
- Allow bots to evaluate and enumerate valid moves using the engine's internal state and validation.
- Ensure the existing engine source code (rules, functions, logic) is completely unmodified.
- Enable high-performance local simulations for model training or game analysis.

**Non-Goals:**
- Modifying or removing the existing client-server architecture used by human players.
- Creating a distributed training infrastructure.
- Altering any core game rules.

## Decisions

- **Decision 1: Engine as a Library:** The new integrated bot module will instantiate and interact with the engine classes (e.g., `Game`, `Player`, `Action`) entirely in-memory, acting as a virtual driver.
- **Decision 2: Enumeration over Network BeamSearch:** Since running locally is cheap and avoids network latency, the bot can perform deep tree search or 100% state enumeration. It will simulate future states by creating independent clones of the engine state for each branch.
- **Decision 3: Zero-Edit Plugin Pattern:** All integration points will use existing methods provided by the engine. The bot will act as a module that uses the engine's public/internal APIs to perform actions and query state, guaranteeing no disruption to existing engine code.

## Risks / Trade-offs

- **Risk:** High memory usage from cloning the engine state for thousands of branches.
  - *Mitigation:* Start with standard deep cloning for 100% enumeration to ensure correctness without touching engine code. If memory becomes a bottleneck, we can investigate reversible moves or optimized state snapshots later.
- **Risk:** The bot might bypass network-level validations and produce "illegal" states not possible in the real client-server game.
  - *Mitigation:* The bot must inject its actions through the exact same execution pipelines (e.g., action handlers or command processors) that the server's network handler uses, ensuring parity with the real game rules.

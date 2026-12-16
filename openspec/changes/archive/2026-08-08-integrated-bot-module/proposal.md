## Why

Currently, the engine runs as a server and bots connect as clients. While this works well for human-played online games, it creates massive network overhead when running thousands of automated bot simulations for game tree enumeration or training. By integrating the bot directly into the engine's environment, we can efficiently compute decisions and simulate game branches locally without any HTTP/TCP overhead or duplicating validation logic.

## What Changes

- Create a new bot module inside the engine project that interacts with the engine logic directly in-memory.
- Implement an algorithm (e.g., 100% enumeration or similar efficient tree search) that uses the engine's internal state to evaluate moves.
- Provide a mechanism to execute bot turns entirely within the engine's process.
- Adhere strictly to a "plug-in" architecture, ensuring the existing engine rules, functions, and internal logic remain completely untouched.

## Capabilities

### New Capabilities
- `integrated-bot`: A local, in-memory bot module that plugs into the engine to simulate, enumerate, and execute game actions without a client-server boundary.

### Modified Capabilities

## Impact

- Enables ultra-fast simulation runs essential for model training and deep game analysis.
- Removes the need for bots to reimplement engine validations or parse network payloads.
- Zero impact on the regular server mode, as engine core logic remains untouched.
- Introduces new local simulation scripts/modules within the codebase.

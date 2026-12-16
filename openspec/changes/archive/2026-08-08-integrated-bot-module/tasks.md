## 1. Module Setup

- [x] 1.1 Create the new package/directory structure for the integrated bot module within the project.
- [x] 1.2 Set up the entry point and main bot controller class for the integrated module.

## 2. Engine Integration

- [x] 2.1 Implement logic to instantiate a local game engine instance entirely in-memory.
- [x] 2.2 Create a wrapper/adapter to submit bot actions directly to the engine's internal command processor.
- [x] 2.3 Implement the ability to fetch valid moves for a given player directly from the current game state.

## 3. Bot Logic & Enumeration

- [x] 3.1 Implement a utility to deeply clone or snapshot the engine state for simulating branching paths.
- [x] 3.2 Create the enumeration loop to simulate all valid moves, apply them to state clones, and evaluate the resulting states.
- [x] 3.3 Create the main decision-making hook that selects the best evaluated move and executes it on the main game state.

## 4. Testing & Validation

- [x] 4.1 Write integration tests to ensure the bot can complete a full game natively in-memory without networking.
- [x] 4.2 Add assertions to verify that the bot only selects valid moves and the engine processes them correctly.
- [x] 4.3 Benchmark the performance of in-memory state enumeration compared to the old client-server beam search approach.

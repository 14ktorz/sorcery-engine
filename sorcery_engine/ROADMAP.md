# Roadmap

This file tracks future work only.

## Near Term

- Expand structured storyline mappings so more canonical Genesis/Deathrite cards resolve without temporary fallback handlers.
- Add focused regression tests for complex multi-effect chains (combat + trigger + artifact interactions in one window).
- Improve bot policy quality without changing game rules (still action-enumeration constrained).

## Mid Term

- Increase canonical card coverage by implementing additional existing effects from card data.
- Add deterministic scenario fixtures for long-horizon integration runs.
- Harden debug invariant checks for edge-case phase/trigger transitions.

## Long Term

- Full data-driven ability dispatch (keyword/ability IDs replacing remaining name-based fallback lookups).
- Performance pass for action enumeration and effect-resolution hotspots.
- Packaging and CLI ergonomics for external simulation tooling.

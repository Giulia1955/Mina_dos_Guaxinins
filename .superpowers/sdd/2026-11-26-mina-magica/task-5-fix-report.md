# Task 5 Fix-Loop Report — Round 1

## Changes

- Corrected the camera up-vector cross-product order in `mina/renderer.py`, so vertical screen positions map in the camera's up/down direction.
- Added a pure picking regression test that checks cells above and below viewport center.
- Preserved and completed the selected-cell outline path: `Renderer.render()` accepts an optional selected coordinate, `_draw_board()` draws its outline in the active player's color, and invalid or rock selections are ignored.
- Expanded tests to verify active-player color selection with multiple players, plus invalid-coordinate and rock-cell rejection.
- The full suite reloads `mina.model` in its import test; enum equality is used for the rock guard so the regression test works across that reload boundary.

## Checks

- `.venv/bin/python -m pytest -q tests/test_renderer_math.py` — **9 passed**.
- `.venv/bin/python -m pytest -q` — **73 passed**.
- `.venv/bin/python -m compileall -q mina tests Main.py` — **passed** (exit status 0).
- `git diff --check` — **passed** (exit status 0).

No visual OpenGL smoke test was run as part of this fix round.

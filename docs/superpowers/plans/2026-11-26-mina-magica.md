# Mina Mágica Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a playable local PyOpenGL cave-exploration game for 2–4 players with a persistent ranking and the approved 8×8/60-playable-cell board.

**Architecture:** Keep deterministic game rules and history storage separate from the rendering loop. Pygame owns the window and input; PyOpenGL draws the 3D cave and HUD. `Main.py` starts the app, while focused `mina` modules own rules, history, rendering, UI, and app-state transitions.

**Tech Stack:** Python 3, Pygame, PyOpenGL, pytest, JSON.

**Python Floor:** Python 3.10 or newer (uses built-in generic types and union syntax).

## Global Constraints

- Use a visible 8×8 matrix with exactly 60 playable cells and 4 blocked rock cells.
- Without web penalties, distribute 60 successful picks evenly: 30, 20, or 15 per player for 2, 3, or 4 players. A web consumes one scheduled opportunity without revealing a cell, so actual picks can differ; continue until all 60 playable cells are revealed.
- Use the user-approved item counts: easy (6 traps, 5 clues, 18 diamonds, 1 lantern), medium (9, 3, 15, 1), hard (12, 1, 12, 1); other playable cells are empty.
- Each diamond is worth a random integer from 1 to 10 carats; clues neighbor at least one diamond and add 3 carats.
- Implement all four specified traps, reveal items on entry, alternate turns, and update the ranking every turn.
- Store completed match history locally in JSON; do not require a network service or external art assets.
- Render a dark magical cave with generated textures, 3D avatars/items, low ambient light, emissive/point-lit mushrooms, crystals, fireflies, and collected lanterns.
- Camera drag rotates and wheel zooms; provide mouse/keyboard tile selection, graphical menus, game end, history/ranking, and restart.

---

## File Map

- `Main.py` — application entry point.
- `requirements.txt` — Pygame, PyOpenGL, and pytest dependencies.
- `README.md` — install, run, controls, and project overview.
- `mina/__init__.py` — package marker.
- `mina/model.py` — enums and dataclasses shared by rules and rendering.
- `mina/rules.py` — board generation, reachable moves, turns, item/trap effects, victory.
- `mina/history.py` — tolerant JSON load/save and aggregate ranking.
- `mina/renderer.py` — OpenGL setup, generated textures, cave geometry, scene, camera, HUD rendering helpers.
- `mina/ui.py` — menu screens, text/controls, click and keyboard mapping.
- `mina/app.py` — Pygame event loop and rules/UI/renderer integration.
- `tests/test_rules.py` — deterministic board and gameplay tests.
- `tests/test_history.py` — persistence and ranking tests.
- `tests/test_imports.py` — verifies all modules import without opening a display.
- `tests/test_app.py` — verifies the app loop opens an OpenGL display and exits on `pygame.QUIT`.
- `tests/test_renderer_math.py` — camera bounds and grid-coordinate math without an OpenGL context.
- `tests/test_ui.py` — menu/input state transitions using injected events.

## Task 1: Create the runnable package skeleton

**Files:** Create `mina/__init__.py`, `mina/model.py`, `mina/rules.py`, `mina/history.py`, `mina/renderer.py`, `mina/ui.py`, `mina/app.py`, `tests/__init__.py`, `requirements.txt`, and `README.md`; modify `Main.py`.

**Interfaces:** `Main.py` calls `mina.app.run()`. Keep the initial `mina.app.run()` implementation as a minimal Pygame OpenGL window that exits cleanly on window close. Declare `pygame>=2.5`, `PyOpenGL>=3.1.7`, and `pytest>=8.0` in `requirements.txt`.

- [ ] **Step 1: Create the package skeleton and dependency file.** Add the listed empty modules/tests package, a `requirements.txt` with the declared versions, and a README containing `python Main.py`; install the dependencies before running Python tests.
- [ ] **Step 2: Write the failing event-loop test.** In `tests/test_app.py`, import `mina.app`, monkeypatch Pygame initialization/display/event/clock/quit calls, feed one `pygame.QUIT` event, call `app.run()`, and assert the display mode included `pygame.OPENGL | pygame.DOUBLEBUF` and `pygame.quit()` was called. Also create `tests/test_imports.py` to import all six modules without opening a display.
- [ ] **Step 3: Verify RED.** Run `pytest -q tests/test_app.py`; expected: the test fails because `mina.app.run` is not implemented. Run `pytest -q tests/test_imports.py`; expected: imports pass without creating a window.
- [ ] **Step 4: Implement the minimal window loop.** In `mina.app.run()`, initialize Pygame, create a double-buffered OpenGL window, process `pygame.QUIT`, and call `pygame.quit()` on exit. Keep window creation inside `run()` so imports remain headless-safe. Make `Main.py` call `mina.app.run()` only under the main guard.
- [ ] **Step 5: Verify GREEN and startup.** Run `pytest -q tests/test_app.py tests/test_imports.py`; expected: all tests pass. Run `python -m compileall -q Main.py mina tests`, then launch `python Main.py` in a graphical desktop and close the window; expected: window opens and exits without traceback.

## Task 2: Model state and generate valid boards

**Files:** Modify `mina/model.py` and `mina/rules.py`; create `tests/test_rules.py`.

**Interfaces:**
- `Difficulty(str, Enum)`: `EASY`, `MEDIUM`, `HARD`.
- `CellKind(str, Enum)`: `EMPTY`, `DIAMOND`, `TRAP`, `CLUE`, `LANTERN`, `ROCK`.
- `TrapKind(str, Enum)`: `THIEF`, `WEB`, `LAVA`, `GIANT_RACCOON`.
- `Cell`: `kind`, `payload`, `revealed`, and `visited_by` fields.
- `Player`: `player_id`, `name`, `color`, `position`, `carried_diamonds`, `lanterns`, `skip_turns`, and mutable integer `score`. `score` is canonical: diamonds and clues increase it, thief/lava/giant effects modify it, and inventory is separately retained so the giant can select items.
- `GameState`: `players`, `board`, `difficulty`, `current_player_index`, `turn_count` (scheduled opportunities, including skips), `finished`, and `event_message`; derive discovered-cell count from `visited_by` markers.
- `generate_board(difficulty: Difficulty, rng: random.Random | None = None) -> dict[tuple[int, int], Cell]`.
- `start_game(names: Sequence[str], difficulty: Difficulty, rng: random.Random | None = None) -> GameState`.

- [ ] **Step 1: Write board-generation tests.** In `tests/test_rules.py`, add parametrized expected-kind counts for easy/medium/hard; assert board has 64 coordinates, four `ROCK`, 60 non-rock cells, every clue has a neighboring diamond, and each map contains all four trap kinds.
- [ ] **Step 2: Run the tests and confirm failure.** Run `pytest -q tests/test_rules.py`; expected: collection succeeds and tests fail because model/generator are not implemented.
- [ ] **Step 3: Define typed state models.** Add the enums and dataclasses listed under Interfaces. Use `tuple[int, int]` grid coordinates, integer player IDs 1–4, and RGB color triples normalized to 0–1.
- [ ] **Step 4: Implement deterministic board generation.** Use 8×8 coordinates; place rocks at `(2, 2)`, `(2, 5)`, `(5, 2)`, `(5, 5)`. Shuffle active coordinates with the injected RNG; allocate exact counts from the approved table; split trap counts as evenly as possible across all four kinds; assign diamond values 1–10. Place clues only on available neighbors of a diamond; retry placement with the same RNG stream if the candidate set is too small.
- [ ] **Step 5: Implement `start_game`.** Accept only 2–4 distinct, non-empty trimmed names; create players with red, blue, green, and gold colors; assign entrances `(-1, 0)`, `(-1, 7)`, `(8, 0)`, and `(8, 7)` by player order; set `position` to the entrance; generate the board and initialize turn and score state.
- [ ] **Step 6: Re-run rules tests.** Run `pytest -q tests/test_rules.py`; expected: all generation/count/adjacency tests pass for fixed seeds.

## Task 3: Implement movement, turns, scoring, and trap effects

**Files:** Modify `mina/model.py` and `mina/rules.py`; extend `tests/test_rules.py`.

**Interfaces:** `reachable_moves(state: GameState) -> set[tuple[int, int]]` returns unexplored active cells reachable from the current avatar by walking through already revealed cells. `play_turn(state: GameState, destination: tuple[int, int], rng: random.Random | None = None) -> MoveResult` reveals/marks exactly one destination and advances or skips the next player. `MoveResult` contains `player_id`, `destination`, `message`, `score_delta`, and `finished`.

- [ ] **Step 1: Add failing movement/scoring tests.** Test that only active frontier cells are legal, a revealed cell cannot score twice, turns rotate in order, and a game without web penalties discovers 60 cells with 30/20/15 picks per player for 2/3/4 players.
- [ ] **Step 2: Add failing trap/clue/lantern tests.** With injected deterministic RNG, test diamond score, clue +3, thief loss bounded by 10–50%, web skips exactly one later turn, lava resets score and carried diamonds, giant removes half the carried diamond/lantern units rounded up, and lantern pickup increments inventory.
- [ ] **Step 3: Run new tests and confirm failure.** Run `pytest -q tests/test_rules.py`; expected: these tests fail before rules are implemented.
- [ ] **Step 4: Implement legal movement and visited markers.** Use orthogonal adjacency. From an outside entrance, seed breadth-first traversal with its adjacent cell; if already revealed, walk the revealed active-cell network to find unrevealed frontier neighbors. Thereafter use breadth-first traversal through revealed active cells; do not traverse rocks. `play_turn` rejects destinations outside `reachable_moves`, marks the selected tile with the active player ID, updates the player's position, and reveals it.
- [ ] **Step 5: Implement events and scoring.** A diamond appends its payload to `carried_diamonds` and adds it to `score`; a clue adds 3 directly to `score` and displays a nearby-diamond message; a lantern increments `lanterns`. A thief subtracts `floor(score * p / 100)` where `p` is an RNG integer in `[10, 50]`. A web sets `skip_turns=1`; lava sets `score=0` and clears carried diamonds; the giant removes `ceil(n/2)` randomly selected carried diamond/lantern units and subtracts the value of any removed diamonds from `score`, clamped at zero. Process skips while rotating turns so a skipped opportunity advances turn order but does not reveal a cell.
- [ ] **Step 6: Verify end conditions and colors.** Finish only after all 60 active cells have been visited, even if web penalties consumed extra opportunities; expose winner/tie by score; assign visited marker colors from player state.
- [ ] **Step 7: Run rules tests.** Run `pytest -q tests/test_rules.py`; expected: generation, movement, all item effects, and turn-count assertions pass.

## Task 4: Persist match history and rank players

**Files:** Modify `mina/history.py`; create `tests/test_history.py`.

**Interfaces:** `load_history(path: Path) -> tuple[list[dict], str | None]`; `save_match(path: Path, match: dict) -> None`; `build_ranking(matches: Sequence[dict]) -> list[dict]`. Missing history returns `([], None)`; malformed history returns `([], warning_text)`. A match record contains ISO timestamp, difficulty, and one result per player (`name`, `score`, `place`).

- [ ] **Step 1: Write failing persistence tests.** In `tests/test_history.py`, add tests for absent file, round-trip saving/loading, invalid JSON warning, and ranking tie-breaks. Use `tmp_path` and assert the exact tuple from `load_history`:

```python
def test_missing_history_is_empty(tmp_path):
	assert load_history(tmp_path / "history.json") == ([], None)

def test_corrupt_history_returns_warning(tmp_path):
	path = tmp_path / "history.json"
	path.write_text("{broken", encoding="utf-8")
	records, warning = load_history(path)
	assert records == []
	assert warning
```
- [ ] **Step 2: Run tests and confirm failure.** Run `pytest -q tests/test_history.py`; expected: tests fail because functions do not exist.
- [ ] **Step 3: Implement JSON functions.** Load UTF-8 JSON with schema checks; write to a sibling temporary file and atomically replace the target; never crash the game on a missing or malformed history file.
- [ ] **Step 4: Implement aggregate ranking.** Aggregate games, wins, best score, and total score by exact player name; return a stable sorted list using the agreed tie-breakers.
- [ ] **Step 5: Run persistence tests.** Run `pytest -q tests/test_history.py`; expected: all file and ranking tests pass using `tmp_path`.

## Task 5: Render the 3D cave and camera

**Files:** Modify `mina/renderer.py`; create `tests/test_renderer_math.py` only for pure camera/coordinate helpers.

**Interfaces:** `Renderer(width: int, height: int)` initializes graphics only after a Pygame OpenGL context exists; `render(state: GameState, camera: CameraState) -> None`; `CameraState` stores yaw, pitch, and distance; `screen_to_cell(x: int, y: int, camera: CameraState) -> tuple[int, int] | None` returns a pickable cell or `None`.

- [ ] **Step 1: Test pure camera boundaries.** Add tests for zoom clamps, pitch clamps, and screen-to-grid rejection outside the viewport; keep tests independent of OpenGL context creation.
- [ ] **Step 2: Implement OpenGL initialization.** Enable depth testing, color material, texture mapping, alpha blending, and lighting; configure low ambient light and point lights for fireflies, crystals, mushrooms, and player lanterns.
- [ ] **Step 3: Generate textures in memory.** Build repeatable stone/floor texture bytes using deterministic color noise; upload them as OpenGL textures; do not load external image files.
- [ ] **Step 4: Draw scene primitives.** Render floor tiles with the 8×8 state, inaccessible rocks, cave walls/ceiling/stalactites, voxel-style colored avatars, and distinct 3D geometry for each item kind. Draw hidden items only when `Cell.revealed` is true; keep discovered items visible thereafter.
- [ ] **Step 5: Implement dark magic lighting.** Use dim ambient/directional fill plus bounded colored point lights; lantern inventory follows each avatar and improves the visible radius around it so adjacent clue markers become easier to see. Add glowing mushroom/crystal geometry and a small set of moving firefly points.
- [ ] **Step 6: Add camera and picking math.** Mouse drag updates yaw/pitch; wheel changes camera distance; clamp values to avoid flipping or clipping. Draw selection/visited outlines using each player's color.
- [ ] **Step 7: Run pure renderer tests and visual smoke test.** Run `pytest -q tests/test_renderer_math.py`; launch the app and verify no GL errors, visible texture/lighting, orbit, zoom, and correct cell picking.

## Task 6: Build menus, HUD, and application flow

**Files:** Modify `mina/ui.py`, `mina/app.py`, `mina/renderer.py`, and `Main.py`.

**Interfaces:** `UI.handle_event(event) -> UIAction | None`; `UI.draw(renderer, state, history, ranking) -> None`, where the renderer supplies OpenGL text/button drawing helpers; `run()` owns initialization and cleanup. `UIAction` carries `kind` and optional payload and represents start game, open history, pause/resume, return to menu, restart, quit, or choose destination.

- [ ] **Step 1: Test UI state transitions without opening a window.** Create `tests/test_ui.py` with tests for menu selection, player count fields, rejecting blank/duplicate names, and selecting easy/medium/hard; inject Pygame-style events and assert returned `UIAction` values without creating a display.
- [ ] **Step 2: Implement main menu and setup flow.** Draw Nova Partida, Histórico/Ranking, and Sair buttons; capture 2–4 distinct names and difficulty; keep event processing in Pygame.
- [ ] **Step 3: Implement in-game HUD.** Show active player, player scores/ranking, turns completed, last event text, available adjacent destinations, and controls. Use the same red/blue/green/gold colors as the board markers.
- [ ] **Step 4: Wire mouse/keyboard and camera.** Convert mouse tile clicks and arrow-key destination selection into `play_turn`; map drag/wheel to camera; map Esc to pause/menu; lock input while game-over UI is active.
- [ ] **Step 5: Implement game over, history, and restart.** Show winner/tie and ranking; save one match exactly once; provide restart with a newly seeded board and return-to-menu; show persisted history/ranking from JSON.
- [ ] **Step 6: Run UI tests and manual flow.** Run `pytest -q tests`; manually complete a 2-player game and smoke-test setup for 3 and 4 players, history, restart, and quit.

## Task 7: Final integration and handoff verification

**Files:** Modify `README.md`, `requirements.txt`, and any failing implementation/test files from prior tasks.

- [ ] **Step 1: Document setup.** Add tested Linux installation steps for the listed packages, `python Main.py`, controls, difficulty rates, trap effects, and JSON history location.
- [ ] **Step 2: Run full automated checks.** Run `pytest -q` and `python -m compileall -q Main.py mina tests`; expected: all tests pass and compileall exits zero.
- [ ] **Step 3: Run a full manual acceptance pass.** Verify 2/3/4 player setup, equal baseline pick distribution without web penalties, extra skipped opportunity when a web is found, all 60 cells eventually revealed, hidden/revealed items, clue adjacency/effect, all four traps, lantern illumination, camera rotation/zoom, ranking, end screen, persistence after relaunch, and restart.
- [ ] **Step 4: Confirm submission contents.** Ensure the project can be delivered as a zip containing `Main.py`, `mina/`, `requirements.txt`, `README.md`, and tests; no runtime-generated history file is required in the initial submission.

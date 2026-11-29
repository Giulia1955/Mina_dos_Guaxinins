# Conclusão da Mina Mágica Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Corrigir a implementação existente, validar toda a suíte e integrar a Mina Mágica na branch principal.

**Architecture:** Preservar a separação atual entre `mina.model`/`mina.rules`, `mina.history`, `mina.ui`, `mina.renderer` e `mina.app`. Corrigir o fluxo de aplicação, atualizar documentação e verificações, sem reescrever módulos funcionais.

**Tech Stack:** Python 3.10+, Pygame, PyOpenGL, pytest, JSON.

## Global Constraints

- Preservar o tabuleiro 8×8 com 60 casas jogáveis e 4 rochas.
- Preservar contagens de itens por dificuldade e as quatro armadilhas.
- O histórico deve ser tolerante a arquivos ausentes ou inválidos.
- Não usar arte externa ou serviços de rede.
- Usar a worktree isolada até a validação completa.

---

### Task 1: Corrigir o erro de execução em `mina/app.py`

**Files:**
- Modify: `mina/app.py:96-112`
- Test: `tests/test_ui.py` and `tests/test_app.py`

**Interfaces:**
- Consumes: `_save_finished_match_once(state, HISTORY_PATH, saved_match)`.
- Produces: a partida finalizada continua com `saved_match=True` após tentativa bem-sucedida ou falha controlada.

- [ ] **Step 1: Adicionar teste de regressão da sintaxe e salvamento único.**

Extend `tests/test_ui.py` if needed so it imports `_save_finished_match_once` and verifies one save; the existing test already exercises this helper.

- [ ] **Step 2: Confirmar falha atual.**

Run:

```bash
.venv/bin/python -m compileall -q Main.py mina tests
```

Expected: `mina/app.py:104-105` fails with `IndentationError`.

- [ ] **Step 3: Corrigir o bloco de salvamento sem alterar a semântica.**

In `mina/app.py`, indent the `try/except` under `if not saved_match:`:

```python
if state.finished:
    ui.screen = "game_over"
    if not saved_match:
        try:
            saved_match = _save_finished_match_once(
                state, HISTORY_PATH, saved_match
            )
        except (OSError, ValueError) as error:
            saved_match = True
            state.event_message += f" Histórico não salvo: {error}"
    history, ranking, _warning = _history_snapshot(HISTORY_PATH)
```

- [ ] **Step 4: Validar compilação e testes focados.**

Run:

```bash
.venv/bin/python -m compileall -q Main.py mina tests
.venv/bin/python -m pytest -q tests/test_ui.py tests/test_history.py tests/test_app.py
```

Expected: compilation succeeds and focused tests pass.

- [ ] **Step 5: Commit the task.**

```bash
git add mina/app.py tests/test_ui.py tests/test_app.py
git diff --cached --stat
git commit -m "fix: complete finished-match application flow"
```

### Task 2: Corrigir testes de aplicativo obsoletos

**Files:**
- Modify: `tests/test_app.py`
- Test: `tests/test_app.py`

**Interfaces:**
- Consumes: `pygame`, `mina.app.run`, `Renderer` and `UI`.
- Produces: unit tests that verify initialization and cleanup without requiring an OpenGL display.

- [ ] **Step 1: Execute os testes do app e preserve o teste que representar comportamento real.**

Run:

```bash
.venv/bin/python -m pytest -q tests/test_app.py -vv
```

Expected: the suite may expose assumptions from the earlier minimal-window implementation.

- [ ] **Step 2: Atualize o fixture de teste para simular display, Renderer e UI.**

Mock `pygame.init`, `pygame.display.set_mode`, `pygame.display.set_caption`, `pygame.event.get`, `pygame.time.Clock`, `pygame.quit`, `mina.app.Renderer` and `mina.app.UI` so `run()` can be executed headlessly. Verify `pygame.quit()` is called and a QUIT event ends the loop.

- [ ] **Step 3: Execute o teste focal.**

Run:

```bash
.venv/bin/python -m pytest -q tests/test_app.py -vv
```

Expected: PASS.

- [ ] **Step 4: Commit the task.**

```bash
git add tests/test_app.py
git commit -m "test: update application window test for integrated loop"
```

### Task 3: Completar documentação de execução e controle

**Files:**
- Modify: `README.md`
- Test: manual documentation review

- [ ] **Step 1: Substituir o README provisório por instruções completas.**

Document:

- Python 3.10+;
- Linux setup with `python -m venv .venv` and `.venv/bin/python -m pip install -r requirements.txt`;
- start with `python Main.py`;
- mouse drag for orbit, mouse wheel for zoom, left click for a tile, arrows plus Enter for keyboard selection, and Esc for pause/menu;
- 2–4 player setup and difficulty;
- item counts and all four traps;
- JSON location `history.json` in the project root;
- tests with `pytest -q` and `compileall`.

- [ ] **Step 2: Validate commands manually.**

Run:

```bash
.venv/bin/python -m compileall -q Main.py mina tests
.venv/bin/python -m pytest -q
```

Expected: commands complete successfully if all prior tasks pass.

- [ ] **Step 3: Commit the task.**

```bash
git add README.md
git commit -m "docs: document setup controls and rules"
```

### Task 4: Validação completa da implementação

**Files:**
- No planned source changes; run all existing tests and inspection.

- [ ] **Step 1: Executar toda a suíte.**

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q Main.py mina tests
```

Expected: all tests pass and compileall exits zero.

- [ ] **Step 2: Inspect diagnostics and Git state.**

```bash
git --no-pager diff --stat
git --no-pager status --short --branch
```

Expected: only intended source, tests, documentation and spec/plan files remain modified or committed.

- [ ] **Step 3: Launch graphical smoke test if display is available.**

```bash
.venv/bin/python Main.py
```

Expected: the window opens, setup/menu can be used, and closing the window exits without traceback.

- [ ] **Step 4: Commit any documentation or test fixes discovered during validation.**

```bash
git add -A
git diff --cached --stat
git diff --cached --check
git commit -m "fix: address final validation findings"
```

Run this task only if validation produced source changes; otherwise skip the commit.

### Task 5: Integrar na branch principal

**Files:**
- Merge: feature branch into `main` from repository root.

- [ ] **Step 1: Verify the worktree is fully committed and passing.**

Run:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q Main.py mina tests
git --no-pager diff --check
git --no-pager status --short --branch
```

Expected: no uncommitted implementation changes and all checks pass.

- [ ] **Step 2: Merge from repository root.**

```bash
cd /home/giulia-mezaroba/Documentos/2Semestre/Mina_dos_Guaxinins
git switch main
git merge --no-ff feature/mina-magica -m "feat: integrate Mina Magica implementation"
```

- [ ] **Step 3: Run final validation on main.**

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q Main.py mina tests
git --no-pager status --short --branch
```

Expected: the implementation is present on `main`, tests pass, and the branch is clean.

- [ ] **Step 4: Prepare final handoff.**

Report integrated files, verification results and any graphical limitations of the execution environment.

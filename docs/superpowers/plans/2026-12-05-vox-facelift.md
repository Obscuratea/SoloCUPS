# SoloCUPS 2.1 Face Lift Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give SoloCUPS a Vox-style look (left rail, status bar, soft cards, new themes) in its own red, and fix the bugs found in review.

**Architecture:** Everything stays in `solocups.py`. Colors come from `palette()` → `T`, styling from `QSS_TEMPLATE`; new themes are new token sets. The tab bar in `MainWindow` is replaced by a `Rail` widget; a `StatusBar` frame goes along the bottom.

**Tech Stack:** Python 3, PyQt6, CUPS command-line tools. Tests use the standard library `unittest` (pytest isn't installed).

**Spec:** `docs/superpowers/specs/2026-12-05-vox-facelift-design.md` (mockups in `docs/superpowers/specs/mockups/`)

## Global Constraints

- One file, PyQt6. No new dependencies.
- Nothing KDE-only: every theme must look right on any desktop. No Glass theme.
- The red cup logo stays red in every theme.
- Themes: `system` ("Match system"), `night` ("Night", default), `light` ("Light"), `gold` ("Gold"), `wallpaper` ("Wallpaper"). Saved `"default"` and `"dark"` load as `night`.
- Gold colors from Vox: window `#0d0c09`, text `#f6f1e4`, accent `#f7d478` → `#c98a2b`.
- Night/Light accents: the cup's red, `#ef3b47` → `#b81d2e` (Light may deepen it for contrast).
- Card corners 20px; soft drop shadow via `QGraphicsDropShadowEffect`.
- Version `2.1.0`, in a `VERSION` constant, shown in the status bar.
- Plain, short UI wording (user preference).
- Run tests with: `cd ~/Projects/SoloCUPS && python3 -m unittest discover -s tests -v`

## Review Focus

1. Theme switch while a dialog is open: the window rebuild must not crash (already guarded in `follow_system`; check `change_theme` from Settings too). Manual check in Task 6.
2. Window narrower than 760px: rail drops its labels, nothing gets cut off. Manual check in Task 4.
3. CUPS off: rail, status bar and pages show "CUPS is off" states, not stale counts. Test in Task 5 (`status_text`).
4. Old settings file with `"theme": "default"` loads as Night. Test in Task 3.
5. Slow refresh (ipptool timing out): no piled-up threads, no older result replacing a newer one. Test in Task 2.

---

### Task 1: Command runner fixes (language, no terminal)

**Files:**
- Modify: `solocups.py` `run()` (lines 53-64), `read_cups_log()`
- Create: `tests/test_solocups.py`

**Interfaces:**
- Produces: `run(cmd, admin=False, timeout=60)` unchanged signature; every call now gets `env` with `LC_ALL=C`, `stdin=subprocess.DEVNULL`, `start_new_session=True`. Module constant `CMD_ENV: dict`.

- [ ] **Step 1: Write failing tests** in `tests/test_solocups.py` (adds the repo root to `sys.path`, imports `solocups`):
  - `test_run_uses_c_locale`: patch `subprocess.run`, call `solocups.run(["lpstat", "-p"])`, assert kwargs `env["LC_ALL"] == "C"`, `stdin is subprocess.DEVNULL`, `start_new_session is True`.
  - `test_run_pkexec_retry_keeps_env`: first fake result has `returncode=1, stderr="Forbidden"`; with `shutil.which` patched to return paths, assert the second call starts with the pkexec path and also has `LC_ALL == "C"`.
- [ ] **Step 2: Run** `python3 -m unittest discover -s tests -v`. Expected: both FAIL.
- [ ] **Step 3: Implement.** `CMD_ENV = {**os.environ, "LC_ALL": "C"}`; pass `env`, `stdin`, `start_new_session` in `run()`'s inner `go()`. `read_cups_log()` already goes through `run()`; leave it.
- [ ] **Step 4: Run tests.** Expected: PASS.
- [ ] **Step 5: Commit** `fix: run CUPS tools in English and without a terminal`

### Task 2: Refresh guard

**Files:**
- Modify: `solocups.py` `ScrollPage`, `PrintersPage.refresh/_render`, `QueuePage.refresh/_render`, `MainWindow.refresh_cups/_cups_checked`

**Interfaces:**
- Produces: `ScrollPage.start(fn, render)`: runs `fn` async unless one is already running for this page; drops a result whose generation is older than `self._gen`. Pages call `self.start(get_printers, self._render)`. `ScrollPage.invalidate()` sets `_last = None` and bumps `_gen` (replaces the direct `page._last = None` writes in `MainWindow`).

- [ ] **Step 1: Write failing tests** (need a `QApplication` in `setUpClass` and `solocups._bridge = solocups.Bridge()`; patch `solocups.run_async` to capture calls instead of starting threads):
  - `test_refresh_skips_while_busy`: two `page.start(...)` calls before any result → `run_async` called once.
  - `test_stale_result_dropped`: start, then `invalidate()`, then deliver the first result → `render` not called.
- [ ] **Step 2: Run tests.** Expected: FAIL (`start` not defined).
- [ ] **Step 3: Implement** on `ScrollPage`: `_busy: bool`, `_gen: int`. The wrapper callback clears `_busy`, ignores results whose captured gen != `_gen`, else calls `render`. Same busy flag for `MainWindow.refresh_cups` (`self._cups_checking`).
- [ ] **Step 4: Run tests.** Expected: PASS.
- [ ] **Step 5: Commit** `fix: don't stack refreshes or show stale results`

### Task 3: Themes

**Files:**
- Modify: `solocups.py` `TOKENS`, `THEMES`, `palette()`, `resolve()`, `load_settings()`, `ThemeCard`, `SettingsPage` hint text, the "Themes" comment block

**Interfaces:**
- Produces: `THEMES` keys `system, night, light, gold, wallpaper` (in that order; `label` and `hint` each). `TOKENS[key]` has `bg, raised, field, ink, ok, warn, bad, accent, accent2, dark: bool`. `palette(key, accent=None, accent2=None, tint=0.0)` falls back to the token accents. New `T` roles: `rail` (rail background), `shadow` (shadow color as hex), `statusbar` (status bar background). `SETTINGS["theme"]` default `"system"`.

- [ ] **Step 1: Write failing tests:**
  - `test_old_default_theme_loads_as_night`: write `{"theme": "default"}` to a temp config (patch `CONFIG_PATH`), `load_settings()`, assert `SETTINGS["theme"] == "night"`. Same for `"dark"`.
  - `test_every_theme_resolves`: for each key in `THEMES`, `resolve(key)` has keys `rail`, `shadow`, `statusbar`, `primary`, `text`.
  - `test_text_contrast`: for `night`, `light`, `gold`, `contrast(T["text"], T["bg"]) >= 7` and `contrast(T["muted"], T["card"]) >= 4.5`.
  - `test_gold_uses_vox_colors`: `resolve("gold")["primary"] == "#f7d478"`, `["primary2"] == "#c98a2b"`, `["bg"] == "#0d0c09"`.
- [ ] **Step 2: Run tests.** Expected: FAIL.
- [ ] **Step 3: Implement.** Night: warm near-black with a faint red tint (mockup: bg `#100a0c`, card `#1b1215`). Light: warm off-white (mockup: bg `#f6f2f2`, card `#ffffff`). `system` resolves to `night` or `light`; `wallpaper` is Night with the wallpaper accent. `ThemeCard` previews `("night", "light")` for system. Update the stale "sharp corners, hairline borders" comment.
- [ ] **Step 4: Run tests.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: Night, Light, Gold themes`

### Task 4: Rail and soft cards

**Files:**
- Modify: `solocups.py` `MainWindow.__init__` (header + tab bar, lines ~2182-2237), `Card`, `RADIUS`, `QSS_TEMPLATE`, `ICONS`, `eyebrow()`

**Interfaces:**
- Consumes: `T["rail"]`, `T["shadow"]` (Task 3).
- Produces: `class Rail(QFrame)` with `buttons: list[NavButton]` and signal `picked(int)`; `class NavButton(QAbstractButton)` (icon above label, checkable, `set_compact(bool)` hides the label). `section(title: str, hint: str, on_add=None) -> QHBoxLayout` (spaced caps title, muted hint, optional small + button). `MainWindow.tab_buttons` becomes `self.rail.buttons`; `show_tab(i)` unchanged.

- [ ] **Step 1: Write failing test** `test_rail_switches_pages`: build `MainWindow()` (patch `run_async` to a no-op), click `rail.buttons[1]`, assert `stack.currentIndex() == 1` and only that button is checked.
- [ ] **Step 2: Run tests.** Expected: FAIL.
- [ ] **Step 3: Implement.** Rail order: Printers (`printer`), Queue (`list`), Add (`plus`), stretch, Settings (`settings-2`); the cup `AppMark(44)` sits at the top. Header keeps title, globe, help, CUPS chip and switch; the "Printer center" eyebrow goes. `Card` gets radius 20 and a `QGraphicsDropShadowEffect` (blur 18, offset (0, 6), color `T["shadow"]` at alpha 115 dark / 30 light). Printers page starts with `section("Printers", "N added", go_add)`; Queue with `section("Queue", ...)`. In `resizeEvent`, call `set_compact(width < 760)` on every NavButton; lower `setMinimumSize` to `(600, 480)`.
- [ ] **Step 4: Run tests.** Expected: PASS.
- [ ] **Step 5: Look at it.** `python3 solocups.py`, compare with `docs/superpowers/specs/mockups/night.png`. Drag the window narrow: labels hide, nothing clipped.
- [ ] **Step 6: Commit** `feat: Vox-style rail and soft cards`

### Task 5: Status bar

**Files:**
- Modify: `solocups.py` `MainWindow` (new bottom frame, `say()`, `_cups_checked`, page renders report counts)

**Interfaces:**
- Consumes: `T["statusbar"]` (Task 3), `ScrollPage` results (Task 2).
- Produces: `VERSION = "2.1.0"`. `status_text(cups_on: bool | None, printers: int | None, jobs: int | None) -> str`: `"Checking…"` for None, `"CUPS is off"` when off, else `"CUPS running · 1 printer · 0 jobs"` (singular/plural). `MainWindow.say(text)` now shows the message in the status bar for 5s, then the normal text returns. The old snack label goes.

- [ ] **Step 1: Write failing tests:** `test_status_text`: `(None, None, None) → "Checking…"`, `(False, 2, 0) → "CUPS is off"`, `(True, 1, 0) → "CUPS running · 1 printer · 0 jobs"`, `(True, 2, 3) → "CUPS running · 2 printers · 3 jobs"`.
- [ ] **Step 2: Run tests.** Expected: FAIL.
- [ ] **Step 3: Implement.** Green dot (`ok_fg`) when on, `bad_fg` when off; version on the right. Printers page passes its count on render; queue count from a light `lpstat -o` count fetched with the CUPS state check.
- [ ] **Step 4: Run tests.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: status bar`

### Task 6: Small fixes, packaging, version

**Files:**
- Modify: `solocups.py` `print_test`, `test_page_path`
- Modify: `PKGBUILD` (root); Delete: `packaging/PKGBUILD`
- Modify: `README.md`, `docs/screenshot.png`

- [ ] **Step 1: Write failing test** `test_fallback_test_page_removed`: patch `os.path.exists` so no CUPS test page is found, patch `run` to succeed, call the function `print_test` uses (`send_test_page(name) -> CompletedProcess`, new, runs in the worker), assert the temp file no longer exists afterwards.
- [ ] **Step 2: Run tests.** Expected: FAIL.
- [ ] **Step 3: Implement** `send_test_page(name)`: print, then delete the file only if it was the temp fallback. `print_test` calls `self.do(lambda: send_test_page(name), ...)`.
- [ ] **Step 4: Run tests.** Expected: PASS.
- [ ] **Step 5: PKGBUILD.** One root `PKGBUILD`: `pkgver=2.1.0`, `pkgrel=1`, `# Maintainer: Obscuratea`, tag source, installs license, keeps `provides/conflicts/replaces=('solocup')`. `sha256sums` stays `SKIP` until the v2.1.0 tag exists (filled at release; not part of this plan). Delete `packaging/PKGBUILD`. `.gitignore`: also ignore root `src/`, `pkg/`, `*.pkg.tar.*`.
- [ ] **Step 6: Full manual pass** with CUPS running (start it with the app's switch): add a printer (a CUPS-PDF or real one), test page, print file, queue hold/release/cancel, every theme, theme switch from Settings with the log dialog open, CUPS off → on. Then a new `docs/screenshot.png` in Night.
- [ ] **Step 7: README.** Features list mentions the themes; nothing else changes.
- [ ] **Step 8: Run all tests**, then commit `chore: 2.1.0 packaging, test page cleanup, screenshot`

# Puzzle Desk — LinkedIn Games Solver Web UI

**FastAPI + Uvicorn** local web dashboard for all 7 implemented solvers: **Queens**, **Zip**, **Mini Sudoku**, **Patches**, **Wend**, **Sumbreak**, and **Tango** (plus **Pinpoint** and **Crossclimb** marked **Coming soon**).

## Start the Server

```bash
.venv/bin/python web/server.py
```

Or with auto-reload during development:

```bash
.venv/bin/uvicorn web.server:app --reload
```

Open `http://127.0.0.1:8000` (interactive OpenAPI docs at `http://127.0.0.1:8000/docs`).

Custom host/port:

```bash
.venv/bin/python web/server.py --host 127.0.0.1 --port 8080
```

## Zero-Storage & Incognito Guarantee

- **Zero credentials / incognito fetching:** live fetch uses a fresh cookie-free `urllib.request.build_opener()` (no `HTTPCookieProcessor`, no `Cookie`, no `Authorization`, no `li_at` session tokens, and no browser profile reuse).
- **Zero disk persistence (RAM-only session cache):** no database, no SQLite, no saved puzzle files, no cookies, no `localStorage`, no `sessionStorage`, and no `IndexedDB`. Solved puzzles stay in an in-process RAM dict (live size shown in brackets next to `RAM only`) so normal refreshes keep them, while `Clear cache`, hard refresh (`⌘⇧R` / `Ctrl+Shift+R`), or restarting the server flushes them.
- Every HTTP response sets `Cache-Control: no-store, no-cache, must-revalidate, max-age=0` and `Pragma: no-cache`.
- Each solve runs in memory using the repo's solver modules (`queens/`, `zip/`, `mini-sudoku/`, `patches/`, `wend/`, `sumbreak/`, `tango/`), independently runs `verify_solution()`, and returns JSON.

## Live Fetch Note

All **7 playable games** fetch **live today's boards** inside a throwaway incognito headless Chrome session (`--headless=new --incognito --user-data-dir=<temp>`, deleted immediately after exit) with **zero credentials, zero cookies, zero saved profile, and zero spoofing**:

- **Queens, Zip, Mini Sudoku, and Tango** load LinkedIn's public `/games/view/<game>/desktop/?skipStartScreen=true` pages and parse the DOM with Python's `html.parser`.
- **Patches, Wend, and Sumbreak** open LinkedIn's public `/games/<game>/` start screen, wait for guest initialization, click the public **Start game** link in the same incognito tab, and read the rendered `GamePlayGuestDesktopPage` DOM / SVG tiles over local CDP WebSocket.

**Local Screenshot OCR**, **Paste Board**, and **Solve Sample** remain available inside the workspace too.

## Local Screenshot OCR (Zero Storage)

`POST /api/ocr/<game>` uses macOS's built-in **Vision framework** (`web/ocr_vision.swift` via `/usr/bin/swift`) to read numbers, operators (`+2`, `x2`, `-1`), and letters **100% locally** with no cloud calls and no third-party packages. Uploaded image bytes are processed in a throwaway temporary directory and deleted immediately after OCR finishes.

- Works best with a tightly cropped screenshot of the puzzle grid.
- For **Patches**, numeric clues default to shape `A` (any) when icons aren't text — update any `S` (square), `W` (wide), or `T` (tall) clues if needed and click **Solve in Memory**.
- For **Wend**, replace empty `.` tiles with `#` for dark blocked cells and verify the `lengths:` line before solving.

## Directory Layout

- `web/server.py` — FastAPI app entrypoint, middleware, and HTTP routes.
- `web/solver_bridge.py` — loads all 7 standalone solver modules in memory and builds step-by-step logical flows for **Queens**, **Mini Sudoku**, and **Tango**.
- `web/fetchers.py` — incognito Chrome DOM & CDP live fetchers and board parsers.
- `web/ocr.py` & `web/ocr_vision.swift` — local macOS Vision OCR + Pillow preprocessing.
- `web/fixtures/` & `web/test_dom_contracts.py` — DOM/SDUI contract fixtures and tests for all 7 playable games.
- `web/static/` — `index.html`, `styles.css`, `app.js`, `shared.js` (shared icons & `createStepController`), and `renderers/*.js`.

## Visual Renderers

- **Queens:** color-coded regions with custom crown SVGs, interactive attack-ring hover, `×` elimination marks, and **step-by-step logical placement order** (`Region single` / `Row single` / `Column single`).
- **Zip:** thick rounded wall bars, start/end nodes, smooth 2.4s animated gradient path overlay, and `Replay path`.
- **Mini Sudoku:** 6×6 grid with bold 2×3 box borders, digit highlighting, and **step-by-step logical hint flow** (`Naked single` / `Hidden single` with forcing unit highlight).
- **Patches:** merged color-coded island rectangles with subtle inner cell-grid lines, SVG shape badges (`S`, `W`, `T`, `A`), and linked legend hover.
- **Wend:** recessed blocked walls, high-contrast dark-mode letters & vivid snaking SVG paths with start dots, and interactive word focus.
- **Sumbreak:** circular color-coded bubble tiles, crisp directional merge arrow, **slide-and-pop merge animation**, step scrubber, and keyboard controls (`←`/`→`/`Space`).
- **Tango:** crisp Sun/Moon vector tokens, `=` / `×` edge-constraint badges between cells, and **step-by-step logical placement flow** (`Edge rule` / `No 3 in a row` / `Row / Col balance` / `Deduction`).

## Tests

```bash
python3 -m unittest discover -s web -v
```

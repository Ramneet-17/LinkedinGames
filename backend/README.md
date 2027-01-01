# Puzzle Desk — LinkedIn Games Solver Web UI

**FastAPI + Uvicorn** local web dashboard for all 7 implemented solvers: **Queens**, **Zip**, **Mini Sudoku**, **Patches**, **Wend**, **Sumbreak**, and **Tango** (plus **Pinpoint** and **Crossclimb** marked **Coming soon**).

## Run profiles

From the repository root, run `uv sync --locked` and `npm --prefix frontend ci --ignore-scripts` with Node.js 22.12 or newer. Both profiles compile their TypeScript entry points through Vite before serving.

Use `uv run desk run --profile static` for a read-only preview at http://127.0.0.1:8090. It uses samples unless you supply an archive with `--data-dir`. Use `uv run desk build --profile static` to generate `dist/pages/` without serving it.

## Start the Local Server

```bash
uv run desk run --profile local
```

Or with auto-reload during development:

```bash
npm --prefix frontend run build:local
uv run --locked uvicorn backend.main:app --reload
```

The local API accepts only loopback connections with a local Host header. The backend launcher binds to `127.0.0.1` by default, maps `localhost` to that address and accepts `::1` for IPv6.

Open `http://127.0.0.1:8000` (interactive OpenAPI docs at `http://127.0.0.1:8000/docs`).

To change the port, run

```bash
uv run desk run --profile local --port 8080
```

## Zero-Storage & Incognito Guarantee

- **Zero credentials / incognito fetching:** live fetch uses a fresh cookie-free `urllib.request.build_opener()` (no `HTTPCookieProcessor`, no `Cookie`, no `Authorization`, no `li_at` session tokens, and no browser profile reuse).
- **Zero disk persistence (RAM-only session cache):** no database, no SQLite, no saved puzzle files, no cookies, no `localStorage`, no `sessionStorage`, and no `IndexedDB`. Solved puzzles stay in an in-process RAM dict (live size shown in brackets next to `RAM only`) so normal refreshes keep them, while `Clear cache`, hard refresh (`⌘⇧R` / `Ctrl+Shift+R`), or restarting the server flushes them.
- Every HTTP response sets `Cache-Control: no-store, no-cache, must-revalidate, max-age=0` and `Pragma: no-cache`.
- Each solve runs in memory using the modules in `solvers/`, independently runs `verify_solution()`, and returns JSON.

## Live Fetch Note

All **7 playable games** fetch **live today's boards** inside a throwaway incognito headless Chrome session (`--headless=new --incognito --user-data-dir=<temp>`, deleted immediately after exit) with **zero credentials, zero cookies, zero saved profile, and zero spoofing**:

- **Queens, Zip, Mini Sudoku, and Tango** load LinkedIn's public `/games/view/<game>/desktop/?skipStartScreen=true` pages and parse the DOM with Python's `html.parser`.
- **Patches, Wend, and Sumbreak** open LinkedIn's public `/games/<game>/` start screen, wait for guest initialization, click the public **Start game** link in the same incognito tab, and read the rendered `GamePlayGuestDesktopPage` DOM / SVG tiles over local CDP WebSocket.

**Paste Board** and **Solve Sample** remain available inside the workspace too.

## Directory Layout

- `backend/main.py` — FastAPI app entrypoint, middleware, and HTTP routes.
- `backend/services/solver_bridge.py` — loads all 7 standalone solver modules in memory and builds step-by-step logical flows for **Queens**, **Mini Sudoku**, and **Tango**.
- `backend/services/fetchers.py` — incognito Chrome DOM & CDP live fetchers and board parsers.
- `tests/fixtures/` & `tests/contracts/test_dom_contracts.py` — DOM/SDUI contract fixtures and tests for all 7 playable games.
- `frontend/src/profiles/` — local and static TypeScript entry points.
- `frontend/` — `index.html`, `styles.css`, `src/app.ts`, `src/shared.ts` (shared icons & `createStepController`), and `src/renderers/*.ts`.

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
uv run desk test -v
```

# Puzzle Desk — LinkedIn Games Solvers

![Release](https://img.shields.io/badge/release-v2.1.0-101828)
![Live Site](https://img.shields.io/badge/demo-GitHub%20Pages-0b8a5b)
![Python](https://img.shields.io/badge/python-3.11%2B-0066ff)

**Live Site:** [ramneet-17.github.io/LinkedinGames](https://ramneet-17.github.io/LinkedinGames/) — updated daily via GitHub Actions with a **1-year (365-day) history** and themed calendar picker.

Standalone Python algorithmic solvers and a TypeScript web dashboard for [LinkedIn daily games](https://www.linkedin.com/games).

Every solver runs independently with its own `verify_solution()` check, unit tests, and CLI. The web UI builds into two distinct profiles: a **read-only static viewer** hosted on GitHub Pages and a **local FastAPI workspace** for incognito live fetching, manual puzzle input, and RAM-only caching.

> **Disclaimer:** Unofficial personal project, not affiliated with or endorsed by LinkedIn. Public game pages are fetched anonymously without credentials or anti-bot bypasses; if LinkedIn challenges a request or changes its layout, paste the board manually instead.

---

## Supported Games

| Game | Status | Solver | Visual Flow |
|---|---|---|---|
| **Queens** | Live | N-Queens with region and no-touching constraints | Color-coded regions, attack rings, logical placement order |
| **Zip** | Live | Hamiltonian path through numbered waypoints and walls | Animated gradient path overlay with wall bars |
| **Mini Sudoku** | Live | 6×6 Sudoku (2×3 boxes) with uniqueness check | Digit highlighting and step-by-step naked/hidden singles |
| **Patches** | Live | Exact rectangle partition (numbered and shape-only clues) | Merged islands with inner grid and pinned clue badges |
| **Wend** | Live | Orthogonal letter-grid word tiling | High-contrast snaking word paths with legend focus |
| **Sumbreak** | Live | Merge and wildcard score optimizer | Bubble tiles, directional chevrons, slide-and-pop playback |
| **Tango** | Live | 6×6 Sun/Moon balance, no-3-in-a-row, `=`/`×` edges | Vector Sun/Moon tokens, edge badges, logical step player |
| **Pinpoint** | Coming soon | — | Placeholder card linking to LinkedIn |
| **Crossclimb** | Coming soon | — | Placeholder card linking to LinkedIn |

---

## Key Features

- **Privacy and zero disk storage:** No database, no SQLite, no saved puzzle files, no cookies, no `localStorage`, no `sessionStorage`, and no `IndexedDB`. Every API response sets `Cache-Control: no-store`.
- **RAM-only session cache:** Solved puzzles live strictly in server memory (with live byte usage shown in the header). Normal page refreshes keep them; **Clear cache**, hard refresh (`⌘⇧R` / `Ctrl+Shift+R`), or restarting the server flushes them.
- **Local-only API boundary:** FastAPI binds exclusively to loopback addresses (`127.0.0.1`, `localhost`, `::1`), disables proxy header trust, and validates a local `Host` header on every request.
- **Incognito guest fetching:** Classic views (**Queens**, **Zip**, **Mini Sudoku**, **Tango**) load in headless incognito Chrome with a throwaway profile and wait via CDP for each board's rendered cells; SDUI views (**Patches**, **Wend**, **Sumbreak**) read the rendered guest board via local CDP.
- **Verified solutions:** Every solver independently verifies all game constraints and reports uniqueness where applicable.
- **Responsive TypeScript UI:** Full-width desktop layout with sidebar navigation and a mobile layout featuring a slide-out games drawer, compact SVG header actions, viewport-fitted answer boards, centered calendar popover, daily puzzle edition numbers (`#976`, `#508`, etc.) on static snapshots, dark/light themes, keyboard shortcuts (`[`, `]`, `Esc`, `←`, `→`, `Space`), and one-click answer copy.

---

## Project Layout

```text
LinkedinGames/
├── solvers/           # Seven independent solver packages, samples, and unit tests
├── backend/
│   ├── main.py        # FastAPI application, loopback middleware, and RAM cache
│   ├── models/        # Pydantic request validation
│   └── services/      # Incognito fetcher and solver bridge
├── frontend/          # Vite + strict TypeScript UI (local & static profiles, 7 renderers)
├── scripts/           # desk CLI, snapshot builder, history pruning, and Pages packaging
├── tests/             # API, DOM/SDUI contract, TypeScript contract, and profile tests
├── cli.py             # Entry point for GitHub Pages workflows
├── pyproject.toml
├── uv.lock
└── .github/
    ├── actions/       # Composite action for packaging snapshot diffs and Pages builds
    └── workflows/     # Daily fetch & publish and 365-day history pruning workflows
```

---

## Requirements

- **[uv](https://docs.astral.sh/uv/)** and **Python 3.11+** (pinned via `.python-version`)
- **Node.js 22.12+ and npm** for the web UI *(not needed for standalone Python solvers)*
- **Google Chrome** *(optional, required for incognito live fetching from LinkedIn)*

---

## Quick Start

From the repository root:

```bash
uv sync --locked
npm --prefix frontend ci --ignore-scripts
uv run desk run --profile local
```

Open `http://127.0.0.1:8000` (OpenAPI docs at `http://127.0.0.1:8000/docs`).

Pass `--port` to use a different port:

```bash
uv run desk run --profile local --port 8080
```

To run Uvicorn directly, build the local frontend first:

```bash
npm --prefix frontend run build:local
uv run --locked uvicorn backend.main:app --reload
```

### Profiles

| Command | Result |
| --- | --- |
| `uv run desk run --profile local` | Build and serve the full FastAPI workspace at `http://127.0.0.1:8000`. |
| `uv run desk build --profile local` | Build the local UI into `dist/local/`. |
| `uv run desk run --profile static` | Build and preview the read-only snapshot viewer at `http://127.0.0.1:8090` with sample data. |
| `uv run desk build --profile static` | Build a read-only sample archive into `dist/pages/`. |
| `uv run desk build --profile static --data-dir <dir>` | Build Pages using an existing archive (`index.json` and `history/`). |

### API Overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Server health, game counts, and RAM cache usage |
| `GET` | `/api/games` | Metadata for all games (including `coming_soon` flags) |
| `GET` | `/api/cache` | Current in-memory entries and byte size |
| `DELETE` / `POST` | `/api/cache` · `/api/cache/clear` | Flush the RAM-only session cache |
| `GET` | `/api/sample/{game_id}` | Return a game's built-in sample puzzle |
| `POST` | `/api/solve/{game_id}` | Solve pasted input or `{ "sample": true }` |
| `POST` | `/api/fetch-and-solve/{game_id}` | Fetch live guest board and solve (`?force=true` bypasses cache) |

---

## Development & Verification

### Frontend dev server

Run FastAPI on port `8000` in one terminal (`uv run desk run --profile local`), then start Vite in another:

```bash
cd frontend
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/api/`, `/docs`, and `/openapi.json` to FastAPI. Strict TypeScript checks cover the Vite config, profile entry points, shared UI components, calendar, and all seven renderers.

### Checks & Tests

```bash
uv run --locked desk verify
```

`desk verify` checks `uv.lock`, runs `tsc --noEmit` across the frontend, and executes the full test suite (all seven standalone solver suites, API tests, DOM/SDUI contract tests, TypeScript contract checks against solver/API/snapshot outputs, and isolated profile builds in temporary directories).

To run only the Python test suite:

```bash
uv run desk test -v
```

---

## GitHub Pages & Automated Snapshots

Two scheduled workflows keep [ramneet-17.github.io/LinkedinGames](https://ramneet-17.github.io/LinkedinGames/) updated on an orphan `snapshots` branch so `main` stays free of generated data:

1. **Daily Fetch & Publish (`.github/workflows/daily-pages.yml`, `08:05 UTC` / `13:35 IST` + catch-up `09:43 UTC` / `15:13 IST`):** Fetches today's puzzles after LinkedIn's `00:00 PT` rollover using headless incognito Chrome with CDP DOM-ready waits for all four classic games and retry-once handling for transient failures. Snapshots are keyed by `America/Los_Angeles` date with edition numbers, skip re-fetching games already verified for the day (override with `--force`), ignore pre-rollover duplicates, preserve verified entries on fallback, write minified `history/YYYY-MM-DD.json` plus `index.json`, and deploy the static `dist/pages/` build.
2. **Prune History (`.github/workflows/prune-history.yml`, `10:29 UTC` / `15:59 IST`):** Removes snapshots older than 365 days, refreshes `index.json`, and redeploys Pages when files are pruned.

Both workflows enforce least-privilege security: top-level `permissions: {}`, full commit-SHA pinning on every action, and three isolated jobs:

- **`prepare` (`contents: read`):** Runs Python, headless Chrome, and `npm ci --ignore-scripts` with `persist-credentials: false`, packaging the snapshot diff and Pages artifact without write access.
- **`write` (`contents: write`):** Applies the patch artifact to the exact base commit and verifies every change is a regular JSON file or deletion under `index.json` or `history/YYYY-MM-DD.json` before pushing to `snapshots`.
- **`deploy` (`pages: write`, `id-token: write`):** Publishes the pre-built Pages artifact.

---

## Standalone Solver CLIs

Each solver package includes its own `README.md`, sample input, and unit tests:

```bash
uv run --locked python solvers/queens/solver.py solvers/queens/sample.txt
uv run --locked python solvers/zip/solver.py solvers/zip/sample.json
uv run --locked python solvers/mini_sudoku/solver.py solvers/mini_sudoku/sample.txt
uv run --locked python solvers/patches/solver.py solvers/patches/sample.txt
uv run --locked python solvers/wend/solver.py solvers/wend/sample.txt
uv run --locked python solvers/sumbreak/solver.py solvers/sumbreak/sample.txt
uv run --locked python solvers/tango/solver.py solvers/tango/sample.json
```

---

## License

Licensed under the [MIT License](LICENSE).

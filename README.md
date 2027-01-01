# Puzzle Desk — LinkedIn Games Solvers

![Release](https://img.shields.io/badge/release-v1.0.0-101828)
![Live Site](https://img.shields.io/badge/demo-GitHub%20Pages-0b8a5b)
![Python](https://img.shields.io/badge/python-3.11%2B-0066ff)

**Live Demo:** [ramneet-17.github.io/LinkedinGames](https://ramneet-17.github.io/LinkedinGames/) — updated daily via GitHub Actions with a **1-year (365-day) history** and themed calendar picker.

Standalone Python 3 algorithmic solvers and a web dashboard for [LinkedIn daily games](https://www.linkedin.com/games).

Every solver runs independently with its own `verify_solution()` check, unit tests, and CLI. The web app runs both **statically on GitHub Pages** (browsing daily snapshots committed by GitHub Actions) and **locally with FastAPI** (on-demand incognito live fetches, manual input, and RAM-only cache).

> **Disclaimer:** Unofficial personal project, not affiliated with or endorsed by LinkedIn. Public game pages are fetched anonymously without credentials or anti-bot bypasses; if LinkedIn changes its DOM or challenges a request, paste the board instead.

---

## Supported Games

| Game | Status | Solver | Visual Flow |
|---|---|---|---|
| **Queens** | Live | N-Queens + region & no-touching constraints | Color-coded regions, attack rings, logical placement order |
| **Zip** | Live | Hamiltonian path through numbered waypoints & walls | Animated gradient path overlay with wall bars |
| **Mini Sudoku** | Live | 6×6 Sudoku (2×3 boxes) with uniqueness check | Digit highlight + step-by-step naked/hidden singles |
| **Patches** | Live | Exact rectangle partition (numbered & shape-only clues) | Merged islands with inner grid & pinned clue badges |
| **Wend** | Live | Orthogonal letter-grid word tiling | High-contrast snaking word paths + legend focus |
| **Sumbreak** | Live | Merge & wildcard score optimizer | Bubble tiles, chevron indicator, slide-and-pop animation |
| **Tango** | Live | 6×6 Sun/Moon balance, no-3-in-a-row, `=`/`×` edges | Vector Sun/Moon tokens, edge badges, logical step player |
| **Pinpoint** | Coming soon | — | Placeholder card with link to LinkedIn |
| **Crossclimb** | Coming soon | — | Placeholder card with link to LinkedIn |

---

## Key Features

- **Privacy & zero disk storage:** No database, no SQLite, no saved puzzle files, no cookies, no `localStorage`, no `sessionStorage`, and no `IndexedDB` (enforced by automated tests). Every HTTP response sets `Cache-Control: no-store`.
- **RAM-only session cache:** Solved puzzles live strictly in server process memory (live byte size shown in the header). Normal page refreshes keep them; **Clear cache**, hard refresh (`⌘⇧R` / `Ctrl+Shift+R`), or restarting the server flushes them completely.
- **Incognito live fetch:** Classic views (**Queens**, **Zip**, **Mini Sudoku**, **Tango**) load via headless incognito Chrome with a throwaway `--user-data-dir`; newer SDUI views (**Patches**, **Wend**, **Sumbreak**) read the rendered guest board via local CDP.
- **Verified answers:** Every solve independently verifies constraints and checks uniqueness where applicable.
- **Modular frontend:** Vite bundles TypeScript profiles and shared modules (`frontend/src/shared.ts` + `frontend/src/renderers/*.ts`) with full-width desktop layout, crisp dark/light contrast, keyboard navigation (`[`, `]`, `Esc`, `←`, `→`, `Space`), and one-click answer copy.

---

## Directory Structure

```text
LinkedinGames/
├── solvers/           # Seven independent packages with examples and unit tests
├── backend/
│   ├── main.py        # FastAPI application, routes and in-memory cache
│   ├── models/        # Request validation
│   └── services/      # Puzzle fetching and solver integration
├── frontend/          # Vite, TypeScript profiles, shared UI and renderers
├── scripts/           # Snapshot generation, retention and Pages packaging
├── tests/             # API, parser contracts, fixtures and profile integration
├── cli.py             # Compatibility launcher for Pages workflows
├── pyproject.toml
├── uv.lock
└── .github/workflows/
```

---

## Requirements

- **uv** and **Python 3.11+**. The project selects Python 3.11 through `.python-version`.
- **Node.js 22.12+ and npm** for the web UI. Standalone Python solvers do not require Node.
- **Google Chrome** *(optional, required for incognito live fetching from LinkedIn)*

---

## Quick Start

Install [uv](https://docs.astral.sh/uv/), then run these commands from the repository root. If you want to keep an older Python 3.9 virtual environment, rename it before syncing. uv recreates incompatible environments.

```bash
uv sync --locked
npm --prefix frontend ci --ignore-scripts
uv run desk run --profile local
```

The local API accepts only loopback connections with a local Host header. The backend launcher binds to `127.0.0.1` by default, maps `localhost` to that address and accepts `::1` for IPv6.

Open `http://127.0.0.1:8000` (interactive OpenAPI docs at `http://127.0.0.1:8000/docs`).

Commit `pyproject.toml` and `uv.lock` together. Use `uv lock --check` to check consistency and `uv sync --locked --no-dev` for a runtime-only installation. Snapshot generation uses the Python standard library. Both Pages workflows install the locked npm dependencies and build the viewer with Vite.

The launcher builds the UI before serving it. When starting Uvicorn directly, first build the local UI.

```bash
npm --prefix frontend run build:local
uv run --locked uvicorn backend.main:app --reload
```

To change the local port, run

```bash
uv run desk run --profile local --port 8080
```

### API Overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Server health, playable/total game counts, RAM cache usage |
| `GET` | `/api/games` | Metadata for all games (including `coming_soon` flags) |
| `GET` | `/api/cache` | Current in-memory session entries and byte size |
| `DELETE` / `POST` | `/api/cache` · `/api/cache/clear` | Flush the RAM-only session cache |
| `GET` | `/api/sample/{game_id}` | Return a game's built-in sample puzzle text |
| `POST` | `/api/solve/{game_id}` | Solve pasted input or `{ "sample": true }` |
| `POST` | `/api/fetch-and-solve/{game_id}` | Fetch live incognito board and solve (`?force=true` bypasses cache) |

---

## Frontend development

Run the Quick Start setup first. Start FastAPI on port 8000 in one terminal.

```bash
uv run desk run --profile local
```

In a second terminal, run the following from the repository root.

```bash
cd frontend
npm run dev
```

Open http://127.0.0.1:5173. Vite proxies API and documentation requests to FastAPI. Keep FastAPI running when testing the local production bundle.

```bash
npm run build:local
npm run preview
```

Open http://127.0.0.1:4173 to preview `dist/local/`. The build runs `npm run typecheck` first. Strict TypeScript checks cover the Vite configuration, all application modules, both profiles and the seven renderers. The entry points live in `src/profiles/{local,static}/main.ts`. The controller, calendar, shared controls and all renderers are native TypeScript modules under `src/`.

Vite builds each profile into its own directory. FastAPI serves the compiled HTML and hashed assets in `dist/local/`. The static build excludes editor controls and the local entry before bundling. Use the static CLI below to include snapshot data in `dist/pages/`. Publish only that directory.

## Project checks

Run `uv run desk --help` for the command list. For a full check before a PR, use

```bash
uv run --locked desk verify
```

This checks the lockfile and frontend types, then runs the complete test suite. The integration tests build both profiles in temporary directories so verification leaves `dist/` untouched. The outer `--locked` prevents uv from refreshing a stale lock before verification.

## Running Tests

Install the frontend dependencies first to include the profile builds and the TypeScript contract test. It checks the seven solvers, local API responses and snapshot formats against `frontend/src/types/`. Without Node and the frontend dependencies, Python skips the frontend integration and type checks.

Run all standalone solver suites, web API tests, and contract tests:

```bash
uv run desk test -v
```

## GitHub Actions & Static Pages (1-Year History)

Two GitHub Actions keep the live site ([ramneet-17.github.io/LinkedinGames](https://ramneet-17.github.io/LinkedinGames/)) compact and up to date **without committing bot data to `main`**:

1. **Daily fetch & publish (`.github/workflows/daily-pages.yml`, `01:15 UTC` daily):** Checks out `main` (code) and the dedicated orphan **`snapshots`** branch (data), installs `wamerican` if needed for Wend, runs `scripts/build_snapshot.py` in headless incognito Chrome, writes minified `history/YYYY-MM-DD.json` (~27 KB raw / ~3.9 KB gzipped per day), refreshes `index.json`, pushes **only to `snapshots`**, and deploys the read-only `dist/pages/` build to **GitHub Pages**.
2. **Retention cleanup (`.github/workflows/prune-history.yml`, `02:30 UTC` daily):** Runs `python -m scripts.prune_history --days 365` on `snapshots`, deletes any snapshot older than 1 year (365 days), refreshes `index.json`, and redeploys Pages when anything is removed.

Both workflows use the static profile. It packages only the viewer, shared rendering assets and snapshot data. The browser never probes the local API. The local profile uses FastAPI and reports connection failures without falling back to snapshots.

### Branch Protection
- `main` is protected by a **PR-only Repository Ruleset** (no direct pushes, 1 approving review required, no force-push, no deletion; only repository admin can bypass PR review).
- Automated daily snapshots live strictly on the orphan `snapshots` branch (`index.json` + `history/YYYY-MM-DD.json`), keeping `main` clean.

> **Note:** GitHub Pages is free on **public** repositories. Also, LinkedIn occasionally challenges automated requests from datacenter/CI IPs — any blocked game is recorded honestly as unavailable instead of failing the workflow.

### Run profiles

Run these commands from the repository root after setup. The existing `python cli.py --profile ...` and `--build-only` flags still work for scripts and Pages workflows.

| Command | Result |
| --- | --- |
| `uv run desk run --profile local` | Open http://127.0.0.1:8000 for live fetching, samples and manual solving. Choose **Sample** to load an editable example, change it and select **Solve input**. |
| `uv run desk build --profile local` | Compile the local editor to `dist/local/` without starting FastAPI. |
| `uv run desk run --profile static` | Open http://127.0.0.1:8090 to preview read-only sample solutions. |
| `uv run desk build --profile static` | Build a read-only sample archive in `dist/pages/`. |
| `uv run desk build --profile static --data-dir _snapshots` | Build Pages from an existing archive with `index.json` and `history/`. |

The static profile replaces `dist/pages/` on each build. Replace `build` with `run` to preview a real archive. The calendar, solution playback and answer copying work without a solver API.

Check all frontend modules with `npm --prefix frontend run typecheck`.

---

## Using Solvers Standalone

Each solver folder contains a `README.md` with its exact input format and CLI usage:

```bash
uv run --locked python solvers/queens/solver.py solvers/queens/sample.txt
uv run --locked python solvers/zip/solver.py solvers/zip/sample.json
uv run --locked python solvers/mini_sudoku/solver.py solvers/mini_sudoku/sample.txt
uv run --locked python solvers/patches/solver.py solvers/patches/sample.txt
uv run --locked python solvers/wend/solver.py solvers/wend/sample.txt
uv run --locked python solvers/sumbreak/solver.py solvers/sumbreak/sample.txt
uv run --locked python solvers/tango/solver.py solvers/tango/sample.json
```

"""Check TypeScript contracts against actual Python responses without network access."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from backend.main import create_app
from backend.services.solver_bridge import PLAYABLE_GAME_ORDER
from scripts.build_snapshot import build_snapshot, refresh_index, write_snapshot_to_history
from tests.local_client import local_client

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
TSC = FRONTEND / "node_modules/typescript/bin/tsc"


@unittest.skipUnless(TSC.is_file() and shutil.which("node"), "Run npm ci in frontend first")
class FrontendContracts(unittest.TestCase):
    def test_solver_and_snapshot_contracts(self):
        with tempfile.TemporaryDirectory(dir=FRONTEND) as directory:
            folder = Path(directory)
            snapshot = build_snapshot(samples_only=True)
            self.assertCountEqual(snapshot["entries"], PLAYABLE_GAME_ORDER)
            empty_index = refresh_index(folder)
            write_snapshot_to_history(folder, snapshot)

            def partial_fetch(game):
                if game == "zip":
                    return {"ok": False, "status": "blocked", "message": "Unavailable"}
                return {
                    "ok": True, "game": game, "source": "linkedin_live",
                    "url": f"https://www.linkedin.com/games/{game}",
                    "puzzle_text": snapshot["entries"][game]["inputText"],
                    "result": snapshot["entries"][game]["result"],
                }

            partial = build_snapshot(fetcher=partial_fetch)
            self.assertEqual(set(partial["errors"]), {"zip"})
            cases = [
                ("SnapshotIndex", empty_index),
                ("SnapshotIndex", refresh_index(folder)),
                ("Snapshot", snapshot),
                ("Snapshot", partial),
            ]
            with local_client(create_app(fetcher=partial_fetch)) as client:
                cases.append(('ApiResponses["games"]', client.get("/api/games").json()))
                cases.append(('ApiResponses["sample"]', client.get("/api/sample/queens").json()))
                for game in PLAYABLE_GAME_ORDER:
                    response = client.post(f"/api/solve/{game}", json={"sample": True})
                    self.assertEqual(response.status_code, 200)
                    cases.append(("SolveResponse", response.json()))
                invalid = client.post("/api/solve/queens", json={"input": ""})
                self.assertEqual(invalid.status_code, 400)
                cases.append(("SolveResponse", invalid.json()))
                cases.append(("CacheResponse", client.get("/api/cache").json()))
                for game in ("queens", "queens", "zip"):
                    # Exercise the initial fetch, cache hit and blocked response.
                    outcome = client.post(f"/api/fetch-and-solve/{game}")
                    self.assertEqual(outcome.status_code, 200)
                    cases.append(('ApiResponses["fetch"]', outcome.json()))
                cases.append(('ApiResponses["clear"]', client.delete("/api/cache").json()))
                cases.append(("CacheResponse", client.get("/api/cache").json()))

            # Contextual typing preserves literal game IDs and coordinate tuples.
            source = [
                'import type { SnapshotIndex, Snapshot } from "../src/types/snapshot";',
                'import type { ApiResponses, SolveResponse, CacheResponse } from "../src/types/api";',
            ]
            for i, (model, payload) in enumerate(cases):
                source.append(f"export const test{i}: {model} = {json.dumps(payload)};")
            (folder / "contracts.ts").write_text("\n".join(source), encoding="utf-8")
            (folder / "tsconfig.json").write_text(
                json.dumps({"extends": "../tsconfig.json", "include": ["contracts.ts"]}),
                encoding="utf-8",
            )
            check = subprocess.run(
                ["node", str(TSC), "--project", directory, "--pretty", "false"],
                cwd=FRONTEND, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

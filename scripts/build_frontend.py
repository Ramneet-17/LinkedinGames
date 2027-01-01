"""Compile an isolated Vite profile and stage the archive for GitHub Pages."""

import shutil
import subprocess
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
LOCAL = ROOT / "dist/local"
PAGES = ROOT / "dist/pages"


def compile_profile(profile: Literal["local", "static"], output: Path) -> None:
    npm = shutil.which("npm")
    if not npm or not (FRONTEND / "node_modules/vite/bin/vite.js").is_file():
        raise SystemExit("Install Node.js 22.12+ and run npm --prefix frontend ci first.")
    subprocess.run(
        [npm, "run", f"build:{profile}", "--", "--outDir", str(output.absolute())],
        cwd=FRONTEND,
        check=True,
    )


def build_pages(data: Path, output: Path = PAGES) -> None:
    if not (data / "index.json").is_file() or not (data / "history").is_dir():
        raise ValueError(f"Missing snapshot index or history in {data}")
    if data.resolve().is_relative_to(output.resolve()):
        raise ValueError("Snapshot input must be outside the Vite output directory")

    compile_profile("static", output)
    # Refuse to publish a bundle with local editor or solver requests.
    scripts = list((output / "assets").glob("*.js"))
    if not scripts:
        raise ValueError("Pages build has no JavaScript assets")
    for script in scripts:
        source = script.read_text(encoding="utf-8")
        if any(token in source for token in ("/api/", "ws-solve-btn", "ws-input")):
            raise ValueError(f"Local solver code found in {script.name}")

    history = output / "data/history"
    history.mkdir(parents=True)
    shutil.copyfile(data / "index.json", output / "data/index.json")
    for day in (data / "history").glob("????-??-??.json"):
        shutil.copyfile(day, history / day.name)

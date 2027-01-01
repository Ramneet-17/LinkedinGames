"""Build the read-only Pages profile from an existing snapshot archive."""

import re
import shutil
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "frontend"
OUTPUT = STATIC.parent / "dist" / "pages"


def build(data: Path, output: Path = OUTPUT) -> None:
    if not (data / "index.json").is_file() or not (data / "history").is_dir():
        raise ValueError(f"Missing snapshot index or history in {data}")

    html = (STATIC / "index.html").read_text(encoding="utf-8")
    html = re.sub(r"<!-- local -->.*?<!-- /local -->", "", html, flags=re.S)
    html = html.replace("./local.js", "./snapshot.js")
    html = html.replace("FastAPI RAM-only server", "Static daily snapshot")
    html = html.replace("RAM only (0 B)", "Daily snapshots")
    html = re.sub(r'title="Held only in server RAM[^"]*"', 'title="Read-only snapshots"', html)
    if re.search(r"<(?:textarea|input|form)\b|<!-- local -->|/docs", html, re.I):
        raise ValueError("Unexpected local controls in Pages template")

    if output.exists():
        shutil.rmtree(output)
    (output / "data/history").mkdir(parents=True)
    (output / "renderers").mkdir()
    (output / "index.html").write_text(html, encoding="utf-8")
    for pattern in ("app.js", "snapshot.js", "calendar.js", "shared.js", "renderers/*.js",
                    "styles.css", "favicon.svg", ".nojekyll", "robots.txt", "sitemap.xml", "google*.html"):
        for asset in STATIC.glob(pattern):
            shutil.copyfile(asset, output / asset.relative_to(STATIC))
    shutil.copyfile(data / "index.json", output / "data/index.json")
    for day in (data / "history").glob("????-??-??.json"):
        shutil.copyfile(day, output / "data/history" / day.name)

"""Launch Puzzle Desk with an explicit local or static profile."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.build_frontend import LOCAL, PAGES, build_pages, compile_profile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, choices=("local", "static"))
    parser.add_argument("--port", type=int)
    parser.add_argument("--data-dir", type=Path, help="Static snapshot archive (defaults to samples)")
    parser.add_argument("--build-only", action="store_true", help="Build the selected profile and exit")
    args = parser.parse_args()
    if args.profile == "local":
        if args.data_dir:
            parser.error("--data-dir requires the static profile")
        compile_profile("local", LOCAL)
        if args.build_only:
            return 0
        from backend import main as server

        return server.main(["--port", str(args.port or 8000)])

    if args.data_dir:
        build_pages(args.data_dir)
    else:
        from scripts import build_snapshot

        with TemporaryDirectory() as directory:
            if build_snapshot.main(["--samples-only", "--data-dir", directory]):
                return 1
            build_pages(Path(directory))
    print(f"Built {PAGES}")
    if not args.build_only:
        import uvicorn
        from starlette.staticfiles import StaticFiles

        uvicorn.run(StaticFiles(directory=PAGES, html=True), host="127.0.0.1", port=args.port or 8090)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

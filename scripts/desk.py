"""Build, run and check Puzzle Desk from a repository checkout."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.build_frontend import FRONTEND, LOCAL, PAGES, ROOT, build_pages, compile_profile


def create_static_app(directory: Path):
    """Serve files with Starlette handling missing paths and unsupported methods."""
    from starlette.applications import Starlette
    from starlette.staticfiles import StaticFiles

    app = Starlette()
    app.mount("/", StaticFiles(directory=directory, html=True))
    return app


def port_number(value: str) -> int:
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def parse_args(argv=None):
    parser = argparse.ArgumentParser(prog="desk", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Build and serve a profile on localhost")
    build = commands.add_parser("build", help="Write dist/local or dist/pages and exit")
    for command in (run, build):
        command.add_argument("--profile", required=True, choices=("local", "static"))
        command.add_argument("--data-dir", type=Path, help="Static archive (defaults to samples)")
    run.add_argument("--port", type=port_number, help="Local defaults to 8000, static to 8090")
    for name, help_text in (
        ("test", "Run the test suite"),
        ("verify", "Check the lockfile, frontend types, both builds and all tests"),
    ):
        commands.add_parser(name, help=help_text).add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)
    if args.command in ("run", "build") and args.profile == "local" and args.data_dir:
        parser.error("--data-dir requires the static profile")
    return args


def run_checks(*, verify: bool, verbose: bool) -> int:
    if verify:
        uv = shutil.which("uv")
        npm = shutil.which("npm")
        if not uv:
            raise SystemExit("Install uv to verify the project lockfile.")
        if not npm or not shutil.which("node") or not all(
            (FRONTEND / "node_modules" / tool).is_file()
            for tool in ("typescript/bin/tsc", "vite/bin/vite.js")
        ):
            raise SystemExit("Install Node.js and run npm --prefix frontend ci --ignore-scripts first.")
        subprocess.run([uv, "lock", "--check"], cwd=ROOT, check=True)
        subprocess.run([npm, "run", "typecheck"], cwd=FRONTEND, check=True)

    # The integration suite compiles both bundles in disposable directories.
    command = [sys.executable, "-m", "unittest", "discover"]
    if verbose:
        command.append("-v")
    return subprocess.run(command, cwd=ROOT).returncode


def launch(args) -> int:
    if args.profile == "local":
        compile_profile("local", LOCAL)
        if args.command == "build":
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
    if args.command == "run":
        import uvicorn

        uvicorn.run(create_static_app(PAGES), host="127.0.0.1", port=args.port or 8090)
    return 0


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        if args.command in ("test", "verify"):
            return run_checks(verify=args.command == "verify", verbose=args.verbose)
        return launch(args)
    except subprocess.CalledProcessError as exc:
        print(f"Command failed: {exc.cmd[0]} (exit {exc.returncode})", file=sys.stderr)
        return exc.returncode
    except (OSError, ValueError) as exc:
        print(f"desk: {exc}", file=sys.stderr)
        return 1

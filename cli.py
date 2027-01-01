"""Compatibility launcher for the original profile flags and Pages workflows."""

import sys

from scripts.desk import main


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--build-only" in args:
        args.remove("--build-only")
        args.insert(0, "build")
    else:
        args.insert(0, "run")
    raise SystemExit(main(args))

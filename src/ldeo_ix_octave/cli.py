import argparse
import sys

from ldeo_ix_octave import __version__

COMMANDS = ("check", "run", "report", "build", "pull", "form", "version")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ldeo-ix", description="Process LADCP casts with LDEO_IX under Octave in Docker.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("version", help="print the package version")
    return parser


def main(argv=None, docker=None) -> int:
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    if args.command == "version":
        print(f"ldeo-ix-octave {__version__}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())

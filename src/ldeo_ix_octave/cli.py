import argparse
import sys
import tempfile

from ldeo_ix_octave import __version__
from ldeo_ix_octave import build as build_mod
from ldeo_ix_octave.docker import Docker
from ldeo_ix_octave.errors import BuildError, ConfigError

COMMANDS = ("check", "run", "report", "build", "pull", "form", "version")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ldeo-ix", description="Process LADCP casts with LDEO_IX under Octave in Docker.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("version", help="print the package version")
    b = sub.add_parser("build", help="build the image from the repository clone")
    b.add_argument("--context", help="the repository clone (default: the current folder, then the folder this package was installed from)")
    b.add_argument("--tag", help="image tag (default: from image.yaml)")
    b.add_argument("--upstream-ref", help="build from this upstream LDEO_IX ref, applying the patch series (fails if it does not apply)")
    return parser


def _build(args, docker) -> int:
    context = build_mod.find_context(args.context)
    settings = build_mod.load_image_settings(context)
    if args.upstream_ref:
        settings = build_mod.ImageSettings(settings.series, settings.repo, args.upstream_ref)
    tag = args.tag or settings.tag
    problem = docker.available()
    if problem:
        raise BuildError(problem)
    if args.upstream_ref:
        with tempfile.TemporaryDirectory() as work:
            staged = build_mod.stage_context(context, settings, work)
            return docker.call(build_mod.build_argv(docker.exe, staged, tag, settings))
    return docker.call(build_mod.build_argv(docker.exe, context, tag, settings))


def main(argv=None, docker=None) -> int:
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    docker = docker or Docker()
    try:
        if args.command == "version":
            print(f"ldeo-ix-octave {__version__}")
            return 0
        if args.command == "build":
            return _build(args, docker)
    except (ConfigError, BuildError) as exc:
        for problem in getattr(exc, "problems", [str(exc)]):
            print(f"error: {problem}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())

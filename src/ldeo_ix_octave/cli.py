"""The `ldeo-ix` command line. Exit codes: 0 done, 1 a cast or Docker command failed, 2 refused (bad file, failed check, bad
argument, Docker unusable), 130 stopped with Ctrl-C, 143/129 stopped by SIGTERM/SIGHUP."""
import argparse
import dataclasses
import os
import signal
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from ldeo_ix_octave import __version__
from ldeo_ix_octave import build as build_mod
from ldeo_ix_octave import checks, runner, stage
from ldeo_ix_octave import report as report_mod
from ldeo_ix_octave.checks import Problem
from ldeo_ix_octave.config import load_cruise
from ldeo_ix_octave.docker import DEFAULT_TAG, Docker, check_mount_path
from ldeo_ix_octave.errors import BuildError, ConfigError

COMMANDS = ("check", "run", "report", "build", "pull", "form", "version")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ldeo-ix", description="Process LADCP casts with LDEO_IX under Octave in Docker.")
    sub = parser.add_subparsers(dest="command", metavar="{" + ",".join(COMMANDS) + "}")

    def cruise_args(p, casts=True):
        p.add_argument("-c", "--cruise", default="cruise.yaml", help="the cruise file (default: cruise.yaml)")
        if casts:
            p.add_argument("--cast", type=int, action="append", dest="casts", metavar="N", help="only this station (repeat for several)")

    cruise_args(sub.add_parser("check", help="validate the file and every input; run nothing"))
    r = sub.add_parser("run", help="check, then process the casts one container each")
    cruise_args(r)
    r.add_argument("--from-step", type=int, default=1, help="restart at this process_cast step, 1 to 17 (needs the earlier checkpoints)")
    cruise_args(sub.add_parser("report", help="one table of every cast and its provenance (needs no Docker)"), casts=False)
    b = sub.add_parser("build", help="build the image from the repository clone")
    b.add_argument("--context", help="the repository clone (default: the current folder, then the folder this package was installed from)")
    b.add_argument("--tag", help="image tag (default: from image.yaml)")
    b.add_argument("--upstream-ref", help="build from this upstream LDEO_IX ref, applying the patch series (fails if it does not apply)")
    p = sub.add_parser("pull", help="docker pull an image published by someone else")
    p.add_argument("image")
    f = sub.add_parser("form", help="start the web form on localhost")
    cruise_args(f, casts=False)
    f.add_argument("--port", type=int, default=8080, help="port on 127.0.0.1 (default: 8080)")
    v = sub.add_parser("version", help="print the package version and, if present, the image")
    v.add_argument("-c", "--cruise", help="read the image tag from this cruise file (default: the tag in image.yaml of the clone, else ldeo-ix-octave:ix15)")
    return parser


def _default_tag() -> str:
    """The tag `ldeo-ix build` gives the image: from image.yaml when the clone is found, else the built-in default. Never raises."""
    try:
        return build_mod.load_image_settings(build_mod.find_context()).tag
    except BuildError:
        return DEFAULT_TAG


def _tag(cruise) -> str:
    return cruise.image or _default_tag()


def _rc(code) -> int:
    """A Docker command's own status as this tool's: 0, or 1."""
    return 0 if code == 0 else 1


def _stations(args):
    """The --cast values without repeats (a repeated station would otherwise be processed twice), or None for all."""
    return list(dict.fromkeys(args.casts)) if getattr(args, "casts", None) else None


def _print_problems(problems) -> int:
    for problem in problems:
        print(problem)
    return sum(1 for p in problems if p.level == "error")


def _mount_problems(paths) -> list:
    """Docker cannot mount a path with a colon or a comma; say so once, up front, rather than per cast at argv build time."""
    for path in paths:
        try:
            check_mount_path(path)
        except ConfigError as exc:
            return [Problem("error", None, message) for message in exc.problems]
    return []


def _prepare(args, docker):
    """Load the cruise and gather every problem: the file's inputs, the mount paths, Docker and the image."""
    cruise = load_cruise(args.cruise)
    stations = _stations(args)
    selected = cruise.select(stations)                     # ConfigError for an unknown station
    root = Path(cruise.root)
    problems = checks.check_cruise(cruise, stations, docker, _tag(cruise))
    problems += _mount_problems([root]) or _mount_problems([root / "results" / c.name for c in selected])
    return cruise, stations, selected, problems


@contextmanager
def _terminate_as_exit():
    """SIGTERM and SIGHUP raise SystemExit(128 + signal) while a container runs, so the runner records "interrupted" and the
    container is killed, as for Ctrl-C. The old handlers come back afterwards."""
    def handler(signum, frame):
        raise SystemExit(128 + signum)

    old = {}
    for name in ("SIGTERM", "SIGHUP"):
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        try:
            old[sig] = signal.signal(sig, handler)
        except (ValueError, OSError):                      # not the main thread
            pass
    try:
        yield
    finally:
        for sig, previous in old.items():
            try:
                signal.signal(sig, previous if previous is not None else signal.SIG_DFL)
            except (ValueError, OSError):
                pass


def _check(args, docker) -> int:
    cruise, _, selected, problems = _prepare(args, docker)
    errors = _print_problems(problems)
    warnings = sum(1 for p in problems if p.level == "warning")
    print(f"checked {len(selected)} cast(s): {errors} error(s), {warnings} warning(s)")
    return 2 if errors else 0


def _run(args, docker) -> int:
    if not 1 <= args.from_step <= 17:
        print("error: --from-step must be between 1 and 17", file=sys.stderr)
        return 2
    cruise, stations, selected, problems = _prepare(args, docker)
    problems += checks.check_resume(cruise, selected, args.from_step)
    if _print_problems(problems):
        print("nothing was run: fix the errors above (see 'ldeo-ix check')", file=sys.stderr)
        return 2
    try:
        with _terminate_as_exit():
            code, _ = runner.run_cruise(cruise, docker, _tag(cruise), stations, args.from_step)
    except (KeyboardInterrupt, SystemExit):
        print("the cast that was running is recorded as interrupted in its provenance.json", file=sys.stderr)
        raise
    return code


def _report(args, docker) -> int:
    print(report_mod.render(report_mod.collect(load_cruise(args.cruise))))
    return 0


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
            staged, commit = build_mod.stage_context(context, settings, work)
            # the patches were applied to upstream by construction; the label names the commit that was really built, not the typed ref
            resolved = dataclasses.replace(settings, ref=commit)
            tree = stage.tree_sha256(Path(staged) / "ldeo_ix")
            return _rc(docker.call(build_mod.build_argv(docker.exe, staged, tag, resolved, tree, "yes")))
    tree, matches = build_mod.tree_state(context, settings)
    if matches == "no":
        print(f"WARNING: ldeo_ix/ differs from series {settings.series}: the provenance of casts processed with this image will say modified",
              file=sys.stderr)
    elif matches == "unknown":
        print(f"WARNING: patches/{settings.series}/tree.sha256 is missing, so it cannot be told whether ldeo_ix/ matches series "
              f"{settings.series}: the image is labelled unknown", file=sys.stderr)
    return _rc(docker.call(build_mod.build_argv(docker.exe, context, tag, settings, tree, matches)))


def _pull(args, docker) -> int:
    image = args.image
    if not image or image.startswith("-") or any(c.isspace() or ord(c) < 32 for c in image):
        print(f"error: {image!r} is not an image name", file=sys.stderr)
        return 2
    problem = docker.available()
    if problem:
        raise BuildError(f"Docker is not usable: {problem}")
    return _rc(docker.call([docker.exe, "pull", image]))


def _form(args, docker) -> int:
    if not 1 <= args.port <= 65535:
        print("error: --port must be between 1 and 65535", file=sys.stderr)
        return 2
    cruise = load_cruise(args.cruise)
    root = Path(cruise.root)
    work = root / "form_work"
    problems = []
    if not root.is_dir():
        problems.append(Problem("error", None, f"the root folder {root} does not exist or is not a folder"))
    problems += _mount_problems([root, work])
    problems += checks.check_docker(docker, _tag(cruise))     # not check_cruise: the form is used before the casts' files are all in place
    if _print_problems(problems):
        return 2
    try:
        work.mkdir(exist_ok=True)
    except OSError as exc:
        print(f"error: cannot create {work}: {exc.strerror or exc}", file=sys.stderr)
        return 2
    print(f"the form will be at http://localhost:{args.port}/ ; it writes into {work}; stop it with Ctrl-C")
    try:
        with _terminate_as_exit():
            return _rc(docker.run_form(_tag(cruise), root, work, args.port))
    except KeyboardInterrupt:                              # Ctrl-C is how the form is stopped; run_form has already killed the container
        print("form stopped")
        return 0


def _version(args, docker) -> int:
    print(f"ldeo-ix-octave {__version__}")
    tag = _tag(load_cruise(args.cruise)) if args.cruise else _default_tag()
    unavailable = docker.available()
    if unavailable:
        print(f"docker: {unavailable}")
    elif not docker.has_image(tag):
        print(f"image {tag}: not found (build it with 'ldeo-ix build', or fetch it with 'ldeo-ix pull')")
    else:
        labels = docker.image_labels(tag)
        print(f"image {tag} {docker.image_id(tag)[:19]} upstream {str(labels.get('ldeo-ix.upstream.ref', '?'))[:7]} "
              f"series {labels.get('ldeo-ix.series', '?')}")
        built_by = labels.get("ldeo-ix.package.version")
        if isinstance(built_by, str) and built_by not in ("", __version__):
            print(f"image was built by version {built_by}, this is {__version__}: rebuild with ldeo-ix build")
    return 0


_HANDLERS = {"check": _check, "run": _run, "report": _report, "build": _build, "pull": _pull, "form": _form, "version": _version}


def main(argv=None, docker=None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    if args.command is None:
        parser.print_help()
        return 2
    docker = docker if docker is not None else Docker()
    try:
        return _HANDLERS[args.command](args, docker)
    except (ConfigError, BuildError) as exc:
        for problem in getattr(exc, "problems", [str(exc)]):
            print(f"error: {problem}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted (Ctrl-C)", file=sys.stderr)
        return 130
    except SystemExit as exc:                              # SIGTERM/SIGHUP, from _terminate_as_exit
        print("terminated by a signal", file=sys.stderr)
        return exc.code if isinstance(exc.code, int) else 1


if __name__ == "__main__":
    sys.exit(main())

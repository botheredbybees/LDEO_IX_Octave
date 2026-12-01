"""Find the repository clone, read image.yaml, and build the image."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import yaml

from ldeo_ix_octave import __version__, stage
from ldeo_ix_octave.errors import BuildError

_SKIP = shutil.ignore_patterns(".git", ".venv*", "test_data", "nuyina_data", "results", "__pycache__", "*.egg-info", ".pytest_cache", ".superpowers")
_SERIES = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


@dataclass(frozen=True)
class ImageSettings:
    series: str
    repo: str
    ref: str

    def __post_init__(self):
        # series becomes a path (patches/<series>/) and a tag; repo and ref reach git and docker as arguments
        if not _SERIES.fullmatch(self.series):
            raise BuildError(f"the series {self.series!r} must be a plain name such as ix15")
        for what, value in (("repo", self.repo), ("ref", self.ref)):
            if not value or value.startswith("-") or any(c.isspace() or ord(c) < 32 for c in value):
                raise BuildError(f"the upstream {what} {value!r} is empty, starts with '-' or contains whitespace")

    @property
    def tag(self) -> str:
        return f"ldeo-ix-octave:{self.series}"


def load_image_settings(context) -> ImageSettings:
    path = Path(context) / "image.yaml"
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        upstream = doc["upstream"]
        return ImageSettings(str(doc["series"]), str(upstream["repo"]), str(upstream["ref"]))
    except (OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        raise BuildError(f"{path} must give series: and upstream: {{repo:, ref:}} ({exc})") from exc


def find_context(explicit=None) -> Path:
    candidates = [Path(explicit)] if explicit else [Path.cwd(), Path(__file__).resolve().parents[2]]
    for candidate in candidates:
        if (candidate / "Dockerfile").is_file() and (candidate / "ldeo_ix").is_dir():
            return candidate
    raise BuildError("ldeo-ix build needs the repository clone (the folder with the Dockerfile and ldeo_ix/): "
                     "run it from the clone, or pass --context PATH")


def tree_state(context, settings):
    """(hash of context/ldeo_ix, "yes"|"no"|"unknown"): does the ldeo_ix/ that Docker will copy equal what upstream plus the
    series gives (patches/<series>/tree.sha256, written by scripts/make_patches.py)? "unknown" when the series has no such file."""
    got = stage.tree_sha256(Path(context) / "ldeo_ix")
    try:
        want = (Path(context) / "patches" / settings.series / "tree.sha256").read_text(encoding="utf-8").split()[0]
    except (OSError, IndexError):
        return got, "unknown"
    return got, ("yes" if got == want else "no")


def build_argv(exe, context, tag, settings, tree_sha256="", tree_matches="unknown") -> list:
    return [exe, "build", "-t", tag,
            "--build-arg", f"LDEO_IX_UPSTREAM_REPO={settings.repo}",
            "--build-arg", f"LDEO_IX_UPSTREAM_REF={settings.ref}",
            "--build-arg", f"LDEO_IX_SERIES={settings.series}",
            "--build-arg", f"LDEO_IX_TREE_SHA256={tree_sha256}",
            "--build-arg", f"LDEO_IX_TREE_MATCHES_SERIES={tree_matches}",
            "--build-arg", f"LDEO_IX_PACKAGE_VERSION={__version__}",
            str(context)]


def stage_context(context, settings, workdir, runner=subprocess.run):
    """Copy the context and replace ldeo_ix/ with upstream at settings.ref plus the patch series; refuse if it does not apply.

    Returns (staged context folder, the full commit hash that settings.ref resolved to)."""
    context, workdir = Path(context), Path(workdir)
    series_dir = context / "patches" / settings.series
    if not (series_dir / "series").is_file():
        raise BuildError(f"there is no patch series for {settings.series!r} (patches/{settings.series}/series)")
    staged = workdir / "context"
    shutil.copytree(context, staged, ignore=_SKIP, symlinks=True)
    shutil.rmtree(staged / "ldeo_ix", ignore_errors=True)
    clone = workdir / "upstream"
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}          # a private or wrong repo must fail, not wait for a password
    for argv in (["git", "-c", "core.autocrlf=false", "clone", "--quiet", "--", settings.repo, str(clone)],
                 ["git", "-C", str(clone), "checkout", "--quiet", "--detach", settings.ref]):
        try:
            done = runner(argv, capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
        except OSError as exc:
            raise BuildError(f"cannot run git ({exc.strerror or exc}); install git to build from another upstream ref") from exc
        if done.returncode != 0:
            raise BuildError(f"could not fetch {settings.repo} at {settings.ref}: {(done.stderr or '').strip()[-200:]}")
    try:
        done = runner(["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
    except OSError as exc:
        raise BuildError(f"cannot run git ({exc.strerror or exc})") from exc
    commit = (done.stdout or "").strip()
    if done.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise BuildError(f"could not resolve {settings.ref} to a commit in {settings.repo}")
    shutil.rmtree(clone / ".git")
    stage.apply_series(clone, series_dir)
    shutil.move(str(clone), str(staged / "ldeo_ix"))
    return staged, commit

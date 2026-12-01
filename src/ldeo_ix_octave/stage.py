"""Turn an upstream LDEO_IX checkout into ldeo_ix/ by a hash-guarded series of whole-file replacements.

Whole files, not diffs: exact bytes (line endings included), and a hash of the upstream file we expect, so a ref the
series was not made for fails loudly instead of being built partly patched.

Series line format (tab separated): ``<op>\\t<path>\\t<base sha256 or ->\\t<new sha256 or ->`` with op in
replace, add, delete. Paths are relative to the upstream root and use ``/``.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
from pathlib import Path, PurePosixPath

from ldeo_ix_octave.errors import BuildError

OPS = ("replace", "add", "delete")
_HEX = re.compile(r"[0-9a-f]{64}")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_sha256(root) -> str:
    """The identity of a source tree: SHA-256 over the lines ``<relpath> <sha256 of the file>\\n``, sorted by relative path
    (``/`` separators, UTF-8), for every file under root except anything inside a ``.git`` folder and macOS ``.DS_Store`` files. Bytes are hashed exactly as
    they are (line endings included), so two trees have the same hash only when every file is byte-identical.
    scripts/make_patches.py writes this for ldeo_ix/ as patches/<series>/tree.sha256."""
    root = Path(root)
    lines = sorted(f"{p.relative_to(root).as_posix()} {_sha(p)}\n" for p in root.rglob("*")
                   if p.is_file() and ".git" not in p.relative_to(root).parts and p.name != ".DS_Store")
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


def series_lines(series_dir) -> list:
    path = Path(series_dir) / "series"
    try:
        text = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as err:
        raise BuildError(f"cannot read the patch series {path}: {err}") from err
    return [line for line in text.split("\n") if line.strip()]


def _parse(line: str):
    """One series line -> (op, rel, base, new); BuildError when it is malformed or its path is unsafe."""
    fields = line.split("\t")
    if len(fields) != 4:
        raise BuildError(f"malformed series line (need 4 tab-separated fields, got {len(fields)}): {line!r}")
    op, rel, base, new = fields
    if op not in OPS:
        raise BuildError(f"unknown operation {op!r} in series line: {line!r}")
    pure = PurePosixPath(rel)
    if not rel or "\\" in rel or pure.is_absolute() or any(p in ("..", ".", "") for p in rel.split("/")):
        raise BuildError(f"unsafe path in series line (must be relative, no '..'): {rel!r}")
    want_base = op in ("replace", "delete")
    want_new = op in ("replace", "add")
    for name, value, wanted in (("base", base, want_base), ("new", new, want_new)):
        if wanted and not _HEX.fullmatch(value):
            raise BuildError(f"{rel}: the {name} hash for {op} must be a lowercase sha256, got {value!r}")
        if not wanted and value != "-":
            raise BuildError(f"{rel}: the {name} hash for {op} must be '-', got {value!r}")
    return op, rel, (base if want_base else None), (new if want_new else None)


def _inside(root: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def apply_series(upstream_dir, series_dir) -> list:
    """Apply the series to upstream_dir in place; return the series lines.

    Everything is checked before anything is changed: a series that does not fit leaves the tree untouched.
    """
    upstream_dir, series_dir = Path(upstream_dir), Path(series_dir)
    if not upstream_dir.is_dir():
        raise BuildError(f"the upstream folder does not exist: {upstream_dir}")
    lines = series_lines(series_dir)
    steps = [_parse(line) for line in lines]  # malformed lines fail here, before any check of the tree

    problems = []
    seen = set()
    for op, rel, base, new in steps:
        if rel in seen:
            problems.append(f"{rel}: listed more than once in the series")
            continue
        seen.add(rel)
        target = upstream_dir / rel
        if target.is_symlink() or not _inside(upstream_dir, target.parent):
            problems.append(f"{rel}: is a symbolic link or leaves the upstream folder")
            continue
        if op in ("replace", "delete"):
            if not target.is_file():
                problems.append(f"{rel}: not in this upstream version")
            elif _sha(target) != base:
                problems.append(f"{rel}: differs from the version the patches were made for")
        else:
            if target.exists():
                problems.append(f"{rel}: already exists upstream")
            for parent in target.parents:  # the first folder that exists must be a folder
                if parent.exists():
                    if not parent.is_dir():
                        problems.append(f"{rel}: {parent.relative_to(upstream_dir)} is a file, not a folder")
                    break
        if op in ("replace", "add"):
            source = series_dir / "files" / rel
            if source.is_symlink() or not source.is_file() or not _inside(series_dir / "files", source):
                problems.append(f"{rel}: the replacement file is missing from the series")
            elif _sha(source) != new:
                problems.append(f"{rel}: the replacement file does not match its recorded hash")
    if problems:
        raise BuildError("the patches do not apply to this upstream version: " + "; ".join(problems))

    try:
        for op, rel, base, new in steps:
            target = upstream_dir / rel
            if op == "delete":
                target.unlink()
                continue
            source = series_dir / "files" / rel
            existed = target.exists()
            mode = target.stat().st_mode if existed else None
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)  # byte for byte
            if existed:
                os.chmod(target, mode & 0o7777)  # keep upstream's mode (executable bit)
            else:
                shutil.copymode(source, target)
    except OSError as err:  # everything was validated, so this is a full disk or a permission problem
        raise BuildError(f"applying the patches failed part way ({err}); discard this upstream folder") from err
    return lines

#!/usr/bin/env python3
"""Make patches/<series>/ from an upstream checkout and ldeo_ix/.

Usage: python3 scripts/make_patches.py UPSTREAM_DIR SERIES
UPSTREAM_DIR is a clone of github.com/athurnherr/LDEO_IX at the ref the series is for (its .git folder is ignored).
Writes patches/<series>/series, files/ (the replacement and added files), diffs/ (unified diffs, for people to read) and tree.sha256.
tree.sha256 is the identity of the whole ldeo_ix/ folder the series produces: the SHA-256 of the text made of one line
"<relative path> <sha256 of the file>" per file (paths with "/", sorted, each line ending in "\n", nothing under .git skipped
except .git itself), hashed as UTF-8. `ldeo-ix build` compares it with the ldeo_ix/ it is about to copy into the image, so the
image can say whether it holds upstream plus this series or a modified copy (ldeo_ix_octave.stage.tree_sha256 is the one
implementation).
Deterministic: the same inputs give the same bytes (sorted, no timestamps), so a re-run leaves git status clean.
File modes are not recorded: a replaced file keeps upstream's mode when the series is applied, so a mode-only
difference between upstream and ldeo_ix/ (whether or not the bytes also differ) is lost. The script prints a warning
on stderr for each file whose executable bit differs.
"""
import difflib
import hashlib
import io
import shutil
import stat
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))   # the same tree_sha256 as ldeo-ix build uses, whether or not the package is installed
from ldeo_ix_octave.stage import tree_sha256  # noqa: E402


def tree(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): p for p in sorted(root.rglob("*"))
            if p.is_file() and ".git" not in p.relative_to(root).parts}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def lines_of(path):
    """Lines with their endings untouched (CRLF stays visible in the diff); None when not UTF-8."""
    if path is None:
        return []
    try:
        return io.StringIO(path.read_bytes().decode("utf-8"), newline="").readlines()
    except UnicodeDecodeError:
        return None


def main(upstream: str, series: str, mine: Path = REPO / "ldeo_ix", out: Path = REPO / "patches") -> None:
    if not Path(upstream).is_dir():
        sys.exit(f"UPSTREAM_DIR is not a folder: {upstream}")
    a, b = tree(Path(upstream)), tree(Path(mine))
    if not a:
        sys.exit(f"UPSTREAM_DIR has no files (wrong folder, or a failed clone?): {upstream}")
    if not b:
        sys.exit(f"{mine} has no files")
    for rel in sorted(set(a) | set(b)):
        if "\t" in rel or "\n" in rel or "\\" in rel:
            sys.exit(f"cannot record a path with a tab, newline or backslash: {rel!r}")
    base = out / series
    if base.exists():
        shutil.rmtree(base)
    (base / "files").mkdir(parents=True)
    (base / "diffs").mkdir()
    lines = []
    for rel in sorted(set(a) | set(b)):
        pa, pb = a.get(rel), b.get(rel)
        same_bytes = pa is not None and pb is not None and pa.read_bytes() == pb.read_bytes()
        if pa is not None and pb is not None and bool(pa.stat().st_mode & stat.S_IXUSR) != bool(pb.stat().st_mode & stat.S_IXUSR):
            print(f"warning: {rel} differs from upstream in its executable bit, which is not recorded", file=sys.stderr)
        if same_bytes:
            continue
        if pb is not None:
            (base / "files" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pb, base / "files" / rel)
            shutil.copymode(pb, base / "files" / rel)
        op = "replace" if pa is not None and pb is not None else "add" if pb is not None else "delete"
        lines.append(f"{op}\t{rel}\t{sha(pa) if pa else '-'}\t{sha(pb) if pb else '-'}")
        old, new = lines_of(pa), lines_of(pb)
        if old is None or new is None:
            diff = f"binary or non-UTF-8 file, {op}d\n"
        else:
            diff = "".join(difflib.unified_diff(old, new, f"a/{rel}" if pa else "/dev/null", f"b/{rel}" if pb else "/dev/null"))
        target = base / "diffs" / (rel + ".diff")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(diff.encode("utf-8"))
    (base / "series").write_bytes(("\n".join(lines) + "\n" if lines else "").encode("utf-8"))
    (base / "tree.sha256").write_bytes((tree_sha256(mine) + "\n").encode("ascii"))
    print(f"{len(lines)} file(s) differ from upstream; wrote {base}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])

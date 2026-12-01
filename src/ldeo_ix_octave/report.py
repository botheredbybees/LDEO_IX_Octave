"""`ldeo-ix report`: one table per cruise, read from the provenance records. Needs no Docker and never raises on a bad record."""
from __future__ import annotations

import json
import re
from pathlib import Path

from ldeo_ix_octave import provenance

UNREADABLE = "unreadable record"


_OWN_WARNING = re.compile(r"\bWARNING\b|^\s*Warning:")   # not "SHOW WARNINGS" (a step header) and not Octave's lower-case "warning:" at column 0


def _warnings(results: Path, name: str):
    """The number of LDEO_IX's own warning lines in the cast's log (the capitalised `WARNING` banner lines, `** WARNING` lines and
    mixed-case ` Warning: ...` lines), or "" when there is no readable log (a blank, not a false 0). A banner counts as two lines.
    Octave's lower-case `warning:` notices about the MATLAB code are not counted: the example cast has about 9,000 of them and they
    say nothing about the cast. A rough count of lines, not of distinct warnings."""
    log = results / "V7" / f"{name}.log"
    try:
        text = log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return sum(1 for line in text.splitlines() if _OWN_WARNING.search(line))


def _text(record, *keys) -> str:
    """A string found by following keys through nested dicts; "" when any step is missing or not what it should be."""
    for key in keys:
        record = record.get(key) if isinstance(record, dict) else None
    return record if isinstance(record, str) else ""


def _load(path: Path):
    """The record as a dict with an integer exit_code, or None when the file is not a usable record."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    code = record.get("exit_code") if isinstance(record, dict) else None
    return record if isinstance(code, int) and not isinstance(code, bool) else None


def _row(cast, status, record=None, warnings="") -> dict:
    record = record or {}
    return {"cast": cast.name, "station": cast.station, "status": status, "finished": _text(record, "ended"), "warnings": warnings,
            "image": _text(record, "image", "id").replace("sha256:", "")[:12], "upstream": _upstream(record)}


def _upstream(record) -> str:
    """The first 7 characters of the upstream commit, with "modified" after it when the image's ldeo_ix/ was not upstream plus the series."""
    ref = _text(record, "upstream", "ref")[:7]
    upstream = record.get("upstream")
    modified = isinstance(upstream, dict) and upstream.get("tree_matches_series") is False
    return f"{ref} modified".strip() if modified else ref


def _stale(cruise_cast, record) -> bool:
    """True when the record lists other input files than the cruise file now gives this cast (the file was edited after the run)."""
    inputs = record.get("inputs")
    return isinstance(inputs, dict) and set(inputs) != set(provenance.input_paths(cruise_cast))


def collect(cruise) -> list:
    rows = []
    for cast in cruise.casts:
        results = Path(cruise.root) / "results" / cast.name
        record_path = results / "provenance.json"
        try:
            present = record_path.exists()
        except OSError:
            present = True
        if not present:
            rows.append(_row(cast, "not run"))
            continue
        record = _load(record_path)
        if record is None:
            rows.append(_row(cast, UNREADABLE))
            continue
        code = record["exit_code"]
        if _stale(cast, record):
            rows.append(_row(cast, "stale (input files changed)", record))
            continue
        try:
            has_output = (results / "V7" / f"{cast.name}.mat").is_file()
        except OSError:
            has_output = False
        if code == 0:
            status = "FAILED (no output)" if not has_output else "ok (inputs changed)" if record.get("inputs_changed_during_run") else "ok"
        elif record.get("error") == "interrupted":
            status = "interrupted"
        elif record.get("container_started") is False:
            status = "FAILED (not started)"
        else:
            status = f"FAILED (exit {code})"
        # a failed run's log may be left from an earlier run, so only a run that finished is counted
        rows.append(_row(cast, status, record, _warnings(results, cast.name) if code == 0 else ""))
    return rows


def render(rows) -> str:
    columns = [("cast", "cast"), ("station", "stn"), ("status", "status"), ("finished", "finished (UTC)"),
               ("warnings", "warnings"), ("image", "image"), ("upstream", "upstream")]
    table = [[title for _, title in columns]] + [[str(row[key]) for key, _ in columns] for row in rows]
    widths = [max(len(line[i]) for line in table) for i in range(len(columns))]
    return "\n".join("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(line)).rstrip() for line in table)

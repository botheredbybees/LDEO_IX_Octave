"""Everything `ldeo-ix check` looks at before anything runs. Reports every problem, not only the first."""
from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ldeo_ix_octave import pd0, provenance

_UTC = dt.timezone.utc


@dataclass(frozen=True)
class Problem:
    level: str            # "error" or "warning"
    cast: Optional[int]
    message: str

    def __str__(self):
        where = f"cast {self.cast}: " if self.cast is not None else ""
        return f"{self.level}: {where}{self.message}"


def check_cruise(cruise, stations=None, docker=None, tag=None) -> list:
    if not cruise.root.is_dir():
        why = "is not a folder" if cruise.root.exists() else "does not exist"
        return [Problem("error", None, f"the root folder {cruise.root} {why}")]
    problems = []
    for cast in cruise.select(stations):
        problems += _check_cast(cruise, cast)
    if docker is not None:
        problems += check_docker(docker, tag)
    return problems


def check_docker(docker, tag) -> list:
    """Docker usable first, then the image there, then the image has an id; the first thing wrong is the only thing said."""
    unavailable = docker.available()
    if unavailable:
        return [Problem("error", None, f"Docker is not usable: {unavailable}")]
    if not docker.has_image(tag):
        return [Problem("error", None, f"the image {tag} was not found; build it with 'ldeo-ix build' (or pull it with 'ldeo-ix pull')")]
    if not docker.image_id(tag):
        return [Problem("error", None, f"the image {tag} has no id (is Docker running and the image built?)")]
    return []


def check_resume(cruise, selected, from_step) -> list:
    """`run --from-step K` (K > 1) needs the checkpoint written after step K-1, and that checkpoint must have been made from the
    inputs as they are now. Without the checkpoint LDEO_IX falls back to an earlier one or to step 1 and reprocesses, while the
    provenance record would still say it resumed at K. With changed inputs it would carry the old data forward while the new
    record listed the new hashes."""
    if from_step <= 1:
        return []
    out = []
    for cast in selected:
        results = Path(cruise.root) / "results" / cast.name
        needed = results / "checkpoints" / f"{cast.name}_{from_step - 1}.mat"
        if not needed.is_file():
            out.append(Problem("error", cast.station,
                               f"cannot resume at step {from_step}: results/{cast.name}/checkpoints/{cast.name}_{from_step - 1}.mat "
                               f"does not exist (run the cast from step 1 first, and do not delete its checkpoints)"))
            continue
        changed = _inputs_changed_since_checkpoints(cruise, cast, results)
        if changed:
            out.append(Problem("error", cast.station,
                               f"cannot resume at step {from_step}: the inputs have changed since the checkpoints were made ({changed}); "
                               f"run the cast from step 1"))
    return out


def _inputs_changed_since_checkpoints(cruise, cast, results) -> str:
    """The input paths whose content differs from what the checkpoints were made from, as text; "" when none differ.

    The checkpoints were made by the latest run that started a container; its provenance.json lists the input hashes taken before
    it. A record of an attempt that never started a container hashed the inputs only at that moment, so it proves nothing: the
    inputs of the attempt it resumed (carried in resumed_from) are used instead, and with none the answer is "cannot tell"."""
    record = provenance.read_record(results)
    if record is None:
        return "there is no readable provenance.json to compare with"
    held = record.get("inputs")
    during = record.get("inputs_changed_during_run")
    if record.get("container_started") is False:
        carried = record.get("resumed_from")
        held, during = (carried.get("inputs"), None) if isinstance(carried, dict) else (None, None)
    if not isinstance(held, dict):
        return "the provenance.json does not say which inputs the checkpoints came from"
    now = provenance.hash_inputs(cruise, cast)
    differ = sorted({rel for rel in set(held) | set(now) if held.get(rel) != now.get(rel)}
                    | {rel for rel in (during if isinstance(during, list) else []) if isinstance(rel, str)})
    return ", ".join(differ)


_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_SYSTEM_UTC = re.compile(rb"^\*\s*System UTC\s*=\s*([A-Za-z]{3})\s+(\d{1,2})\s+(\d{4})\s+(\d{1,2}):(\d{2}):(\d{2})\s*$")
HEX_TIME_TOLERANCE = 10   # seconds between the hex file's first-scan time and time.start before `check` warns


def _hex_system_utc(path):
    """The time of the `* System UTC = Jun 17 2024 08:08:07` header line of a Sea-Bird hex file (read from its first 200 lines only),
    or None when the line is absent, malformed or not a real date."""
    try:
        with path.open("rb") as fh:
            for number, line in enumerate(fh, 1):
                if number > 200:
                    break
                found = _SYSTEM_UTC.match(line.rstrip(b"\r\n"))
                if found:
                    month, day, year, hour, minute, second = found.groups()
                    return dt.datetime(int(year), _MONTHS[month.decode().lower()], int(day), int(hour), int(minute), int(second), tzinfo=_UTC)
    except (OSError, KeyError, ValueError):
        pass
    return None


def _check_hex_time(cast, path) -> list:
    """With the quick-convert route (a hex file) time.start must be the CTD's first scan, which the hex header gives as System UTC."""
    first = _hex_system_utc(path)
    if first is None or abs((first - cast.start).total_seconds()) <= HEX_TIME_TOLERANCE:
        return []
    fmt = "%Y-%m-%d %H:%M:%S"
    return [Problem("warning", cast.station,
                    f"the CTD's first scan time is {first:{fmt}} but time.start is {cast.start:{fmt}}: with the quick-convert route "
                    "time.start must be the CTD's first scan (the `* System UTC` line of the hex file)")]


def _check_cast(cruise, cast) -> list:
    out = []

    def err(message):
        out.append(Problem("error", cast.station, message))

    def need(rel, what):
        path = cruise.root / rel
        try:
            if not path.is_file():
                err(f"{what} not found: {rel}")
                return None
            if not path.resolve().is_relative_to(Path(cruise.root).resolve()):
                err(f"{what} is a link that leaves the root folder (the container cannot see it): {rel}")
                return None
            with path.open("rb"):
                pass
        except OSError as exc:
            err(f"{what} cannot be read ({exc.strerror or exc}): {rel}")
            return None
        return path

    down = need(cast.ladcp_down, "LADCP down-looker file")
    up = need(cast.ladcp_up, "LADCP up-looker file") if cast.ladcp_up else None
    if cast.ctd_hex:
        hex_path = need(cast.ctd_hex, "CTD hex file")
        need(cast.ctd_xmlcon, "CTD XMLCON file")
        if hex_path is not None:
            out += _check_hex_time(cast, hex_path)
    if cast.ctd_cnv:
        need(cast.ctd_cnv, "CTD cnv file")
    nav = need(cast.nav, "navigation table")
    if cast.sadcp_mat:
        need(cast.sadcp_mat, "shipboard ADCP mat file")
    if cast.sadcp_contour_dir:
        folder = cruise.root / cast.sadcp_contour_dir
        for name in ("contour_xy.mat", "contour_uv.mat"):
            try:
                present = (folder / name).is_file()
            except OSError:
                present = False
            if not present:
                err(f"shipboard ADCP file not found or unreadable: {cast.sadcp_contour_dir}/{name}")

    out += _check_pd0(cast, down, up)
    if nav is not None:
        out += _check_nav(cast, nav)
    return out


def _check_pd0(cast, down, up) -> list:
    out, spans = [], {}
    level = "warning" if cast.skip_clock_check else "error"
    for label, rel, path in (("down", cast.ladcp_down, down), ("up", cast.ladcp_up, up)):
        if path is None:
            continue
        try:
            first, last = pd0.time_span(path)
        except pd0.Pd0Error as exc:
            out.append(Problem("error", cast.station, f"the LADCP {label}-looker file is not RDI PD0 data ({exc}): {rel}"))
            continue
        spans[label] = (first.replace(tzinfo=_UTC), last.replace(tzinfo=_UTC))
    for label, (first, last) in spans.items():
        fmt = "%Y-%m-%d %H:%M:%S"
        if last < cast.start or first > cast.end:
            out.append(Problem(level, cast.station,
                               f"the LADCP {label}-looker file covers {first:{fmt}} to {last:{fmt}} UTC, which does not overlap the cast "
                               f"({cast.start:{fmt}} to {cast.end:{fmt}}): wrong file, or a clock that is not UTC?"))
        elif first > cast.start or last < cast.end:
            out.append(Problem("warning", cast.station, f"the LADCP {label}-looker file does not cover the whole cast ({first:{fmt}} to {last:{fmt}} UTC)"))
    if len(spans) == 2:
        (d0, d1), (u0, u1) = spans["down"], spans["up"]
        if d1 < u0 or u1 < d0:
            out.append(Problem("error", cast.station, "the down and up LADCP files do not overlap in time: they are not from the same deployment"))
    return out


def _check_nav(cast, path) -> list:
    f = cast.nav_fields
    t_col, lat_col, lon_col = f["time_field"], f["lat_field"], f["lon_field"]       # all required by config.py
    header = f["header_lines"]
    width = f["fields_per_line"]          # every row must have exactly this many columns: LDEO_IX reads with fscanf [width,inf]
    min_cols = max(t_col, lat_col, lon_col)
    count, low, high, bad, first_bad = 0, math.inf, -math.inf, 0, None
    with path.open(encoding="utf-8-sig", errors="replace") as fh:   # utf-8-sig: a Windows export may start with a BOM
        for number, line in enumerate(fh, 1):
            if number <= header or not line.strip():
                continue
            try:
                values = [float(x) for x in line.split()]
            except ValueError:
                values = None
            ok = values is not None and len(values) >= min_cols and len(values) == width
            if ok:
                ok = (math.isfinite(values[t_col - 1]) and -90 <= values[lat_col - 1] <= 90
                      and -180 <= values[lon_col - 1] <= 360)
            if not ok:
                bad += 1
                first_bad = first_bad or number
                continue
            t = values[t_col - 1]
            count += 1
            low, high = min(low, t), max(high, t)
    out = []
    if bad:
        out.append(Problem("error", cast.station, f"the navigation table {cast.nav} has {bad} row(s) that are not all-numeric or are out of range, the first at line {first_bad}"))
    if count < 2:
        out.append(Problem("error", cast.station, f"the navigation table {cast.nav} needs at least two good fixes"))
        return out
    if f.get("time_base", 0) != 0:
        out.append(Problem("warning", cast.station, "navigation time coverage was not checked because nav time_base is not 0"))
        return out
    duration = (cast.end - cast.start).total_seconds()
    if low > 1 or high < duration - 1:
        out.append(Problem("error", cast.station,
                           f"navigation covers {low:.0f} to {high:.0f} s from time.start but the cast needs 0 to {duration:.0f} s"))
    elif high - low > duration + 8 * 3600:
        out.append(Problem("warning", cast.station,
                           f"the navigation table spans {(high - low) / 3600:.1f} h; more than four hours either side of the cast is too much; keep it to the cast plus an hour or two each side "
                           "(the magnetic declination uses the median position of the whole table)"))
    return out

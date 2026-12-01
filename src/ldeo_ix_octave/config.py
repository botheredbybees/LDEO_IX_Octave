"""Load and validate a cruise.yaml. Pure Python: no Docker, no network."""
from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import yaml

from ldeo_ix_octave.errors import ConfigError

CTD_FIELD_KEYS = ("header_lines", "fields_per_line", "time_field", "pressure_field",
                  "temperature_field", "salinity_field", "badvals", "time_base")
NAV_FIELD_KEYS = ("header_lines", "fields_per_line", "time_field", "lat_field", "lon_field", "time_base", "error")
_FLOAT_KEYS = {"badvals", "error"}
# Keys that must be present for every cast once defaults and the cast's own values are merged. LDEO_IX has defaults for them
# (loadctd.m: 4 columns, loadnav.m: 3 columns) and reads with fscanf [N,inf], so a file with a different width would be misread
# without any error; an explicit value is therefore required. badvals, time_base and error stay optional.
CTD_REQUIRED = {"header_lines": "the number of lines to skip at the top of the CTD file",
                "fields_per_line": "LDEO_IX would otherwise assume 4 columns",
                "time_field": "the column that holds the time",
                "pressure_field": "the column that holds the pressure",
                "temperature_field": "the column that holds the temperature",
                "salinity_field": "the column that holds the salinity"}
NAV_REQUIRED = {"header_lines": "the number of lines to skip at the top of the navigation table",
                "fields_per_line": "LDEO_IX would otherwise assume 3 columns",
                "time_field": "the column that holds the time",
                "lat_field": "the column that holds the latitude",
                "lon_field": "the column that holds the longitude"}
_CAST_KEYS = {"station", "name", "ladcp", "ctd", "nav", "sadcp", "time", "position", "extra"}
_SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_DRIVE = re.compile(r"[A-Za-z]:")

EXTRA_SETTINGS = {
    "zbottom": {"type": float, "ok": lambda v: math.isfinite(v) and v > 0,
                "doc": "water depth at the cast position in metres, positive (p.zbottom); lets LDEO_IX check bottom-track"},
    "ctdmaxlag": {"type": int, "ok": lambda v: v > 0,
                  "doc": "largest CTD/LADCP lag to search, in pings (p.ctdmaxlag); raise it when the lag exceeds the 150-ping default"},
}


@dataclass(frozen=True)
class Cast:
    station: int
    name: str
    ladcp_down: str
    ladcp_up: str
    ctd_hex: str
    ctd_xmlcon: str
    ctd_cnv: str
    nav: str
    sadcp_contour_dir: str
    sadcp_mat: str
    start: dt.datetime
    end: dt.datetime
    lat: float
    lon: float
    extra: dict = field(default_factory=dict)
    ctd_fields: dict = field(default_factory=dict)
    nav_fields: dict = field(default_factory=dict)
    skip_clock_check: bool = False


@dataclass(frozen=True)
class Cruise:
    cruise: str
    root: Path
    image: str
    casts: tuple
    source: Path

    def select(self, stations):
        if not stations:
            return list(self.casts)
        by_station = {c.station: c for c in self.casts}
        missing = [s for s in stations if s not in by_station]
        if missing:
            have = ", ".join(str(s) for s in sorted(by_station))
            raise ConfigError([f"no cast {missing[0]} in the cruise file; the casts are {have}"])
        return [by_station[s] for s in stations]


def time_vector(when: dt.datetime) -> list:
    seconds = when.second + (when.microsecond / 1e6 if when.microsecond else 0)
    return [when.year, when.month, when.day, when.hour, when.minute, seconds]


def load_cruise(path) -> Cruise:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError([f"cannot read {path}: {exc.strerror or exc}"]) from exc
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError([f"{path} is not valid YAML: {exc}"]) from exc
    return parse_cruise(doc, path.resolve().parent, source=path)


def _unknown(keys, allowed):
    # key=str: a YAML mapping can mix key types, and sorted() alone would raise TypeError
    return sorted(set(keys) - set(allowed), key=str)


def parse_cruise(doc, base: Path, source: Path | None = None) -> Cruise:
    if not isinstance(doc, dict):
        raise ConfigError(["the file must be a mapping with cruise:, root: and casts:"])
    problems: list[str] = []
    for key in _unknown(doc, {"cruise", "root", "image", "defaults", "casts"}):
        problems.append(f"unknown top-level key {key!r}")

    name = doc.get("cruise")
    if not isinstance(name, str) or not name.strip():
        problems.append("cruise: a name is required")
        name = ""
    elif any(ord(ch) < 32 or ord(ch) == 127 for ch in name):
        problems.append(f"cruise: the name must not contain control characters such as a newline, not {name!r}")   # it reaches job.json and Octave source
        name = ""
    root_raw = doc.get("root")
    if isinstance(root_raw, str) and root_raw.strip():
        try:
            root = Path(root_raw).expanduser()
            root = (root if root.is_absolute() else Path(base) / root).resolve()
        except (RuntimeError, ValueError, OSError) as exc:
            problems.append(f"root: cannot use {root_raw!r} ({exc})")
            root = Path(base)
    else:
        problems.append("root: the folder that holds your data is required")
        root = Path(base)
    image = doc.get("image") or ""
    if not isinstance(image, str):
        problems.append("image: must be a text tag such as ldeo-ix-octave:ix15")
        image = ""

    defaults = doc.get("defaults") or {}
    if not isinstance(defaults, dict):
        problems.append("defaults: must be a mapping")
        defaults = {}
    for key in _unknown(defaults, {"ctd", "nav"}):
        problems.append(f"defaults: unknown key {key!r}")
    ctd_default = _fields(defaults.get("ctd"), CTD_FIELD_KEYS, "defaults.ctd", problems)
    nav_default = _fields(defaults.get("nav"), NAV_FIELD_KEYS, "defaults.nav", problems)

    raw_casts = doc.get("casts")
    if not isinstance(raw_casts, list) or not raw_casts:
        problems.append("casts: a list with at least one cast is required")
        raw_casts = []
    casts, stations, names = [], {}, {}
    for index, raw in enumerate(raw_casts, 1):
        cast = _parse_cast(raw, index, ctd_default, nav_default, problems)
        if cast is None:
            continue
        if cast.station in stations:
            problems.append(f"station {cast.station} appears twice")
        if cast.name.lower() in names:
            problems.append(f"name {cast.name!r} appears twice (names that differ only in case would overwrite each other on macOS)")
        stations[cast.station] = names[cast.name.lower()] = True
        casts.append(cast)

    if problems:
        raise ConfigError(problems)
    return Cruise(cruise=name, root=root, image=image, casts=tuple(casts), source=Path(source) if source else Path(base))


def _fields(value, allowed, where, problems) -> dict:
    if value is None:
        return {}
    if not isinstance(value, dict):
        problems.append(f"{where}: must be a mapping")
        return {}
    out = {}
    for key, item in value.items():
        if key not in allowed:
            problems.append(f"{where}: unknown key {key!r}; the keys are {', '.join(allowed)}")
        elif isinstance(item, bool) or not isinstance(item, (int, float)):
            hint = " (YAML reads -9e99 as text: write -9.0e+99)" if isinstance(item, str) and key in _FLOAT_KEYS else ""
            problems.append(f"{where}.{key}: must be a number{hint}")
        elif key in _FLOAT_KEYS:
            out[key] = float(item)
        elif not isinstance(item, int):
            problems.append(f"{where}.{key}: must be a whole number")
        elif key == "header_lines" and item < 0:
            problems.append(f"{where}.header_lines: must be 0 or more")
        elif (key.endswith("_field") or key == "fields_per_line") and item < 1:
            problems.append(f"{where}.{key}: columns are counted from 1")
        else:
            out[key] = item
    return out


def _require(fields, required, where, problems):
    def home(where):
        return "set it under defaults.ctd, or in the cast's own ctd:" if where.endswith(": ctd") else "set it under defaults.nav"

    for key, why in required.items():
        if key not in fields:
            problems.append(f"{where}.{key} is required: {why} ({home(where)})")


def _rel(value, where, problems) -> str:
    if not isinstance(value, str) or not value.strip():
        problems.append(f"{where}: a file path is required")
        return ""
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        # paths are written into set_cast_params.m, which Octave runs: a newline would start a new statement
        problems.append(f"{where}: must not contain control characters such as a newline, not {value!r}")
        return ""
    path = PurePosixPath(value.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts or _DRIVE.match(value.strip()):
        problems.append(f"{where}: must be a relative path inside the root folder, not {value!r}")
        return ""
    if path.as_posix() == ".":
        problems.append(f"{where}: must name a file, not the root folder itself")
        return ""
    return path.as_posix()


def _when(value, where, problems):
    if isinstance(value, dt.datetime):
        when = value
    elif isinstance(value, str):
        try:
            when = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            problems.append(f"{where}: {value!r} is not an ISO 8601 time such as 2026-06-17T01:10:00Z")
            return None
    else:
        problems.append(f"{where}: {value!r} is not an ISO 8601 time such as 2026-06-17T01:10:00Z")
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.timezone.utc)
    return when.astimezone(dt.timezone.utc)


def _parse_cast(raw, index, ctd_default, nav_default, problems):
    start_count = len(problems)
    where = f"cast #{index}"
    if not isinstance(raw, dict):
        problems.append(f"{where}: must be a mapping")
        return None

    # Settle the label first so every message for this cast carries the same one.
    station = raw.get("station")
    station_ok = not isinstance(station, bool) and isinstance(station, int) and station >= 1
    if station_ok:
        where = f"cast {station}"
    else:
        problems.append(f"{where}: station must be a whole number, 1 or more")
        station = -1

    drot_in_extra = isinstance(raw.get("extra"), dict) and "drot" in raw["extra"]
    if "drot" in raw or drot_in_extra:
        problems.append(f"{where}: drot is not allowed; with real navigation the declination is computed in process_cast step 3 (docs/vessel-data-preparation.md)")
    for key in _unknown(raw, _CAST_KEYS | {"drot"}):
        problems.append(f"{where}: unknown key {key!r}")

    name = raw.get("name")
    if not isinstance(name, str) or not _SAFE_NAME.fullmatch(name):
        problems.append(f"{where}: name must be letters, digits, '.', '_' or '-' (it names a folder and the output files)")
        name = ""

    ladcp_raw = raw.get("ladcp")
    ladcp_is_map = isinstance(ladcp_raw, dict)
    ladcp = ladcp_raw if ladcp_is_map else {}
    if not ladcp_is_map:
        problems.append(f"{where}: ladcp: must be a mapping with down: (and optionally up:)")
    for key in _unknown(ladcp, {"down", "up", "skip_clock_check"}):
        problems.append(f"{where}: ladcp: unknown key {key!r}")
    down = _rel(ladcp.get("down"), f"{where}: ladcp.down", problems) if "down" in ladcp else ""
    if ladcp_is_map and "down" not in ladcp:
        problems.append(f"{where}: ladcp.down is required")
    up = _rel(ladcp["up"], f"{where}: ladcp.up", problems) if ladcp.get("up") else ""
    skip_clock = ladcp.get("skip_clock_check", False)
    if not isinstance(skip_clock, bool):
        problems.append(f"{where}: ladcp.skip_clock_check must be true or false")
        skip_clock = False

    ctd_raw = raw.get("ctd")
    ctd_is_map = isinstance(ctd_raw, dict)
    ctd = ctd_raw if ctd_is_map else {}
    if not ctd_is_map:
        problems.append(f"{where}: ctd: must be a mapping")
    sources = {k: ctd[k] for k in ("hex", "xmlcon", "cnv") if ctd.get(k)}
    overrides = {k: v for k, v in ctd.items() if k not in ("hex", "xmlcon", "cnv")}
    ctd_fields = {**ctd_default, **_fields(overrides, CTD_FIELD_KEYS, f"{where}: ctd", problems)}
    hex_path = xmlcon = cnv = ""
    if ("hex" in sources) != ("xmlcon" in sources):
        problems.append(f"{where}: ctd: hex and xmlcon must be given together")
    if "cnv" in sources and ("hex" in sources or "xmlcon" in sources):
        problems.append(f"{where}: ctd: only one CTD source is allowed, either hex with xmlcon or cnv")
    if not sources and ctd_is_map:
        problems.append(f"{where}: ctd: give a CTD source, either hex with xmlcon or cnv")
    if "hex" in sources:
        hex_path = _rel(sources["hex"], f"{where}: ctd.hex", problems)
    if "xmlcon" in sources:
        xmlcon = _rel(sources["xmlcon"], f"{where}: ctd.xmlcon", problems)
    if "cnv" in sources:
        cnv = _rel(sources["cnv"], f"{where}: ctd.cnv", problems)

    if ctd_is_map:
        _require(ctd_fields, CTD_REQUIRED, f"{where}: ctd", problems)
    _require(nav_default, NAV_REQUIRED, f"{where}: nav", problems)

    nav = _rel(raw.get("nav"), f"{where}: nav", problems)

    sadcp = raw.get("sadcp")
    contour = mat = ""
    if sadcp is not None:
        if not isinstance(sadcp, dict) or not sadcp or not (set(sadcp) <= {"contour_dir", "mat"}):
            problems.append(f"{where}: sadcp: must be a mapping with contour_dir or mat")
        elif "contour_dir" in sadcp and "mat" in sadcp:
            problems.append(f"{where}: sadcp: only one of contour_dir and mat is allowed")
        elif "contour_dir" in sadcp:
            contour = _rel(sadcp["contour_dir"], f"{where}: sadcp.contour_dir", problems)
        else:
            mat = _rel(sadcp["mat"], f"{where}: sadcp.mat", problems)

    start = end = None
    times = raw.get("time")
    if isinstance(times, dict):
        start = _when(times.get("start"), f"{where}: time.start", problems)
        end = _when(times.get("end"), f"{where}: time.end", problems)
        if start and end and end <= start:
            problems.append(f"{where}: time.end must be after start")
    else:
        problems.append(f"{where}: time: must be a mapping with start: and end:")

    lat = lon = None
    pos = raw.get("position")
    if isinstance(pos, dict):
        lat, lon = pos.get("lat"), pos.get("lon")
        for label, value, low, high in (("lat", lat, -90, 90), ("lon", lon, -180, 360)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
                problems.append(f"{where}: position.{label} must be between {low} and {high}")
    else:
        problems.append(f"{where}: position: must be a mapping with lat: and lon:")

    extra = {}
    extra_raw = raw.get("extra")
    if extra_raw is None:
        extra_raw = {}
    elif not isinstance(extra_raw, dict):
        problems.append(f"{where}: extra: must be a mapping such as {{zbottom: 646}}")
        extra_raw = {}
    for key, value in extra_raw.items():
        if key == "drot":
            continue  # already reported above
        spec = EXTRA_SETTINGS.get(key)
        if spec is None:
            problems.append(f"{where}: unknown extra setting {key!r}; the settings are {', '.join(EXTRA_SETTINGS)}")
        elif isinstance(value, bool) or not isinstance(value, (int, float)) or (spec["type"] is int and not isinstance(value, int)) or not spec["ok"](value):
            problems.append(f"{where}: extra.{key} is not valid ({spec['doc']})")
        else:
            extra[key] = spec["type"](value)

    if len(problems) > start_count:
        return None
    return Cast(station=station, name=name, ladcp_down=down, ladcp_up=up, ctd_hex=hex_path, ctd_xmlcon=xmlcon,
                ctd_cnv=cnv, nav=nav, sadcp_contour_dir=contour, sadcp_mat=mat, start=start, end=end,
                lat=float(lat), lon=float(lon), extra=extra, ctd_fields=ctd_fields, nav_fields=dict(nav_default),
                skip_clock_check=skip_clock)

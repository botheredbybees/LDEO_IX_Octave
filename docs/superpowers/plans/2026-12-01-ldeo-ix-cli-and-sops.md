# `ldeo-ix` command and SOP set Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One installable command, `ldeo-ix`, that processes LADCP casts from a single `cruise.yaml` through the existing Octave image, records what produced each profile, and ships with the SOPs another organisation's data officer needs.

**Architecture:** A host-side Python package `ldeo_ix_octave` (`src/`, PyYAML + the `docker` command only) validates `cruise.yaml`, writes one `job.json` per cast and runs one container per cast as the calling user. Inside the image a new entrypoint, `ldeo-ix-run`, reads `job.json`, calls the existing `webapp` modules directly (no HTTP) to convert the CTD/SADCP and generate `set_cast_params.m`, then runs `process_cast`. The host writes `provenance.json` per cast. The upstream LDEO_IX version is a build setting: a byte-exact, hash-guarded "patch series" turns an upstream checkout into `ldeo_ix/`.

**Tech Stack:** Python 3.10+ (host; tests run in `.venv312`), PyYAML, pytest, Docker, GNU Octave 9.2 image (existing), the existing FastAPI `webapp` modules inside the image.

**Spec:** `docs/superpowers/specs/2026-12-01-ldeo-ix-cli-and-sops-design.md` (Confluence 2609184805, Epic NDO-1433).

## Global Constraints

- `ldeo_ix/` is third-party code: never edit it; any change needs a `CHANGES.md` entry. The MIT `LICENSE` covers only the packaging. Do not relicense `ldeo_ix/`. Nothing in this plan edits `NOTICE.md` until Peter has the maintainer's wording (Task 15).
- No vessel-specific code in the package. AAD scripts appear only as the worked example in `docs/adapters.md`.
- Host side needs only Python, PyYAML and the `docker` command: no `jq`, `curl`, bash. Linux and macOS (it uses `os.getuid`); Windows via WSL, stated in the docs.
- Exit codes: `0` all good, `1` one or more casts failed, `2` the configuration or an input is wrong (nothing was run).
- Every file access in the image resolves its path under the mount root (`webapp.paths.resolve_within`).
- `drot` is refused in `cruise.yaml` (declination is computed in `process_cast` step 3).
- `$TMPDIR` in the commands below is any scratch folder outside the repository (in a Claude session, the session scratchpad). Nothing from it is committed.
- Python tests: `.venv312/bin/python -m pytest tests -q` from the repo root. Tests marked `docker` or `network` are skipped by default.
- No AI-authorship trailer on any commit pushed to a shared remote; the GitHub repo is public. **Do not push, tag, or publish an image or release asset without Peter's explicit go-ahead.** Commit locally only.
- Ship work: none. This plan changes no ship host.

## Decisions made while planning (spec changes, applied in Task 1)

1. **Example cast (Peter, 2026-12-01).** The spec's `examples/fake_cruise` becomes `examples/p16n_2015_cast003/`: GO-SHIP P16N 2015 station 3, the public cast this project was developed and validated against, with LDEO's own archived solution (`003.nc`) as the external reference. The AADC datasets have no raw LADCP files and the Investigator IN2021_V04 cast's navigation does not cover the cast (`CHANGES.md`), so nothing else public was complete. Its CTD is a binary 24 Hz file, so the example ships a small adapter (`prepare_ctd.py`) that makes the 2 Hz CTD/navigation file. The data are a release asset, not committed. Nuyina cast 006 stays a private check that `ldeo-ix run` gives the same numbers as the old `process_cast.sh` and exercises the hex, SADCP and `zbottom` paths (Task 11, Part B).
2. **`ldeo-ix build` needs a repository clone** (the Dockerfile and `ldeo_ix/` are not in the pip package). `pip install .` from the clone gives the command; `ldeo-ix build` finds the clone.
3. **Patch series, not CHANGES.md parsing.** `patches/<series>/series` lists `replace|add|delete <path> <base sha256> <new sha256>`; the replacement files sit beside it. The build refuses a ref whose files do not match the recorded base hashes. `CHANGES.md` stays the human-readable list.
4. **`ldeo-ix report`** shows cast, status, finish time, warning count, image id and upstream ref. Bottom depth and headline numbers are left out of v1 (no verified parse of the result files yet).
5. **`ldeo-ix check`** checks navigation coverage (elapsed seconds from `time.start`, when `nav.time_base` is 0) and the LADCP clock against the cast window. It does not check CTD time coverage in v1 (the CTD time base varies between formats).
6. **`ldeo-ix pull IMAGE`** is a plain `docker pull`; no image is published by this plan.

## File Structure

```
pyproject.toml                         package metadata, `ldeo-ix` script, pytest config
image.yaml                             upstream repo/ref/series the image is built from
.dockerignore                          (modify) keep data and venvs out of the build context
Dockerfile                             (modify) in-image entrypoint, upstream labels, patch list
patches/ix15/{series,files/...,diffs/...}   byte-exact patch series for IX_15
scripts/make_patches.py                makes patches/<series>/ from an upstream checkout
scripts/make_example.sh                packs the example cast into a tarball (not committed)
src/ldeo_ix_octave/
  __init__.py      __version__ only (also imported inside the image: no heavy imports)
  errors.py        ConfigError, BuildError
  config.py        cruise.yaml -> Cruise / Cast; EXTRA_SETTINGS; time_vector
  pd0.py           first/last ensemble time of an RDI PD0 file
  checks.py        `ldeo-ix check`
  jobspec.py       Cast -> job.json dict (host side)
  image_run.py     `ldeo-ix-run` (inside the image; stdlib + webapp)
  docker.py        argv builders and the Docker wrapper
  provenance.py    SHA-256, provenance.json
  runner.py        one container per cast
  report.py        `ldeo-ix report`
  build.py         image.yaml, build context, `docker build` argv
  stage.py         apply a patch series to an upstream checkout
  cli.py           argparse, exit codes
tests/             one test file per module, plus fakes.py, pd0_fixtures.py
webapp/models.py, webapp/template_gen.py     (modify) named extra settings
examples/p16n_2015_cast003/{cruise.yaml,files.txt,prepare_ctd.py,README.md,reference/003.lad}
docs/{quickstart,adapters,products}.md, docs/sops/*.md
```

---

### Task 1: Package skeleton, `ldeo-ix version`, spec update

**Files:**
- Create: `pyproject.toml`, `src/ldeo_ix_octave/__init__.py`, `src/ldeo_ix_octave/errors.py`, `src/ldeo_ix_octave/cli.py`, `tests/test_cli_version.py`
- Modify: `.gitignore`, `docs/superpowers/specs/2026-12-01-ldeo-ix-cli-and-sops-design.md`

**Interfaces:**
- Produces: `ldeo_ix_octave.__version__: str`; `ldeo_ix_octave.errors.ConfigError(problems: list[str])` with `.problems`; `ldeo_ix_octave.errors.BuildError(Exception)`; `cli.main(argv: list[str] | None = None, docker=None) -> int`; `cli.COMMANDS: tuple[str, ...]`.

- [ ] **Step 1: Write the failing test**

`tests/test_cli_version.py`:
```python
from ldeo_ix_octave import __version__, cli


def test_version_prints_the_package_version(capsys):
    assert cli.main(["version"]) == 0
    assert __version__ in capsys.readouterr().out


def test_an_unknown_command_exits_2(capsys):
    assert cli.main(["nonsense"]) == 2
```

- [ ] **Step 2: Run it to see it fail**

Run: `.venv312/bin/python -m pytest tests/test_cli_version.py -q`
Expected: FAIL (`ModuleNotFoundError: ldeo_ix_octave`).

- [ ] **Step 3: Write the skeleton**

`pyproject.toml`:
```toml
[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "ldeo-ix-octave"
dynamic = ["version"]
description = "Process LADCP casts with LDEO_IX under GNU Octave in Docker, from one cruise.yaml, with a provenance record per cast"
readme = "README.md"
license = "MIT"
license-files = ["LICENSE"]
requires-python = ">=3.10"
dependencies = ["PyYAML>=6"]

[project.optional-dependencies]
dev = ["pytest>=8"]

[project.scripts]
ldeo-ix = "ldeo_ix_octave.cli:main"

[tool.setuptools.dynamic]
version = {attr = "ldeo_ix_octave.__version__"}

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-m 'not docker and not network'"
markers = [
  "docker: needs Docker and the built image (run with -m docker)",
  "network: needs the internet (run with -m network)",
]
```

`src/ldeo_ix_octave/__init__.py`:
```python
__version__ = "0.1.0.dev0"
```

`src/ldeo_ix_octave/errors.py`:
```python
class ConfigError(Exception):
    """The configuration or an input is wrong. Carries every problem found, not only the first."""

    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


class BuildError(Exception):
    """The image cannot be built as asked."""
```

`src/ldeo_ix_octave/cli.py`:
```python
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
```

Append to `.gitignore`: `*.egg-info/`, `build/`, `dist/`, `results/`.

- [ ] **Step 4: Install and run the tests**

Run: `.venv312/bin/pip install -e '.[dev]' && .venv312/bin/python -m pytest tests -q`
Expected: 2 passed.

- [ ] **Step 5: Update the spec with the six decisions above**

Edit the spec: in "Documentation" replace `examples/fake_cruise` with `examples/p16n_2015_cast003` and say the data are a release asset and LDEO's solution is the reference; in "Commands" change the `report` row to the v1 columns, add "needs a clone" to `build`, say `pull IMAGE` is `docker pull`, and say `check` checks navigation coverage and the LADCP clock, not CTD time coverage; in "Architecture" replace "patches listed in `CHANGES.md` and applied by the build" with the patch series wording; in "Open questions" remove the example-cast and the `extra` list bullets' first half as decided. Set `Status: Approved (decisions of 2026-12-01 applied)`.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml src tests .gitignore docs/superpowers/specs/2026-12-01-ldeo-ix-cli-and-sops-design.md
git commit -m "Add the ldeo_ix_octave package skeleton and ldeo-ix version; apply the planning decisions to the design"
```

---

### Task 2: Named `extra` settings in the web generator

**Files:**
- Modify: `webapp/models.py`, `webapp/template_gen.py`
- Test: `webapp/tests/test_template_gen_extra.py`

**Interfaces:**
- Produces: `CastEntry.extra_params: dict[str, int | float]` (default `{}`); `render_set_cast_params` writes `    p.<name> = <value>;` lines for each, sorted by name, after `p.btrk_used`; raises `ValueError` for a name that is not an identifier or a value that is not a finite number.

- [ ] **Step 1: Write the failing tests**

`webapp/tests/test_template_gen_extra.py`:
```python
import pytest

from webapp.models import CastEntry, CruiseSession
from webapp.template_gen import render_set_cast_params


def _text(**extra):
    cast = CastEntry(cast_name="c1", ladcp_station=4, ladcp_cast=4, extra_params=extra)
    return render_set_cast_params(CruiseSession(cruise_id="X", casts=[cast]))


def test_named_extras_become_p_assignments():
    text = _text(zbottom=646, ctdmaxlag=300)
    assert "    p.zbottom = 646;" in text
    assert "    p.ctdmaxlag = 300;" in text


def test_a_float_keeps_its_decimals():
    assert "    p.zbottom = 640.8;" in _text(zbottom=640.8)


def test_no_extras_writes_nothing_extra():
    assert "p.zbottom" not in _text()


@pytest.mark.parametrize("name", ["bad name", "x;system('id')", "1abc", ""])
def test_a_name_that_is_not_an_identifier_is_refused(name):
    with pytest.raises(ValueError):
        _text(**{name: 1})


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_a_non_finite_value_is_refused(value):
    with pytest.raises(ValueError):
        _text(zbottom=value)
```

- [ ] **Step 2: Run to see it fail**

Run: `.venv312/bin/python -m pytest webapp/tests/test_template_gen_extra.py -q`
Expected: FAIL (`extra_params` is not a field).

- [ ] **Step 3: Implement**

In `webapp/models.py` add `from typing import Optional, Union` and, inside `CastEntry` after `btrk_used`:
```python
    extra_params: dict[str, Union[int, float]] = Field(default_factory=dict)
```

In `webapp/template_gen.py` add `import math`, `import re` at the top and, after `add("p.btrk_used", cast.btrk_used)`:
```python
    for name in sorted(cast.extra_params):
        value = cast.extra_params[name]
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
            raise ValueError(f"extra setting name {name!r} is not a plain identifier")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"extra setting {name} must be a finite number, not {value!r}")
        add(f"p.{name}", value)
```

- [ ] **Step 4: Run the web app suite**

Run: `.venv312/bin/python -m pytest webapp/tests -q`
Expected: all pass (109 existing + 9 new).

- [ ] **Step 5: Commit**

```bash
git add webapp/models.py webapp/template_gen.py webapp/tests/test_template_gen_extra.py
git commit -m "webapp: write named extra settings (p.zbottom, p.ctdmaxlag) into set_cast_params.m, refusing unsafe names"
```

---

### Task 3: `cruise.yaml` loader and validation

**Files:**
- Create: `src/ldeo_ix_octave/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Consumes: `errors.ConfigError`.
- Produces:
  - `EXTRA_SETTINGS: dict[str, dict]` with keys `zbottom` (float > 0) and `ctdmaxlag` (int > 0), each `{"type", "ok", "doc"}`.
  - `Cast` (frozen dataclass): `station:int, name:str, ladcp_down:str, ladcp_up:str, ctd_hex:str, ctd_xmlcon:str, ctd_cnv:str, nav:str, sadcp_contour_dir:str, sadcp_mat:str, start:datetime, end:datetime, lat:float, lon:float, extra:dict, ctd_fields:dict, nav_fields:dict, skip_clock_check:bool`.
  - `Cruise` (frozen dataclass): `cruise:str, root:Path, image:str, casts:tuple[Cast,...], source:Path`; `Cruise.select(stations: list[int] | None) -> list[Cast]` (raises `ConfigError` for an unknown station).
  - `parse_cruise(doc, base: Path) -> Cruise`, `load_cruise(path) -> Cruise` (both raise `ConfigError`), `time_vector(when) -> list`.

- [ ] **Step 1: Write the failing tests**

`tests/test_config.py`:
```python
import datetime as dt
from pathlib import Path

import pytest

from ldeo_ix_octave.config import EXTRA_SETTINGS, load_cruise, parse_cruise, time_vector
from ldeo_ix_octave.errors import ConfigError

BASE = Path("/tmp/cruise-files")


def doc(**cast_over):
    cast = {
        "station": 4,
        "name": "IN2026_V01_004",
        "ladcp": {"down": "ladcp/004dn.000", "up": "ladcp/004up.000"},
        "ctd": {"hex": "ctd/004.hex", "xmlcon": "ctd/004.XMLCON"},
        "nav": "nav/004.navtable",
        "time": {"start": "2026-06-17T01:10:00Z", "end": "2026-06-17T01:55:00Z"},
        "position": {"lat": -63.512, "lon": 141.234},
    }
    cast.update(cast_over)
    return {
        "cruise": "IN2026_V01",
        "root": "data",
        "defaults": {
            "ctd": {"header_lines": 0, "time_field": 1, "pressure_field": 2, "temperature_field": 3, "salinity_field": 4, "badvals": -9.99e-29},
            "nav": {"time_field": 1, "lat_field": 2, "lon_field": 3},
        },
        "casts": [cast],
    }


def problems(d):
    with pytest.raises(ConfigError) as exc:
        parse_cruise(d, BASE)
    return exc.value.problems


def test_a_valid_file_loads_with_defaults_merged():
    cruise = parse_cruise(doc(), BASE)
    cast = cruise.casts[0]
    assert cruise.root == (BASE / "data").resolve()
    assert (cast.station, cast.name, cast.ladcp_down, cast.ladcp_up) == (4, "IN2026_V01_004", "ladcp/004dn.000", "ladcp/004up.000")
    assert (cast.ctd_hex, cast.ctd_xmlcon, cast.ctd_cnv) == ("ctd/004.hex", "ctd/004.XMLCON", "")
    assert cast.ctd_fields["pressure_field"] == 2 and cast.nav_fields["lat_field"] == 2
    assert cast.start == dt.datetime(2026, 6, 17, 1, 10, tzinfo=dt.timezone.utc)
    assert (cast.lat, cast.lon, cast.extra) == (-63.512, 141.234, {})


def test_the_up_looker_is_optional():
    d = doc(ladcp={"down": "ladcp/004dn.000"})
    assert parse_cruise(d, BASE).casts[0].ladcp_up == ""


def test_a_cast_can_override_a_ctd_field():
    d = doc(ctd={"cnv": "ctd/004.cnv", "header_lines": 282})
    cast = parse_cruise(d, BASE).casts[0]
    assert cast.ctd_cnv == "ctd/004.cnv" and cast.ctd_fields["header_lines"] == 282


def test_yaml_timestamps_are_accepted(tmp_path):
    f = tmp_path / "cruise.yaml"
    f.write_text("""
cruise: X
root: .
casts:
  - station: 1
    name: x1
    ladcp: {down: a.000}
    ctd: {cnv: c.cnv}
    nav: n.txt
    time: {start: 2026-06-17T01:10:00Z, end: 2026-06-17T01:55:00Z}
    position: {lat: -60, lon: 140}
""")
    assert load_cruise(f).casts[0].end == dt.datetime(2026, 6, 17, 1, 55, tzinfo=dt.timezone.utc)


def test_named_extras_are_validated():
    cast = parse_cruise(doc(extra={"zbottom": 646, "ctdmaxlag": 300}), BASE).casts[0]
    assert cast.extra == {"zbottom": 646.0, "ctdmaxlag": 300}
    assert set(EXTRA_SETTINGS) == {"zbottom", "ctdmaxlag"}


def test_time_vector_is_whole_seconds_when_it_can_be():
    assert time_vector(dt.datetime(2024, 6, 17, 8, 8, 7, tzinfo=dt.timezone.utc)) == [2024, 6, 17, 8, 8, 7]
    assert time_vector(dt.datetime(2024, 6, 17, 9, 0, 57, 667000, tzinfo=dt.timezone.utc))[-1] == pytest.approx(57.667)


@pytest.mark.parametrize("change, expect", [
    ({"drot": 5}, "drot is not allowed"),
    ({"extra": {"drot": 5}}, "drot is not allowed"),
    ({"extra": {"bogus": 1}}, "unknown extra setting 'bogus'"),
    ({"extra": {"zbottom": -5}}, "zbottom"),
    ({"extra": {"ctdmaxlag": 2.5}}, "ctdmaxlag"),
    ({"nope": 1}, "unknown key 'nope'"),
    ({"station": "four"}, "station must be a whole number"),
    ({"name": "has space"}, "name must be"),
    ({"ladcp": {"up": "x.000"}}, "ladcp.down is required"),
    ({"ladcp": {"down": "../secret"}}, "must be a relative path"),
    ({"ladcp": {"down": "/etc/passwd"}}, "must be a relative path"),
    ({"ctd": {"hex": "ctd/004.hex"}}, "hex and xmlcon must be given together"),
    ({"ctd": {"hex": "a", "xmlcon": "b", "cnv": "c"}}, "only one CTD source"),
    ({"ctd": {}}, "give a CTD source"),
    ({"nav": ""}, "nav"),
    ({"sadcp": {"contour_dir": "a", "mat": "b"}}, "only one of contour_dir and mat"),
    ({"time": {"start": "yesterday", "end": "2026-06-17T01:55:00Z"}}, "not an ISO 8601"),
    ({"time": {"start": "2026-06-17T02:00:00Z", "end": "2026-06-17T01:55:00Z"}}, "end must be after start"),
    ({"position": {"lat": 95, "lon": 0}}, "lat must be between"),
])
def test_each_mistake_is_named(change, expect):
    assert any(expect in p for p in problems(doc(**change))), problems(doc(**change))


def test_every_problem_is_reported_not_only_the_first():
    d = doc(drot=1, nope=2)
    d["casts"][0]["station"] = "x"
    assert len(problems(d)) >= 3


def test_duplicate_stations_and_names_are_refused():
    d = doc()
    d["casts"].append(dict(d["casts"][0]))
    ps = problems(d)
    assert any("station 4 appears twice" in p for p in ps) and any("name 'IN2026_V01_004' appears twice" in p for p in ps)


def test_a_missing_file_and_bad_top_level_are_refused(tmp_path):
    with pytest.raises(ConfigError):
        load_cruise(tmp_path / "nope.yaml")
    assert any("cruise" in p for p in problems({"root": "x", "casts": []}))
    with pytest.raises(ConfigError):
        parse_cruise(["not", "a", "mapping"], BASE)


def test_select_returns_all_or_the_named_casts_and_refuses_an_unknown_one():
    d = doc()
    cruise = parse_cruise(d, BASE)
    assert [c.station for c in cruise.select(None)] == [4]
    assert [c.station for c in cruise.select([4])] == [4]
    with pytest.raises(ConfigError) as exc:
        cruise.select([99])
    assert "no cast 99" in exc.value.problems[0] and "4" in exc.value.problems[0]
```

- [ ] **Step 2: Run to see it fail**

Run: `.venv312/bin/python -m pytest tests/test_config.py -q`
Expected: FAIL (`No module named ldeo_ix_octave.config`).

- [ ] **Step 3: Implement `src/ldeo_ix_octave/config.py`**

```python
"""Load and validate a cruise.yaml. Pure Python: no Docker, no network."""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import yaml

from ldeo_ix_octave.errors import ConfigError

CTD_FIELD_KEYS = ("header_lines", "fields_per_line", "time_field", "pressure_field",
                  "temperature_field", "salinity_field", "badvals", "time_base")
NAV_FIELD_KEYS = ("header_lines", "fields_per_line", "time_field", "lat_field", "lon_field", "time_base", "error")
_FLOAT_KEYS = {"badvals", "error"}
_CAST_KEYS = {"station", "name", "ladcp", "ctd", "nav", "sadcp", "time", "position", "extra"}
_SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")

EXTRA_SETTINGS = {
    "zbottom": {"type": float, "ok": lambda v: v > 0,
                "doc": "water depth at the cast position in metres, positive (p.zbottom); lets LDEO_IX check bottom-track"},
    "ctdmaxlag": {"type": int, "ok": lambda v: v > 0,
                  "doc": "largest CTD/LADCP lag to search, in pings (p.ctdmaxlag); raise it when the lag exceeds the 150-scan default"},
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


def parse_cruise(doc, base: Path, source: Path | None = None) -> Cruise:
    if not isinstance(doc, dict):
        raise ConfigError(["the file must be a mapping with cruise:, root: and casts:"])
    problems: list[str] = []
    for key in sorted(set(doc) - {"cruise", "root", "image", "defaults", "casts"}):
        problems.append(f"unknown top-level key {key!r}")

    name = doc.get("cruise")
    if not isinstance(name, str) or not name.strip():
        problems.append("cruise: a name is required")
        name = ""
    root_raw = doc.get("root")
    if isinstance(root_raw, str) and root_raw.strip():
        root = Path(root_raw).expanduser()
        root = (root if root.is_absolute() else Path(base) / root).resolve()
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
    for key in sorted(set(defaults) - {"ctd", "nav"}):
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
        if cast.name in names:
            problems.append(f"name {cast.name!r} appears twice")
        stations[cast.station] = names[cast.name] = True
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
            problems.append(f"{where}.{key}: must be a number")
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


def _rel(value, where, problems) -> str:
    if not isinstance(value, str) or not value.strip():
        problems.append(f"{where}: a file path is required")
        return ""
    path = PurePosixPath(value.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts:
        problems.append(f"{where}: must be a relative path inside the root folder, not {value!r}")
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
    drot_in_extra = isinstance(raw.get("extra"), dict) and "drot" in raw["extra"]
    if "drot" in raw or drot_in_extra:
        problems.append(f"{where}: drot is not allowed; with real navigation the declination is computed in process_cast step 3 (docs/vessel-data-preparation.md)")
    for key in sorted(set(raw) - _CAST_KEYS - {"drot"}):
        problems.append(f"{where}: unknown key {key!r}")

    station = raw.get("station")
    if isinstance(station, bool) or not isinstance(station, int) or station < 0:
        problems.append(f"{where}: station must be a whole number, 0 or more")
        station = -1
    else:
        where = f"cast {station}"
    name = raw.get("name")
    if not isinstance(name, str) or not _SAFE_NAME.fullmatch(name):
        problems.append(f"{where}: name must be letters, digits, '.', '_' or '-' (it names a folder and the output files)")
        name = ""

    ladcp = raw.get("ladcp") if isinstance(raw.get("ladcp"), dict) else {}
    if not isinstance(raw.get("ladcp"), dict):
        problems.append(f"{where}: ladcp: must be a mapping with down: (and optionally up:)")
    for key in sorted(set(ladcp) - {"down", "up", "skip_clock_check"}):
        problems.append(f"{where}: ladcp: unknown key {key!r}")
    down = _rel(ladcp.get("down"), f"{where}: ladcp.down", problems) if "down" in ladcp else ""
    if "down" not in ladcp and isinstance(raw.get("ladcp"), dict):
        problems.append(f"{where}: ladcp.down is required")
    up = _rel(ladcp["up"], f"{where}: ladcp.up", problems) if ladcp.get("up") else ""
    skip_clock = bool(ladcp.get("skip_clock_check", False))

    ctd = raw.get("ctd") if isinstance(raw.get("ctd"), dict) else {}
    if not isinstance(raw.get("ctd"), dict):
        problems.append(f"{where}: ctd: must be a mapping")
    sources = {k: ctd[k] for k in ("hex", "xmlcon", "cnv") if ctd.get(k)}
    overrides = {k: v for k, v in ctd.items() if k not in ("hex", "xmlcon", "cnv")}
    ctd_fields = {**ctd_default, **_fields(overrides, CTD_FIELD_KEYS, f"{where}: ctd", problems)}
    hex_path = xmlcon = cnv = ""
    if ("hex" in sources) != ("xmlcon" in sources):
        problems.append(f"{where}: ctd: hex and xmlcon must be given together")
    if "cnv" in sources and ("hex" in sources or "xmlcon" in sources):
        problems.append(f"{where}: ctd: only one CTD source is allowed, either hex with xmlcon or cnv")
    if not sources and isinstance(raw.get("ctd"), dict):
        problems.append(f"{where}: ctd: give a CTD source, either hex with xmlcon or cnv")
    if "hex" in sources:
        hex_path = _rel(sources["hex"], f"{where}: ctd.hex", problems)
    if "xmlcon" in sources:
        xmlcon = _rel(sources["xmlcon"], f"{where}: ctd.xmlcon", problems)
    if "cnv" in sources:
        cnv = _rel(sources["cnv"], f"{where}: ctd.cnv", problems)

    nav = _rel(raw.get("nav"), f"{where}: nav", problems)

    sadcp = raw.get("sadcp")
    contour = mat = ""
    if sadcp is not None:
        if not isinstance(sadcp, dict) or not (set(sadcp) <= {"contour_dir", "mat"}) or not sadcp:
            problems.append(f"{where}: sadcp: must be a mapping with contour_dir or mat")
        elif "contour_dir" in sadcp and "mat" in sadcp:
            problems.append(f"{where}: sadcp: only one of contour_dir and mat is allowed")
        elif "contour_dir" in sadcp:
            contour = _rel(sadcp["contour_dir"], f"{where}: sadcp.contour_dir", problems)
        else:
            mat = _rel(sadcp["mat"], f"{where}: sadcp.mat", problems)

    times = raw.get("time") if isinstance(raw.get("time"), dict) else {}
    start = _when(times.get("start"), f"{where}: time.start", problems)
    end = _when(times.get("end"), f"{where}: time.end", problems)
    if start and end and end <= start:
        problems.append(f"{where}: time.end must be after start")

    pos = raw.get("position") if isinstance(raw.get("position"), dict) else {}
    lat, lon = pos.get("lat"), pos.get("lon")
    for label, value, low, high in (("lat", lat, -90, 90), ("lon", lon, -180, 360)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
            problems.append(f"{where}: position.{label} must be between {low} and {high}")

    extra = {}
    extra_raw = raw.get("extra") or {}
    if not isinstance(extra_raw, dict):
        problems.append(f"{where}: extra: must be a mapping such as {{zbottom: 646}}")
        extra_raw = {}
    for key, value in extra_raw.items():
        spec = EXTRA_SETTINGS.get(key)
        if key == "drot":
            continue
        if spec is None:
            problems.append(f"{where}: unknown extra setting {key!r}; the settings are {', '.join(EXTRA_SETTINGS)}")
        elif isinstance(value, bool) or not isinstance(value, (int, float)) or (spec["type"] is int and not isinstance(value, int)) or not spec["ok"](value):
            problems.append(f"{where}: extra.{key} is not valid ({spec['doc']})")
        else:
            extra[key] = spec["type"](value)

    nav_fields = dict(nav_default)
    if len(problems) > start_count:
        return None
    return Cast(station=station, name=name, ladcp_down=down, ladcp_up=up, ctd_hex=hex_path, ctd_xmlcon=xmlcon,
                ctd_cnv=cnv, nav=nav, sadcp_contour_dir=contour, sadcp_mat=mat, start=start, end=end,
                lat=float(lat), lon=float(lon), extra=extra, ctd_fields=ctd_fields, nav_fields=nav_fields,
                skip_clock_check=skip_clock)
```

- [ ] **Step 4: Run the tests and fix until they pass**

Run: `.venv312/bin/python -m pytest tests/test_config.py -q`
Expected: all pass. If a parametrised message does not match, change the message in `config.py`, not the test's `expect` text.

- [ ] **Step 5: Commit**

```bash
git add src/ldeo_ix_octave/config.py tests/test_config.py
git commit -m "ldeo-ix: load and validate cruise.yaml, reporting every problem"
```

---

### Task 4: RDI PD0 time reader

**Files:**
- Create: `src/ldeo_ix_octave/pd0.py`, `tests/pd0_fixtures.py`
- Test: `tests/test_pd0.py`

**Interfaces:**
- Produces: `pd0.Pd0Error(Exception)`; `pd0.time_span(path) -> tuple[datetime, datetime]` (naive datetimes, the instrument's real-time clock, first and last ensemble); `tests/pd0_fixtures.write_pd0(path, start: datetime, seconds: int)`.

- [ ] **Step 1: Write the fixture and failing tests**

`tests/pd0_fixtures.py`:
```python
import datetime as dt


def ensemble(when: dt.datetime) -> bytes:
    fixed = b"\x00\x00" + bytes(57)
    var = (b"\x80\x00" + (1).to_bytes(2, "little")
           + bytes([when.year - 2000, when.month, when.day, when.hour, when.minute, when.second, when.microsecond // 10000])
           + bytes(20))
    header_len = 6 + 2 * 2
    offsets = [header_len, header_len + len(fixed)]
    body = bytes([0x7F, 0x7F]) + b"\x00\x00" + b"\x00" + bytes([2]) + b"".join(o.to_bytes(2, "little") for o in offsets) + fixed + var
    body = body[:2] + len(body).to_bytes(2, "little") + body[4:]
    return body + b"\x00\x00"


def write_pd0(path, start: dt.datetime, seconds: int = 60):
    data = b"".join(ensemble(start + dt.timedelta(seconds=s)) for s in range(seconds + 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
```

`tests/test_pd0.py`:
```python
import datetime as dt

import pytest

from ldeo_ix_octave import pd0
from pd0_fixtures import ensemble, write_pd0

T0 = dt.datetime(2026, 6, 17, 1, 5, 0)


def test_the_span_is_first_and_last_ensemble(tmp_path):
    write_pd0(tmp_path / "a.000", T0, seconds=120)
    assert pd0.time_span(tmp_path / "a.000") == (T0, T0 + dt.timedelta(seconds=120))


def test_a_truncated_last_ensemble_is_ignored(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(ensemble(T0) + ensemble(T0 + dt.timedelta(seconds=1)) + ensemble(T0 + dt.timedelta(seconds=2))[:40])
    assert pd0.time_span(f)[1] == T0 + dt.timedelta(seconds=1)


def test_garbage_before_the_first_ensemble_is_skipped(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(b"junk" + ensemble(T0))
    assert pd0.time_span(f) == (T0, T0)


def test_a_file_that_is_not_pd0_is_refused(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(b"this is text, not an RDI file" * 20)
    with pytest.raises(pd0.Pd0Error):
        pd0.time_span(f)
```
Add `tests/conftest.py`: `import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent))`.

- [ ] **Step 2: Run to see it fail**

Run: `.venv312/bin/python -m pytest tests/test_pd0.py -q` → FAIL (no module `pd0`).

- [ ] **Step 3: Implement `src/ldeo_ix_octave/pd0.py`**

```python
"""Read the first and last ensemble time of an RDI Workhorse PD0 file (variable leader real-time clock)."""
import datetime as dt
from pathlib import Path


class Pd0Error(Exception):
    pass


def _clock(data: bytes, pos: int, n_types: int):
    for i in range(n_types):
        at = 6 + 2 * i
        offset = int.from_bytes(data[pos + at:pos + at + 2], "little")
        if data[pos + offset:pos + offset + 2] == b"\x80\x00":     # variable leader
            y, mo, d, h, mi, s, hs = data[pos + offset + 4:pos + offset + 11]
            try:
                return dt.datetime(2000 + y, mo, d, h, mi, s, hs * 10000)
            except ValueError:
                return None
    return None


def time_span(path):
    data = Path(path).read_bytes()
    pos, first, last = 0, None, None
    while pos + 6 <= len(data):
        if data[pos] != 0x7F or data[pos + 1] != 0x7F:
            nxt = data.find(b"\x7f\x7f", pos + 1)
            if nxt < 0:
                break
            pos = nxt
            continue
        size = int.from_bytes(data[pos + 2:pos + 4], "little")
        if size < 8 or pos + size + 2 > len(data):
            break
        when = _clock(data, pos, data[pos + 5])
        if when is not None:
            first = first or when
            last = when
        pos += size + 2
    if first is None:
        raise Pd0Error("no RDI PD0 ensembles found")
    return first, last
```

- [ ] **Step 4: Run** `.venv312/bin/python -m pytest tests/test_pd0.py -q` → 4 passed.

- [ ] **Step 5: Sanity-check on a real file (read only)**

Run: `.venv312/bin/python -c "from ldeo_ix_octave import pd0; print(pd0.time_span('/home/bbb/sourcecode/Nuyina/LADCP/test_data/2015_P16N/003DL000.000'))"`
Expected: a first and last ensemble time on 2015-04-11 about three hours apart (the cast is about 3.1 h long). If not, fix the clock offsets before continuing. (Also try `nuyina_data/202324050_006/ladcp/2324050_006_down_ladcp.000`: first and last should bracket the profile start `08:14:39` and end `08:41:49` in that cast's `.txt`.)

- [ ] **Step 6: Commit**

```bash
git add src/ldeo_ix_octave/pd0.py tests/pd0_fixtures.py tests/test_pd0.py tests/conftest.py
git commit -m "ldeo-ix: read the first and last ensemble time of RDI PD0 files"
```

---

### Task 5: `ldeo-ix check` logic

**Files:**
- Create: `src/ldeo_ix_octave/checks.py`, `tests/fakes.py`
- Test: `tests/test_checks.py`

**Interfaces:**
- Consumes: `config.Cruise/Cast`, `pd0.time_span`, a docker object with `available() -> str | None` and `has_image(tag) -> bool`.
- Produces: `checks.Problem(level, cast, message)` (frozen, `str()` gives `error: cast 4: ...`); `checks.check_cruise(cruise, stations=None, docker=None, tag=None) -> list[Problem]`; `tests/fakes.FakeDocker`.

- [ ] **Step 1: Write the fake and failing tests**

`tests/fakes.py`:
```python
import json
from pathlib import Path


class FakeDocker:
    exe = "docker"

    def __init__(self, available=None, image=True, exit_codes=None):
        self._available, self._image, self.exit_codes = available, image, exit_codes or {}
        self.runs, self.calls = [], []

    def available(self):
        return self._available

    def has_image(self, tag):
        return self._image

    def image_id(self, tag):
        return "sha256:feedface"

    def image_labels(self, tag):
        return {"ldeo-ix.upstream.ref": "ecfda32", "ldeo-ix.series": "ix15"}

    def run_cast(self, tag, root, results):
        name = Path(results).name
        self.runs.append(name)
        rc = self.exit_codes.get(name, 0)
        (Path(results) / "run-info.json").write_text(json.dumps(
            {"package_version": "9.9", "octave": "GNU Octave 9.2.0", "upstream_repo": "r", "upstream_ref": "ecfda32", "patches": ["replace a"]}))
        (Path(results) / "set_cast_params.m").write_text("p.x = 1;\n")
        if rc == 0:
            (Path(results) / "V7").mkdir(exist_ok=True)
            (Path(results) / "V7" / f"{name}.mat").write_text("x")
            (Path(results) / "V7" / f"{name}.log").write_text("WARNING: one\nok\n")
        return rc

    def call(self, argv):
        self.calls.append(argv)
        return 0
```

`tests/test_checks.py`:
```python
import datetime as dt

import pytest

from fakes import FakeDocker
from ldeo_ix_octave import checks
from ldeo_ix_octave.config import parse_cruise
from pd0_fixtures import write_pd0

START = dt.datetime(2026, 6, 17, 1, 10)
END = dt.datetime(2026, 6, 17, 1, 55)


def build(tmp_path, nav_rows=None, ladcp_start=dt.datetime(2026, 6, 17, 1, 5), extra_cast=None, nav_header=0):
    root = tmp_path / "data"
    write_pd0(root / "ladcp" / "004dn.000", ladcp_start, seconds=3300)
    write_pd0(root / "ladcp" / "004up.000", ladcp_start, seconds=3300)
    (root / "ctd").mkdir()
    (root / "ctd" / "004.hex").write_text("x")
    (root / "ctd" / "004.XMLCON").write_text("x")
    rows = nav_rows if nav_rows is not None else [f"{t} -63.5 141.2" for t in range(-100, 2800, 10)]
    (root / "nav").mkdir()
    (root / "nav" / "004.navtable").write_text("\n".join(["header"] * nav_header + rows) + "\n")
    cast = {
        "station": 4, "name": "c4", "ladcp": {"down": "ladcp/004dn.000", "up": "ladcp/004up.000"},
        "ctd": {"hex": "ctd/004.hex", "xmlcon": "ctd/004.XMLCON"}, "nav": "nav/004.navtable",
        "time": {"start": "2026-06-17T01:10:00Z", "end": "2026-06-17T01:55:00Z"},
        "position": {"lat": -63.5, "lon": 141.2},
    }
    cast.update(extra_cast or {})
    doc = {"cruise": "X", "root": "data", "defaults": {"nav": {"time_field": 1, "lat_field": 2, "lon_field": 3, "header_lines": nav_header}}, "casts": [cast]}
    return parse_cruise(doc, tmp_path)


def messages(problems, level="error"):
    return [p.message for p in problems if p.level == level]


def test_a_good_cruise_has_no_problems(tmp_path):
    assert checks.check_cruise(build(tmp_path)) == []


def test_missing_files_are_all_listed(tmp_path):
    cruise = build(tmp_path)
    (cruise.root / "ctd" / "004.hex").unlink()
    (cruise.root / "nav" / "004.navtable").unlink()
    ms = messages(checks.check_cruise(cruise))
    assert any("ctd/004.hex" in m for m in ms) and any("nav/004.navtable" in m for m in ms)


def test_a_missing_root_is_one_clear_error(tmp_path):
    cruise = build(tmp_path)
    for p in sorted(cruise.root.rglob("*"), reverse=True):
        p.unlink() if p.is_file() else p.rmdir()
    cruise.root.rmdir()
    assert "does not exist" in messages(checks.check_cruise(cruise))[0]


def test_nav_with_a_text_row_names_the_line(tmp_path):
    cruise = build(tmp_path, nav_rows=["-100 -63.5 141.2", "oops -63.5 141.2", "3000 -63.5 141.2"])
    assert any("line 2" in m for m in messages(checks.check_cruise(cruise)))


def test_nav_that_ends_before_the_cast_does(tmp_path):
    cruise = build(tmp_path, nav_rows=[f"{t} -63.5 141.2" for t in range(-100, 1000, 10)])
    assert any("navigation covers" in m for m in messages(checks.check_cruise(cruise)))


def test_nav_that_ends_within_a_second_of_the_cast_end_is_fine(tmp_path):
    # the last CTD scan is the cast end only to within rounding
    cruise = build(tmp_path, nav_rows=[f"{t} -63.5 141.2" for t in (-5, 0, 1000, 2699.5)])
    assert checks.check_cruise(cruise) == []


def test_nav_coverage_uses_the_header_lines(tmp_path):
    cruise = build(tmp_path, nav_header=2)
    assert checks.check_cruise(cruise) == []


def test_a_file_that_is_not_pd0_is_an_error(tmp_path):
    cruise = build(tmp_path)
    (cruise.root / "ladcp" / "004dn.000").write_bytes(b"text" * 100)
    assert any("not RDI PD0" in m for m in messages(checks.check_cruise(cruise)))


def test_a_ladcp_file_from_another_time_is_an_error(tmp_path):
    cruise = build(tmp_path, ladcp_start=dt.datetime(2026, 6, 20, 1, 5))
    assert any("does not overlap the cast" in m for m in messages(checks.check_cruise(cruise)))


def test_the_clock_check_can_be_downgraded_to_a_warning(tmp_path):
    cruise = build(tmp_path, ladcp_start=dt.datetime(2026, 6, 20, 1, 5), extra_cast={"ladcp": {"down": "ladcp/004dn.000", "up": "ladcp/004up.000", "skip_clock_check": True}})
    problems = checks.check_cruise(cruise)
    assert not messages(problems) and any("does not overlap" in m for m in messages(problems, "warning"))


def test_a_file_that_misses_part_of_the_cast_is_a_warning(tmp_path):
    cruise = build(tmp_path, ladcp_start=dt.datetime(2026, 6, 17, 1, 20))
    problems = checks.check_cruise(cruise)
    assert not messages(problems) and any("does not cover the whole cast" in m for m in messages(problems, "warning"))


def test_docker_missing_and_image_missing_are_reported(tmp_path):
    cruise = build(tmp_path)
    assert any("Docker" in m for m in messages(checks.check_cruise(cruise, docker=FakeDocker(available="the 'docker' command was not found"), tag="t")))
    assert any("ldeo-ix build" in m for m in messages(checks.check_cruise(cruise, docker=FakeDocker(image=False), tag="t")))
    assert checks.check_cruise(cruise, docker=FakeDocker(), tag="t") == []


def test_only_selected_casts_are_checked(tmp_path):
    cruise = build(tmp_path)
    (cruise.root / "ctd" / "004.hex").unlink()
    assert checks.check_cruise(cruise, stations=[4]) != []
```

- [ ] **Step 2: Run to see it fail** — `.venv312/bin/python -m pytest tests/test_checks.py -q` → FAIL (no `checks`).

- [ ] **Step 3: Implement `src/ldeo_ix_octave/checks.py`**

```python
"""Everything `ldeo-ix check` looks at before anything runs. Reports every problem, not only the first."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Optional

from ldeo_ix_octave import pd0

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
        return [Problem("error", None, f"the root folder {cruise.root} does not exist")]
    problems = []
    for cast in cruise.select(stations):
        problems += _check_cast(cruise, cast)
    if docker is not None:
        unavailable = docker.available()
        if unavailable:
            problems.append(Problem("error", None, f"Docker is not usable: {unavailable}"))
        elif not docker.has_image(tag):
            problems.append(Problem("error", None, f"the image {tag} was not found; build it with 'ldeo-ix build' (or pull it with 'ldeo-ix pull')"))
    return problems


def _check_cast(cruise, cast) -> list:
    out = []

    def err(message):
        out.append(Problem("error", cast.station, message))

    def need(rel, what):
        path = cruise.root / rel
        if not path.is_file():
            err(f"{what} not found: {rel}")
            return None
        try:
            path.open("rb").close()
        except OSError as exc:
            err(f"{what} cannot be read ({exc.strerror}): {rel}")
            return None
        return path

    down = need(cast.ladcp_down, "LADCP down-looker file")
    up = need(cast.ladcp_up, "LADCP up-looker file") if cast.ladcp_up else None
    if cast.ctd_hex:
        need(cast.ctd_hex, "CTD hex file")
        need(cast.ctd_xmlcon, "CTD XMLCON file")
    if cast.ctd_cnv:
        need(cast.ctd_cnv, "CTD cnv file")
    nav = need(cast.nav, "navigation table")
    if cast.sadcp_mat:
        need(cast.sadcp_mat, "shipboard ADCP mat file")
    if cast.sadcp_contour_dir:
        folder = cruise.root / cast.sadcp_contour_dir
        for name in ("contour_xy.mat", "contour_uv.mat"):
            if not (folder / name).is_file():
                err(f"shipboard ADCP file not found: {cast.sadcp_contour_dir}/{name}")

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
    t_col, lat_col, lon_col = f.get("time_field"), f.get("lat_field"), f.get("lon_field")
    if not (t_col and lat_col and lon_col):
        return [Problem("error", cast.station, "the navigation columns are not set: give time_field, lat_field and lon_field under defaults.nav")]
    header = f.get("header_lines", 0)
    width = f.get("fields_per_line")
    need = max(t_col, lat_col, lon_col)
    times, bad, first_bad = [], 0, None
    with path.open(encoding="utf-8", errors="replace") as fh:
        for number, line in enumerate(fh, 1):
            if number <= header or not line.strip():
                continue
            try:
                values = [float(x) for x in line.split()]
            except ValueError:
                values = None
            ok = values is not None and len(values) >= need and (width is None or len(values) == width)
            if ok:
                ok = -90 <= values[lat_col - 1] <= 90 and -180 <= values[lon_col - 1] <= 360
            if not ok:
                bad += 1
                first_bad = first_bad or number
                continue
            times.append(values[t_col - 1])
    out = []
    if bad:
        out.append(Problem("error", cast.station, f"the navigation table {cast.nav} has {bad} row(s) that are not all-numeric or are out of range, the first at line {first_bad}"))
    if len(times) < 2:
        out.append(Problem("error", cast.station, f"the navigation table {cast.nav} needs at least two good fixes"))
        return out
    if f.get("time_base", 0) != 0:
        out.append(Problem("warning", cast.station, "navigation time coverage was not checked because nav time_base is not 0"))
        return out
    duration = (cast.end - cast.start).total_seconds()
    low, high = min(times), max(times)
    if low > 1 or high < duration - 1:
        out.append(Problem("error", cast.station,
                           f"navigation covers {low:.0f} to {high:.0f} s from time.start but the cast needs 0 to {duration:.0f} s"))
    elif high - low > duration + 4 * 3600:
        out.append(Problem("warning", cast.station,
                           f"the navigation table spans {(high - low) / 3600:.1f} h; keep it to the cast plus about an hour each side "
                           "(the magnetic declination uses the median position of the whole table)"))
    return out
```

- [ ] **Step 4: Run** `.venv312/bin/python -m pytest tests -q` → all pass.

- [ ] **Step 5: Commit**

```bash
git add src/ldeo_ix_octave/checks.py tests/fakes.py tests/test_checks.py
git commit -m "ldeo-ix: check the configuration and every input before anything runs"
```

---

### Task 6: Job file and the in-image entrypoint `ldeo-ix-run`

**Files:**
- Create: `src/ldeo_ix_octave/jobspec.py`, `src/ldeo_ix_octave/image_run.py`
- Test: `tests/test_jobspec.py`, `tests/test_image_run.py`

**Interfaces:**
- Consumes: `config.Cruise/Cast`, `config.time_vector`; `webapp.{config,paths,quick_convert,sadcp_convert,template_gen,validation}`, `webapp.models.{CastEntry,CruiseSession}`.
- Produces:
  - `jobspec.job_for(cruise, cast, from_step=1) -> dict` with keys `schema, cruise, station, from_step, fields, ctd, sadcp` (`fields` are `CastEntry` keyword arguments; `ctd` is `{"hex","xmlcon"}` or `{"cnv"}`; `sadcp` is `{"contour_dir"}`, `{"mat"}` or `None`; all paths relative to `/cruise`).
  - `image_run.JobError`; `image_run.prepare(job, data_root) -> str` (writes `set_cast_params.m`, creates `V7/` and `checkpoints/`, returns the text); `image_run.run_octave(station, from_step, data_root, log_path) -> int`; `image_run.main(argv=None) -> int` (0 ok, 1 Octave failed or no output, 2 job error). Writes `run-info.json` (`package_version, octave, upstream_repo, upstream_ref, patches`) and `run.log` into the data folder.

- [ ] **Step 1: Write the failing tests**

`tests/test_jobspec.py`:
```python
from pathlib import Path

from ldeo_ix_octave.config import parse_cruise
from ldeo_ix_octave.jobspec import job_for

DOC = {
    "cruise": "X", "root": "data",
    "defaults": {"ctd": {"header_lines": 0, "time_field": 1, "pressure_field": 2, "temperature_field": 3, "salinity_field": 4, "badvals": -9.99e-29},
                 "nav": {"time_field": 1, "lat_field": 2, "lon_field": 3, "header_lines": 0}},
    "casts": [{"station": 4, "name": "c4", "ladcp": {"down": "ladcp/d.000", "up": "ladcp/u.000"},
               "ctd": {"hex": "ctd/4.hex", "xmlcon": "ctd/4.XMLCON"}, "nav": "nav/4.tab",
               "sadcp": {"contour_dir": "codas/contour"},
               "time": {"start": "2026-06-17T01:10:00Z", "end": "2026-06-17T01:55:30.5Z"},
               "position": {"lat": -63.5, "lon": 141.2}, "extra": {"zbottom": 646, "ctdmaxlag": 300}}],
}


def test_the_job_carries_every_setting():
    cruise = parse_cruise(DOC, Path("/tmp"))
    job = job_for(cruise, cruise.casts[0], from_step=3)
    assert job["schema"] == 1 and job["from_step"] == 3 and job["station"] == 4 and job["cruise"] == "X"
    f = job["fields"]
    assert f["cast_name"] == "c4" and f["ladcp_station"] == 4 and f["ladcp_cast"] == 4
    assert (f["ladcpdo"], f["ladcpup"], f["nav"]) == ("ladcp/d.000", "ladcp/u.000", "nav/4.tab")
    assert f["time_start"] == [2026, 6, 17, 1, 10, 0] and f["time_end"][-1] == 30.5
    assert f["ctd_pressure_field"] == 2 and f["nav_lat_field"] == 2 and f["extra_params"] == {"zbottom": 646.0, "ctdmaxlag": 300}
    assert job["ctd"] == {"hex": "ctd/4.hex", "xmlcon": "ctd/4.XMLCON"}
    assert job["sadcp"] == {"contour_dir": "codas/contour"}
    assert "drot" not in f
```

`tests/test_image_run.py`:
```python
import json
from pathlib import Path

import pytest

pytest.importorskip("pydantic")
pytest.importorskip("scipy")

from webapp import config as web_config                       # noqa: E402

from ldeo_ix_octave import image_run                          # noqa: E402
from ldeo_ix_octave.config import parse_cruise                # noqa: E402
from ldeo_ix_octave.jobspec import job_for                    # noqa: E402
from test_jobspec import DOC                                  # noqa: E402


@pytest.fixture
def mounts(tmp_path, monkeypatch):
    root, data = tmp_path / "cruise", tmp_path / "data"
    (root / "ctd").mkdir(parents=True)
    (root / "ctd" / "4.cnv").write_text("x")
    data.mkdir()
    monkeypatch.setattr(web_config, "MOUNTS", {"data": data, "ladcp": root, "ctd": root, "sadcp": root, "nav": root, "codas": root})
    return root, data


def cnv_job(from_step=1, **cast_over):
    doc = json.loads(json.dumps(DOC))
    doc["casts"][0]["ctd"] = {"cnv": "ctd/4.cnv"}
    del doc["casts"][0]["sadcp"]
    doc["casts"][0].update(cast_over)
    cruise = parse_cruise(doc, Path("/tmp"))
    return job_for(cruise, cruise.casts[0], from_step)


def test_prepare_writes_set_cast_params_with_mount_paths_and_extras(mounts):
    root, data = mounts
    text = image_run.prepare(cnv_job(), data)
    assert text == (data / "set_cast_params.m").read_text()
    assert f"f.ladcpdo = '{root}/ladcp/d.000';" in text
    assert f"f.ctd = '{root}/ctd/4.cnv';" in text
    assert "p.time_start = [2026 6 17 1 10 0];" in text
    assert "p.zbottom = 646.0;" in text and "p.ctdmaxlag = 300;" in text
    assert "case 4" in text and "p.drot" not in text
    assert (data / "V7").is_dir() and (data / "checkpoints").is_dir()


def test_prepare_refuses_a_path_outside_the_mount(mounts):
    root, data = mounts
    job = cnv_job()
    job["ctd"] = {"cnv": "../../etc/passwd"}
    with pytest.raises(image_run.JobError):
        image_run.prepare(job, data)


def test_prepare_reports_missing_required_fields(mounts):
    root, data = mounts
    job = cnv_job()
    job["fields"]["ladcpdo"] = ""
    with pytest.raises(image_run.JobError, match="ladcpdo"):
        image_run.prepare(job, data)


def _write_job(data, job):
    (data / "job.json").write_text(json.dumps(job))
    return str(data / "job.json")


def test_main_runs_octave_and_writes_run_info(mounts, monkeypatch):
    root, data = mounts

    def fake_octave(station, from_step, data_root, log_path):
        assert (station, from_step) == (4, 1)
        (data_root / "V7" / "c4.mat").write_text("x")
        return 0

    monkeypatch.setattr(image_run, "run_octave", fake_octave)
    monkeypatch.setattr(image_run, "octave_version", lambda: "GNU Octave, version 9.2.0")
    assert image_run.main([_write_job(data, cnv_job())]) == 0
    info = json.loads((data / "run-info.json").read_text())
    assert info["octave"].endswith("9.2.0") and "package_version" in info and "patches" in info


def test_main_fails_when_octave_fails_or_writes_no_output(mounts, monkeypatch):
    root, data = mounts
    monkeypatch.setattr(image_run, "run_octave", lambda *a: 0)
    monkeypatch.setattr(image_run, "octave_version", lambda: "")
    assert image_run.main([_write_job(data, cnv_job())]) == 1          # exit 0 but no V7/c4.mat
    monkeypatch.setattr(image_run, "run_octave", lambda *a: 3)
    assert image_run.main([_write_job(data, cnv_job())]) == 1


def test_main_exit_2_for_a_bad_job(mounts, capsys):
    root, data = mounts
    job = cnv_job()
    job["ctd"] = {"cnv": "../x"}
    assert image_run.main([_write_job(data, job)]) == 2
    assert "error:" in capsys.readouterr().err
```

- [ ] **Step 2: Run to see it fail** — `.venv312/bin/python -m pytest tests/test_jobspec.py tests/test_image_run.py -q` → FAIL.

- [ ] **Step 3: Implement `src/ldeo_ix_octave/jobspec.py`**

```python
"""Host side: turn one Cast into the job.json the image reads. The schema is checked from both ends by tests/test_image_run.py."""
from ldeo_ix_octave.config import time_vector

SCHEMA = 1


def job_for(cruise, cast, from_step: int = 1) -> dict:
    fields = {
        "cast_name": cast.name,
        "ladcp_station": cast.station,
        "ladcp_cast": cast.station,
        "ladcpdo": cast.ladcp_down,
        "ladcpup": cast.ladcp_up,
        "nav": cast.nav,
        "lat": cast.lat,
        "lon": cast.lon,
        "time_start": time_vector(cast.start),
        "time_end": time_vector(cast.end),
        "extra_params": dict(cast.extra),
    }
    for key, value in cast.ctd_fields.items():
        fields[f"ctd_{key}"] = value
    for key, value in cast.nav_fields.items():
        fields[f"nav_{key}"] = value
    ctd = {"hex": cast.ctd_hex, "xmlcon": cast.ctd_xmlcon} if cast.ctd_hex else {"cnv": cast.ctd_cnv}
    if cast.sadcp_contour_dir:
        sadcp = {"contour_dir": cast.sadcp_contour_dir}
    elif cast.sadcp_mat:
        sadcp = {"mat": cast.sadcp_mat}
    else:
        sadcp = None
    return {"schema": SCHEMA, "cruise": cruise.cruise, "station": cast.station, "from_step": from_step,
            "fields": fields, "ctd": ctd, "sadcp": sadcp}
```

- [ ] **Step 4: Implement `src/ldeo_ix_octave/image_run.py`**

```python
"""Runs INSIDE the image: one cast from one job.json. Standard library plus the webapp modules. No HTTP, no PyYAML.

Exit codes: 0 processed, 1 Octave failed or wrote no output, 2 the job is wrong (nothing was run).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from ldeo_ix_octave import __version__


class JobError(Exception):
    pass


def prepare(job: dict, data_root: Path) -> str:
    from webapp import config, paths, quick_convert, sadcp_convert, template_gen, validation
    from webapp.models import CastEntry, CruiseSession

    data_root = Path(data_root)

    def within(mount, relative):
        try:
            return paths.resolve_within(config.MOUNTS[mount], relative)
        except paths.PathOutsideMountError as exc:
            raise JobError(str(exc)) from exc

    fields = dict(job["fields"])
    try:
        ctd = job["ctd"]
        if "hex" in ctd:
            fields["ctd"] = quick_convert.convert(within("ctd", ctd["hex"]), within("ctd", ctd["xmlcon"]), data_root)
        else:
            fields["ctd"] = str(within("ctd", ctd["cnv"]))
        sadcp = job.get("sadcp")
        if sadcp and "contour_dir" in sadcp:
            fields["sadcp"] = sadcp_convert.convert(within("codas", sadcp["contour_dir"]), data_root)
        elif sadcp:
            fields["sadcp"] = str(within("sadcp", sadcp["mat"]))
    except (quick_convert.QuickConvertError, sadcp_convert.SadcpConvertError) as exc:
        raise JobError(str(exc)) from exc

    cast = CastEntry(**fields)
    cast.checkpoints_file = f"checkpoints/{cast.cast_name}"
    cast.res_file = f"V7/{cast.cast_name}"
    session = CruiseSession(cruise_id=job["cruise"], casts=[cast])
    result = validation.validate_session(session)
    if not result.is_valid:
        raise JobError("; ".join(m for messages in result.errors.values() for m in messages))
    # file existence was checked on the host by `ldeo-ix check`; the web form's warnings do not apply here

    text = template_gen.render_set_cast_params(session)
    (data_root / "set_cast_params.m").write_text(text, encoding="utf-8")
    for relative in (cast.res_file, cast.checkpoints_file):
        (data_root / relative).parent.mkdir(parents=True, exist_ok=True)
    return text


def run_octave(station, from_step, data_root, log_path) -> int:
    command = ["octave-cli", "--no-gui", "--eval", f"process_cast({int(station)},{int(from_step)},0)"]
    with open(log_path, "w", encoding="utf-8", errors="replace") as log:
        proc = subprocess.Popen(command, cwd=data_root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        for line in proc.stdout:
            sys.stdout.write(line)
            log.write(line)
        return proc.wait()


def octave_version() -> str:
    try:
        out = subprocess.run(["octave-cli", "--version"], capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.splitlines()[0] if out else ""


def _patches() -> list:
    path = Path(os.environ.get("LDEO_IX_PATCH_LIST", "/opt/patches/series"))
    try:
        return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError:
        return []


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: ldeo-ix-run /data/job.json", file=sys.stderr)
        return 2
    from webapp import config

    data_root = config.MOUNTS["data"]
    try:
        job = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
        prepare(job, data_root)
    except (OSError, ValueError, KeyError, JobError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:                                  # a pydantic or conversion error is still a job error
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    info = {"package_version": __version__, "octave": octave_version(),
            "upstream_repo": os.environ.get("LDEO_IX_UPSTREAM_REPO", ""),
            "upstream_ref": os.environ.get("LDEO_IX_UPSTREAM_REF", ""), "patches": _patches()}
    (data_root / "run-info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")

    code = run_octave(job["station"], job["from_step"], data_root, data_root / "run.log")
    output = data_root / "V7" / f"{job['fields']['cast_name']}.mat"
    if code == 0 and not output.is_file():
        print(f"error: process_cast finished but {output} was not written; see run.log", file=sys.stderr)
        return 1
    return 0 if code == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 5: Run** `.venv312/bin/python -m pytest tests -q` → all pass. (`test_image_run.py` is skipped on an interpreter without the webapp requirements: it must run in `.venv312`.)

- [ ] **Step 6: Commit**

```bash
git add src/ldeo_ix_octave/jobspec.py src/ldeo_ix_octave/image_run.py tests/test_jobspec.py tests/test_image_run.py
git commit -m "ldeo-ix: job file and the in-image ldeo-ix-run entrypoint (no HTTP, no jq or curl)"
```

---

### Task 7: Docker wrapper, provenance record, runner

**Files:**
- Create: `src/ldeo_ix_octave/docker.py`, `src/ldeo_ix_octave/provenance.py`, `src/ldeo_ix_octave/runner.py`
- Test: `tests/test_docker_argv.py`, `tests/test_provenance.py`, `tests/test_runner.py`

**Interfaces:**
- Consumes: `jobspec.job_for`, `config`, `tests/fakes.FakeDocker`.
- Produces:
  - `docker.DEFAULT_TAG = "ldeo-ix-octave:ix15"`, `docker.MOUNT_ENV`, `docker.run_argv(exe, tag, root, results, uid, gid) -> list[str]`, `docker.form_argv(exe, tag, root, work, port, uid, gid) -> list[str]`, `docker.Docker(exe="docker")` with `available() -> str | None`, `has_image(tag) -> bool`, `image_id(tag) -> str`, `image_labels(tag) -> dict`, `run_cast(tag, root, results) -> int`, `call(argv) -> int`.
  - `provenance.sha256_file(path) -> str`; `provenance.input_paths(cast) -> list[str]`; `provenance.build_record(cruise, cast, results, started, ended, exit_code, image, from_step) -> dict`; `provenance.write_record(results, record) -> Path` (`results/provenance.json`).
  - `runner.CastResult(name, station, exit_code, seconds, results)`; `runner.run_cast(cruise, cast, docker, tag, from_step=1) -> CastResult`; `runner.run_cruise(cruise, docker, tag, stations=None, from_step=1, out=print) -> tuple[int, list[CastResult]]`.

- [ ] **Step 1: Write the failing tests**

`tests/test_docker_argv.py`:
```python
from pathlib import Path

from ldeo_ix_octave import docker


def test_the_run_argv_runs_as_the_user_with_a_read_only_cruise_and_a_writable_data_folder():
    argv = docker.run_argv("docker", "img:ix15", Path("/d/cruise"), Path("/d/cruise/results/c4"), 1000, 1001)
    assert argv[:2] == ["docker", "run"] and "--rm" in argv
    assert argv[argv.index("--user") + 1] == "1000:1001"
    assert "/d/cruise:/cruise:ro" in argv and "/d/cruise/results/c4:/data" in argv
    for var in docker.MOUNT_ENV:
        assert f"{var}=/cruise" in argv
    assert argv[-3:] == ["img:ix15", "ldeo-ix-run", "/data/job.json"]
    assert "HOME=/tmp" in argv


def test_the_form_argv_binds_to_localhost_only():
    argv = docker.form_argv("docker", "img", Path("/d/c"), Path("/d/c/form_work"), 8080, 1000, 1000)
    assert "127.0.0.1:8080:8080" in argv and argv[-1] == "img" and "/d/c/form_work:/data" in argv


def test_available_reports_a_missing_command():
    assert "not found" in docker.Docker(exe="definitely-not-docker-xyz").available()
```

`tests/test_provenance.py`:
```python
import datetime as dt
import hashlib
import json
from pathlib import Path

from ldeo_ix_octave import provenance
from ldeo_ix_octave.config import parse_cruise
from test_jobspec import DOC


def cruise():
    return parse_cruise(DOC, Path("/tmp"))


def test_sha256_matches_hashlib(tmp_path):
    f = tmp_path / "a"
    f.write_bytes(b"abc" * 1000)
    assert provenance.sha256_file(f) == hashlib.sha256(b"abc" * 1000).hexdigest()


def test_input_paths_list_every_file_the_cast_reads():
    cast = cruise().casts[0]
    assert provenance.input_paths(cast) == [
        "ladcp/d.000", "ladcp/u.000", "ctd/4.hex", "ctd/4.XMLCON", "nav/4.tab",
        "codas/contour/contour_xy.mat", "codas/contour/contour_uv.mat"]


def test_the_record_says_what_made_the_profile(tmp_path):
    c = cruise()
    cast = c.casts[0]
    root = tmp_path / "root"
    results = root / "results" / "c4"
    results.mkdir(parents=True)
    object.__setattr__(c, "root", root)
    (root / "ladcp").mkdir()
    (root / "ladcp" / "d.000").write_bytes(b"down")
    (results / "set_cast_params.m").write_text("p.x = 1;\n")
    (results / "run-info.json").write_text(json.dumps({"package_version": "0.1.0", "octave": "GNU Octave, version 9.2.0",
                                                       "upstream_repo": "https://example/ldeo", "upstream_ref": "ecfda32", "patches": ["replace a"]}))
    t0 = dt.datetime(2026, 12, 1, 1, 0, tzinfo=dt.timezone.utc)
    rec = provenance.build_record(c, cast, results, t0, t0 + dt.timedelta(seconds=90), 0, {"tag": "img:ix15", "id": "sha256:abc"}, 1)
    assert rec["cast"] == "c4" and rec["exit_code"] == 0 and rec["from_step"] == 1
    assert rec["image"] == {"tag": "img:ix15", "id": "sha256:abc"}
    assert rec["upstream"] == {"repo": "https://example/ldeo", "ref": "ecfda32"} and rec["patches"] == ["replace a"]
    assert rec["octave"].endswith("9.2.0") and rec["set_cast_params"]["text"] == "p.x = 1;\n"
    assert rec["inputs"]["ladcp/d.000"] == hashlib.sha256(b"down").hexdigest()
    assert rec["inputs"]["ladcp/u.000"] is None                      # a missing input is recorded, not hidden
    assert rec["started"] == "2026-12-01T01:00:00Z" and rec["seconds"] == 90
    path = provenance.write_record(results, rec)
    assert path.name == "provenance.json" and json.loads(path.read_text())["cast"] == "c4"
```

`tests/test_runner.py`:
```python
import json
from pathlib import Path

from fakes import FakeDocker
from ldeo_ix_octave import runner
from ldeo_ix_octave.config import parse_cruise
from test_jobspec import DOC


def two_cast_cruise(tmp_path):
    import copy
    doc = copy.deepcopy(DOC)
    second = copy.deepcopy(doc["casts"][0])
    second.update({"station": 5, "name": "c5"})
    doc["casts"].append(second)
    return parse_cruise(doc, tmp_path)


def test_each_cast_gets_a_job_and_a_provenance_record(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    fake = FakeDocker()
    code, results = runner.run_cruise(cruise, fake, "img", out=lambda *_: None)
    assert code == 0 and fake.runs == ["c4", "c5"]
    for name in ("c4", "c5"):
        folder = cruise.root / "results" / name
        assert json.loads((folder / "job.json").read_text())["fields"]["cast_name"] == name
        rec = json.loads((folder / "provenance.json").read_text())
        assert rec["exit_code"] == 0 and rec["image"]["id"] == "sha256:feedface"


def test_a_failed_cast_does_not_stop_the_others_and_the_exit_code_is_1(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    fake = FakeDocker(exit_codes={"c4": 1})
    code, results = runner.run_cruise(cruise, fake, "img", out=lambda *_: None)
    assert code == 1 and fake.runs == ["c4", "c5"]
    assert [r.exit_code for r in results] == [1, 0]
    assert json.loads((cruise.root / "results" / "c4" / "provenance.json").read_text())["exit_code"] == 1


def test_only_selected_casts_run_and_from_step_reaches_the_job(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    fake = FakeDocker()
    runner.run_cruise(cruise, fake, "img", stations=[5], from_step=7, out=lambda *_: None)
    assert fake.runs == ["c5"]
    assert json.loads((cruise.root / "results" / "c5" / "job.json").read_text())["from_step"] == 7
```

- [ ] **Step 2: Run to see it fail** — `.venv312/bin/python -m pytest tests -q` → FAIL on the three new files.

- [ ] **Step 3: Implement `src/ldeo_ix_octave/docker.py`**

```python
"""The only module that talks to the docker command."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

DEFAULT_TAG = "ldeo-ix-octave:ix15"
MOUNT_ENV = ("LDEO_LADCP_DIR", "LDEO_CTD_DIR", "LDEO_SADCP_DIR", "LDEO_NAV_DIR", "LDEO_CODAS_DIR")


def _common(exe, root, data, uid, gid):
    argv = [exe, "run", "--rm", "--user", f"{uid}:{gid}", "-e", "HOME=/tmp",
            "-v", f"{Path(root)}:/cruise:ro", "-v", f"{Path(data)}:/data"]
    for var in MOUNT_ENV:
        argv += ["-e", f"{var}=/cruise"]
    return argv


def run_argv(exe, tag, root, results, uid, gid) -> list:
    return _common(exe, root, results, uid, gid) + [tag, "ldeo-ix-run", "/data/job.json"]


def form_argv(exe, tag, root, work, port, uid, gid) -> list:
    argv = _common(exe, root, work, uid, gid)
    return argv[:3] + ["-p", f"127.0.0.1:{port}:8080"] + argv[3:] + [tag]


class Docker:
    def __init__(self, exe="docker"):
        self.exe = exe

    def available(self):
        if shutil.which(self.exe) is None:
            return f"the {self.exe!r} command was not found; install Docker"
        done = subprocess.run([self.exe, "version", "--format", "{{.Server.Version}}"], capture_output=True, text=True)
        if done.returncode != 0:
            lines = done.stderr.strip().splitlines()
            return "Docker is installed but not answering: " + (lines[-1] if lines else "no message")
        return None

    def has_image(self, tag) -> bool:
        return subprocess.run([self.exe, "image", "inspect", tag], capture_output=True).returncode == 0

    def image_id(self, tag) -> str:
        done = subprocess.run([self.exe, "image", "inspect", "--format", "{{.Id}}", tag], capture_output=True, text=True)
        return done.stdout.strip() if done.returncode == 0 else ""

    def image_labels(self, tag) -> dict:
        done = subprocess.run([self.exe, "image", "inspect", "--format", "{{json .Config.Labels}}", tag], capture_output=True, text=True)
        try:
            return json.loads(done.stdout) or {} if done.returncode == 0 else {}
        except ValueError:
            return {}

    def run_cast(self, tag, root, results) -> int:
        import os
        return self.call(run_argv(self.exe, tag, root, results, os.getuid(), os.getgid()))

    def call(self, argv) -> int:
        return subprocess.call(argv)
```

- [ ] **Step 4: Implement `src/ldeo_ix_octave/provenance.py`**

```python
"""The record of what code and inputs made each profile."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ldeo_ix_octave import __version__

SCHEMA = 1


def sha256_file(path, chunk=1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def input_paths(cast) -> list:
    paths = [cast.ladcp_down]
    if cast.ladcp_up:
        paths.append(cast.ladcp_up)
    if cast.ctd_hex:
        paths += [cast.ctd_hex, cast.ctd_xmlcon]
    if cast.ctd_cnv:
        paths.append(cast.ctd_cnv)
    paths.append(cast.nav)
    if cast.sadcp_mat:
        paths.append(cast.sadcp_mat)
    if cast.sadcp_contour_dir:
        paths += [f"{cast.sadcp_contour_dir}/contour_xy.mat", f"{cast.sadcp_contour_dir}/contour_uv.mat"]
    return paths


def _read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _iso(when):
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def build_record(cruise, cast, results, started, ended, exit_code, image, from_step) -> dict:
    results = Path(results)
    info = _read_json(results / "run-info.json")
    params = results / "set_cast_params.m"
    inputs = {}
    for rel in input_paths(cast):
        path = Path(cruise.root) / rel
        inputs[rel] = sha256_file(path) if path.is_file() else None
    record = {
        "schema": SCHEMA,
        "cruise": cruise.cruise,
        "cast": cast.name,
        "station": cast.station,
        "package_version": __version__,
        "image": {"tag": image.get("tag", ""), "id": image.get("id", "")},
        "upstream": {"repo": info.get("upstream_repo", ""), "ref": info.get("upstream_ref", "")},
        "patches": info.get("patches", []),
        "octave": info.get("octave", ""),
        "in_image_package_version": info.get("package_version", ""),
        "from_step": from_step,
        "exit_code": exit_code,
        "started": _iso(started),
        "ended": _iso(ended),
        "seconds": int(round((ended - started).total_seconds())),
        "inputs": inputs,
    }
    if params.is_file():
        text = params.read_text(encoding="utf-8")
        record["set_cast_params"] = {"sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "text": text}
    return record


def write_record(results, record) -> Path:
    path = Path(results) / "provenance.json"
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return path
```

- [ ] **Step 5: Implement `src/ldeo_ix_octave/runner.py`**

```python
"""One container per cast, in order. A failed cast does not stop the others."""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path

from ldeo_ix_octave import jobspec, provenance


@dataclass(frozen=True)
class CastResult:
    name: str
    station: int
    exit_code: int
    seconds: int
    results: Path


def run_cast(cruise, cast, docker, tag, from_step=1) -> CastResult:
    results = Path(cruise.root) / "results" / cast.name
    results.mkdir(parents=True, exist_ok=True)
    (results / "job.json").write_text(json.dumps(jobspec.job_for(cruise, cast, from_step), indent=2) + "\n", encoding="utf-8")
    started = dt.datetime.now(dt.timezone.utc)
    code = docker.run_cast(tag, cruise.root, results)
    ended = dt.datetime.now(dt.timezone.utc)
    image = {"tag": tag, "id": docker.image_id(tag)}
    record = provenance.build_record(cruise, cast, results, started, ended, code, image, from_step)
    provenance.write_record(results, record)
    return CastResult(cast.name, cast.station, code, record["seconds"], results)


def run_cruise(cruise, docker, tag, stations=None, from_step=1, out=print):
    done = []
    for cast in cruise.select(stations):
        out(f"== cast {cast.station} ({cast.name}) ==")
        result = run_cast(cruise, cast, docker, tag, from_step)
        done.append(result)
        out(f"-- cast {cast.station}: {'ok' if result.exit_code == 0 else f'FAILED (exit {result.exit_code}); see {result.results}/run.log'} in {result.seconds} s")
    failed = [r for r in done if r.exit_code != 0]
    out(f"{len(done) - len(failed)} of {len(done)} cast(s) processed" + (f"; failed: {', '.join(str(r.station) for r in failed)}" if failed else ""))
    return (1 if failed else 0), done
```

- [ ] **Step 6: Run** `.venv312/bin/python -m pytest tests -q` → all pass.

- [ ] **Step 7: Commit**

```bash
git add src/ldeo_ix_octave/docker.py src/ldeo_ix_octave/provenance.py src/ldeo_ix_octave/runner.py tests/test_docker_argv.py tests/test_provenance.py tests/test_runner.py
git commit -m "ldeo-ix: docker wrapper, provenance record per cast, one container per cast as the calling user"
```

---

### Task 8: Patch series for the IX_15 baseline

**Files:**
- Create: `scripts/make_patches.py`, `src/ldeo_ix_octave/stage.py`, `patches/ix15/series`, `patches/ix15/files/**`, `patches/ix15/diffs/**`
- Test: `tests/test_stage.py`

**Interfaces:**
- Produces: `stage.apply_series(upstream_dir: Path, series_dir: Path) -> list[str]` (modifies `upstream_dir` in place; raises `BuildError` naming the file when a base hash differs or a file is missing; returns the series lines); `stage.series_lines(series_dir) -> list[str]`. Series line format: `<op>\t<path>\t<base sha256 or ->\t<new sha256 or ->` with `op` in `replace|add|delete`.

- [ ] **Step 1: Write the failing tests**

`tests/test_stage.py`:
```python
import hashlib
import subprocess
from pathlib import Path

import pytest

from ldeo_ix_octave import stage
from ldeo_ix_octave.errors import BuildError


def h(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make(tmp_path, base=b"old\n"):
    up, series = tmp_path / "up", tmp_path / "series"
    (up / "sub").mkdir(parents=True)
    (up / "sub" / "a.m").write_bytes(base)
    (up / "gone.txt").write_bytes(b"bye")
    (series / "files" / "sub").mkdir(parents=True)
    (series / "files" / "sub" / "a.m").write_bytes(b"new\r\n")
    (series / "files" / "added.m").write_bytes(b"fresh")
    (series / "series").write_text("\n".join([
        f"replace\tsub/a.m\t{h(b'old' + chr(10).encode())}\t{h(b'new' + chr(13).encode() + chr(10).encode())}",
        f"add\tadded.m\t-\t{h(b'fresh')}",
        f"delete\tgone.txt\t{h(b'bye')}\t-",
    ]) + "\n")
    return up, series


def test_the_series_turns_upstream_into_the_patched_tree_byte_for_byte(tmp_path):
    up, series = make(tmp_path)
    lines = stage.apply_series(up, series)
    assert (up / "sub" / "a.m").read_bytes() == b"new\r\n" and (up / "added.m").read_bytes() == b"fresh"
    assert not (up / "gone.txt").exists() and len(lines) == 3


def test_a_ref_whose_file_differs_is_refused_and_nothing_is_changed(tmp_path):
    up, series = make(tmp_path, base=b"a different upstream\n")
    with pytest.raises(BuildError, match="sub/a.m"):
        stage.apply_series(up, series)
    assert (up / "sub" / "a.m").read_bytes() == b"a different upstream\n" and (up / "gone.txt").exists()


def test_a_missing_upstream_file_is_refused(tmp_path):
    up, series = make(tmp_path)
    (up / "gone.txt").unlink()
    with pytest.raises(BuildError, match="gone.txt"):
        stage.apply_series(up, series)


@pytest.mark.network
def test_upstream_ix15_plus_the_series_equals_ldeo_ix(tmp_path):
    repo = Path(__file__).resolve().parents[1]
    up = tmp_path / "up"
    subprocess.run(["git", "clone", "--quiet", "https://github.com/athurnherr/LDEO_IX", str(up)], check=True)
    subprocess.run(["git", "-C", str(up), "checkout", "--quiet", "ecfda32c8760d017cb17803db884d62f965c07ac"], check=True)
    subprocess.run(["rm", "-rf", str(up / ".git")], check=True)
    stage.apply_series(up, repo / "patches" / "ix15")
    done = subprocess.run(["diff", "-r", str(up), str(repo / "ldeo_ix")], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[:2000]
```

- [ ] **Step 2: Run to see it fail** — `.venv312/bin/python -m pytest tests/test_stage.py -q` → FAIL (no `stage`).

- [ ] **Step 3: Implement `src/ldeo_ix_octave/stage.py`**

```python
"""Turn an upstream LDEO_IX checkout into ldeo_ix/ by a hash-guarded series of whole-file replacements.

Whole files, not diffs: exact bytes (line endings included), and a hash of the upstream file we expect, so a ref the
series was not made for fails loudly instead of being built partly patched.
"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from ldeo_ix_octave.errors import BuildError


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def series_lines(series_dir) -> list:
    text = (Path(series_dir) / "series").read_text(encoding="utf-8")
    return [line for line in text.splitlines() if line.strip()]


def apply_series(upstream_dir, series_dir) -> list:
    upstream_dir, series_dir = Path(upstream_dir), Path(series_dir)
    lines = series_lines(series_dir)
    steps = []
    problems = []
    for line in lines:
        op, rel, base, new = line.split("\t")
        target = upstream_dir / rel
        if op in ("replace", "delete"):
            if not target.is_file():
                problems.append(f"{rel}: not in this upstream version")
            elif _sha(target) != base:
                problems.append(f"{rel}: differs from the version the patches were made for")
        elif op == "add" and target.exists():
            problems.append(f"{rel}: already exists upstream")
        if op in ("replace", "add") and not (series_dir / "files" / rel).is_file():
            problems.append(f"{rel}: the replacement file is missing from the series")
        steps.append((op, rel, new))
    if problems:
        raise BuildError("the patches do not apply to this upstream version: " + "; ".join(problems))
    for op, rel, new in steps:
        target = upstream_dir / rel
        if op == "delete":
            target.unlink()
        else:
            source = series_dir / "files" / rel
            if _sha(source) != new:
                raise BuildError(f"{rel}: the replacement file does not match its recorded hash")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    return lines
```

- [ ] **Step 4: Run the offline tests** — `.venv312/bin/python -m pytest tests/test_stage.py -q` → 3 passed, 1 deselected.

- [ ] **Step 5: Write `scripts/make_patches.py`**

```python
#!/usr/bin/env python3
"""Make patches/<series>/ from an upstream checkout and ldeo_ix/.

Usage: python3 scripts/make_patches.py UPSTREAM_DIR SERIES
UPSTREAM_DIR is a clone of github.com/athurnherr/LDEO_IX at the ref the series is for (its .git folder is ignored).
Writes patches/<series>/series, files/ (the replacement and added files) and diffs/ (unified diffs, for people to read).
"""
import difflib
import hashlib
import shutil
import sys
from pathlib import Path


def tree(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): p for p in sorted(root.rglob("*"))
            if p.is_file() and ".git" not in p.relative_to(root).parts}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(upstream: str, series: str, mine: str = "ldeo_ix", out: str = "patches") -> None:
    a, b = tree(Path(upstream)), tree(Path(mine))
    base = Path(out) / series
    if base.exists():
        shutil.rmtree(base)
    (base / "files").mkdir(parents=True)
    (base / "diffs").mkdir()
    lines = []
    for rel in sorted(set(a) | set(b)):
        pa, pb = a.get(rel), b.get(rel)
        if pa and pb and pa.read_bytes() == pb.read_bytes():
            continue
        if pb:
            (base / "files" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pb, base / "files" / rel)
        op = "replace" if pa and pb else "add" if pb else "delete"
        lines.append(f"{op}\t{rel}\t{sha(pa) if pa else '-'}\t{sha(pb) if pb else '-'}")
        try:
            old = pa.read_text(encoding="utf-8").splitlines(keepends=True) if pa else []
            new = pb.read_text(encoding="utf-8").splitlines(keepends=True) if pb else []
            diff = "".join(difflib.unified_diff(old, new, f"a/{rel}" if pa else "/dev/null", f"b/{rel}" if pb else "/dev/null"))
        except UnicodeDecodeError:
            diff = f"binary or non-UTF-8 file {op}d\n"
        target = base / "diffs" / (rel + ".diff")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(diff, encoding="utf-8")
    (base / "series").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(lines)} file(s) differ from upstream; wrote {base}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
```

- [ ] **Step 6: Generate the IX_15 series and compare it with `CHANGES.md`**

```bash
git clone --quiet https://github.com/athurnherr/LDEO_IX "$TMPDIR/ldeo_up"   # TMPDIR: the session scratchpad
git -C "$TMPDIR/ldeo_up" checkout --quiet ecfda32c8760d017cb17803db884d62f965c07ac
python3 scripts/make_patches.py "$TMPDIR/ldeo_up" ix15
cut -f1,2 patches/ix15/series
```
Expected: the `replace` lines are the six files of the `CHANGES.md` table (`getinv.m`, `plotraw.m`, `end_processing_step.m`, `loadnav.m`, `loadrdi.m`, `magdev.m`) and nothing else except `delete` lines for any Mercurial metadata (`.hgignore`, `.hgtags`) if the clone has them. If another file appears, stop: either `CHANGES.md` is incomplete (fix it) or `ldeo_ix/` was changed without a record (ask Peter).

- [ ] **Step 7: Run the network invariant**

Run: `.venv312/bin/python -m pytest tests/test_stage.py -m network -q`
Expected: 1 passed (upstream@ecfda32 plus the series equals `ldeo_ix/`, byte for byte).

- [ ] **Step 8: Commit**

```bash
git add scripts/make_patches.py src/ldeo_ix_octave/stage.py tests/test_stage.py patches
git commit -m "Patch series for the IX_15 baseline: hash-guarded whole-file replacements that rebuild ldeo_ix/ from upstream"
```

---

### Task 9: Image changes and `ldeo-ix build`

**Files:**
- Create: `image.yaml`, `src/ldeo_ix_octave/build.py`
- Modify: `Dockerfile`, `.dockerignore`
- Test: `tests/test_build.py`

**Interfaces:**
- Consumes: `stage.apply_series`, `errors.BuildError/ConfigError`.
- Produces: `build.ImageSettings(series, repo, ref)` with `.tag` (`ldeo-ix-octave:<series>`); `build.load_image_settings(context) -> ImageSettings`; `build.find_context(explicit=None) -> Path`; `build.build_argv(exe, context, tag, settings) -> list[str]`; `build.stage_context(context, settings, workdir, runner=subprocess.run) -> Path` (a copy of the context whose `ldeo_ix/` is a freshly patched upstream at `settings.ref`).

- [ ] **Step 1: Write the failing tests**

`tests/test_build.py`:
```python
from pathlib import Path

import pytest

from ldeo_ix_octave import build
from ldeo_ix_octave.errors import BuildError


def ctx(tmp_path, image_yaml=None):
    c = tmp_path / "ctx"
    (c / "ldeo_ix").mkdir(parents=True)
    (c / "Dockerfile").write_text("FROM x\n")
    (c / "image.yaml").write_text(image_yaml or "series: ix15\nupstream:\n  repo: https://example/ldeo\n  ref: abc123\n")
    return c


def test_settings_come_from_image_yaml(tmp_path):
    s = build.load_image_settings(ctx(tmp_path))
    assert (s.series, s.repo, s.ref, s.tag) == ("ix15", "https://example/ldeo", "abc123", "ldeo-ix-octave:ix15")


def test_a_bad_image_yaml_is_refused(tmp_path):
    with pytest.raises(BuildError):
        build.load_image_settings(ctx(tmp_path, "series: ix15\n"))


def test_the_build_argv_passes_the_upstream_as_build_args(tmp_path):
    c = ctx(tmp_path)
    s = build.load_image_settings(c)
    argv = build.build_argv("docker", c, s.tag, s)
    assert argv[:2] == ["docker", "build"] and argv[argv.index("-t") + 1] == "ldeo-ix-octave:ix15"
    assert "LDEO_IX_UPSTREAM_REF=abc123" in argv and "LDEO_IX_SERIES=ix15" in argv and argv[-1] == str(c)


def test_find_context_refuses_a_folder_that_is_not_the_repository(tmp_path):
    with pytest.raises(BuildError, match="clone"):
        build.find_context(tmp_path)
    assert build.find_context(ctx(tmp_path)) == tmp_path / "ctx"


def test_the_repository_itself_is_a_valid_context():
    assert (build.find_context() / "Dockerfile").is_file()
```

- [ ] **Step 2: Run to see it fail** — FAIL (no `build`).

- [ ] **Step 3: Implement `image.yaml` and `src/ldeo_ix_octave/build.py`**

`image.yaml`:
```yaml
# The upstream LDEO_IX the image is built from, and the patch series (patches/<series>/) that makes it run under Octave.
series: ix15
upstream:
  repo: https://github.com/athurnherr/LDEO_IX
  ref: ecfda32c8760d017cb17803db884d62f965c07ac
```

`src/ldeo_ix_octave/build.py`:
```python
"""Find the repository clone, read image.yaml, and build the image."""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import yaml

from ldeo_ix_octave import stage
from ldeo_ix_octave.errors import BuildError

_SKIP = shutil.ignore_patterns(".git", ".venv*", "test_data", "nuyina_data", "results", "__pycache__", "*.egg-info", ".pytest_cache", ".superpowers")


@dataclass(frozen=True)
class ImageSettings:
    series: str
    repo: str
    ref: str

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


def build_argv(exe, context, tag, settings) -> list:
    return [exe, "build", "-t", tag,
            "--build-arg", f"LDEO_IX_UPSTREAM_REPO={settings.repo}",
            "--build-arg", f"LDEO_IX_UPSTREAM_REF={settings.ref}",
            "--build-arg", f"LDEO_IX_SERIES={settings.series}",
            str(context)]


def stage_context(context, settings, workdir, runner=subprocess.run) -> Path:
    """Copy the context and replace ldeo_ix/ with upstream at settings.ref plus the patch series; refuse if it does not apply."""
    context, workdir = Path(context), Path(workdir)
    staged = workdir / "context"
    shutil.copytree(context, staged, ignore=_SKIP)
    shutil.rmtree(staged / "ldeo_ix")
    clone = workdir / "upstream"
    for argv in (["git", "clone", "--quiet", settings.repo, str(clone)], ["git", "-C", str(clone), "checkout", "--quiet", settings.ref]):
        if runner(argv, capture_output=True, text=True).returncode != 0:
            raise BuildError(f"could not fetch {settings.repo} at {settings.ref}")
    shutil.rmtree(clone / ".git")
    series_dir = context / "patches" / settings.series
    if not (series_dir / "series").is_file():
        raise BuildError(f"there is no patch series for {settings.series!r} (patches/{settings.series}/series)")
    stage.apply_series(clone, series_dir)
    shutil.move(str(clone), str(staged / "ldeo_ix"))
    return staged
```

- [ ] **Step 4: Modify `Dockerfile` and `.dockerignore`**

In `Dockerfile`, after the `COPY magdec/magdec.py ...` / `RUN chmod +x /usr/local/bin/magdec` lines and before `EXPOSE 8080`, insert:
```dockerfile
# ldeo-ix command support: the upstream this image was built from, the patch list, and the in-image entrypoint.
ARG LDEO_IX_UPSTREAM_REPO=https://github.com/athurnherr/LDEO_IX
ARG LDEO_IX_UPSTREAM_REF=ecfda32c8760d017cb17803db884d62f965c07ac
ARG LDEO_IX_SERIES=ix15
ENV LDEO_IX_UPSTREAM_REPO=${LDEO_IX_UPSTREAM_REPO} \
    LDEO_IX_UPSTREAM_REF=${LDEO_IX_UPSTREAM_REF} \
    LDEO_IX_SERIES=${LDEO_IX_SERIES}
LABEL ldeo-ix.upstream.repo=${LDEO_IX_UPSTREAM_REPO} \
      ldeo-ix.upstream.ref=${LDEO_IX_UPSTREAM_REF} \
      ldeo-ix.series=${LDEO_IX_SERIES}
COPY src/ldeo_ix_octave/ /opt/ldeo_ix_octave/
COPY patches/${LDEO_IX_SERIES}/series /opt/patches/series
RUN printf '#!/bin/sh\nexec python3 -m ldeo_ix_octave.image_run "$@"\n' > /usr/local/bin/ldeo-ix-run \
    && chmod +x /usr/local/bin/ldeo-ix-run
```
Append to `.dockerignore`: `test_data/`, `nuyina_data/`, `.venv*/`, `results/`, `**/__pycache__/`, `.pytest_cache/`, `.superpowers/`, `*.egg-info/`, `docs/`.
(The build context must stay small: `nuyina_data/` alone is 91 GB.)

- [ ] **Step 5: Wire `build` into the CLI**

In `src/ldeo_ix_octave/cli.py` add imports `import subprocess, tempfile` and `from ldeo_ix_octave import build as build_mod`, `from ldeo_ix_octave.docker import Docker`, `from ldeo_ix_octave.errors import BuildError, ConfigError`, and replace `main` and `_parser` with:
```python
def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ldeo-ix", description="Process LADCP casts with LDEO_IX under Octave in Docker.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("version", help="print the package version and, if present, the image")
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
```

- [ ] **Step 6: Run the unit tests** — `.venv312/bin/python -m pytest tests -q` → all pass.

- [ ] **Step 7: Build the image and prove the entrypoint exists** (Docker needed; takes minutes the first time)

```bash
.venv312/bin/ldeo-ix build
docker run --rm ldeo-ix-octave:ix15 ldeo-ix-run
docker image inspect --format '{{json .Config.Labels}}' ldeo-ix-octave:ix15
docker run --rm ldeo-ix-octave:ix15 cat /opt/patches/series | cut -f1,2
```
Expected: the build ends `naming to docker.io/library/ldeo-ix-octave:ix15`; `ldeo-ix-run` with no argument prints `usage: ldeo-ix-run /data/job.json` (exit 2); labels show `ldeo-ix.upstream.ref` `ecfda32c…` and `ldeo-ix.series` `ix15`; the series lists the six patched files.

- [ ] **Step 8: Prove `--upstream-ref` works for the baseline** (network)

Run: `.venv312/bin/ldeo-ix build --upstream-ref ecfda32c8760d017cb17803db884d62f965c07ac --tag ldeo-ix-octave:ix15-staged`
Expected: builds. Then `docker run --rm ldeo-ix-octave:ix15 sh -c 'cd /opt/ldeo_ix && sha256sum *.m | sha256sum'` and the same for `ldeo-ix-octave:ix15-staged` print identical hashes.
And a refusal: `.venv312/bin/ldeo-ix build --upstream-ref HEAD~5 --tag t 2>&1 | tail -2` must print `error: the patches do not apply to this upstream version: ...` and exit 2 (use any older ref that has different `loadnav.m`, e.g. tag `IX_14` if it exists: `git ls-remote --tags https://github.com/athurnherr/LDEO_IX`).

- [ ] **Step 9: Commit**

```bash
git add image.yaml src/ldeo_ix_octave/build.py src/ldeo_ix_octave/cli.py Dockerfile .dockerignore tests/test_build.py
git commit -m "Image: in-image ldeo-ix-run, upstream labels and patch list; ldeo-ix build with the upstream ref as a build setting"
```

---

### Task 10: `ldeo-ix check`, `run`, `report`, `form`, `pull`, `version` on the command line

**Files:**
- Create: `src/ldeo_ix_octave/report.py`
- Modify: `src/ldeo_ix_octave/cli.py`
- Test: `tests/test_report.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: everything above.
- Produces: `report.collect(cruise) -> list[dict]` (keys `cast, station, status, finished, warnings, image, upstream`); `report.render(rows) -> str`; complete CLI per the spec (`--cruise/-c FILE` default `cruise.yaml`; `--cast N` repeatable; `run --from-step K` with K in 1..17; `form --port`; `pull IMAGE`).

- [ ] **Step 1: Write the failing tests**

`tests/test_report.py`:
```python
import json
import copy
from pathlib import Path

from fakes import FakeDocker
from ldeo_ix_octave import report, runner
from ldeo_ix_octave.config import parse_cruise
from test_jobspec import DOC


def test_report_lists_run_failed_and_unrun_casts(tmp_path):
    doc = copy.deepcopy(DOC)
    for station in (5, 6):
        c = copy.deepcopy(doc["casts"][0])
        c.update({"station": station, "name": f"c{station}"})
        doc["casts"].append(c)
    cruise = parse_cruise(doc, tmp_path)
    runner.run_cruise(cruise, FakeDocker(exit_codes={"c5": 1}), "img:ix15", stations=[4, 5], out=lambda *_: None)
    rows = {r["cast"]: r for r in report.collect(cruise)}
    assert rows["c4"]["status"] == "ok" and rows["c4"]["warnings"] == 1 and rows["c4"]["upstream"] == "ecfda32"
    assert rows["c5"]["status"] == "FAILED (exit 1)"
    assert rows["c6"]["status"] == "not run"
    text = report.render(list(rows.values()))
    assert "c4" in text and "FAILED" in text and "not run" in text
```

`tests/test_cli.py`:
```python
import copy

from fakes import FakeDocker
from ldeo_ix_octave import cli
from pd0_fixtures import write_pd0
import datetime as dt
import yaml


def make_cruise(tmp_path, ctd_present=True):
    root = tmp_path / "data"
    write_pd0(root / "ladcp" / "d.000", dt.datetime(2026, 6, 17, 1, 5), 3300)
    (root / "ctd").mkdir()
    if ctd_present:
        (root / "ctd" / "4.cnv").write_text("x")
    (root / "nav").mkdir()
    (root / "nav" / "4.tab").write_text("\n".join(f"{t} -63.5 141.2" for t in range(-100, 2800, 10)) + "\n")
    doc = {"cruise": "X", "root": "data", "defaults": {"nav": {"time_field": 1, "lat_field": 2, "lon_field": 3}},
           "casts": [{"station": 4, "name": "c4", "ladcp": {"down": "ladcp/d.000"}, "ctd": {"cnv": "ctd/4.cnv"}, "nav": "nav/4.tab",
                      "time": {"start": "2026-06-17T01:10:00Z", "end": "2026-06-17T01:55:00Z"}, "position": {"lat": -63.5, "lon": 141.2}}]}
    path = tmp_path / "cruise.yaml"
    path.write_text(yaml.safe_dump(doc))
    return path


def test_check_ok_exits_0(tmp_path, capsys):
    assert cli.main(["check", "-c", str(make_cruise(tmp_path))], docker=FakeDocker()) == 0
    assert "0 error(s)" in capsys.readouterr().out


def test_check_with_a_problem_exits_2_and_lists_it(tmp_path, capsys):
    assert cli.main(["check", "-c", str(make_cruise(tmp_path, ctd_present=False))], docker=FakeDocker()) == 2
    assert "ctd/4.cnv" in capsys.readouterr().out


def test_a_bad_config_exits_2_naming_each_problem(tmp_path, capsys):
    bad = tmp_path / "cruise.yaml"
    bad.write_text("cruise: X\nroot: .\ncasts: []\n")
    assert cli.main(["check", "-c", str(bad)], docker=FakeDocker()) == 2
    assert "casts:" in capsys.readouterr().err


def test_run_refuses_to_start_when_check_fails_and_runs_nothing(tmp_path):
    fake = FakeDocker()
    assert cli.main(["run", "-c", str(make_cruise(tmp_path, ctd_present=False))], docker=fake) == 2
    assert fake.runs == []


def test_run_processes_and_report_shows_it(tmp_path, capsys):
    fake = FakeDocker()
    path = make_cruise(tmp_path)
    assert cli.main(["run", "-c", str(path)], docker=fake) == 0 and fake.runs == ["c4"]
    assert cli.main(["report", "-c", str(path)], docker=fake) == 0
    assert "c4" in capsys.readouterr().out


def test_run_exits_1_when_a_cast_fails(tmp_path):
    assert cli.main(["run", "-c", str(make_cruise(tmp_path))], docker=FakeDocker(exit_codes={"c4": 1})) == 1


def test_an_unknown_cast_exits_2(tmp_path):
    assert cli.main(["check", "-c", str(make_cruise(tmp_path)), "--cast", "99"], docker=FakeDocker()) == 2


def test_from_step_is_limited_to_1_to_17(tmp_path):
    assert cli.main(["run", "-c", str(make_cruise(tmp_path)), "--from-step", "18"], docker=FakeDocker()) == 2


def test_form_starts_the_container_on_localhost(tmp_path):
    fake = FakeDocker()
    assert cli.main(["form", "-c", str(make_cruise(tmp_path)), "--port", "8099"], docker=fake) == 0
    assert "127.0.0.1:8099:8080" in fake.calls[0]


def test_pull_calls_docker_pull(tmp_path):
    fake = FakeDocker()
    assert cli.main(["pull", "example/ldeo-ix-octave:ix15"], docker=fake) == 0
    assert fake.calls == [["docker", "pull", "example/ldeo-ix-octave:ix15"]]


def test_version_shows_the_image_when_there_is_one(tmp_path, capsys):
    assert cli.main(["version"], docker=FakeDocker()) == 0
    out = capsys.readouterr().out
    assert "ldeo-ix-octave" in out and "ecfda32" in out
```

- [ ] **Step 2: Run to see it fail** — FAIL (no `report`, CLI incomplete).

- [ ] **Step 3: Implement `src/ldeo_ix_octave/report.py`**

```python
"""`ldeo-ix report`: one table per cruise, read from the provenance records."""
from __future__ import annotations

import json
from pathlib import Path


def _warnings(results: Path, name: str) -> int:
    log = results / "V7" / f"{name}.log"
    if not log.is_file():
        return 0
    return sum(1 for line in log.read_text(encoding="utf-8", errors="replace").splitlines() if "warning" in line.lower())


def collect(cruise) -> list:
    rows = []
    for cast in cruise.casts:
        results = Path(cruise.root) / "results" / cast.name
        record_path = results / "provenance.json"
        if not record_path.is_file():
            rows.append({"cast": cast.name, "station": cast.station, "status": "not run", "finished": "", "warnings": 0, "image": "", "upstream": ""})
            continue
        record = json.loads(record_path.read_text(encoding="utf-8"))
        ok = record["exit_code"] == 0 and (results / "V7" / f"{cast.name}.mat").is_file()
        rows.append({
            "cast": cast.name, "station": cast.station,
            "status": "ok" if ok else f"FAILED (exit {record['exit_code']})" if record["exit_code"] else "FAILED (no output)",
            "finished": record["ended"], "warnings": _warnings(results, cast.name),
            "image": record["image"]["id"].replace("sha256:", "")[:12], "upstream": record["upstream"]["ref"][:7],
        })
    return rows


def render(rows) -> str:
    columns = [("cast", "cast"), ("station", "stn"), ("status", "status"), ("finished", "finished (UTC)"),
               ("warnings", "warnings"), ("image", "image"), ("upstream", "upstream")]
    table = [[title for _, title in columns]] + [[str(row[key]) for key, _ in columns] for row in rows]
    widths = [max(len(line[i]) for line in table) for i in range(len(columns))]
    return "\n".join("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(line)).rstrip() for line in table)
```

- [ ] **Step 4: Replace `cli.py` with the complete command line**

```python
import argparse
import os
import sys
import tempfile

from ldeo_ix_octave import __version__, build as build_mod, checks, report as report_mod, runner
from ldeo_ix_octave.config import load_cruise
from ldeo_ix_octave.docker import DEFAULT_TAG, Docker, form_argv
from ldeo_ix_octave.errors import BuildError, ConfigError

COMMANDS = ("check", "run", "report", "build", "pull", "form", "version")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ldeo-ix", description="Process LADCP casts with LDEO_IX under Octave in Docker.")
    sub = parser.add_subparsers(dest="command", required=True)

    def cruise_args(p, casts=True):
        p.add_argument("-c", "--cruise", default="cruise.yaml", help="the cruise file (default: cruise.yaml)")
        if casts:
            p.add_argument("--cast", type=int, action="append", dest="casts", metavar="N", help="only this station (repeat for several)")

    cruise_args(sub.add_parser("check", help="validate the file and every input; run nothing"))
    r = sub.add_parser("run", help="check, then process the casts one container each")
    cruise_args(r)
    r.add_argument("--from-step", type=int, default=1, help="restart at this process_cast step, 1 to 17 (needs the earlier checkpoints)")
    cruise_args(sub.add_parser("report", help="one table of every cast and its provenance"), casts=False)
    b = sub.add_parser("build", help="build the image from the repository clone")
    b.add_argument("--context", help="the repository clone (default: the current folder, then where this package was installed from)")
    b.add_argument("--tag", help="image tag (default: from image.yaml)")
    b.add_argument("--upstream-ref", help="build from this upstream LDEO_IX ref, applying the patch series (fails if it does not apply)")
    p = sub.add_parser("pull", help="docker pull an image published by someone else")
    p.add_argument("image")
    f = sub.add_parser("form", help="start the web form on localhost")
    cruise_args(f, casts=False)
    f.add_argument("--port", type=int, default=8080)
    sub.add_parser("version", help="print the package version and, if present, the image")
    return parser


def _tag(cruise) -> str:
    return cruise.image or DEFAULT_TAG


def _print_problems(problems) -> int:
    for problem in problems:
        print(problem)
    errors = sum(1 for p in problems if p.level == "error")
    return errors


def _check(args, docker) -> int:
    cruise = load_cruise(args.cruise)
    problems = checks.check_cruise(cruise, args.casts, docker, _tag(cruise))
    errors = _print_problems(problems)
    print(f"checked {len(cruise.select(args.casts))} cast(s): {errors} error(s), {len(problems) - errors} warning(s)")
    return 2 if errors else 0


def _run(args, docker) -> int:
    if not 1 <= args.from_step <= 17:
        print("error: --from-step must be between 1 and 17", file=sys.stderr)
        return 2
    cruise = load_cruise(args.cruise)
    problems = checks.check_cruise(cruise, args.casts, docker, _tag(cruise))
    if _print_problems(problems):
        print("nothing was run: fix the errors above (see 'ldeo-ix check')")
        return 2
    code, _ = runner.run_cruise(cruise, docker, _tag(cruise), args.casts, args.from_step)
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
    if args.upstream_ref:
        with tempfile.TemporaryDirectory() as work:
            return docker.call(build_mod.build_argv(docker.exe, build_mod.stage_context(context, settings, work), tag, settings))
    return docker.call(build_mod.build_argv(docker.exe, context, tag, settings))


def _pull(args, docker) -> int:
    return docker.call([docker.exe, "pull", args.image])


def _form(args, docker) -> int:
    cruise = load_cruise(args.cruise)
    work = cruise.root / "form_work"
    work.mkdir(exist_ok=True)
    print(f"the form will be at http://localhost:{args.port}/ ; it writes into {work}")
    return docker.call(form_argv(docker.exe, _tag(cruise), cruise.root, work, args.port, os.getuid(), os.getgid()))


def _version(args, docker) -> int:
    print(f"ldeo-ix-octave {__version__}")
    tag = DEFAULT_TAG
    if docker.available() is None and docker.has_image(tag):
        labels = docker.image_labels(tag)
        print(f"image {tag} {docker.image_id(tag)[:19]} upstream {labels.get('ldeo-ix.upstream.ref', '?')[:7]} series {labels.get('ldeo-ix.series', '?')}")
    return 0


_HANDLERS = {"check": _check, "run": _run, "report": _report, "build": _build, "pull": _pull, "form": _form, "version": _version}


def main(argv=None, docker=None) -> int:
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    try:
        return _HANDLERS[args.command](args, docker or Docker())
    except (ConfigError, BuildError) as exc:
        for problem in getattr(exc, "problems", [str(exc)]):
            print(f"error: {problem}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 5: Run** `.venv312/bin/python -m pytest tests -q` → all pass. Fix `FakeDocker.exe`/argv expectations in `test_pull_calls_docker_pull` if needed (`exe` is `"docker"`).

- [ ] **Step 6: Commit**

```bash
git add src/ldeo_ix_octave/report.py src/ldeo_ix_octave/cli.py tests/test_report.py tests/test_cli.py
git commit -m "ldeo-ix: check, run, report, form, pull and version on the command line, with exit codes 0, 1 and 2"
```

---

### Task 11: Example cruise (GO-SHIP P16N 2015 cast 003) and the Docker end-to-end test

The example is the cast the project was developed and validated against: GO-SHIP P16N 2015, station 3 (RB1503, NCEI accession 0221195, public). LDEO's own archived solution for it (`003.nc`, processed with IX_14beta) is the external reference. The raw files and the solution are in the sister project: `~/sourcecode/Nuyina/LADCP/test_data/2015_P16N/` (`003DL000.000`, `003UL000.000`, `003_01.cnv`, `003.nc`; sources and sizes in `LADCP/test_data/sources.md`). Two facts shape the task:
- `003_01.cnv` is a **binary 24 Hz** Sea-Bird file with no latitude/longitude and no salinity column. LDEO's original `003.2Hz` is not available. The sister project's `octave_harness/make_2hz_ctd.py` makes an equivalent 11-column 2 Hz file (computes PSS-78 salinity, uses the recorded constant position). That derivation is an *adapter* step, so it ships with the example as `prepare_ctd.py` and is documented as one in `docs/adapters.md`.
- The package has no shipboard ADCP input for this cast (the NCEI file is a NetCDF, which the package does not read), so the example has no SADCP. The SADCP path is covered by the private Nuyina check in Part B.

**Files:**
- Create: `examples/p16n_2015_cast003/{cruise.yaml,files.txt,prepare_ctd.py,README.md,reference/003.lad}`, `scripts/make_example.sh`, `tests/ldeo_reference.py`, `tests/test_docker_end_to_end.py`
- Modify: `pyproject.toml` (the `dev` extra gains `netCDF4>=1.6` and `numpy>=1.24`)

**Interfaces:**
- Consumes: the built image `ldeo-ix-octave:ix15`; `cli.main`.
- Produces: the unpacked example layout `ladcp/ ctd/ reference_ldeo/003.nc cruise.yaml MANIFEST.sha256`; env var `LDEO_IX_EXAMPLE` (path of the unpacked folder) for the Docker test; `tests/ldeo_reference.compare(lad_path, nc_path) -> dict` with `n, rms_u, rms_v, max_u, max_v` (m/s, on the common depth levels).

**Part A: the public example**

- [ ] **Step 1: Write `scripts/make_example.sh`** (generic; the tarball is never committed)

```bash
#!/usr/bin/env bash
# Packs an example's input files into one tarball.
# Usage: scripts/make_example.sh EXAMPLE_DIR STAGING_DIR OUT.tar.gz
# EXAMPLE_DIR holds cruise.yaml and files.txt (one path per line, relative to STAGING_DIR).
set -euo pipefail
ex=$(cd "$1" && pwd); src=$(cd "$2" && pwd); out=$(realpath "$3"); name=$(basename "$ex")
tmp=$(mktemp -d); dest="$tmp/$name"; mkdir -p "$dest"
while read -r rel; do
  [ -z "$rel" ] && continue
  mkdir -p "$dest/$(dirname "$rel")"; cp "$src/$rel" "$dest/$rel"
done < "$ex/files.txt"
cp "$ex/cruise.yaml" "$dest/cruise.yaml"
( cd "$dest" && find . -type f ! -name MANIFEST.sha256 -print0 | sort -z | xargs -0 sha256sum > MANIFEST.sha256 )
tar -C "$tmp" -czf "$out" "$name"
echo "wrote $out ($(du -h "$out" | cut -f1))"; sha256sum "$out"
```

- [ ] **Step 2: Write `examples/p16n_2015_cast003/prepare_ctd.py`**

Copy `LADCP/octave_harness/make_2hz_ctd.py` and change only what is needed to make it a standalone command: `python3 prepare_ctd.py INPUT_003_01.cnv OUTPUT_003.2Hz` (replace the `REPO`-relative path constants with those two arguments, keep the docstring's caveats, keep the algorithm byte for byte). At the end it must print, in ISO 8601, the `time.start` and `time.end` that go with the file it wrote (the first and last scan time; field 1 of the output is elapsed seconds since the first scan). State at the top of the file what it is for, that it is an adapter and not part of the package, its dependencies (list the imports it really has), and that salinity is computed by PSS-78 because the cnv has none.
Run:
```bash
S=~/sourcecode/Nuyina/LADCP/test_data/2015_P16N
mkdir -p "$TMPDIR/p16n/ladcp" "$TMPDIR/p16n/ctd" "$TMPDIR/p16n/reference_ldeo"
cp "$S"/003DL000.000 "$S"/003UL000.000 "$TMPDIR/p16n/ladcp/" && cp "$S"/003.nc "$TMPDIR/p16n/reference_ldeo/"
.venv312/bin/python examples/p16n_2015_cast003/prepare_ctd.py "$S/003_01.cnv" "$TMPDIR/p16n/ctd/003.2Hz"
```
Expected: it writes the file (about 22,000 rows of 11 numbers, the first field starting at 0) and prints the two times. If it needs a package `.venv312` lacks, install it into a scratch venv and say so in the file's header.

- [ ] **Step 3: Write `examples/p16n_2015_cast003/cruise.yaml` and `files.txt`**

```yaml
cruise: P16N_2015
root: .
defaults:
  ctd: {header_lines: 0, fields_per_line: 11, time_field: 1, pressure_field: 2, temperature_field: 3, salinity_field: 4, badvals: -999, time_base: 0}
  nav: {header_lines: 0, fields_per_line: 11, time_field: 1, lat_field: 10, lon_field: 11, time_base: 0}
casts:
  - station: 3
    name: "003"
    ladcp: {down: ladcp/003DL000.000, up: ladcp/003UL000.000}
    ctd: {cnv: ctd/003.2Hz}
    nav: ctd/003.2Hz                   # the 2 Hz file also carries latitude and longitude (columns 10 and 11)
    time: {start: <printed by prepare_ctd.py>, end: <printed by prepare_ctd.py>}
    position: {lat: -15.498335, lon: -150.19699}
```
Replace the two `<...>` with the ISO times the script printed, so the file has no angle brackets. (The older `examples/set_cast_params_P16N_example.m` has different time values because it was written for a differently derived file; do not copy them.) `files.txt` lists `ladcp/003DL000.000`, `ladcp/003UL000.000`, `ctd/003.2Hz`, `reference_ldeo/003.nc`, one per line.
Note for `docs/products.md`: the job writes `p.ladcp_cast` equal to the station number; the value recorded by LDEO was 1. It only labels the output.

- [ ] **Step 4: Pack, unpack and check**

```bash
bash scripts/make_example.sh examples/p16n_2015_cast003 "$TMPDIR/p16n" "$TMPDIR/p16n.tar.gz"      # about 13 MB
mkdir -p "$TMPDIR/ex" && tar -C "$TMPDIR/ex" -xzf "$TMPDIR/p16n.tar.gz"
.venv312/bin/ldeo-ix check -c "$TMPDIR/ex/p16n_2015_cast003/cruise.yaml"
```
Expected: `checked 1 cast(s): 0 error(s), 0 warning(s)`. If the check says the LADCP files do not overlap the cast, compare the PD0 clock (`pd0.time_span`) with the CTD times: the LADCP clock may not be UTC. Then set `skip_clock_check: true` under `ladcp:` in this example **and** say why in its README; do not change the times to make the check pass.

- [ ] **Step 5: Run it, and compare with LDEO's own solution**

`.venv312/bin/ldeo-ix run -c "$TMPDIR/ex/p16n_2015_cast003/cruise.yaml"` — expected `1 of 1 cast(s) processed`, the results folder owned by you.

Write `tests/ldeo_reference.py`:
```python
"""Compare an ldeo-ix .lad profile with LDEO's archived solution (003.nc: u and v against z)."""
import numpy as np


def read_lad(path):
    rows = []
    for line in open(path, encoding="latin-1"):
        parts = line.split()
        if len(parts) == 4:
            try:
                rows.append([float(x) for x in parts])
            except ValueError:
                pass
    return np.array(rows)


def compare(lad_path, nc_path) -> dict:
    import netCDF4
    mine = read_lad(lad_path)
    with netCDF4.Dataset(nc_path) as ds:
        z, u, v = (np.ma.filled(ds[k][:].astype(float), np.nan) for k in ("z", "u", "v"))
    pairs = [(i, int(np.nanargmin(abs(z - depth)))) for i, depth in enumerate(mine[:, 0]) if np.nanmin(abs(z - depth)) < 1.0]
    du = np.array([mine[i, 1] - u[j] for i, j in pairs])
    dv = np.array([mine[i, 2] - v[j] for i, j in pairs])
    ok = ~(np.isnan(du) | np.isnan(dv))
    du, dv = du[ok], dv[ok]
    return {"n": int(ok.sum()), "rms_u": float(np.sqrt(np.mean(du ** 2))), "rms_v": float(np.sqrt(np.mean(dv ** 2))),
            "max_u": float(np.max(abs(du))), "max_v": float(np.max(abs(dv)))}
```
Run: `PYTHONPATH=tests .venv312/bin/python -c "from ldeo_reference import compare; print(compare('$TMPDIR/ex/p16n_2015_cast003/results/003/V7/003.lad', '$TMPDIR/ex/p16n_2015_cast003/reference_ldeo/003.nc'))"`.
If the variable names or units in `003.nc` differ from `z, u, v` in metres and m/s, read them with `ncdump -h` and fix the function, not the data. Write the numbers down: they go into the test (Step 6), `docs/products.md` and the example README as "agreement with LDEO's published solution (IX_14beta; ours is IX_15 under Octave)". If the RMS difference is larger than about 0.02 m/s, stop and investigate before going on (the sister project found differences of cm/s between versions; a larger one points to a wrong input, not a version difference).

- [ ] **Step 6: Store the regression reference and write the Docker test**

```bash
mkdir -p examples/p16n_2015_cast003/reference
cp "$TMPDIR/ex/p16n_2015_cast003/results/003/V7/003.lad" examples/p16n_2015_cast003/reference/003.lad
```
`tests/test_docker_end_to_end.py`:
```python
import json
import os
import shutil
from pathlib import Path

import pytest

from ldeo_ix_octave import cli
from ldeo_reference import compare, read_lad

pytestmark = pytest.mark.docker
EXAMPLE = os.environ.get("LDEO_IX_EXAMPLE")
REFERENCE = Path(__file__).resolve().parents[1] / "examples" / "p16n_2015_cast003" / "reference" / "003.lad"
# Measured in Task 11 Step 5 against LDEO's archived solution: the measured RMS rounded up to the next 0.005 m/s.
MAX_RMS_AGAINST_LDEO = 0.0   # replace 0.0 with that number when Step 5 is done (the test fails until you do)


@pytest.mark.skipif(not EXAMPLE, reason="set LDEO_IX_EXAMPLE to the unpacked example folder")
def test_the_example_cast_processes_and_matches_the_references(tmp_path):
    work = tmp_path / "ex"
    shutil.copytree(EXAMPLE, work)
    assert cli.main(["run", "-c", str(work / "cruise.yaml")]) == 0
    results = work / "results" / "003"
    assert (results / "V7" / "003.mat").is_file()
    record = json.loads((results / "provenance.json").read_text())
    assert record["exit_code"] == 0 and record["upstream"]["ref"].startswith("ecfda32") and record["image"]["id"].startswith("sha256:")
    assert all(record["inputs"].values()), "every input file must have a hash"
    got, want = read_lad(results / "V7" / "003.lad"), read_lad(REFERENCE)
    assert got.shape == want.shape
    assert abs(got[:, 0] - want[:, 0]).max() == 0 and abs(got[:, 1:3] - want[:, 1:3]).max() < 0.005   # same code, same inputs
    ldeo = compare(results / "V7" / "003.lad", work / "reference_ldeo" / "003.nc")
    assert ldeo["rms_u"] < MAX_RMS_AGAINST_LDEO and ldeo["rms_v"] < MAX_RMS_AGAINST_LDEO
    assert os.stat(results / "provenance.json").st_uid == os.getuid()      # not root-owned
```
Set `MAX_RMS_AGAINST_LDEO` to the Step 5 number (rounded up to the next 0.005) before running.
Run: `LDEO_IX_EXAMPLE="$TMPDIR/ex/p16n_2015_cast003" PYTHONPATH=tests .venv312/bin/python -m pytest tests/test_docker_end_to_end.py -m docker -q` — expected 1 passed.

- [ ] **Step 7: Write `examples/p16n_2015_cast003/README.md`** — what the cast is (GO-SHIP P16N 2015, RB1503, station 3; give the position and date the files show: latitude -15.50, longitude -150.20, 11 April 2015); where each file came from (the NCEI accession 0221195 archive paths in `LADCP/test_data/sources.md`; `003.nc` from the GO-SHIP processed-uv product named there); that `ctd/003.2Hz` is derived by `prepare_ctd.py` and how (PSS-78 salinity, constant position), and therefore what the example does and does not show; the agreement numbers from Step 5; how to unpack and run `ldeo-ix check` then `ldeo-ix run`; the tarball's SHA-256 (until release the README says "published with the 0.1.0 release"; Task 15 fills it in). For data terms, cite the NCEI accession and the GO-SHIP data policy page as the source; do not state a licence this package cannot verify.

- [ ] **Step 8: Commit** (not the tarball, not `results/`)

```bash
git add examples/p16n_2015_cast003 scripts/make_example.sh tests/ldeo_reference.py tests/test_docker_end_to_end.py pyproject.toml
git commit -m "Example cruise (GO-SHIP P16N 2015 cast 003) with LDEO's own solution as the reference, and a Docker end-to-end test"
```

**Part B: private equivalence check on Nuyina cast 006 (not published, not committed)**

This is the spec's "same numbers as the old `process_cast.sh` path" requirement. It also exercises the hex conversion, the SADCP contour conversion and `extra: {zbottom}`, which the public example does not. Data: `nuyina_data/202324050_006/` (read only; never written).

- [ ] **Step 9: Make a private cruise file** in `$TMPDIR/n006/cruise.yaml` (outside the repository) for Nuyina voyage 202324050 station 6, with `ctd: {hex: ctd/202324050_006.hex, xmlcon: ctd/202324050_006.XMLCON}`, `sadcp: {contour_dir: codas/contour}`, `nav: nav/202324050_006.navtable`, times and position from `nuyina_data/202324050_006/cast-config.json` (`time_start` 2024-06-17 08:08:07, `time_end` 09:00:57.667, lat -42.559713, lon 148.487358), `extra: {zbottom: 640.8}`, and `defaults.nav` `{header_lines: 0, time_field: 1, lat_field: 2, lon_field: 3}`. The `defaults.ctd` column numbers come from the converted file's header. Convert once:
```bash
docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD/nuyina_data/202324050_006/ctd:/ctd_data:ro" -v "$TMPDIR/qc:/data" ldeo-ix-octave:ix15 \
  python3 -c "from pathlib import Path; from webapp import quick_convert as q; print(q.convert(Path('/ctd_data/202324050_006.hex'), Path('/ctd_data/202324050_006.XMLCON'), Path('/data')))"
grep -n '^# name\|^\*END\*' "$TMPDIR/qc/quick_convert/202324050_006.UNVALIDATED_QUICKCONVERT.cnv"
```
`header_lines` is the line number of `*END*`; `time_field`, `pressure_field`, `temperature_field`, `salinity_field` are the columns whose `# name` is the elapsed-time, pressure (`prDM`), temperature (`t090C`) and salinity (`sal00`) channel. Copy the inputs into `$TMPDIR/n006/` as `ladcp/ ctd/ nav/ codas/contour/`.

- [ ] **Step 10: Old path against new path**

```bash
S="$TMPDIR/legacy" && rm -rf "$S" && mkdir -p "$S/data" && cp -r "$TMPDIR/n006"/{ladcp,ctd,nav,codas} "$S/"
python3 - "$S" <<'PY'
import json, sys
c = json.load(open("nuyina_data/202324050_006/cast-config.json"))
c.pop("ctd_cnv"); c.pop("extra_params", None)
c.update({"ctd_hex": "202324050_006.hex", "ctd_xmlcon": "202324050_006.XMLCON", "sadcp_contour_dir": "contour"})
json.dump(c, open(sys.argv[1] + "/cast-config.json", "w"), indent=2)
PY
```
Edit the legacy `cast-config.json` so its `ctd_*` numbers equal the private `cruise.yaml`'s, then:
```bash
bash scripts/process_cast.sh "$S" "$S/cast-config.json" ldeo-ix-octave:ix15
sed -i '/zbottom/d' "$TMPDIR/n006/cruise.yaml"          # the old script cannot set zbottom: compare like with like first
.venv312/bin/ldeo-ix run -c "$TMPDIR/n006/cruise.yaml"
diff "$S/data/V7/202324050_006.lad" "$TMPDIR/n006/results/202324050_006/V7/202324050_006.lad" && echo SAME
```
Expected: `SAME` (same image, same inputs, deterministic). If not, stop and find out why before Task 15 removes `process_cast.sh`. Then restore `extra: {zbottom: 640.8}`, run again and confirm the profile differs only near the sea floor. Record the result (SAME, the date, the image id) in the Jira task and in `CHANGES.md` (Task 15).

---

### Task 12: README, quickstart, adapters, products, and the documentation tests

**Files:**
- Modify: `README.md`, `docs/vessel-data-preparation.md`, `CLAUDE.md`
- Create: `docs/quickstart.md`, `docs/adapters.md`, `docs/products.md`, `tests/test_docs.py`

**Interfaces:**
- Consumes: `cli.COMMANDS`, `cli._parser()`.
- Produces: the documents below, and tests that keep them true.

- [ ] **Step 1: Write the failing documentation tests**

`tests/test_docs.py`:
```python
import re
from pathlib import Path

from ldeo_ix_octave import cli

ROOT = Path(__file__).resolve().parents[1]
DOCS = [ROOT / "README.md", *(ROOT / "docs" / n for n in ("quickstart.md", "adapters.md", "products.md", "vessel-data-preparation.md")),
        *sorted((ROOT / "docs" / "sops").glob("*.md"))]
SOPS = sorted((ROOT / "docs" / "sops").glob("*.md"))
HEADINGS = ["## Who does this", "## When", "## What done looks like", "## Before you start", "## Steps", "## If something goes wrong", "## Related"]


def test_every_ldeo_ix_command_in_the_docs_exists():
    for doc in DOCS:
        for match in re.finditer(r"`ldeo-ix (\w[\w-]*)", doc.read_text(encoding="utf-8")):
            assert match.group(1) in cli.COMMANDS, f"{doc.name}: unknown command ldeo-ix {match.group(1)}"


def test_every_documented_flag_exists():
    parser_text = " ".join(a for p in cli._parser()._subparsers._group_actions[0].choices.values() for act in p._actions for a in act.option_strings)
    for doc in DOCS:
        for flag in re.findall(r"`ldeo-ix [^`]*?(--[a-z][a-z-]+)", doc.read_text(encoding="utf-8")):
            assert flag in parser_text, f"{doc.name}: unknown flag {flag}"


def test_each_sop_has_the_standard_headings_in_order():
    assert len(SOPS) >= 13, "the index (README.md) and twelve SOPs"
    for sop in SOPS:
        text = sop.read_text(encoding="utf-8")
        if sop.name == "README.md":
            continue
        positions = [text.find(h) for h in HEADINGS]
        assert all(p >= 0 for p in positions), f"{sop.name} is missing a heading"
        assert positions == sorted(positions), f"{sop.name}: headings out of order"


def test_relative_links_resolve():
    for doc in DOCS:
        for target in re.findall(r"\]\((?!https?:|#|mailto:)([^)#\s]+)", doc.read_text(encoding="utf-8")):
            assert (doc.parent / target).resolve().exists(), f"{doc.relative_to(ROOT)} links to missing {target}"


def test_no_placeholder_text_is_left():
    for doc in DOCS:
        text = doc.read_text(encoding="utf-8")
        for bad in ("TODO", "TBD", "to be set by Peter", "lorem"):
            assert bad not in text, f"{doc.relative_to(ROOT)} contains {bad!r}"
```

- [ ] **Step 2: Run to see the first tests pass trivially and the SOP test fail** — `.venv312/bin/python -m pytest tests/test_docs.py -q` → `test_each_sop_has_the_standard_headings_in_order` FAIL (no SOPs yet). This stays red until Tasks 13 and 14 finish; do not weaken it.

- [ ] **Step 3: Write `README.md`** (rewrite the top, keep the existing Docker usage section under "Without the command: the web form and the old script")

Must contain, in this order: what it is and is not (one paragraph each; "not MATLAB-identical, within 0.4 to 1.1 cm/s RMS of IX_15 results from MATLAB" taken from `CHANGES.md`); **Licence position** (MIT for the packaging only; `ldeo_ix/` is third-party code, see `NOTICE.md`); **Install** (`git clone`, `python3 -m venv .venv && . .venv/bin/activate && pip install .`, `ldeo-ix build`, Linux or macOS, Docker 24 or newer, Python 3.10 or newer; a "tried with" line giving the exact output of `docker --version` and `python3 --version` on the machine that ran Task 11); **Five-minute example** (download the example tarball, `tar xzf`, `cd p16n_2015_cast003`, `ldeo-ix check`, `ldeo-ix run`, `ldeo-ix report`, with the expected output of each as recorded in Task 11); **Your own cruise** (a minimal `cruise.yaml`, link to `docs/quickstart.md`); the exit codes; a table of the commands; links to `docs/`.

- [ ] **Step 4: Write `docs/quickstart.md`**

Sections: Before you start (what you need: LADCP down/up files, CTD hex+XMLCON or a cnv, a navigation table, optional SADCP, the cast times and position); The example in full (every command and its real output from Task 11); Making your own `cruise.yaml` (the full annotated file, every key and which are optional, the `extra` list with `EXTRA_SETTINGS` docs, why `drot` is refused); Reading the check output (each error message and what to do); Reading the results; What to do next (links to the SOPs).

- [ ] **Step 5: Write `docs/adapters.md`**

The adapter idea (the package never fetches data; an adapter is whatever turns your ship's data into the layout and the navigation table the package reads). The contract, restated from `docs/vessel-data-preparation.md`. The worked example: how AAD feeds Nuyina casts in: `scripts/gngga_to_navtable.py` (what it reads, what it writes, the `--cast-start` rule and `--window-hours`), where the other inputs come from on the ship (named in general terms; no internal addresses, credentials, or host names), and the lesson of the nav-time mismatch. An "Is your data like this?" checklist. Add a second, smaller worked example: `examples/p16n_2015_cast003/prepare_ctd.py`, which turns a binary 24 Hz Sea-Bird `.cnv` (a format this package does not read) into the 2 Hz ASCII CTD/navigation file the package does read, and say what it had to assume (PSS-78 salinity, constant position). Mark clearly that the Nuyina scripts and `prepare_ctd.py` are examples, not part of the package.

- [ ] **Step 6: Write `docs/products.md`**

Every file in `results/<cast>/` and `results/<cast>/V7/`, one line each: `job.json`, `run.log`, `run-info.json`, `provenance.json`, `set_cast_params.m`, `quick_convert/`, `sadcp_convert/`, `checkpoints/`, `V7/<name>.mat`, `.lad` (columns `z u v ev`; read the real example for the exact header), `.bot`, `.log`, `.txt`. Then "How to judge a cast": read the `.log` warnings, compare the ADCP-only shear and inverse solutions, check the SADCP weighting, the bottom-track agreement, the profile against the CTD; plus what the report's `warnings` column counts. Base every statement on the example's real output files; if a file's meaning is not documented in the LDEO_IX manual or visible in the example, say "not interpreted by this package" instead of guessing.

- [ ] **Step 7: Update `docs/vessel-data-preparation.md` and `CLAUDE.md`**

In `docs/vessel-data-preparation.md`: replace the `cast-config.json` and `scripts/process_cast.sh` sections with the `cruise.yaml` equivalents and a short "Upgrading from `process_cast.sh`" mapping table (old JSON key to new YAML key). In `CLAUDE.md`: add rows to the layout table for `src/ldeo_ix_octave/`, `patches/`, `image.yaml`, `docs/sops/`, `examples/p16n_2015_cast003/`, and add the working conventions "run `tests/` from `.venv312`", "`ldeo_ix/` is rebuilt from upstream by the patch series: after any change to `ldeo_ix/` run `scripts/make_patches.py` and the network test", and "the in-image entrypoint `ldeo-ix-run` and `jobspec.job_for` are one schema: change both and `tests/test_image_run.py`".

- [ ] **Step 8: Run the doc tests that can pass now** — `.venv312/bin/python -m pytest tests/test_docs.py -q -k "command or flag or links or placeholder"` → pass.

- [ ] **Step 9: Commit**

```bash
git add README.md CLAUDE.md docs/quickstart.md docs/adapters.md docs/products.md docs/vessel-data-preparation.md tests/test_docs.py
git commit -m "Docs: README, quickstart, adapters and products for data officers at other organisations, with tests that keep them true"
```

---

### Task 13: SOPs 1 to 6 (setting up and processing)

**Files:**
- Create: `docs/sops/README.md` (index and template), `docs/sops/install.md`, `prepare-your-data.md`, `convert-ctd-and-sadcp.md`, `process-a-cast.md`, `check-the-results.md`, `process-a-cruise.md`

**Interfaces:**
- Consumes: the commands and files above; the `tests/test_docs.py` rules.
- Produces: six SOPs and the index. Every SOP file has these headings in this order: `## Who does this`, `## When`, `## What done looks like`, `## Before you start`, `## Steps`, `## If something goes wrong`, `## Related`. In `## Steps` every line is one action (one command or one click) with its expected output directly beneath. Write for a data officer who has never seen this project: explain a term the first time it appears.

- [ ] **Step 1: `docs/sops/README.md`** — what an SOP is here, the index table (name, who, when, time it takes), the template (the seven headings with a one-line instruction each), the rule that every SOP is tried once on a clean machine before a release, and that the Confluence copies are made from the repository (the repository is the master).

- [ ] **Step 2: `install.md`** — who: whoever sets up the processing machine; steps: check Docker (`docker version`), check Python (`python3 --version`), clone, venv, `pip install .`, `ldeo-ix version`, `ldeo-ix build` (expect several minutes, internet needed once; what a good last line looks like), `ldeo-ix version` again to see the image line; wrong: Docker permission denied (`docker` group), no internet during build, disk space, Windows (use WSL2).

- [ ] **Step 3: `prepare-your-data.md`** — the folder layout under `root:`; per input: where it comes from, format, how to tell it is right (open the first lines; the PD0 two-byte `7F7F` start can be seen with `xxd -l 2 file`); the navigation table (elapsed seconds from the cast start, lat, lon, all numeric, scoped to the cast plus about an hour); time and position of the cast (where to read them: LADCP deployment log, CTD file, eLog); bottom depth; then run `ldeo-ix check` and read it. Wrong: each `check` error from `src/ldeo_ix_octave/checks.py` with the fix, quoted from the real messages.

- [ ] **Step 4: `convert-ctd-and-sadcp.md`** — what the two conversions are and that `run` does them for you (CTD hex plus XMLCON to a `.cnv`, named `UNVALIDATED_QUICKCONVERT` because it is a quick conversion, not a SeaBird-validated one; SADCP CODAS contour folder to the `.mat` LDEO_IX reads); how to see the converted files (`results/<cast>/quick_convert/`, `sadcp_convert/`); when to supply your own `.cnv` (`ctd: {cnv: ...}`) or SADCP `.mat` instead and how to set the column numbers (`grep -n '^# name\|^\*END\*'` as in Task 11); wrong: conversion errors from `webapp/quick_convert.py` and `webapp/sadcp_convert.py`; a binary Sea-Bird `.cnv` is not read (point to the P16N adapter in `docs/adapters.md`).

- [ ] **Step 5: `process-a-cast.md`** — one cast end to end: edit one entry of `cruise.yaml`, `ldeo-ix check --cast N`, `ldeo-ix run --cast N`, what the console shows, how long it takes (about a minute on the example), where the output is, `ldeo-ix report`. Restarting from a step (`--from-step K`, needs `results/<cast>/checkpoints/`). Wrong: `FAILED` with exit 1 (open `run.log`; the last 30 lines), exit 2 (the job was refused: the message names the field).

- [ ] **Step 6: `check-the-results.md`** — the human review a cast needs before it is used: the checklist from `docs/products.md` "How to judge a cast", with what a good and a bad value looks like taken from the example's real files; how to record the decision (a line in your own log, with the cast name and the provenance `image.id`); when to reprocess; never publish an unreviewed cast.

- [ ] **Step 7: `process-a-cruise.md`** — adding casts to the file (one list entry each; copy the previous one), `ldeo-ix check`, `ldeo-ix run` for everything, the exit codes, what to do with failures (fix and re-run only those: `--cast N`), `ldeo-ix report` as the cruise summary to keep; archiving the `results/` tree with `provenance.json` files; what to do when the same cruise is processed again with a newer image (the report's image column shows which cast was made with which).

- [ ] **Step 8: Run the doc tests** — `.venv312/bin/python -m pytest tests/test_docs.py -q` → still FAIL only on "at least 12 SOPs" (6 of 12). Everything else passes.

- [ ] **Step 9: Follow each SOP once, as written, on the example** (copy the example to a fresh folder; use a fresh virtualenv for `install`). Fix every SOP step that does not work or whose stated output differs from the real one. Record in the commit message which SOPs were followed.

- [ ] **Step 10: Commit**

```bash
git add docs/sops
git commit -m "SOPs 1 to 6: install, prepare your data, convert CTD and SADCP, process a cast, check the results, process a cruise (each followed once on the example)"
```

---

### Task 14: SOPs 7 to 12 (maintaining and releasing)

**Files:**
- Create: `docs/sops/use-the-web-form.md`, `update-the-image.md`, `change-the-upstream-version.md`, `troubleshoot.md`, `rollback-and-uninstall.md`, `release.md`

**Interfaces:** same headings rule as Task 13.

- [ ] **Step 1: `use-the-web-form.md`** — `ldeo-ix form`, open `http://localhost:8080/`, mounts shown, building a cast with the form, what it writes (`form_work/set_cast_params.m`), when to use the form (learning, a one-off cast) instead of `cruise.yaml`; the form is not connected to `ldeo-ix run`. Wrong: port in use (`--port`), blank mounts list.

- [ ] **Step 2: `update-the-image.md`** — `git pull`, `pip install .`, `ldeo-ix build`, `ldeo-ix version`; what changes in the report's image column; re-run the example and compare with `reference/` (`pytest -m docker`); keep the old image tag until the new one is accepted (`docker tag`), how to point `cruise.yaml` `image:` at it.

- [ ] **Step 3: `change-the-upstream-version.md`** — when upstream releases a new version (for example LDEO_XI): `ldeo-ix build --upstream-ref <ref> --tag ldeo-ix-octave:test`; the expected refusal when the patches do not apply and how to read it (it names the files); remaking the series for a new baseline (`scripts/make_patches.py`, `CHANGES.md` entry, the network test); the comparison run on the example and on at least three of your own casts before the new tag is used for real work; record the decision in `CHANGES.md`.

- [ ] **Step 4: `troubleshoot.md`** — a table of symptoms to causes to fixes, built from the real messages in `checks.py`, `config.py`, `image_run.py` and the failure modes found while writing Tasks 5 to 11; plus how to collect what a maintainer needs (`ldeo-ix version`, `provenance.json`, last 30 lines of `run.log`).

- [ ] **Step 5: `rollback-and-uninstall.md`** — keep an old image tag; run a cast with an older image (`image:` in `cruise.yaml`); delete results safely (`results/` only; inputs are read-only inside the container); remove the image (`docker rmi`); uninstall (`pip uninstall ldeo-ix-octave`, delete the clone).

- [ ] **Step 6: `release.md`** — for the maintainers: run all tests (`pytest tests webapp/tests`, `-m docker`, `-m network`), follow every SOP, update `CHANGES.md` and the version in `src/ldeo_ix_octave/__init__.py`, tag, GitHub release with the example tarball and its SHA-256, publish the SOP copies to Confluence (`.claude/scripts/confluence_publish_md.py`, command in Task 15), **and the rule that publishing an image to a registry needs the upstream maintainer's explicit go-ahead at that time**.

- [ ] **Step 7: Run the doc tests** — `.venv312/bin/python -m pytest tests -q` → all pass (12 SOPs plus the index).

- [ ] **Step 8: Follow each of the six SOPs once** as in Task 13 Step 9 (for `update-the-image` and `change-the-upstream-version` use the baseline ref; for `rollback-and-uninstall` use a scratch venv and the `ix15-staged` tag from Task 9). Fix what does not work.

- [ ] **Step 9: Commit**

```bash
git add docs/sops
git commit -m "SOPs 7 to 12: web form, update the image, change the upstream version, troubleshoot, rollback and uninstall, release"
```

---

### Task 15: Release preparation (local; nothing is pushed without Peter)

**Files:**
- Modify: `CHANGES.md`, `README.md`, `src/ldeo_ix_octave/__init__.py`, `docs/superpowers/specs/2026-12-01-ldeo-ix-cli-and-sops-design.md`
- Create: `.github/workflows/test.yml`
- Remove (only after the equality in Task 11 Step 4 was shown): `scripts/process_cast.sh`

**Interfaces:**
- Consumes: all of the above.
- Produces: a clean `master` ready to tag `v0.1.0`; publication steps that wait for Peter.

- [ ] **Step 1: Full verification**

```bash
.venv312/bin/python -m pytest tests webapp/tests magdec/test_magdec.py -q
LDEO_IX_EXAMPLE="$TMPDIR/ex/p16n_2015_cast003" PYTHONPATH=tests .venv312/bin/python -m pytest tests -m "docker or network" -q
```
Expected: everything passes, nothing skipped except the `docker` and `network` tests in the first command.

- [ ] **Step 2: Retire the old driver** — `git rm scripts/process_cast.sh`; update every mention of it (`README.md`, `docs/`, `HANDOVER.md`, `CLAUDE.md`, the 2026-09-06 spec stays as history). Add a "Replaced by `ldeo-ix run`" paragraph to `README.md` with the mapping table link. Run `grep -rn process_cast.sh --include=*.md --include=*.py --include=*.sh .` and fix what is not history.

- [ ] **Step 3: `CHANGES.md`** — a new section "ldeo-ix command (0.1.0)" listing: the new package, the Dockerfile additions (ARGs, ENV, LABELs, `ldeo-ix-run`, `/opt/patches/series`), `.dockerignore`, `patches/ix15` (and that it reproduces `ldeo_ix/` byte for byte from upstream `ecfda32`), `webapp` named extras; and that `ldeo_ix/` itself is unchanged by this release.

- [ ] **Step 4: CI** — `.github/workflows/test.yml` runs on push and pull request: Python 3.12; `pip install -r webapp/requirements.txt -r magdec/requirements.txt -e '.[dev]'`; `pytest tests webapp/tests magdec/test_magdec.py -q`. No Docker job.

- [ ] **Step 5: Version and spec** — set `__version__ = "0.1.0"`; republish nothing yet. In the spec, set `Status: Implemented in 0.1.0` and record the open question outcomes. Commit:

```bash
git add -A -- . ':!nuyina_data' ':!test_data'
git commit -m "Release preparation for 0.1.0: retire process_cast.sh, CHANGES, CI, version"
```

- [ ] **Step 6: STOP and hand Peter this list; do none of it without his go-ahead**
  1. `NOTICE.md` update citing the upstream maintainer's agreement, using wording Peter obtains from him (or a licence line added upstream). The text of `NOTICE.md` is not changed before that.
  2. The example's data terms: the README cites the NCEI accession (0221195) and the GO-SHIP data policy; Peter confirms that is enough to attach the tarball (it includes LDEO's published `003.nc`) to the GitHub release.
  3. `git push` of `master` to GitHub (the repository is public) and the `v0.1.0` tag.
  4. The GitHub release with the example tarball (SHA-256 in the release notes and in the example README).
  5. Registry publication of the image: not part of 0.1.0.

- [ ] **Step 7: After Peter's go-ahead, Confluence and Jira**
  - SOP copies: `python3 .claude/scripts/confluence_publish_md.py --src ~/sourcecode/Nuyina/LDEO_IX_Octave/docs/sops --parent 2515107841 --index-title "LDEO_IX_Octave SOPs: index and template" --title-prefix "LDEO_IX_Octave "` (dry run first, then `--apply`).
  - Republish the design page 2609184805 from the final spec with the same script's `--only` option.
  - Transition the Jira Tasks and Epic NDO-1433 only on Peter's word; Dev Log comment on the LDEO_IX_Octave Dev Log page.

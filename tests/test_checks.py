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

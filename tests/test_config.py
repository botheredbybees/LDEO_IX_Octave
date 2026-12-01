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
            "ctd": {"header_lines": 0, "fields_per_line": 4, "time_field": 1, "pressure_field": 2, "temperature_field": 3, "salinity_field": 4,
                    "badvals": -9.99e-29},
            "nav": {"header_lines": 0, "fields_per_line": 3, "time_field": 1, "lat_field": 2, "lon_field": 3},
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
defaults:
  ctd: {header_lines: 0, fields_per_line: 4, time_field: 1, pressure_field: 2, temperature_field: 3, salinity_field: 4}
  nav: {header_lines: 0, fields_per_line: 3, time_field: 1, lat_field: 2, lon_field: 3}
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
    ({"station": 0}, "station must be a whole number, 1 or more"),     # image_run refuses station < 1: the two must agree
    ({"station": -3}, "station must be a whole number, 1 or more"),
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


@pytest.mark.parametrize("path", ["ladcp/a\nsystem('id')", "a\0b", "a\rb", ".", "./"])
def test_a_path_that_would_break_the_octave_file_or_names_the_root_is_refused(path):
    assert any("nav" in p for p in problems(doc(nav=path)))


def test_names_that_differ_only_in_case_are_duplicates():
    d = doc()
    other = dict(d["casts"][0])
    other.update({"station": 5, "name": "in2026_v01_004"})
    d["casts"].append(other)
    assert any("appears twice" in p for p in problems(d))


def test_an_unusable_root_is_a_problem_not_a_crash():
    d = doc()
    d["root"] = "~no-such-user-xyz/data"
    assert any(p.startswith("root:") for p in problems(d))


def test_a_badvals_written_as_9e99_gets_the_yaml_hint():
    d = doc()
    d["defaults"]["ctd"]["badvals"] = "-9e+99"          # what PyYAML gives for `badvals: -9e+99`
    assert any("write -9.0e+99" in p for p in problems(d))


@pytest.mark.parametrize("section, key", [
    ("ctd", "header_lines"), ("ctd", "fields_per_line"), ("ctd", "time_field"), ("ctd", "pressure_field"),
    ("ctd", "temperature_field"), ("ctd", "salinity_field"),
    ("nav", "header_lines"), ("nav", "fields_per_line"), ("nav", "time_field"), ("nav", "lat_field"), ("nav", "lon_field"),
])
def test_a_missing_column_key_is_a_problem_naming_the_key_and_the_cast(section, key):
    d = doc()
    del d["defaults"][section][key]
    found = problems(d)
    assert any(f"cast 4: {section}.{key} is required" in p for p in found), found


def test_the_fields_per_line_message_says_what_ldeo_ix_would_assume():
    d = doc()
    del d["defaults"]["ctd"]["fields_per_line"]
    del d["defaults"]["nav"]["fields_per_line"]
    found = " ".join(problems(d))
    assert "LDEO_IX would otherwise assume 4 columns" in found and "LDEO_IX would otherwise assume 3 columns" in found


def test_a_cast_can_supply_a_required_ctd_key_itself():
    d = doc(ctd={"cnv": "ctd/004.cnv", "fields_per_line": 19})
    del d["defaults"]["ctd"]["fields_per_line"]
    assert parse_cruise(d, BASE).casts[0].ctd_fields["fields_per_line"] == 19


def test_optional_keys_may_be_left_out():
    d = doc()
    del d["defaults"]["ctd"]["badvals"]
    cast = parse_cruise(d, BASE).casts[0]
    assert "badvals" not in cast.ctd_fields and "time_base" not in cast.ctd_fields and "error" not in cast.nav_fields


def test_no_defaults_at_all_names_every_missing_key():
    d = doc()
    del d["defaults"]
    found = problems(d)
    assert sum("is required" in p for p in found) == 11


@pytest.mark.parametrize("name", ["bad\nname", "bad\x00name", "tab\there", "del\x7f"])
def test_a_cruise_name_with_a_control_character_is_refused(name):
    d = doc()
    d["cruise"] = name
    assert any(p.startswith("cruise:") and "control character" in p for p in problems(d))

import datetime as dt
import json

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
    doc = {"cruise": "X", "root": "data", "defaults": {"ctd": {"header_lines": 0, "fields_per_line": 4, "time_field": 1, "pressure_field": 2, "temperature_field": 3, "salinity_field": 4}, "nav": {"time_field": 1, "lat_field": 2, "lon_field": 3, "header_lines": nav_header, "fields_per_line": 3}}, "casts": [cast]}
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


def test_a_nuyina_sized_table_two_hours_either_side_is_not_flagged(tmp_path):
    cruise = build(tmp_path, nav_rows=[f"{t} -63.5 141.2" for t in range(-7200, 2700 + 7200 + 1, 60)])
    assert checks.check_cruise(cruise) == []


def test_a_table_spanning_far_more_than_the_cast_is_a_warning_not_an_error(tmp_path):
    cruise = build(tmp_path, nav_rows=[f"{t} -63.5 141.2" for t in range(-86400, 2700 + 86400 + 1, 600)])
    problems = checks.check_cruise(cruise)
    assert not messages(problems) and any("spans" in m for m in messages(problems, "warning"))


def test_a_nonzero_time_base_skips_the_coverage_check_with_a_warning(tmp_path):
    cruise = build(tmp_path, nav_rows=["5 -63.5 141.2", "6 -63.5 141.2"])
    cruise = parse_cruise({"cruise": "X", "root": "data", "defaults": {"ctd": {"header_lines": 0, "fields_per_line": 4, "time_field": 1, "pressure_field": 2, "temperature_field": 3, "salinity_field": 4}, "nav": {"time_field": 1, "lat_field": 2, "lon_field": 3, "time_base": 4, "header_lines": 0, "fields_per_line": 3}},
                           "casts": [{**{"station": 4, "name": "c4", "ladcp": {"down": "ladcp/004dn.000", "up": "ladcp/004up.000"},
                                         "ctd": {"hex": "ctd/004.hex", "xmlcon": "ctd/004.XMLCON"}, "nav": "nav/004.navtable",
                                         "time": {"start": "2026-06-17T01:10:00Z", "end": "2026-06-17T01:55:00Z"},
                                         "position": {"lat": -63.5, "lon": 141.2}}}]}, tmp_path)
    problems = checks.check_cruise(cruise)
    assert not messages(problems) and any("not checked" in m for m in messages(problems, "warning"))


def test_fewer_than_two_good_fixes_is_an_error(tmp_path):
    assert any("at least two" in m for m in messages(checks.check_cruise(build(tmp_path, nav_rows=["0 -63.5 141.2"]))))


def test_down_and_up_files_from_different_deployments_are_an_error(tmp_path):
    cruise = build(tmp_path)
    write_pd0(cruise.root / "ladcp" / "004up.000", dt.datetime(2026, 6, 20, 1, 5), seconds=3300)
    assert any("not from the same deployment" in m for m in messages(checks.check_cruise(cruise)))


def test_a_missing_sadcp_contour_file_is_an_error(tmp_path):
    cruise = build(tmp_path, extra_cast={"sadcp": {"contour_dir": "codas/contour"}})
    assert any("contour_xy.mat" in m for m in messages(checks.check_cruise(cruise)))


def test_a_nan_time_and_a_byte_order_mark_are_handled(tmp_path):
    cruise = build(tmp_path, nav_rows=["nan -63.5 141.2"] + [f"{t} -63.5 141.2" for t in range(-100, 2800, 10)])
    assert any("not all-numeric" in m for m in messages(checks.check_cruise(cruise)))
    nav = cruise.root / "nav" / "004.navtable"
    nav.write_bytes(b"\xef\xbb\xbf" + "\n".join(f"{t} -63.5 141.2" for t in range(-100, 2800, 10)).encode() + b"\n")
    assert checks.check_cruise(cruise) == []


def test_an_image_without_an_id_is_one_error_in_check_cruise(tmp_path):
    class NoId(FakeDocker):
        def image_id(self, tag):
            return ""
    found = messages(checks.check_cruise(build(tmp_path), docker=NoId(), tag="t"))
    assert len(found) == 1 and "image t has no id" in found[0]
    assert checks.check_docker(FakeDocker(), "t") == []


def _checkpoint(cruise, step=15):
    folder = cruise.root / "results" / "c4" / "checkpoints"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"c4_{step}.mat").write_text("x")


def _record(cruise, **over):
    from ldeo_ix_octave import provenance
    record = {"cast": "c4", "exit_code": 0, "container_started": True, "inputs": provenance.hash_inputs(cruise, cruise.casts[0])}
    record.update(over)
    (cruise.root / "results" / "c4").mkdir(parents=True, exist_ok=True)
    (cruise.root / "results" / "c4" / "provenance.json").write_text(json.dumps(record))


def test_resuming_needs_the_previous_steps_checkpoint(tmp_path):
    cruise = build(tmp_path)
    assert checks.check_resume(cruise, cruise.casts, 1) == []
    problems = checks.check_resume(cruise, cruise.casts, 16)
    assert len(problems) == 1 and problems[0].level == "error" and "c4_15.mat" in problems[0].message
    _checkpoint(cruise)
    _record(cruise)
    assert checks.check_resume(cruise, cruise.casts, 16) == []


def test_resuming_after_an_input_changed_is_refused_naming_the_file(tmp_path):
    cruise = build(tmp_path)
    _checkpoint(cruise)
    _record(cruise)
    (cruise.root / "nav" / "004.navtable").write_text("0 -63.5 141.2\n10 -63.5 141.2\n")
    problems = checks.check_resume(cruise, cruise.casts, 16)
    assert len(problems) == 1 and problems[0].level == "error" and problems[0].cast == 4
    assert "cannot resume at step 16: the inputs have changed since the checkpoints were made (nav/004.navtable)" in problems[0].message
    assert "run the cast from step 1" in problems[0].message


def test_resuming_without_a_readable_record_is_refused(tmp_path):
    cruise = build(tmp_path)
    _checkpoint(cruise)
    problems = checks.check_resume(cruise, cruise.casts, 16)           # no provenance.json at all
    assert len(problems) == 1 and "inputs have changed" in problems[0].message and "provenance.json" in problems[0].message
    (cruise.root / "results" / "c4" / "provenance.json").write_text("{not json")
    assert len(checks.check_resume(cruise, cruise.casts, 16)) == 1
    _record(cruise, inputs="nonsense")
    assert len(checks.check_resume(cruise, cruise.casts, 16)) == 1


def test_a_record_that_itself_resumed_is_compared_by_its_own_inputs(tmp_path):
    cruise = build(tmp_path)
    _checkpoint(cruise)
    _record(cruise, from_step=10, resumed_from={"inputs": {"ladcp/004dn.000": "old"}})
    assert checks.check_resume(cruise, cruise.casts, 16) == []


def test_an_attempt_that_never_started_does_not_vouch_for_the_checkpoints(tmp_path):
    """The runner hashes the inputs now even when no container ran, so such a record must not hide an input change."""
    from ldeo_ix_octave import provenance
    cruise = build(tmp_path)
    _checkpoint(cruise)
    old = provenance.hash_inputs(cruise, cruise.casts[0])
    (cruise.root / "nav" / "004.navtable").write_text("0 -63.5 141.2\n10 -63.5 141.2\n")       # changed after the real run
    _record(cruise, container_started=False, exit_code=1, from_step=1)                       # then a refused attempt, hashed now
    assert len(checks.check_resume(cruise, cruise.casts, 16)) == 1
    _record(cruise, container_started=False, exit_code=1, from_step=16, resumed_from={"inputs": old})
    problems = checks.check_resume(cruise, cruise.casts, 16)
    assert len(problems) == 1 and "nav/004.navtable" in problems[0].message


def test_a_file_that_changed_during_the_earlier_run_counts_as_changed(tmp_path):
    cruise = build(tmp_path)
    _checkpoint(cruise)
    _record(cruise, inputs_changed_during_run=["ctd/004.hex"])
    problems = checks.check_resume(cruise, cruise.casts, 16)
    assert len(problems) == 1 and "ctd/004.hex" in problems[0].message


def test_a_link_that_leaves_the_root_is_an_error_at_check_time(tmp_path):
    cruise = build(tmp_path)
    outside = tmp_path / "elsewhere.hex"
    outside.write_text("x")
    link = cruise.root / "ctd" / "004.hex"
    link.unlink()
    link.symlink_to(outside)
    assert any("link that leaves the root" in m for m in messages(checks.check_cruise(cruise)))


def test_a_four_column_nav_table_with_fields_per_line_3_is_an_error_naming_the_first_line(tmp_path):
    """LDEO_IX would read such a table as 3 columns and scramble it without an error."""
    cruise = build(tmp_path, nav_rows=[f"{t} -63.5 141.2 7" for t in range(-100, 2800, 10)])
    ms = messages(checks.check_cruise(cruise))
    assert any("not all-numeric or are out of range" in m and "first at line 1" in m for m in ms), ms


HEX_HEADER = "* Sea-Bird SBE 9 Data File:\n* FileName = x.hex\n* System UTC = {when}\n* NMEA UTC (Time) = Jun 17 2026  01:00:00\n*END*\n00AA\n"


def _hex_cruise(tmp_path, when):
    cruise = build(tmp_path)
    (cruise.root / "ctd" / "004.hex").write_text(HEX_HEADER.format(when=when) if when else "* Sea-Bird\n*END*\n00AA\n")
    return cruise


def test_a_hex_time_far_from_time_start_is_a_warning_naming_both_times(tmp_path):
    cruise = _hex_cruise(tmp_path, "Jun 17 2026 01:13:00")                      # time.start is 01:10:00
    ms = messages(checks.check_cruise(cruise), "warning")
    assert any("the CTD's first scan time is 2026-06-17 01:13:00 but time.start is 2026-06-17 01:10:00" in m
               and "with the quick-convert route time.start must be the CTD's first scan" in m for m in ms), ms
    assert not messages(checks.check_cruise(cruise))                             # a warning, not an error


def test_a_hex_time_within_ten_seconds_of_time_start_is_silent(tmp_path):
    for when in ("Jun 17 2026 01:10:00", "Jun 17 2026 01:10:10", "Jun 17 2026 01:09:50"):
        assert checks.check_cruise(_hex_cruise(tmp_path / when.replace(":", ""), when)) == [], when
    assert any("first scan time" in m for m in messages(checks.check_cruise(_hex_cruise(tmp_path / "late", "Jun 17 2026 01:10:11")), "warning"))


def test_a_hex_file_without_a_usable_system_utc_line_is_silent(tmp_path):
    assert checks.check_cruise(_hex_cruise(tmp_path / "none", None)) == []
    assert checks.check_cruise(_hex_cruise(tmp_path / "junk", "not a time")) == []
    assert checks.check_cruise(_hex_cruise(tmp_path / "month", "Foo 17 2026 01:13:00")) == []
    assert checks.check_cruise(_hex_cruise(tmp_path / "day", "Jun 40 2026 01:13:00")) == []


def test_only_the_first_200_lines_of_the_hex_file_are_read(tmp_path):
    cruise = build(tmp_path)
    (cruise.root / "ctd" / "004.hex").write_text("* x\n" * 300 + HEX_HEADER.format(when="Jun 17 2026 03:00:00"))
    assert checks.check_cruise(cruise) == []

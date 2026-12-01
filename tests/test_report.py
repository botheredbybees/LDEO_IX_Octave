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


def _cruise(tmp_path):
    return parse_cruise(copy.deepcopy(DOC), tmp_path)


def _write(tmp_path, text):
    folder = tmp_path / "data" / "results" / "c4"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "provenance.json").write_bytes(text if isinstance(text, bytes) else text.encode())


def test_a_corrupt_or_odd_record_is_shown_as_unreadable_and_never_crashes(tmp_path):
    for text in ("{not json", "[]", "null", "42", b"\xff\xfe\x00", '{"exit_code": "x"}', '{"exit_code": true}', "{}",
                 "[" * 100000):
        _write(tmp_path, text)
        row = report.collect(_cruise(tmp_path))[0]
        assert row["status"] == "unreadable record", text
        assert "unreadable record" in report.render([row])


def test_a_record_with_missing_or_wrong_typed_fields_still_gives_a_row(tmp_path):
    _write(tmp_path, json.dumps({"exit_code": 0, "image": "nope", "upstream": [], "ended": 5}))
    row = report.collect(_cruise(tmp_path))[0]
    assert row["status"] == "FAILED (no output)" and row["image"] == "" and row["upstream"] == "" and row["finished"] == ""


def test_an_interrupted_cast_and_one_that_never_started(tmp_path):
    _write(tmp_path, json.dumps({"exit_code": 130, "error": "interrupted", "container_started": True}))
    assert report.collect(_cruise(tmp_path))[0]["status"] == "interrupted"
    _write(tmp_path, json.dumps({"exit_code": 1, "error": "x", "container_started": False}))
    assert report.collect(_cruise(tmp_path))[0]["status"] == "FAILED (not started)"


def test_a_half_run_cruise_with_no_results_folder_reports_not_run(tmp_path):
    assert report.collect(_cruise(tmp_path))[0]["status"] == "not run"


def test_an_unreadable_log_counts_no_warnings(tmp_path):
    runner.run_cruise(_cruise(tmp_path), FakeDocker(), "img", out=lambda *_: None)
    (tmp_path / "data" / "results" / "c4" / "V7" / "c4.log").write_bytes(b"\xff\xfe warning\n")
    assert report.collect(_cruise(tmp_path))[0]["status"] == "ok"


def test_the_warnings_column_is_blank_when_there_is_no_log(tmp_path):
    doc = copy.deepcopy(DOC)
    c = copy.deepcopy(doc["casts"][0])
    c.update({"station": 5, "name": "c5"})
    doc["casts"].append(c)
    cruise = parse_cruise(doc, tmp_path)
    runner.run_cruise(cruise, FakeDocker(exit_codes={"c5": 1}), "img", stations=[5], out=lambda *_: None)
    _write(tmp_path, "{broken")
    rows = {r["cast"]: r for r in report.collect(cruise)}
    assert rows["c4"]["warnings"] == "" and rows["c5"]["warnings"] == ""    # unreadable record; failed cast with no log
    runner.run_cruise(cruise, FakeDocker(), "img", stations=[4], out=lambda *_: None)
    assert {r["cast"]: r for r in report.collect(cruise)}["c4"]["warnings"] == 1


def test_only_ldeo_ix_own_warning_lines_are_counted(tmp_path):
    log = tmp_path / "V7" / "c.log"
    log.parent.mkdir()
    log.write_text("################ [003] step 16: PLOT RESULTS & SHOW WARNINGS ####\n"
                   " WARNING WARNING WARNING WARNING\n"
                   "warning: implicit conversion\nwarning: called from\n"
                   " Warning: non-constant ping rate in downlooker data (staggered pinging?)\n"
                   " WARNING WARNING WARNING WARNING\n"
                   "** WARNING  check ambiguity velocity setting in CMD-file   **\n"
                   "Warning: no leading space\n", encoding="utf-8")
    # the banner is two lines, plus the mixed-case Warning: lines and the ** WARNING line; lower-case warning: and SHOW WARNINGS are not counted
    assert report._warnings(tmp_path, "c") == 5


def _good_run(tmp_path, **record_over):
    """A completed cast whose record is then changed by record_over (None removes a key)."""
    cruise = _cruise(tmp_path)
    runner.run_cruise(cruise, FakeDocker(), "img", out=lambda *_: None)
    path = tmp_path / "data" / "results" / "c4" / "provenance.json"
    record = json.loads(path.read_text())
    for key, value in record_over.items():
        if value is None:
            record.pop(key, None)
        else:
            record[key] = value
    path.write_text(json.dumps(record))
    return cruise


def test_a_cast_that_ran_on_modified_ldeo_ix_says_so_in_the_upstream_column(tmp_path):
    cruise = _good_run(tmp_path, upstream={"repo": "r", "ref": "ecfda32aabbcc", "tree_sha256": "ab" * 32, "tree_matches_series": False})
    row = report.collect(cruise)[0]
    assert row["upstream"] == "ecfda32 modified"
    assert report.render([row]).splitlines()[1].rstrip().endswith("ecfda32 modified")
    for matches in (True, None):
        cruise = _good_run(tmp_path, upstream={"repo": "r", "ref": "ecfda32aabbcc", "tree_matches_series": matches})
        assert report.collect(cruise)[0]["upstream"] == "ecfda32"


def test_an_input_that_changed_during_the_run_is_shown_in_the_status(tmp_path):
    assert report.collect(_good_run(tmp_path))[0]["status"] == "ok"
    cruise = _good_run(tmp_path, inputs_changed_during_run=["nav/4.tab"])
    assert report.collect(cruise)[0]["status"] == "ok (inputs changed)"
    assert report.collect(_good_run(tmp_path, inputs_changed_during_run=[]))[0]["status"] == "ok"


def test_a_record_whose_input_list_differs_from_the_cruise_file_is_stale(tmp_path):
    cruise = _good_run(tmp_path)
    assert report.collect(cruise)[0]["status"] == "ok"
    other = copy.deepcopy(DOC)
    other["casts"][0]["ladcp"] = {"down": "ladcp/d.000"}              # the up-looker was dropped from the cruise file
    row = report.collect(parse_cruise(other, tmp_path))[0]
    assert row["status"] == "stale (input files changed)"
    # the same set of paths, whatever the hashes, is not stale; neither is a record with no input list at all
    assert report.collect(_good_run(tmp_path, inputs={p: None for p in json.loads(
        (tmp_path / "data/results/c4/provenance.json").read_text())["inputs"]}))[0]["status"] == "ok"
    assert report.collect(_good_run(tmp_path, inputs=None))[0]["status"] == "ok"


def test_the_warnings_column_is_blank_for_a_failed_cast_even_when_an_older_log_is_there(tmp_path):
    cruise = _good_run(tmp_path)
    assert report.collect(cruise)[0]["warnings"] == 1
    cruise = _good_run(tmp_path, exit_code=1)                         # a later run failed; V7/c4.log is from the earlier good run
    row = report.collect(cruise)[0]
    assert row["status"] == "FAILED (exit 1)" and row["warnings"] == ""

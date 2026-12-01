import json
import os
from pathlib import Path

import pytest

pytest.importorskip("pydantic")
pytest.importorskip("scipy")

from webapp import config as web_config                       # noqa: E402

from ldeo_ix_octave import image_run                          # noqa: E402
from ldeo_ix_octave.errors import ConfigError                # noqa: E402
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


# --- added in Task 6 review: hostile or malformed job files, the process, and the import boundary ---

def test_a_quote_in_a_path_is_doubled_in_the_octave_source(mounts):
    root, data = mounts
    job = cnv_job()
    job["fields"]["ladcpdo"] = "ladcp/it's.000"
    text = image_run.prepare(job, data)
    assert f"f.ladcpdo = '{root}/ladcp/it''s.000';" in text


@pytest.mark.parametrize("where", ["cast_name", "ladcpdo", "ladcpup", "nav", "cruise", "cnv", "sadcp_mat", "sadcp_dir", "hex", "xmlcon"])
def test_a_control_character_in_the_job_is_a_job_error(mounts, where):
    root, data = mounts
    job = cnv_job()
    bad = "x\nf.evil = 1;"
    if where in ("cast_name", "ladcpdo", "ladcpup", "nav"):
        job["fields"][where] = bad
    elif where == "cruise":
        job["cruise"] = bad
    elif where == "cnv":
        job["ctd"] = {"cnv": bad}
    elif where == "sadcp_mat":
        job["sadcp"] = {"mat": bad}
    elif where == "sadcp_dir":
        job["sadcp"] = {"contour_dir": bad}
    else:
        job["ctd"] = {"hex": "ctd/4.hex", "xmlcon": "ctd/4.xmlcon"}
        job["ctd"][where] = bad
    with pytest.raises(image_run.JobError, match="control character"):
        image_run.prepare(job, data)
    assert not (data / "set_cast_params.m").exists()


@pytest.mark.parametrize("key", ["ladcpdo", "ladcpup", "nav"])
def test_ladcp_and_nav_paths_must_stay_inside_their_mount(mounts, key):
    root, data = mounts
    job = cnv_job()
    job["fields"][key] = "../../etc/passwd"
    with pytest.raises(image_run.JobError, match=key):
        image_run.prepare(job, data)


def test_cast_name_cannot_walk_out_of_the_output_folder(mounts):
    root, data = mounts
    job = cnv_job()
    job["fields"]["cast_name"] = "../../evil"
    with pytest.raises(image_run.JobError, match="cast_name"):
        image_run.prepare(job, data)


def test_time_vector_elements_must_be_numbers(mounts):
    root, data = mounts
    job = cnv_job()
    job["fields"]["time_start"] = [2026, 6, 17, 1, 10, "0]; system('x'); ["]
    with pytest.raises(image_run.JobError, match="time_start"):
        image_run.prepare(job, data)


def test_unknown_schema_and_station_mismatch_are_job_errors(mounts):
    root, data = mounts
    job = cnv_job()
    job["schema"] = 2
    with pytest.raises(image_run.JobError, match="schema"):
        image_run.prepare(job, data)
    job = cnv_job()
    job["station"] = 5
    with pytest.raises(image_run.JobError, match="station"):
        image_run.prepare(job, data)


def test_station_1_is_the_lowest_both_ends_accept_and_station_0_is_refused_by_both(mounts):
    """config.py and image_run.prepare must agree on the station range, or a cruise file passes check and fails in the container."""
    root, data = mounts
    image_run.prepare(cnv_job(station=1), data)
    with pytest.raises(ConfigError):
        cnv_job(station=0)
    job = cnv_job()
    job["station"] = job["fields"]["ladcp_station"] = 0
    with pytest.raises(image_run.JobError, match="1 or more"):
        image_run.prepare(job, data)


def test_a_field_of_the_wrong_type_is_a_job_error_not_a_traceback(mounts):
    root, data = mounts
    job = cnv_job()
    job["fields"]["ladcp_station"] = "four"
    with pytest.raises(image_run.JobError):
        image_run.prepare(job, data)
    assert image_run.main([_write_job(data, job)]) == 2


def test_main_writes_run_info_before_octave_runs(mounts, monkeypatch):
    root, data = mounts
    seen = {}

    def fake_octave(station, from_step, data_root, log_path):
        seen["info"] = (data_root / "run-info.json").is_file()
        seen["params"] = (data_root / "set_cast_params.m").is_file()
        return 3

    monkeypatch.setattr(image_run, "run_octave", fake_octave)
    monkeypatch.setattr(image_run, "octave_version", lambda: "v")
    assert image_run.main([_write_job(data, cnv_job())]) == 1
    assert seen == {"info": True, "params": True}


def test_an_output_left_by_an_earlier_run_does_not_count(mounts, monkeypatch):
    root, data = mounts
    (data / "V7").mkdir()
    (data / "V7" / "c4.mat").write_text("old")
    monkeypatch.setattr(image_run, "run_octave", lambda *a: 0)
    monkeypatch.setattr(image_run, "octave_version", lambda: "")
    assert image_run.main([_write_job(data, cnv_job())]) == 1


def _fake_octave(tmp_path, monkeypatch, body):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    script = bindir / "octave-cli"
    script.write_text("#!/bin/sh\n" + body)
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")


def test_run_octave_streams_both_streams_to_run_log_without_deadlock(mounts, tmp_path, monkeypatch, capfd):
    root, data = mounts
    # well over one pipe buffer on stdout and on stderr, so a reader that drains only one stream would hang
    _fake_octave(tmp_path, monkeypatch,
                 'echo "args: $@"; pwd; i=0; while [ $i -lt 4000 ]; do echo "out line $i xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"; '
                 'echo "err line $i xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx" >&2; i=$((i+1)); done; exit 7\n')
    log = data / "run.log"
    assert image_run.run_octave(4, 3, data, log) == 7
    text = log.read_text()
    assert "args: --no-gui --eval process_cast(4,3,0)" in text and str(data) in text
    assert "out line 3999" in text and "err line 3999" in text
    assert "out line 0 " in capfd.readouterr().out


def test_run_octave_reports_a_missing_octave(mounts, tmp_path, monkeypatch, capsys):
    root, data = mounts
    monkeypatch.setenv("PATH", str(tmp_path))
    assert image_run.run_octave(4, 1, data, data / "run.log") == 1
    assert "octave-cli" in capsys.readouterr().err and "octave-cli" in (data / "run.log").read_text()


def test_image_run_needs_no_pyyaml_and_imports_no_config_or_checks(tmp_path):
    import subprocess
    import sys
    code = r'''
import json, sys
sys.modules["yaml"] = None                      # any "import yaml" now raises ImportError
from ldeo_ix_octave import image_run
data = sys.argv[1]
job = {"schema": 1, "cruise": "X", "station": 4, "from_step": 1,
       "fields": {"cast_name": "c4", "ladcp_station": 4, "ladcp_cast": 4, "ladcpdo": "d.000", "ladcpup": "u.000", "nav": "n.tab",
                  "lat": -63.5, "lon": 141.2, "time_start": [2026, 6, 17, 1, 10, 0], "time_end": [2026, 6, 17, 1, 55, 30.5], "extra_params": {}},
       "ctd": {"cnv": "4.cnv"}, "sadcp": None}
image_run.prepare(job, data)
bad = sorted(m for m in sys.modules if m in ("yaml", "ldeo_ix_octave.config", "ldeo_ix_octave.checks", "ldeo_ix_octave.jobspec", "ldeo_ix_octave.cli"))
print(json.dumps({"loaded": [m for m in bad if sys.modules[m] is not None]}))
'''
    data = tmp_path / "d"
    data.mkdir()
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(p for p in sys.path if p),
               LDEO_DATA_DIR=str(data), LDEO_LADCP_DIR=str(tmp_path), LDEO_CTD_DIR=str(tmp_path), LDEO_NAV_DIR=str(tmp_path))
    done = subprocess.run([sys.executable, "-c", code, str(data)], capture_output=True, text=True, env=env)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout.splitlines()[-1]) == {"loaded": []}
    assert "f.ladcpdo" in (data / "set_cast_params.m").read_text()


# --- fix round 1 (review of Task 6): the job's own fields are an allowlist; strict numbers; timeout; log robustness ---

import time                                                   # noqa: E402

from ldeo_ix_octave import config as host_config, jobspec     # noqa: E402
from test_jobspec import DOC as HOST_DOC                      # noqa: E402


def full_doc():
    doc = json.loads(json.dumps(HOST_DOC))
    doc["defaults"]["ctd"] = {"header_lines": 3, "fields_per_line": 6, "time_field": 1, "pressure_field": 2, "temperature_field": 3,
                              "salinity_field": 4, "badvals": -9.99e-29, "time_base": 0}
    doc["defaults"]["nav"] = {"header_lines": 1, "fields_per_line": 5, "time_field": 1, "lat_field": 2, "lon_field": 3, "time_base": 0, "error": 30}
    return doc


def test_the_allowlists_equal_what_job_for_produces_and_what_config_defines():
    cruise = parse_cruise(full_doc(), Path("/tmp"))
    fields = job_for(cruise, cruise.casts[0])["fields"]
    assert image_run.ALLOWED_FIELDS == set(fields)
    assert image_run.CTD_KEYS == host_config.CTD_FIELD_KEYS
    assert image_run.NAV_KEYS == host_config.NAV_FIELD_KEYS
    assert set(image_run.EXTRA_KEYS) == set(host_config.EXTRA_SETTINGS)
    assert {k[4:] for k in fields if k.startswith("ctd_")} == set(host_config.CTD_FIELD_KEYS)
    assert {k[4:] for k in fields if k.startswith("nav_")} == set(host_config.NAV_FIELD_KEYS)


def test_the_full_job_for_output_is_accepted(mounts):
    root, data = mounts
    doc = full_doc()
    doc["casts"][0]["ctd"] = {"cnv": "ctd/4.cnv"}
    del doc["casts"][0]["sadcp"]
    cruise = parse_cruise(doc, Path("/tmp"))
    text = image_run.prepare(job_for(cruise, cruise.casts[0]), data)
    assert "f.ctd_header_lines = 3;" in text and "f.nav_fields_per_line = 5;" in text and "p.nav_error = 30.0;" in text


def test_the_schema_and_safe_name_constants_match_the_host_side():
    assert image_run.SUPPORTED_SCHEMA == jobspec.SCHEMA
    assert image_run._SAFE_NAME.pattern == host_config._SAFE_NAME.pattern


def test_critical_checkpoints_steps_cannot_carry_octave_code(mounts):
    root, data = mounts
    job = cnv_job()
    job["fields"]["checkpoints_steps"] = "1:16; system('touch /tmp/pwned')"
    with pytest.raises(image_run.JobError, match="checkpoints_steps"):
        image_run.prepare(job, data)
    assert not (data / "set_cast_params.m").exists()


@pytest.mark.parametrize("payload", ["x\nsystem('id')\n%", "/etc/passwd"])
def test_critical_fields_sadcp_is_refused_even_when_job_sadcp_is_null(mounts, payload):
    root, data = mounts
    job = cnv_job()
    assert job["sadcp"] is None
    job["fields"]["sadcp"] = payload
    with pytest.raises(image_run.JobError, match="sadcp"):
        image_run.prepare(job, data)
    assert not (data / "set_cast_params.m").exists()


@pytest.mark.parametrize("key", ["ctd", "drot", "checkpoints_file", "res_file", "checkpoints_steps", "id", "btrk_mode", "btrk_used", "nav_time_bogus", "bogus"])
def test_any_field_outside_the_allowlist_is_named_in_the_error(mounts, key):
    root, data = mounts
    job = cnv_job()
    job["fields"][key] = 1
    with pytest.raises(image_run.JobError, match=key):
        image_run.prepare(job, data)


@pytest.mark.parametrize("extra", [{"drot": 3}, {"zbottom": 600.0, "bogus": 1}, {"ctdmaxlag": 0}, {"zbottom": -5.0}, {"ctdmaxlag": 300.5},
                                   {"zbottom": "646"}, {"ctdmaxlag": True}, {"zbottom": float("nan")}])
def test_extra_params_are_limited_to_the_known_settings_and_ranges(mounts, extra):
    root, data = mounts
    job = cnv_job()
    job["fields"]["extra_params"] = extra
    with pytest.raises(image_run.JobError, match="extra_params"):
        image_run.prepare(job, data)


@pytest.mark.parametrize("key,value", [
    ("ctd_badvals", "nan"), ("lat", "inf"), ("lat", float("inf")), ("lon", float("nan")), ("lat", True),
    ("ctd_header_lines", "3"), ("ctd_header_lines", "3;x"), ("ctd_header_lines", 3.0), ("ctd_time_field", True), ("nav_lat_field", 2.5),
    ("nav_time_base", "0"), ("ladcp_cast", "4"), ("ladcp_cast", 4.0), ("nav_error", "30"), ("lon", [1])])
def test_numbers_must_be_real_numbers_of_the_right_kind(mounts, key, value):
    root, data = mounts
    job = cnv_job()
    job["fields"][key] = value
    with pytest.raises(image_run.JobError):
        image_run.prepare(job, data)


@pytest.mark.parametrize("vector", [[10 ** 400, 1, 1, 1, 1, 1], [2026, 6, 17, 1, 10, float("nan")], [2026, 6, 17, 1, 10, True], "2026", 5])
def test_a_bad_time_vector_is_a_job_error_not_an_overflow(mounts, vector):
    root, data = mounts
    job = cnv_job()
    job["fields"]["time_start"] = vector
    with pytest.raises(image_run.JobError, match="time_start"):
        image_run.prepare(job, data)


def test_hex_and_contour_variants_go_through_the_converters(mounts, monkeypatch):
    from webapp import quick_convert, sadcp_convert
    root, data = mounts
    seen = {}

    def fake_ctd(hex_path, xmlcon_path, data_root):
        seen["ctd"] = (hex_path, xmlcon_path, data_root)
        return "quick_convert/4.UNVALIDATED_QUICKCONVERT.cnv"

    def fake_sadcp(contour_dir, data_root):
        seen["sadcp"] = (contour_dir, data_root)
        return "sadcp_convert/x.SADCP.mat"

    monkeypatch.setattr(quick_convert, "convert", fake_ctd)
    monkeypatch.setattr(sadcp_convert, "convert", fake_sadcp)
    cruise = parse_cruise(json.loads(json.dumps(HOST_DOC)), Path("/tmp"))
    text = image_run.prepare(job_for(cruise, cruise.casts[0]), data)
    assert seen["ctd"] == (root.resolve() / "ctd" / "4.hex", root.resolve() / "ctd" / "4.XMLCON", data)
    assert seen["sadcp"] == (root.resolve() / "codas" / "contour", data)
    assert "f.ctd = 'quick_convert/4.UNVALIDATED_QUICKCONVERT.cnv';" in text and "f.sadcp = 'sadcp_convert/x.SADCP.mat';" in text


def test_the_sadcp_mat_variant_writes_the_mount_resolved_path(mounts):
    root, data = mounts
    doc = json.loads(json.dumps(HOST_DOC))
    doc["casts"][0]["ctd"] = {"cnv": "ctd/4.cnv"}
    doc["casts"][0]["sadcp"] = {"mat": "sadcp/x.mat"}
    cruise = parse_cruise(doc, Path("/tmp"))
    job = job_for(cruise, cruise.casts[0])
    assert job["sadcp"] == {"mat": "sadcp/x.mat"}
    text = image_run.prepare(job, data)
    assert f"f.sadcp = '{root.resolve()}/sadcp/x.mat';" in text
    job["sadcp"] = {"mat": "../x.mat"}
    with pytest.raises(image_run.JobError, match="sadcp.mat"):
        image_run.prepare(job, data)


def test_run_octave_stops_a_run_that_outlasts_the_timeout(mounts, tmp_path, monkeypatch, capsys):
    root, data = mounts
    _fake_octave(tmp_path, monkeypatch, "echo started; sleep 30\n")      # a child of the shell: the whole group must go
    monkeypatch.setenv("LDEO_IX_RUN_TIMEOUT", "1")
    begin = time.monotonic()
    assert image_run.run_octave(4, 1, data, data / "run.log") == 1
    assert time.monotonic() - begin < 15
    assert "LDEO_IX_RUN_TIMEOUT" in capsys.readouterr().err
    assert "started" in (data / "run.log").read_text()


def test_a_bad_timeout_setting_falls_back_to_the_default(monkeypatch, capsys):
    monkeypatch.setenv("LDEO_IX_RUN_TIMEOUT", "soon")
    assert image_run._timeout() == image_run.DEFAULT_TIMEOUT and "LDEO_IX_RUN_TIMEOUT" in capsys.readouterr().err
    monkeypatch.setenv("LDEO_IX_RUN_TIMEOUT", "-3")
    assert image_run._timeout() == image_run.DEFAULT_TIMEOUT
    monkeypatch.delenv("LDEO_IX_RUN_TIMEOUT")
    assert image_run._timeout() == 14400


def test_a_log_that_cannot_be_opened_does_not_stop_octave(mounts, tmp_path, monkeypatch, capsys):
    root, data = mounts
    _fake_octave(tmp_path, monkeypatch, "echo fine; exit 0\n")
    assert image_run.run_octave(4, 1, data, data / "no_such_dir" / "run.log") == 0
    captured = capsys.readouterr()
    assert "warning" in captured.err and "fine" in captured.out


@pytest.mark.skipif(not os.path.exists("/dev/full"), reason="needs /dev/full")
def test_a_log_that_cannot_be_written_does_not_stop_octave(mounts, tmp_path, monkeypatch, capsys):
    root, data = mounts
    _fake_octave(tmp_path, monkeypatch, "echo one; echo two; exit 0\n")
    assert image_run.run_octave(4, 1, data, "/dev/full") == 0
    captured = capsys.readouterr()
    assert captured.err.count("warning") == 1 and "one" in captured.out and "two" in captured.out


def test_a_broken_stdout_does_not_abort_a_good_run(mounts, tmp_path, monkeypatch):
    root, data = mounts
    _fake_octave(tmp_path, monkeypatch, "echo one; echo two; exit 0\n")
    calls = []

    def broken(raw):
        calls.append(raw)
        raise BrokenPipeError

    monkeypatch.setattr(image_run, "_echo", broken)
    assert image_run.run_octave(4, 1, data, data / "run.log") == 0
    assert len(calls) == 1                                    # echoing stopped after the first failure
    assert (data / "run.log").read_text() == "one\ntwo\n"


@pytest.mark.parametrize("matches, expect", [("yes", True), ("no", False), ("unknown", None), ("", None), ("garbage", None)])
def test_run_info_carries_the_tree_hash_and_whether_it_matches_the_series(mounts, monkeypatch, matches, expect):
    root, data = mounts
    monkeypatch.setattr(image_run, "run_octave", lambda s, f, d, l: ((d / "V7" / "c4.mat").write_text("x"), 0)[1])
    monkeypatch.setattr(image_run, "octave_version", lambda: "")
    monkeypatch.setenv("LDEO_IX_TREE_SHA256", "ab" * 32)
    monkeypatch.setenv("LDEO_IX_TREE_MATCHES_SERIES", matches)
    assert image_run.main([_write_job(data, cnv_job())]) == 0
    info = json.loads((data / "run-info.json").read_text())
    assert info["tree_sha256"] == "ab" * 32 and info["tree_matches_series"] is expect


def test_a_refused_job_leaves_its_message_in_run_log(mounts, capsys):
    root, data = mounts
    job = cnv_job()
    job["ctd"] = {"cnv": "../x"}
    assert image_run.main([_write_job(data, job)]) == 2
    err = capsys.readouterr().err
    log = (data / "run.log").read_text()
    assert err.strip() and log.strip() == err.strip() and log.startswith("error:")
    # a job file that cannot even be read is refused the same way
    assert image_run.main([str(data / "missing.json")]) == 2
    assert "error:" in (data / "run.log").read_text()

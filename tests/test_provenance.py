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


def test_sha256_reads_in_chunks(tmp_path):
    f = tmp_path / "a"
    f.write_bytes(b"x" * 10_000)
    assert provenance.sha256_file(f, chunk=7) == hashlib.sha256(b"x" * 10_000).hexdigest()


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
    assert rec["upstream"] == {"repo": "https://example/ldeo", "ref": "ecfda32", "tree_sha256": "", "tree_matches_series": None} and rec["patches"] == ["replace a"]
    assert rec["octave"].endswith("9.2.0") and rec["set_cast_params"]["text"] == "p.x = 1;\n"
    assert rec["inputs"]["ladcp/d.000"] == hashlib.sha256(b"down").hexdigest()
    assert rec["inputs"]["ladcp/u.000"] is None                      # a missing input is recorded, not hidden
    assert rec["started"] == "2026-12-01T01:00:00Z" and rec["seconds"] == 90
    path = provenance.write_record(results, rec)
    assert path.name == "provenance.json" and json.loads(path.read_text())["cast"] == "c4"


def test_every_input_is_a_key_even_when_missing_and_the_record_is_json(tmp_path):
    c = cruise()
    object.__setattr__(c, "root", tmp_path)
    results = tmp_path / "results" / "c4"
    results.mkdir(parents=True)
    t0 = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)
    rec = provenance.build_record(c, c.casts[0], results, t0, t0, 1, {"tag": "t", "id": ""}, 1)
    assert list(rec["inputs"]) == provenance.input_paths(c.casts[0])
    assert all(v is None for v in rec["inputs"].values())
    assert "set_cast_params" not in rec and rec["upstream"] == {"repo": "", "ref": "", "tree_sha256": "", "tree_matches_series": None}
    assert json.loads(json.dumps(rec)) == rec


def test_write_record_is_atomic_and_leaves_no_temp_file(tmp_path):
    (tmp_path / "provenance.json").write_text("old")
    path = provenance.write_record(tmp_path, {"cast": "c4"})
    assert json.loads(path.read_text()) == {"cast": "c4"}
    assert [p.name for p in tmp_path.iterdir()] == ["provenance.json"]


def test_a_failed_write_keeps_the_old_record(tmp_path):
    (tmp_path / "provenance.json").write_text("old")
    try:
        provenance.write_record(tmp_path, {"bad": object()})
    except TypeError:
        pass
    assert (tmp_path / "provenance.json").read_text() == "old"
    assert [p.name for p in tmp_path.iterdir()] == ["provenance.json"]


def test_a_run_with_no_container_does_not_read_the_run_files_in_the_folder(tmp_path):
    c = cruise()
    object.__setattr__(c, "root", tmp_path)
    results = tmp_path / "results" / "c4"
    results.mkdir(parents=True)
    (results / "run-info.json").write_text(json.dumps({"octave": "old", "upstream_ref": "old"}))
    (results / "set_cast_params.m").write_text("old")
    t0 = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)
    rec = provenance.build_record(c, c.casts[0], results, t0, t0, 1, {"tag": "t", "id": ""}, 1, container_started=False, error="x")
    assert rec["container_started"] is False and rec["octave"] == "" and rec["upstream"]["ref"] == "" and "set_cast_params" not in rec
    assert provenance.build_record(c, c.casts[0], results, t0, t0, 0, {"tag": "t", "id": ""}, 1)["container_started"] is True


def test_resumed_summary_never_raises_on_malformed_records():
    for bad in ("x", None, [], {}, {"cast": "c4", "resumed_from": {"resume_depth": "x"}},
                {"cast": "c4", "resumed_from": {"resume_depth": [1]}}, {"cast": "c4", "resumed_from": {"resume_depth": True}},
                {"cast": "c4", "resumed_from": 5, "set_cast_params": "junk"}, {"cast": "c4", "set_cast_params": {"text": 7}}):
        out = provenance.resumed_summary(bad, "c4")
        assert out is None or (out["resume_depth"] in (0, 1) and out["set_cast_params_text"] is None)
    assert provenance.resumed_summary({"cast": "c5"}, "c4") is None


def test_resume_link_carries_the_lineage_past_a_never_started_attempt():
    first = {"cast": "c4", "image": {"id": "sha256:a"}, "exit_code": 0, "container_started": True}
    carried = provenance.resumed_summary(first, "c4")
    refused = {"cast": "c4", "container_started": False, "image": {"id": ""}, "error": "e", "resumed_from": carried}
    assert provenance.resume_link(refused, "c4") == carried
    legacy = {"cast": "c4", "image": {"id": ""}, "error": "e", "resumed_from": carried}   # written before container_started existed
    assert provenance.resume_link(legacy, "c4") == carried
    assert provenance.resume_link({"cast": "c4", "container_started": False, "resumed_from": None}, "c4") is None
    started_failed = {"cast": "c4", "image": {"id": "sha256:a"}, "error": "OSError: x", "exit_code": 1}
    assert provenance.resume_link(started_failed, "c4")["image"] == {"id": "sha256:a"}


def test_the_record_file_follows_the_umask_not_mkstemp_0600(tmp_path):
    import os
    old = os.umask(0o022)
    try:
        path = provenance.write_record(tmp_path, {"cast": "c"})
    finally:
        os.umask(old)
    assert (path.stat().st_mode & 0o777) == 0o644


T0 = dt.datetime(2026, 12, 1, 1, 0, tzinfo=dt.timezone.utc)
T1 = T0 + dt.timedelta(seconds=90)


def test_the_upstream_block_records_the_tree_hash_and_whether_the_tree_matches_the_series(tmp_path):
    for sent, expect in ((True, True), (False, False), (None, None), ("yes", None)):
        results = tmp_path / str(sent)
        results.mkdir()
        (results / "run-info.json").write_text(json.dumps({"upstream_repo": "r", "upstream_ref": "ecfda32", "tree_sha256": "ab" * 32,
                                                           "tree_matches_series": sent}))
        rec = provenance.build_record(cruise(), cruise().casts[0], results, T0, T1, 0, {"tag": "t", "id": "i"}, 1)
        assert rec["upstream"] == {"repo": "r", "ref": "ecfda32", "tree_sha256": "ab" * 32, "tree_matches_series": expect}
    bare = tmp_path / "bare"
    bare.mkdir()
    rec = provenance.build_record(cruise(), cruise().casts[0], bare, T0, T1, 0, {"tag": "t", "id": "i"}, 1)
    assert rec["upstream"]["tree_sha256"] == "" and rec["upstream"]["tree_matches_series"] is None

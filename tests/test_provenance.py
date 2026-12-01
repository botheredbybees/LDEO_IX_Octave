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
    assert rec["upstream"] == {"repo": "https://example/ldeo", "ref": "ecfda32"} and rec["patches"] == ["replace a"]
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
    assert "set_cast_params" not in rec and rec["upstream"] == {"repo": "", "ref": ""}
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

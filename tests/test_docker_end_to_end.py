import json
import os
import shutil
from pathlib import Path

import pytest

import ldeo_ix_octave
from ldeo_ix_octave import cli
from ldeo_reference import compare, read_lad

pytestmark = pytest.mark.docker
EXAMPLE = os.environ.get("LDEO_IX_EXAMPLE")
REFERENCE = Path(__file__).resolve().parents[1] / "examples" / "p16n_2015_cast003" / "reference" / "003.lad"
# Measured against LDEO's archived solution (003.nc): rms u 0.0640, v 0.0359 m/s, rounded up to the next 0.005.
# A regression guard, not an accuracy claim. Known differences from LDEO's run: it used 12 shipboard ADCP profiles
# (its log: "found 12 SADCP profiles", "Check SADCP rms 0.018"); it ran IX_13beta, ours is IX_15; its navigation was per
# scan where ours is a constant position; its cast window and magnetic declination differ (12.3 deg against IGRF 12.248).
# We did not test which of these accounts for the gap. The sister LADCP project's Octave harness, using the same derived
# CTD file and no SADCP, gives the same level (u 0.068, v 0.030), so the gap is not caused by this package's wrapper.
MAX_RMS_U_AGAINST_LDEO = 0.065
MAX_RMS_V_AGAINST_LDEO = 0.040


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
    assert record["in_image_package_version"] == ldeo_ix_octave.__version__
    assert record["upstream"]["tree_matches_series"] is True and len(record["upstream"]["tree_sha256"]) == 64
    got, want = read_lad(results / "V7" / "003.lad"), read_lad(REFERENCE)
    assert got.shape == want.shape
    assert abs(got[:, 0] - want[:, 0]).max() == 0 and abs(got[:, 1:3] - want[:, 1:3]).max() < 0.005   # same code, same inputs
    ldeo = compare(results / "V7" / "003.lad", work / "reference_ldeo" / "003.nc")
    assert ldeo["rms_u"] < MAX_RMS_U_AGAINST_LDEO and ldeo["rms_v"] < MAX_RMS_V_AGAINST_LDEO
    assert os.stat(results / "provenance.json").st_uid == os.getuid()      # not root-owned

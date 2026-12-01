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
# Measured against LDEO's archived solution (003.nc, IX_13beta): rms u 0.0640, v 0.0359 m/s, rounded up to the next
# 0.005. This is a regression guard, not an accuracy claim: LDEO's solution also used 12 shipboard-ADCP profiles that
# the example does not include (the NCEI file is NetCDF, which the package does not read), and it ran a different version.
# The sister LADCP project's own Octave harness measured the same level for this cast without SADCP: u 0.068, v 0.030.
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
    got, want = read_lad(results / "V7" / "003.lad"), read_lad(REFERENCE)
    assert got.shape == want.shape
    assert abs(got[:, 0] - want[:, 0]).max() == 0 and abs(got[:, 1:3] - want[:, 1:3]).max() < 0.005   # same code, same inputs
    ldeo = compare(results / "V7" / "003.lad", work / "reference_ldeo" / "003.nc")
    assert ldeo["rms_u"] < MAX_RMS_U_AGAINST_LDEO and ldeo["rms_v"] < MAX_RMS_V_AGAINST_LDEO
    assert os.stat(results / "provenance.json").st_uid == os.getuid()      # not root-owned

import numpy as np
import pytest

from ldeo_reference import compare, read_lad


def write_lad(path, rows):
    lines = ["Filename    = V7/003", "Columns     = z:u:v:ev"]
    lines += ["%6.1f %6.3f %6.3f %6.3f " % tuple(r) for r in rows]
    path.write_text("\n".join(lines) + "\n", encoding="latin-1")


def write_nc(path, z, u, v):
    netCDF4 = pytest.importorskip("netCDF4")
    with netCDF4.Dataset(path, "w") as ds:
        ds.createDimension("z", len(z))
        for name, values in (("z", z), ("u", u), ("v", v)):
            ds.createVariable(name, "f8", ("z",))[:] = values


def test_read_lad_keeps_only_four_number_rows(tmp_path):
    write_lad(tmp_path / "a.lad", [(10, 0.1, -0.2, 0.05), (20, 0.3, 0.4, 0.06)])
    rows = read_lad(tmp_path / "a.lad")
    assert rows.shape == (2, 4) and rows[1, 0] == 20 and rows[0, 2] == pytest.approx(-0.2)


def test_compare_interpolates_ldeo_onto_our_depths(tmp_path):
    # LDEO's profile is linear in depth, so interpolation onto our grid is exact: u = 0.01*z/10, v = 0
    write_lad(tmp_path / "a.lad", [(5, 0.0, 0.0, 0), (10, 0.11, 0.02, 0), (20, 0.18, -0.02, 0), (35, 0.0, 0.0, 0)])
    z = np.array([8.0, 16.0, 32.0])
    write_nc(tmp_path / "a.nc", z, 0.001 * z, np.zeros(3))
    got = compare(tmp_path / "a.lad", tmp_path / "a.nc")
    # 5 and 35 m lie outside LDEO's 8 to 32 m range; 10 m: u diff 0.11-0.01 = 0.10; 20 m: 0.18-0.02 = 0.16
    assert got["n"] == 2
    assert got["rms_u"] == pytest.approx(np.sqrt((0.10 ** 2 + 0.16 ** 2) / 2))
    assert got["rms_v"] == pytest.approx(0.02)
    assert got["max_u"] == pytest.approx(0.16) and got["max_v"] == pytest.approx(0.02)


def test_compare_without_overlap_raises(tmp_path):
    write_lad(tmp_path / "a.lad", [(100, 0.1, 0.1, 0)])
    write_nc(tmp_path / "a.nc", np.array([8.0, 16.0]), np.zeros(2), np.zeros(2))
    with pytest.raises(ValueError, match="no overlapping depth levels"):
        compare(tmp_path / "a.lad", tmp_path / "a.nc")

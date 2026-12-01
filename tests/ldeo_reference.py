"""Compare an ldeo-ix .lad profile with LDEO's archived solution (003.nc: u and v against z)."""
import numpy as np


def read_lad(path):
    rows = []
    with open(path, encoding="latin-1") as handle:
        for line in handle:
            parts = line.split()
            if len(parts) == 4:
                try:
                    rows.append([float(x) for x in parts])
                except ValueError:
                    pass
    return np.array(rows)


def compare(lad_path, nc_path) -> dict:
    """RMS and max difference in u and v (m/s). LDEO's profile is interpolated linearly onto our depths
    (our 8 m grid differs from LDEO's 8.23 m grid), over the depth range both cover, finite pairs only."""
    import netCDF4
    mine = read_lad(lad_path)
    with netCDF4.Dataset(nc_path) as ds:
        z, u, v = (np.ma.filled(ds[k][:].astype(float), np.nan) for k in ("z", "u", "v"))
    good = np.isfinite(z) & np.isfinite(u) & np.isfinite(v)
    z, u, v = z[good], u[good], v[good]
    order = np.argsort(z)
    z, u, v = z[order], u[order], v[order]
    covered = (mine[:, 0] >= z[0]) & (mine[:, 0] <= z[-1]) & np.isfinite(mine[:, 1]) & np.isfinite(mine[:, 2])
    if not covered.any():
        raise ValueError("no overlapping depth levels")
    depth = mine[covered, 0]
    du = mine[covered, 1] - np.interp(depth, z, u)
    dv = mine[covered, 2] - np.interp(depth, z, v)
    return {"n": int(covered.sum()), "rms_u": float(np.sqrt(np.mean(du ** 2))), "rms_v": float(np.sqrt(np.mean(dv ** 2))),
            "max_u": float(np.max(abs(du))), "max_v": float(np.max(abs(dv)))}

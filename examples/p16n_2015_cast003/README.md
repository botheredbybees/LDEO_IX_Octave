# Example: GO-SHIP P16N 2015, station 3 (RB1503)

One public LADCP cast, to try `ldeo-ix` end to end and to compare with the solution LDEO published for the same cast.

- Cruise: GO-SHIP P16N 2015 (RB1503), station 3, 11 April 2015.
- Position: latitude -15.50, longitude -150.20 (the files carry -15.498335, -150.19699).
- Water depth: about 4300 m. The LADCP profile runs from about 18:00:45 to 21:06:42 UTC.

## Where the files come from

| File in the example | Source |
|---|---|
| `ladcp/003DL000.000`, `ladcp/003UL000.000` | NCEI accession 0221195 (GOSHIP-LADCP.0221195), `arc0162/0221195/1.1/data/0-data/2015_P16N/2015_P16N/raw-level0/LADCP_raw/003/` |
| `ctd/003.2Hz` | **Derived**, see below. The input is `CTD_24Hz/003_01.cnv` from the same NCEI archive path. |
| `reference_ldeo/003.nc` | LDEO's archived solution for this cast, from the UH SOEST GO-SHIP LADCP site (`processed_uv_netcdf_20170330.tgz`, `https://currents.soest.hawaii.edu/go-ship/ladcp_rst_2015-2018/`). Processed by LDEO_IX_13beta. |

The data are public. The terms of use are those of the NCEI accession 0221195 and the GO-SHIP data policy (go-ship.org); this package does not add or state a licence for them. Cite the cruise and the NCEI accession if you use them.

## `ctd/003.2Hz` is not LDEO's original file

NCEI holds this cast's CTD only as `003_01.cnv`, a binary 24 Hz Sea-Bird file with no latitude, no longitude and no salinity column. LDEO's own `003.2Hz` is not available. `prepare_ctd.py` (in this folder; an adapter, not part of the package; needs numpy) makes an equivalent ~2 Hz ASCII CTD/navigation file:

- Each row averages 12 consecutive scans (2 Hz on average; rows are 0.44 to 0.66 s apart, because the cnv's time column is float32).
- Salinity is computed by PSS-78 (the cnv has none). Temperature is converted from ITS-90 to IPTS-68.
- Latitude and longitude are the constant position recorded for the cast, not a per-scan fix.
- The file starts at the first CTD scan (17:36:23 UTC, about 24 minutes before LDEO's own cast window, and ends about 3 minutes after it). `prepare_ctd.py` prints the start and end times that `cruise.yaml` carries.

So the example shows the whole path from raw files to a profile, but not what a real GPS-merged navigation file does to the solution.

## What this example does not include: shipboard ADCP

The NCEI shipboard ADCP file is NetCDF, which the package does not read, so there is no SADCP here. The SADCP path is exercised by a private Nuyina cast, not by this example. `ldeo-ix check` prints two warnings ("does not cover the whole cast"): the LADCP files start about 3 minutes after the first CTD scan. That is expected and harmless; the LADCP covers the whole profile.

## Agreement with LDEO's published solution

Measured with `tests/ldeo_reference.py` (LDEO's u and v are interpolated linearly onto our 8 m depth grid; 535 of 537 levels; one at each end lies outside LDEO's depth range): RMS difference **0.064 m/s in u and 0.036 m/s in v** (largest differences 0.14 and 0.11 m/s). In other words about 6 cm/s RMS in u and 3.5 cm/s in v.

Known differences from LDEO's run: it used 12 shipboard ADCP profiles (its log: "found 12 SADCP profiles", "Check SADCP rms 0.018"); it ran IX_13beta, ours is IX_15; its navigation was per scan where ours is a constant position; its cast window and magnetic declination differ (12.3 deg against 12.248 deg from IGRF here). We did not test which of these accounts for the gap. The sister LADCP project's Octave harness, using the same derived CTD file and no SADCP, gives the same level (u 0.068, v 0.030 m/s), so the gap is not caused by this package's wrapper. The number is a **regression guard, not an accuracy claim**: `tests/test_docker_end_to_end.py` fails if a change moves the result beyond it.

`reference/003.lad` is the profile from a full run (all 17 steps) of the released image; the Docker test checks that a new run reproduces it to 0.005 m/s. Re-running only the late steps (`ldeo-ix run --cast 3 --from-step 16`) leaves the same profile, but the `Start_Time` line in the `.lad` header then shows the cruise start time instead of the profile start, which is why the reference comes from a full run.

## Run it

```bash
tar -xzf p16n_2015_cast003.tar.gz
ldeo-ix check -c p16n_2015_cast003/cruise.yaml
ldeo-ix run   -c p16n_2015_cast003/cruise.yaml
```

The run takes about 4 to 5 minutes on a laptop (213 s and 267 s were measured). The results are in `p16n_2015_cast003/results/003/` (`V7/003.lad` is the profile, `provenance.json` the record of the run). `MANIFEST.sha256` in the unpacked folder lists the SHA-256 of every input file.

The data tarball is not in the repository. SHA-256 of the 0.1.0 tarball: `6444488ba2b12168328f24f1e3400ffe8af4ae5fa4e875978c09bcecb42ce481`. `scripts/make_example.sh` builds it reproducibly (sorted names, fixed times and owners, no gzip timestamp; checked with GNU tar 1.35 and gzip 1.12), so the same inputs give the same tarball. This SHA identifies the published tarball; `MANIFEST.sha256` inside it is the per-file check.

To rebuild the tarball from the raw files: `python3 prepare_ctd.py 003_01.cnv ctd/003.2Hz`, gather the files listed in `files.txt` into one folder, then `scripts/make_example.sh examples/p16n_2015_cast003 <that folder> p16n_2015_cast003.tar.gz`.

`p.ladcp_cast` is written as the station number (3); LDEO recorded 1. It only labels the output.

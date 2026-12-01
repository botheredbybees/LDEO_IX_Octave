# Preparing your vessel's data for `ldeo-ix`

`ldeo-ix` processes LADCP casts from files in one folder, described by one `cruise.yaml`. It has no knowledge of any particular vessel, instrument brand or data archive. That part is yours. This page describes the contract your own preparation step (an [adapter](adapters.md)) has to meet.

## The folder layout

Pick one folder (the `root:` in `cruise.yaml`) and put every input file under it. The sub-folders are yours to name. Every path in `cruise.yaml` is written relative to the root, and the package refuses an absolute path or a `..` in one.

```
my_cruise/
  cruise.yaml
  ladcp/      raw LADCP down and up files
  ctd/        CTD .hex and .XMLCON, or converted ASCII files
  nav/        your navigation tables
  codas/      (optional) a CODAS contour/ folder
  sadcp/      (optional) a converted SADCP .mat file
  results/    created by `ldeo-ix run`; one folder per cast
```

The container sees the root folder read-only, so your inputs cannot be changed by a run. Results go to `results/<cast name>/`. The container runs as the user who called `ldeo-ix`, so the results belong to you, not to root.

A colon or a comma in the full path of the root folder or of a results folder is refused, because Docker cannot mount such a path safely.

## CTD

Two options, set under `ctd:` for each cast:

- **A raw Sea-Bird `.hex` file with its `.XMLCON`**: `ctd: {hex: ctd/012.hex, xmlcon: ctd/012.XMLCON}`. The image converts them with Quick-convert. Its output is marked `UNVALIDATED_QUICKCONVERT`: it has not been checked against Sea-Bird's own conversion software, so treat it as a real but unvalidated conversion, not a substitute for SBE Data Processing if you have access to it. The converted file is written to `results/<cast>/quick_convert/`.
- **An already-converted ASCII file**: `ctd: {cnv: ctd/012.cnv}`. The package passes it to LDEO_IX untouched.

Either way, you also describe the columns, once under `defaults: ctd:` or per cast under `ctd:`. All six keys in the first three rows of the table below are required (LDEO_IX would otherwise assume a 4-column file and misread any other without an error); `badvals` and `time_base` may be left out. All column numbers count from 1:

| Key | Meaning |
|---|---|
| `header_lines` | Lines to skip at the top. |
| `fields_per_line` | Columns in each data row. |
| `time_field`, `pressure_field`, `temperature_field`, `salinity_field` | Which column holds each. |
| `badvals` | The number the file uses for missing data. Sea-Bird files often use `-9e99`; in YAML it must be written `-9.0e+99` (with the dot), or it is read as text and refused. |
| `time_base` | `0`: the time column is elapsed seconds since `time.start`, which must therefore be the instant the file's time column counts from (for a Sea-Bird `.hex` file see "`time.start` for hex input" in [quickstart.md](quickstart.md)). `1`: the time column is the day of the year. Other values are not interpreted by this package. |

If you do not know the column numbers, run `ldeo-ix form`: the web form previews your file and lets you pick the columns, and you can copy the numbers into `cruise.yaml`.

For the converter in the image, the Nuyina file had its header end at line 283 (`header_lines: 283`), 19 columns, time in column 11, pressure in 2, temperature in 3 and salinity in 5. Those numbers belong to that CTD's configuration. Yours will differ: they are one instrument's output, not defaults. Read them from the converted file in `results/<cast>/quick_convert/` after a first run, with

```bash
grep -n '^# name\|^\*END\*' results/<cast>/quick_convert/<name>.UNVALIDATED_QUICKCONVERT.cnv
```

The `# name N = ...` lines list the columns counting from 0, so the column number to give is N + 1 (`# name 10 = timeS` is `time_field: 11`; `prDM` at name 1 is `pressure_field: 2`; `t090C` at name 2 is `temperature_field: 3`; `sal00` at name 4 is `salinity_field: 5`). The number of `# name` lines is `fields_per_line` (19 for that file) and the line number of `*END*` is `header_lines` (283 for that file). A first run needs a guess for these numbers; the conversion happens before LDEO_IX reads the columns, so the converted file is there to read even if the run then fails.

## Navigation: the part you build yourself

This is different for every organisation. The package needs your navigation as a **plain whitespace-separated, all-numeric table**, one row per fix, no header, with a time column, a latitude column and a longitude column. The usual layout is `elapsed_seconds latitude longitude`:

```
0.000 -42.559128 148.490637
10.021 -42.559140 148.490655
```

- With `time_base: 0` the first column is elapsed seconds counted from the cast's `time.start`. Rows before the start are negative.
- Latitude and longitude must be in decimal degrees, not NMEA `ddmm.mmmm`.
- You name the columns under `defaults: nav:` with `time_field`, `lat_field`, `lon_field`, and the table's `header_lines` (`0` for a table with no header) and `fields_per_line` (`3` above). All five are required: LDEO_IX would otherwise assume a 3-column table and misread a wider one without an error. `ldeo-ix check` also compares every row's column count with `fields_per_line`.
- `ldeo-ix check` reads the whole table. It refuses rows that are not all numbers or are out of range, a table with fewer than two good fixes, and a table that does not cover `0` to the cast duration (with one second of slack). It only tests coverage when `time_base` is `0`.

**Keep the table to the cast, not the day.** LDEO_IX computes the magnetic declination from the median position of the whole table it is given. A table that covers a day, or a long transit, can pull the declination away from the cast's real position. `ldeo-ix check` warns when the table's total span is longer than the cast duration plus eight hours. A table that covers the cast plus an hour or two on each side is about right. A cast that straddles midnight needs both days' fixes in the table.

Whatever your vessel's navigation log looks like (NMEA sentences, a CSV export, a proprietary logger dump), you need a small script that reads it and writes this table. `scripts/gngga_to_navtable.py` is AAD's converter for its own GPS (GGA) export. It is a complete example of the shape of such a converter and is described in [docs/adapters.md](adapters.md). Its column names and input format are specific to AAD's pipeline; do not reuse it unless your data has exactly that shape.

## Shipboard ADCP (optional)

If you have shipboard ADCP (SADCP) data already processed through UHDAS and CODAS, its `contour/` folder (holding `contour_xy.mat` and `contour_uv.mat`) is what the conversion expects: `sadcp: {contour_dir: codas/contour}`. The image converts it once per cast to `results/<cast>/sadcp_convert/<instrument>.SADCP.mat`. The conversion is a Python port of LDEO_IX's own `mkSADCP.m` and does no calibration of its own.

If you already have a converted `.mat` file, use `sadcp: {mat: sadcp/my_sadcp.mat}` instead. Give one of the two, not both.

If you have no shipboard ADCP data, leave `sadcp:` out. LDEO_IX processes the cast without it, with less independent control on the result.

## Magnetic declination: do not set it

`cruise.yaml` has no `drot` key, and the package refuses one (also inside `extra:`). With real navigation, LDEO_IX computes the declination itself in step 3 of `process_cast`, and the LDEO_IX manual says it must be left to do so: setting it by hand changes when a bottom-track quality test applies and gives a different, wrong solution. If your instrument reports a declination, do not copy it into `cruise.yaml`.

LDEO_IX IX_15 computes the declination with its own built-in IGRF13 code (`p.magdec_source = 2`). It uses the median position of the navigation table, which is why the table has to be scoped to the cast.

## What `ldeo-ix check` tests before anything runs

`ldeo-ix check` reads `cruise.yaml` and every file it names, starts no container, and prints every problem it finds, not only the first. Among them:

- **The file**: unknown keys, a missing `root:`, `cruise:` or casts, two casts with the same station or name, times that are not ISO 8601, a position out of range, a `drot`.
- **The CTD source**: exactly one of `hex` with `xmlcon`, or `cnv`.
- **The SADCP source**: `contour_dir` or `mat`, not both.
- **The files**: each named file exists and can be read.
- **The LADCP files**: each is RDI PD0 data, and its first and last ensemble times overlap the cast window. The down and up files must overlap each other.
- **The navigation table**: as above.
- **Docker**: the `docker` command works and the image exists.

If anything is an error, `ldeo-ix run` refuses to start (exit code 2) and runs nothing. `docs/quickstart.md` lists the messages and what to do about each.

## Putting it together: `cruise.yaml`

```yaml
cruise: myvessel_2024
root: .
defaults:
  ctd: {header_lines: 283, fields_per_line: 19, time_field: 11, pressure_field: 2, temperature_field: 3, salinity_field: 5, badvals: -9.0e+99, time_base: 0}
  nav: {header_lines: 0, fields_per_line: 3, time_field: 1, lat_field: 2, lon_field: 3, time_base: 0}
casts:
  - station: 12
    name: myvessel_012
    ladcp: {down: ladcp/myvessel_012_down.000, up: ladcp/myvessel_012_up.000}
    ctd: {hex: ctd/myvessel_012.hex, xmlcon: ctd/myvessel_012.XMLCON}
    nav: nav/myvessel_012.navtable
    sadcp: {contour_dir: codas/contour}
    time: {start: "2024-06-17T03:43:15Z", end: "2024-06-17T04:24:28.917Z"}
    position: {lat: -42.559128, lon: 148.490637}
```

`station` is the number LDEO_IX uses for the cast (it becomes both the station and the cast number). `name` names the results folder and the output files: letters, digits, `.`, `_` and `-`. Times are ISO 8601 and UTC; a time with no timezone is read as UTC. `docs/quickstart.md` lists every key.

Then:

```bash
ldeo-ix check -c my_cruise/cruise.yaml
ldeo-ix run -c my_cruise/cruise.yaml
```

## Upgrading from `process_cast.sh`

`scripts/process_cast.sh` was the older driver; it was removed in 0.1.0. A copy is in git history: `git log --diff-filter=D --format=%h -- scripts/process_cast.sh` prints the commit that removed it, and `git show <that commit>^:scripts/process_cast.sh` prints the script. The table below is for moving a `cast-config.json` to a `cruise.yaml`.

The script processed one cast from a `cast-config.json`, needed `jq` and `curl`, and started a web server inside a container to do it. It did not pass the `extra` settings (`zbottom`, `ctdmaxlag`) at all. `ldeo-ix run` replaces it and gave the same profile as the script on the one cast it was compared with (a Nuyina 202324050 cast, the `.lad` file identical, compared on 2026-12-01 with the same image and without `zbottom`, which the script cannot pass).

| Old `cast-config.json` key | New `cruise.yaml` key |
|---|---|
| `station` | `casts[].station` |
| `cast_name` | `casts[].name` |
| `ladcpdo` | `casts[].ladcp.down` |
| `ladcpup` | `casts[].ladcp.up` (optional) |
| `ctd_hex`, `ctd_xmlcon` | `casts[].ctd.hex`, `casts[].ctd.xmlcon` |
| `ctd_cnv` | `casts[].ctd.cnv` |
| `ctd_header_lines`, `ctd_fields_per_line`, `ctd_time_field`, `ctd_pressure_field`, `ctd_temperature_field`, `ctd_salinity_field`, `ctd_badvals`, `ctd_time_base` | the same names without the `ctd_` prefix, under `defaults.ctd` (or under `casts[].ctd` for one cast) |
| `nav` | `casts[].nav` |
| `nav_header_lines`, `nav_fields_per_line`, `nav_time_field`, `nav_lat_field`, `nav_lon_field`, `nav_time_base`, `nav_error` | the same names without the `nav_` prefix, under `defaults.nav` |
| `sadcp_contour_dir` | `casts[].sadcp.contour_dir` |
| `sadcp_mat_path` | `casts[].sadcp.mat` |
| `lat`, `lon` | `casts[].position.lat`, `casts[].position.lon` |
| `time_start`, `time_end` (`[year, month, day, hour, minute, second]`) | `casts[].time.start`, `casts[].time.end` (ISO 8601, UTC) |
| `btrk_mode`, `btrk_used` | not settable; the values in use are `3` and `1` |
| (not available) | `casts[].extra`: `zbottom`, `ctdmaxlag` |
| (not available) | `casts[].ladcp.skip_clock_check` |
| `drot` | refused, as before |

Three differences in how paths are written:

- Old paths were relative to the sub-folders of the staging directory (`ctd/`, `nav/`, `ladcp/`). New paths are relative to `root:` and include the sub-folder: `ctd/myvessel_012.hex`.
- The old `ctd_cnv` was relative to the staging directory's `data/` folder. The new `ctd.cnv` is relative to `root:`.
- The old `codas/` and `sadcp/` mounts are now ordinary sub-folders of the root.

## The usual pattern for your own adapter

1. Fetch your raw LADCP, CTD, navigation and shipboard ADCP data by whatever means your organisation uses (an S3 bucket, a shipboard file share, a USB stick). This package has no opinion.
2. Convert your raw navigation to the table above, with the same `time.start` as the cast in `cruise.yaml`.
3. Put everything under one root folder.
4. Write a `cruise.yaml` like the one above.
5. Run `ldeo-ix check`, then `ldeo-ix run`.

AAD's own such script fetches from AAD's private shore-side archive. It is deliberately not part of this repository: it is specific to AAD's archive and credentials, and bundling it would make the repository work for one organisation at the expense of everyone else. See [docs/adapters.md](adapters.md) for the two worked examples that are here.

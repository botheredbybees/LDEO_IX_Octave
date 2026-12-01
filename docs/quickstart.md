# Quickstart

This page takes you from nothing to a processed cast, using the public example, and then shows how to write the `cruise.yaml` for your own data. If you have not installed the package yet, do that first: see "Install" in the [README](../README.md).

Terms used here:

- **LADCP**: a Lowered Acoustic Doppler Current Profiler, lowered on the CTD frame. Most casts use two, one looking down and one up. Each writes a binary file.
- **PD0**: the binary ensemble format Teledyne RDI instruments write. The LADCP files are PD0 files.
- **SADCP**: the ship's own hull-mounted (shipboard) ADCP. Optional here; LDEO_IX uses it to anchor the profile.
- **Checkpoint**: a snapshot of LDEO_IX's state saved after each processing step, so a later step can be re-run without redoing the earlier ones.
- **Provenance**: the record, in `provenance.json`, of which code and which input files made a result.

## Before you start

For each cast you need:

- the LADCP down-looker file, and the up-looker file if you used two instruments (PD0 files);
- a CTD file for the same cast: a raw Sea-Bird `.hex` file with its `.XMLCON`, or an ASCII file with time, pressure, temperature and salinity columns;
- a navigation table: one row per GPS fix, with a time, latitude and longitude, as plain numbers (see [vessel-data-preparation.md](vessel-data-preparation.md));
- the cast's start and end time (UTC) and one latitude and longitude;
- optionally, shipboard ADCP data that is already processed with CODAS (a `contour/` folder) or converted to a `.mat` file.

And on your machine: the package installed (`ldeo-ix version` works) and the image built (`ldeo-ix build`). `ldeo-ix version` prints the image line when the image is there:

```
ldeo-ix-octave 0.1.0
image ldeo-ix-octave:ix15 sha256:754e1b1d1c24 upstream ecfda32 series ix15
```

## The example in full

The example is station 3 of GO-SHIP cruise P16N 2015 (11 April 2015, about 4300 m of water). Its [README](../examples/p16n_2015_cast003/README.md) says where each file comes from and what was derived. The data are a tarball with the SHA-256 given in the README. It is meant to be a release asset of version 0.1.0; until that release publishes it, building it takes extra steps (get the four public files, `pip install numpy`, run the example's `prepare_ctd.py`, then `scripts/make_example.sh`, which needs GNU tar and gzip: on macOS install `gnu-tar` first). The [README](../README.md#five-minute-example) lists them in order, and no download address is given because none exists yet. With the tarball in hand, unpack it and go into the folder:

```bash
tar -xzf p16n_2015_cast003.tar.gz
cd p16n_2015_cast003
ls
```

```
cruise.yaml  ctd  ladcp  MANIFEST.sha256  reference_ldeo
```

`ladcp/` holds the two PD0 files (`003DL000.000`, the down-looker, and `003UL000.000`, the up-looker), `ctd/` holds `003.2Hz`, the CTD and navigation in one ASCII file, and `reference_ldeo/` holds LDEO's own solution for comparison. `MANIFEST.sha256` lists the SHA-256 of every input file; `sha256sum -c MANIFEST.sha256` checks them (on macOS, `shasum -a 256 -c MANIFEST.sha256`).

### 1. Check

```bash
ldeo-ix check
```

```
warning: cast 3: the LADCP down-looker file does not cover the whole cast (2015-04-11 17:39:40 to 2015-04-11 21:16:41 UTC)
warning: cast 3: the LADCP up-looker file does not cover the whole cast (2015-04-11 17:39:39 to 2015-04-11 21:16:38 UTC)
checked 1 cast(s): 0 error(s), 2 warning(s)
```

`ldeo-ix check` reads `cruise.yaml` in the current folder (use `-c FILE` for another) and every file it names, and starts no container. It exits 0 when there are no errors, warnings or not, and 2 when there is any error. Here the two warnings are expected: the LADCP files start about three minutes after the first CTD scan.

### 2. Run

```bash
ldeo-ix run
```

`ldeo-ix run` repeats the check and refuses to start if there is an error. Then it starts one container for each cast and shows everything Octave prints, about 28,000 lines (the same text goes to `results/003/run.log`). It takes about 4 to 5 minutes on a laptop (227 seconds were measured for this page; the example's README quotes a similar figure). The run ends with:

```
== cast 3 (003) ==
-- cast 3: ok in 227 s
1 of 1 cast(s) processed
```

Each of the 17 steps of LDEO_IX's `process_cast` announces itself with a line like this in the output:

```
################ [003] step 1: LOAD LADCP DATA #######################
```

The exit code is 0 when every cast was processed and 1 when any cast failed. A failed cast does not stop the others. If a cast failed, its line reads like this (the path is the results folder of your cast, and the time is how long it ran):

```
-- cast 3: FAILED (exit 1); see /home/me/p16n_2015_cast003/results/003/run.log in 31 s
```

To process only some stations, add `--cast 3` (repeat it for several).

### 3. Report

```bash
ldeo-ix report
```

```
cast  stn  status  finished (UTC)        warnings  image         upstream
003   3    ok      2026-12-01T04:00:46Z  4         754e1b1d1c24  ecfda32
```

The table reads each cast's `provenance.json` and needs no Docker. `status` is `ok`, `not run`, `FAILED (exit N)`, `FAILED (not started)`, `FAILED (no output)`, `interrupted`, `unreadable record`, `ok (inputs changed)` (an input file changed while the cast was running, so the result may not match the file you have now: run it again), or `stale (input files changed)` (the cast's list of input files in `cruise.yaml` is no longer the one the record was made with: the record describes an older description of the cast, so run the cast again). The `warnings` column is blank for a cast that did not finish (its log may be left from an earlier run). `image` is the first 12 characters of the image id that processed the cast, and `upstream` the first 7 of the upstream LDEO_IX commit (followed by `modified` when the image's copy of LDEO_IX was not upstream plus the patch series; see [products.md](products.md)). `warnings` counts the lines of the cast's log that LDEO_IX marked as its own warnings (lines with the capitalised word `WARNING`, where a banner is two lines, and lines starting `Warning:`). Octave's own lower-case `warning:` notices (about 9,000 for this cast) are not counted. It is a rough count of warning lines, not of distinct warnings: this cast has two warnings, which give 4 lines. Read [products.md](products.md) before you rely on it.

### 4. Look at what you got

```
results/003/
  job.json  provenance.json  run-info.json  run.log  set_cast_params.m
  checkpoints/003_0.mat ... 003_16.mat
  V7/003.lad  003.bot  003.log  003.mat  003.txt
```

`V7/003.lad` is the profile: a few header lines, then one row per depth with the depth in metres and the east velocity, north velocity and an error estimate in m/s. The first rows of this one:

```
Filename    = V7/003
Date        = 2015/ 4/11
Start_Time  = 18: 0:45
Start_Lat   = 15°S 29.9001'
Start_Lon   = 150°W 11.8194'
Deviation   = 12.247989
Columns     = z:u:v:ev
   8.0 -0.002 -0.092  0.182 
  16.0  0.024 -0.111  0.109 
```

(The degree sign is written as a single byte, not UTF-8.) [products.md](products.md) describes every file and how to judge the cast.

### 5. Resume part of a run

If you only want to re-run the last steps, `--from-step K` restarts at step K from the checkpoint saved after step K-1:

```bash
ldeo-ix run --cast 3 --from-step 16
```

This took 7 seconds here and ended with `-- cast 3: ok in 7 s`. It is refused (exit code 2, nothing is run) when the checkpoint of step K-1 is missing, and also when any input file differs from the one the checkpoints were made from (the check compares the file hashes with the cast's `provenance.json`): after changing an input, run the cast from step 1. Three things to know.

1. The profile is the same, but the `Start_Time` line in the `.lad` header can change (here from `18: 0:45` to `17:36:23.313`, which is the cast's `time.start`, the first CTD scan in this example, instead of the profile start).
2. `provenance.json` is rewritten for the last attempt only: it records `from_step` and a `resumed_from` block with the summary of the run it resumed (the block is `null` when there was no usable earlier record), so one record never describes more than the latest attempt.
3. **The log is overwritten too.** After `--from-step K`, `V7/<name>.log` and `run.log` cover only steps K to 17 (here 80 lines), and so does the `warnings` count of `ldeo-ix report` (it showed 0). Judge a cast from a full run, or keep a copy of the earlier log before you resume.

## Making your own `cruise.yaml`

`cruise.yaml` is one file for a whole cruise. The file below uses every key. Required keys are marked, everything else may be left out.

```yaml
cruise: myvessel_2024            # required: a name for the cruise (text)
root: .                          # required: the folder that holds your data; relative to this file
image: ldeo-ix-octave:ix15       # optional: the image tag (default ldeo-ix-octave:ix15)

defaults:                        # column descriptions shared by all casts (the CTD ones may instead be set in each cast)
  ctd:                           # columns of your CTD file (counted from 1); all six keys that follow are required
    header_lines: 283            #   lines to skip at the top (0 for none)
    fields_per_line: 19          #   columns in each data row
    time_field: 11               #   which column is time
    pressure_field: 2
    temperature_field: 3
    salinity_field: 5
    badvals: -9.0e+99            #   optional: missing-data flag; YAML needs the dot: -9.0e+99, not -9e99
    time_base: 0                 #   optional: 0 = elapsed seconds since time.start (the default); 1 = day of the year
  nav:                           # columns of your navigation table; the five keys up to lon_field are required
    header_lines: 0              #   lines to skip at the top (0 for none)
    fields_per_line: 3           #   columns in each row; every row must have exactly this many
    time_field: 1
    lat_field: 2
    lon_field: 3
    time_base: 0                 #   optional
    error: 30                    #   optional: navigation position error, default 30 (see the notes below)

casts:                           # required: one entry per cast
  - station: 12                  # required: whole number, 1 or more; no two casts may share it
    name: myvessel_012           # required: names results/<name>/ and the output files; letters, digits . _ -
    ladcp:
      down: ladcp/myvessel_012_down.000     # required: the down-looker PD0 file
      up: ladcp/myvessel_012_up.000         # optional: the up-looker file
      skip_clock_check: false               # optional: true turns the LADCP clock error into a warning
    ctd:                         # required: either hex with xmlcon, or cnv, not both
      hex: ctd/myvessel_012.hex
      xmlcon: ctd/myvessel_012.XMLCON
      # cnv: ctd/myvessel_012.cnv           # an already-converted ASCII file, instead of the two above
      # any column key from defaults.ctd may also be set here to override it for this cast
    nav: nav/myvessel_012.navtable          # required: the navigation table
    sadcp:                       # optional: one of the two, not both
      contour_dir: codas/contour #   a CODAS contour/ folder, converted for you
      # mat: sadcp/myvessel.SADCP.mat       #   or a converted .mat file
    time:                        # required: ISO 8601, UTC (no timezone means UTC)
      start: "2024-06-17T03:43:15Z"
      end: "2024-06-17T04:24:28.917Z"
    position:                    # required: one position for the cast
      lat: -42.559128            #   -90 to 90
      lon: 148.490637            #   -180 to 360
    extra:                       # optional: extra LDEO_IX settings
      zbottom: 640.8             #   water depth in metres, positive (p.zbottom)
      ctdmaxlag: 300             #   largest CTD/LADCP lag to search, in pings (p.ctdmaxlag)
```

Notes on the keys:

- **Paths** are relative to `root:`. An absolute path, a `..` or a control character in a path is refused. A colon or a comma in the full path of the root folder or of a results folder is refused, because Docker cannot mount such a path safely.
- **Names** (`name:`) use letters, digits, `.`, `_` and `-`, and start with a letter or digit. Two names that differ only in case are refused (they would overwrite each other on macOS).
- **Times** are ISO 8601 in UTC. `time.end` must be after `time.start`. With `time_base: 0`, `time.start` is also the instant that the CTD file's time column and the navigation file's time column count from, so it must be that instant, not just "about when the cast started".
- **`time.start` for hex input.** Verified on one instrument's output only: in a Sea-Bird `.hex` file the header line `* System UTC = Jun 17 2024 08:08:07` (in the converted `.cnv`, `# start_time = Jun 17 2024 08:08:07 [System UTC, first data scan.]`) gave exactly the `time.start` used for a Nuyina cast, and the log then reported a CTD-to-navigation time adjustment of only 3 seconds (`adjusting GPS time to CTD time (+3 seconds)`). In that converted file the time column (`timeS`, elapsed seconds) starts at 262.042 on the first data row, so the first data row is not at `time.start`. Read the line from your own file: `grep -a 'System UTC' file.hex` or `grep 'start_time' file.cnv`. Why a wrong value fails silently: with `time_base: 0`, `loadctd.m` adds `time.start` to the time column, then estimates a CTD-to-LADCP offset from when each reaches 90 % of its greatest depth and shifts the CTD time (and the navigation time) by it, without a warning. A wrong `time.start` is therefore partly absorbed rather than rejected. For a hex file `ldeo-ix check` reads the `* System UTC = ...` line (from the first 200 lines only) and warns when it differs from `time.start` by more than 10 seconds: `warning: cast 3: the CTD's first scan time is X but time.start is Y: with the quick-convert route time.start must be the CTD's first scan`. It says nothing when the line is absent or cannot be read, and it does not look at the time in a `.cnv` or any other ASCII file. Not established: how large an error the offset estimate absorbs, or what other CTD software writes; check the log line above (it appears only when the CTD and navigation are different files) and the step 6 and 7 lines described in [products.md](products.md).
- **Navigation time** with `time_base: 0` is elapsed seconds from `time.start`, and may be negative. `ldeo-ix check` tests that the table covers `0` to the cast duration (with one second of slack) and warns if the table's total span is longer than the cast duration plus eight hours. It does not test coverage when `time_base` is not 0.
- **`nav.error`** (`error:` under `defaults.nav`, default 30): LDEO_IX divides twice this number by the profile duration in seconds to get the barotropic velocity error it prints, `2 x error / duration`. For the example, 2 x 30 / 11157 s gives the logged `Barotropic velocity error 0.0053778 [m/s]`, so the number is a distance in metres. Leave it at 30 unless you know your navigation's position error.
- **`defaults:`** apply to every cast. A CTD column key set under a cast's own `ctd:` overrides the default for that cast. The navigation columns are set only in `defaults.nav`. **The column keys are required, not optional:** `header_lines`, `fields_per_line`, `time_field`, `pressure_field`, `temperature_field` and `salinity_field` for the CTD, and `header_lines`, `fields_per_line`, `time_field`, `lat_field` and `lon_field` for the navigation table must each be set (for the CTD, in `defaults.ctd` or in the cast's own `ctd:`). LDEO_IX has built-in defaults for them (a 4-column CTD file, a 3-column navigation table) and reads the file as a stream of numbers, so a file of another width would be misread without any error; the package therefore refuses a file that leaves one out, with a message such as `cast 3: ctd.fields_per_line is required: LDEO_IX would otherwise assume 4 columns`. Only `badvals`, `time_base` and `error` may be left out.
- **`up:`** is optional: a cast with a down-looker only is processed.
- **`skip_clock_check`**: the check compares each LADCP file's first and last ensemble times with the cast window. A file that does not overlap the window at all is an error (wrong file, or an instrument clock that is not UTC). Set `skip_clock_check: true` only when you know the clock was off; the error then becomes a warning.
- **`zbottom` is not cosmetic.** On one Nuyina cast, setting `zbottom: 640.8` made the profile end at 620 m instead of 690 m (without it LDEO_IX estimated the bottom at 715.09 m), and it moved the velocities by up to 0.003 m/s at 0 to 100 m, 0.015 m/s at 100 to 300 m, 0.050 m/s at 300 to 500 m and 0.066 m/s at 500 to 620 m. The likely mechanism is the bottom-track constraint, but it was not tested. Set `zbottom` only when you know the water depth independently of the LADCP, and leave it out otherwise.
- **`ctdmaxlag`** raises the largest lag LDEO_IX searches when matching the CTD to the LADCP; the default is 150 pings. Raise it when the CTD/LADCP lag is larger than that default.
- **`drot` is refused.** With real navigation, LDEO_IX computes the magnetic declination itself in `process_cast` step 3, and the LDEO_IX manual says it must be left to do so: setting it by hand changes the timing of a bottom-track quality test and gives a different, wrong solution. The package refuses `drot` at the top of a cast and inside `extra:`.
- Any other key is refused with its name in the message; so is any `extra` setting other than the two above.

## Reading the check output

Every line starts with `error:` or `warning:`. Errors stop `ldeo-ix run` (exit code 2, nothing is run); warnings do not. The messages you are most likely to see:

| Message (shortened) | What it means and what to do |
|---|---|
| `defaults.ctd.badvals: must be a number (YAML reads -9e99 as text: write -9.0e+99)` | Add the dot: `-9.0e+99`. |
| `cast 3: drot is not allowed; ...` | Delete `drot`. The declination is computed for you. |
| `cast 3: unknown key 'colour'` | A key the file does not use. Check the spelling against the annotated file above. |
| `cast 3: ctd.cnv: must be a relative path inside the root folder, not '/etc/passwd'` | Put the file under `root:` and write its path relative to it. |
| `cast 3: ctd: hex and xmlcon must be given together` / `only one CTD source is allowed ...` | Give either `hex` with `xmlcon`, or `cnv`. |
| `cast 3: time.end must be after start` / `... is not an ISO 8601 time ...` | Write times like `"2026-06-17T01:10:00Z"`, UTC, with `end` later than `start`. |
| `station 3 appears twice` / `name '...' appears twice` | Station numbers and names must be unique in the file. |
| `cast 3: LADCP down-looker file not found: ladcp/003DL001.000` | The path is wrong, or the file is not there. Paths are relative to `root:`. |
| `the LADCP down-looker file is not RDI PD0 data (...)` | The file is not a PD0 file (for example a converted or text file). Give the raw instrument file. |
| `the LADCP down-looker file covers A to B UTC, which does not overlap the cast (...): wrong file, or a clock that is not UTC?` | Compare the two time ranges. Either the file belongs to another cast, or the instrument clock is not UTC (convert the cast times to the instrument's clock, or set `ladcp.skip_clock_check: true` if you know it is off). |
| `warning: ... does not cover the whole cast` | The file starts after, or ends before, the cast window. A few minutes is usually harmless (the LADCP is switched on at the surface); a large gap is not. |
| `the down and up LADCP files do not overlap in time: they are not from the same deployment` | The two instruments' files are from different casts. |
| `the navigation table ... has N row(s) that are not all-numeric or are out of range, the first at line L` | Remove the header (or set `header_lines`), and check that the table holds only numbers, with latitude from -90 to 90, and that every row has exactly `fields_per_line` columns. |
| `the navigation table ... needs at least two good fixes` | The table is empty or almost. |
| `navigation covers 0 to 12799 s from time.start but the cast needs 0 to 19999 s` | The table is too short, or its elapsed seconds are counted from a different instant than `time.start`. Rebuild it with the same start time as in `cruise.yaml`. |
| `warning: the navigation table spans H h; ...` | The table's total span is more than the cast duration plus eight hours. Cut it to the cast plus an hour or two either side. |
| `Docker is not usable: ...` | The `docker` command is missing, or the Docker service is not running or you may not use it. |
| `the image ldeo-ix-octave:ix15 was not found; build it with 'ldeo-ix build' ...` | Run `ldeo-ix build`. |
| `the folder ... has a colon or a comma in its path, which Docker cannot mount safely ...` | The root folder, or a results folder under it, has a colon or comma in its full path. Move or rename it. |
| `error: no cast 99 in the cruise file; the casts are 3` | `--cast` named a station that is not in the file. |
| `error: --from-step must be between 1 and 17` | Give a step number from 1 to 17. |
| `nothing was run: fix the errors above (see 'ldeo-ix check')` | `ldeo-ix run` found errors and refused to start. |

The check does not look at the CTD file's time coverage (the CTD time base varies between formats; only the hex header time is compared with `time.start`, as above), nor at whether the navigation columns hold sensible values beyond range limits.

## Reading the results

Open `results/<cast>/V7/<cast>.lad` for the profile and `V7/<cast>.log` for what LDEO_IX did. [products.md](products.md) says what every file is, what the lines in the log mean, and how to decide whether a cast is good.

## What to do next

- Prepare your own data: [vessel-data-preparation.md](vessel-data-preparation.md) and [adapters.md](adapters.md).
- Step-by-step procedures (install, prepare your data, process a cast, check the results, process a cruise, use the web form, update the image, change the upstream version, troubleshoot, roll back) are in `docs/sops/`.
- To describe casts through a web form instead of editing files, `ldeo-ix form` starts the form on `http://localhost:8080/` (`--port` changes the port). The form writes into `form_work/` inside your root folder.

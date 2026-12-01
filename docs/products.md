# What comes out, and how to judge a cast

`ldeo-ix run` writes everything for one cast into `<root>/results/<cast name>/`. This page describes each file and then how to decide whether the cast is good. Everything here was read from the real results of the public example (`examples/p16n_2015_cast003/`, cast name `003`). Where a file's meaning is not documented in the LDEO_IX manual or visible in the example, this page says "not interpreted by this package" rather than guess.

Terms: **LADCP** is the lowered ADCP (Acoustic Doppler Current Profiler) on the CTD frame; **SADCP** is the ship's own ADCP; a **checkpoint** is a snapshot of LDEO_IX's state saved after a processing step; **provenance** is the record of which code and inputs made a result.

## The files

```
results/003/
  job.json  run.log  run-info.json  provenance.json  set_cast_params.m
  quick_convert/        (only when the CTD was given as .hex)
  sadcp_convert/        (only when the SADCP was given as a CODAS contour/ folder)
  checkpoints/003_0.mat ... 003_16.mat
  V7/003.lad  003.bot  003.log  003.mat  003.txt
```

| File | What it is |
|---|---|
| `job.json` | The description of the cast that `ldeo-ix run` handed to the container: the station, the times and position, the CTD and navigation column numbers, the file paths, the `extra` settings and `from_step`. It is written before the container starts. Its `schema` is 1. |
| `run.log` | Everything the container printed while it ran `process_cast`, including Octave's start-up notices. About 28,000 lines for the example (985 KB). It is also what appears on your screen during `ldeo-ix run`. |
| `run-info.json` | Written by the container: the package version inside the image, the Octave version, the upstream LDEO_IX repository and commit the image was built from, and the patch series applied to it (one line per file, with the SHA-256 of the file before and after). |
| `provenance.json` | The record of the run, written by `ldeo-ix run` (next section). |
| `set_cast_params.m` | The file LDEO_IX reads to learn the cast's settings, generated from `cruise.yaml`. It is the same file the web form writes. Keys such as `p.btrk_mode = 3;` and `p.btrk_used = 1;` are always written with those values. A copy is also stored inside `provenance.json`. |
| `quick_convert/<name>.UNVALIDATED_QUICKCONVERT.cnv` | The CTD file converted from `.hex` and `.XMLCON` by the image's quick-convert. The name says what it is: it has not been checked against Sea-Bird's own software. |
| `sadcp_convert/<instrument>.SADCP.mat` | The shipboard ADCP data converted from a CODAS `contour/` folder to the `.mat` file LDEO_IX reads. |
| `checkpoints/<name>_N.mat` | LDEO_IX's state after step N (N = 1 to 16). `<name>_0.mat` is a small marker file. `ldeo-ix run --from-step K` loads the checkpoint of step K-1 (and refuses to start, exit code 2, if that file is missing or if an input file differs from the hashes in `provenance.json`, which means the checkpoints were made from other data); checkpoints after the restart point are deleted. **These files are large**: for the example cast, 1.1 GB in total (41 MB for the first, 121 MB for the last). They can be deleted once you will not use `--from-step`. |
| `V7/<name>.lad` | The velocity profile: the result. See below. |
| `V7/<name>.bot` | The bottom-track velocities LDEO_IX holds for the cast, one row each: depth, u, v and an error (columns `z:u:v:err`), with `Bottom depth` in the header. It is only written when bottom-track data exist. |
| `V7/<name>.log` | LDEO_IX's own record of the steps that were run (Octave's `diary`). The place to look when you judge a cast. For the example, 26,889 lines. **After a run resumed with `--from-step K` it covers only steps K to 17** (80 lines after `--from-step 16`, and `run.log` is overwritten the same way), so judge a cast from a full run, or keep a copy of the earlier log before you resume. |
| `V7/<name>.mat` | The full result in Octave's text-file format: the structures `dr` (the profiles), `p` and `ps` (the parameters), `f` (the file names), `da` (an archive structure) and `att`. Read it with Octave's `load`. |
| `V7/<name>.txt` | A one-page processing protocol: input files, profile start and end time, start and end position, magnetic deviation, thresholds, a few results (bottom found at, maximum instrument depth, maximum profile depth), the bottom-track settings, and the processing time. |

LDEO_IX can also write figures as PostScript, PNG or PDF files. In this image the plotting functions are empty stubs (the container has no display), so no figure files are written.

### `V7/<name>.lad`

The `.lad` file has a header of seven lines and then one row per depth. The header of the example:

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

- `z` is the depth in metres; `u` and `v` are the east and north velocity in m/s. `ev` is LDEO_IX's error estimate for the inverse solution (the variable `uerr` in the code); this package does not interpret it further. The example has 537 rows, from 8 m to 4296 m, every 8 m. The vertical resolution depends on the cast (the log says `vertical resolution (ps.dz) is 8 [m]`).
- `Start_Time` and the date are the start of the profile in UTC. When a run is resumed with `--from-step`, this line can show the cast's `time.start` (in the example, the first CTD scan) instead; the profile itself is the same.
- `Deviation` is the magnetic declination in degrees that LDEO_IX computed for the cast.
- The degree sign in the latitude and longitude lines is written as one byte (Latin-1), not as UTF-8. A text editor or a program that insists on UTF-8 will show it as an error character; the numbers are unaffected.

### `provenance.json`

One JSON object per cast. Its `schema` is 1. New fields may be added in later versions without changing the number, so read it by key. It holds:

| Key | Content |
|---|---|
| `schema`, `cruise`, `cast`, `station` | The record's version, and the names from `cruise.yaml`. |
| `package_version` | The version of `ldeo-ix` that ran. |
| `image` | The image tag, and the image id that actually ran (a SHA-256). |
| `upstream`, `patches`, `octave`, `in_image_package_version` | From `run-info.json`: the upstream LDEO_IX repository and commit, the patch series, the Octave version, and the package version inside the image. `upstream` also holds `tree_sha256`, the hash of the `ldeo_ix/` folder in the image, and `tree_matches_series`: `true` when that folder is upstream plus the patch series, `false` when the image was built from a clone whose `ldeo_ix/` had been edited since the series was made (`ldeo-ix report` then shows `modified` after the upstream value), and `null` when the image does not say (built by a bare `docker build`, or before this field existed). |
| `from_step` | The step the run started at (1 for a whole run). |
| `resumed_from` | Present when `from_step` is above 1: a summary of the run this one resumed (its image, upstream commit, parameters, times, exit code and inputs), or `null` when there was no usable earlier record. One record describes only the last attempt, so earlier attempts are only visible through this summary. |
| `exit_code`, `container_started`, `error` | How it ended. `container_started` is false when no container was started. `error` is present only when something went wrong (for example `interrupted`). |
| `started`, `ended`, `seconds` | UTC times and the duration. |
| `inputs` | The SHA-256 of every input file the cast reads, keyed by its path relative to `root:`. |
| `inputs_changed_during_run` | The input files whose hash differed before and after the run. It should be an empty list. It is absent when no container was started. |
| `set_cast_params` | The SHA-256 and the full text of the generated `set_cast_params.m`. |

With this record, two profiles can be compared by what made them: same image id, same upstream commit, same input hashes. A resume (`--from-step`) is only allowed when the current input hashes equal the ones in the earlier record, so the `inputs` of a record always describe the data its checkpoints were made from.

## How to judge a cast

The package does not decide whether a cast is good, and LDEO_IX gives no single score. A person reads the log and looks at the profile. Work through these points. The lines quoted come from the example's `V7/003.log`.

### 1. Read LDEO_IX's own warnings, not the count

`ldeo-ix report` shows a `warnings` column. It counts the lines in `V7/<name>.log` that LDEO_IX marked as its own warnings: lines containing the capitalised word `WARNING` (a banner of `WARNING` words, and lines such as `** WARNING  check ambiguity velocity setting in CMD-file   **`) and lines starting `Warning:` (LDEO_IX also writes some warnings in mixed case). It does not count Octave's own lower-case `warning:` notices about the MATLAB code (`warning: missing semicolon ...`, `warning: called from ...`): the example's log has about 9,000 of them and they say nothing about the cast. A banner is two lines (an opening and a closing one), so the number is a rough count of warning lines, not of distinct warnings, and not a score. A cast whose number is very different from the others in the same cruise is worth a look. After a resumed run the count covers only the steps that were run again.

To see LDEO_IX's own warnings yourself, leave out Octave's:

```bash
grep -n -i warning results/003/V7/003.log | grep -v ':warning:'
```

For the example this prints five lines, which are two warnings and one step heading:

- the warning `Warning: non-constant ping rate in downlooker data (staggered pinging?)`, framed by an opening and a closing banner of `WARNING` words (three lines);
- the warning `** WARNING  check ambiguity velocity setting in CMD-file   **` (one line);
- the heading of step 16, `PLOT RESULTS & SHOW WARNINGS`, which contains the word but is not a warning (it is not counted by `ldeo-ix report`).

That is 4 lines in the report for 2 warnings. Each warning is something to look into; neither, by itself, decides whether the cast is wrong. Step 16 prints a few more notes at the end; for the example they were `do not know calibration of this instrument make a guess:` and `Battery Voltage is 62.3 V`.

### 2. Check the CTD and LADCP agree

Step 6 matches the CTD time series to the LADCP's vertical velocity. Look for the lag lines:

```
 BESTTLAG:  lag is: 44  for which 77% of 44 lags agree
 best lag W: 44 CTD scans ~ -22 seconds  corr:0.99109
```

A correlation close to 1 and most lags agreeing is what a good match looks like. Lines such as `not enough data to determine lag` and `lag: 0  correlation: NaN` for individual windows, as in the example, do not stop it. If the lag is larger than the default search range, set `extra: {ctdmaxlag: ...}` in `cruise.yaml`.

Step 7 compares depths:

```
 LADCP minus CTD depth mean: -12.9697  std: 11.5139
 maximum depth from int W is :4297
 should be                   :4297
  bottom found at 4305 +/- 1 m
```

The log prints both maximum depths so that you can compare them; for the example they agree. The `.txt` file repeats `bottom found at (m)`, `maximum instr dep(m)` and `maximum prof dep (m)`. Compare them with the CTD's maximum depth and, when you know it independently, with the water depth.

### 3. Check the bottom track

Step 4 builds a bottom track from the instrument's own and from the echo strength. Step 14 prints the comparison of the solution with it:

```
 25 bottom track ctd-vel weights of about : 1.9933
 Check bottom track rms:  0.050  should be smaller than  0.149 /  1.000
```

and `CHECKBTRK` prints the bias and spread of the bottom-track velocities against the solution, with notes such as `large V bottom track bias` or `H std ... large means bottom is rough/sloped`. The value after `Check bottom track rms` should be below the number after `should be smaller than`. What the `/ 1.000` means is not interpreted by this package.

If you set `zbottom`, remember it changes the whole solution (see `quickstart.md`), not only the bottom bins.

### 4. Check the shipboard ADCP weighting, if you used one

Step 13 should say how many SADCP profiles it found:

```
LOADSADCP: load SADCP data file sadcp_convert/codas.SADCP.mat
 found 2 SADCP profiles 
```

(These two lines are from a Nuyina cast that used shipboard ADCP data, not from the example; the same applies to the other SADCP lines quoted below.)

If it says `can not find SADCP data file:` (as it does for the example, which has no SADCP) the cast was processed without it, and step 14 says `no SADCP data`. With SADCP, step 14 prints `mean sadcp weight` and `weight for SADCP vel is (ps.sadcpfac) 1`, and a line `Check SADCP        rms: ... should be smaller than ...`. Read it the same way as the bottom-track line. A value far above the limit means the SADCP and the LADCP solution disagree by more than LDEO_IX expects.

### 5. Read the overall solution check

Step 14 ends with a block like this:

```
CHECKINV all values are given in [m/s] 
 Velocity profile error:  0.088  should be about noise:  0.063
 Check bottom track rms:  0.050  should be smaller than  0.149 /  1.000
 GPS-LADCP ship spd diff: 0.000  should be smaller than  0.005 /  1.000
```

`Velocity profile error` should be close to the noise figure after it. `GPS-LADCP ship spd diff` compares the ship's speed from the navigation with the speed LDEO_IX derives from the LADCP. For the example it is 0.000; the example's navigation is a constant position, and its `.txt` shows a ship speed of 0 (see the example's README). Because the navigation enters this number, a large value is a reason to re-check the navigation table's time base and the cast start time.

### 6. Compare the solutions in the `.mat`

LDEO_IX also keeps the solution from the down-looker alone and from the up-looker alone (`dr.u_do`, `dr.v_do`, `dr.u_up`, `dr.v_up`; the log says `solve only down trace` and `solve only up trace`), and the older shear-based solution (`dr.u_shear_method`, `dr.v_shear_method`, step 15) beside the inverse solution (`dr.u`, `dr.v`), all on the same depth grid. A profile where these disagree strongly deserves a look. To compare them without MATLAB, run Octave in the image:

```bash
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/results/003:/d:ro" ldeo-ix-octave:ix15 octave-cli --eval "load('/d/V7/003.mat'); d = dr.u - dr.u_shear_method; d = d(isfinite(d)); printf('%d levels, rms u difference %.4f m/s\n', numel(d), sqrt(mean(d.^2)))"
```

For the example this prints `537 levels, rms u difference 0.0591 m/s` after Octave's notices. Neither LDEO_IX nor this package gives a threshold for it; use it to compare casts from one cruise with each other.

### 7. Look at the profile

Plot `z` against `u` and `v` from the `.lad` file in your usual tool. A step in a single bin or spikes at a few levels are worth tracing back through the log. The profile should end near the bottom depth, as the `.txt` file reports it. The package does not draw the figures LDEO_IX would normally show (they are stubbed).

### 8. Compare with a reference where you have one

For the example, `tests/ldeo_reference.py` compares the result with LDEO's published solution; the example's README gives the numbers and says they are a regression guard and not an accuracy claim. For your own cruise, a repeat cast, a neighbouring cast or the SADCP are the reference you have.

## If a cast fails

`ldeo-ix run` prints `-- cast N: FAILED (exit 1); see <folder>/run.log`. The cause is usually the last lines of `run.log` (or `V7/<name>.log`): the step that was running and an Octave error. `ldeo-ix report` shows `FAILED (not started)` when no container was started, and `interrupted` after Ctrl-C or a kill signal. `provenance.json` is written in each case, with `error` set when something went wrong outside LDEO_IX.

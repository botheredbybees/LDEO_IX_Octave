# SOP: Process one cast

## Who does this

The data officer who prepared the cruise folder. You need to run commands in a terminal; you do not need to know how LDEO_IX works.

## When

When the files for a cast are in the cruise folder and `ldeo-ix check` reports no errors ([prepare-your-data.md](prepare-your-data.md)). Also when you need to re-run one cast of a cruise alone, for example after correcting its entry in `cruise.yaml`.

Time: 3.5 to 4.5 minutes per cast on a laptop for the public example (218 seconds in the run this page was checked against; 213 and 267 seconds were measured earlier). A cast with fewer ensembles is faster. A restart from step 16 takes about 7 seconds.

## What done looks like

- `ldeo-ix run` ends with `-- cast N: ok in S s` and `1 of 1 cast(s) processed`, and its exit code is 0.
- `ldeo-ix report` shows the cast with the status `ok`.
- `results/<cast>/V7/<cast>.lad`, the velocity profile, exists.

A cast that has run is not yet a cast you can use. The next procedure, [check-the-results.md](check-the-results.md), decides that.

## Before you start

- The package is installed and the image is built ([install.md](install.md)); `ldeo-ix version` prints an `image` line.
- The cruise folder is prepared, and you are inside it, in the terminal where the virtual environment is switched on (your prompt starts with `(.venv)`). `cruise.yaml` is in this folder.
- About 1.2 GB of free disk space for the cast: most of it is checkpoints. A **checkpoint** is a snapshot of LDEO_IX's state saved after each of its 17 steps, so a later step can be re-run without redoing the earlier ones.
- Docker is running.

The steps below use the public example (station 3, cast name `003`). Use your own station number and cast name.

## Steps

1. Check the cast. `--cast 3` limits the check to station 3; leave it out to check every cast in the file.

   ```bash
   ldeo-ix check --cast 3
   ```

   It takes under a second and prints, for the example:

   ```
   warning: cast 3: the LADCP down-looker file does not cover the whole cast (2015-04-11 17:39:40 to 2015-04-11 21:16:41 UTC)
   warning: cast 3: the LADCP up-looker file does not cover the whole cast (2015-04-11 17:39:39 to 2015-04-11 21:16:38 UTC)
   checked 1 cast(s): 0 error(s), 2 warning(s)
   ```

   Do not go on while the last line shows any error. Errors are explained in [prepare-your-data.md](prepare-your-data.md).

2. Process the cast.

   ```bash
   ldeo-ix run --cast 3
   ```

   `ldeo-ix run` repeats the check, refuses to start if there is an error, then starts one container (a sealed Linux environment holding Octave and LDEO_IX) for the cast. It shows everything Octave prints, about 28,000 lines, which scroll past quickly; the same text is kept in `results/003/run.log`. The lines are noisy (thousands of `warning:` lines from Octave itself are normal). Each of the 17 processing steps announces itself, so you can see progress:

   ```
   ################ [003] step 1: LOAD LADCP DATA #######################
   ```

   Wait for the prompt to come back. The last three lines are:

   ```
   == cast 3 (003) ==
   -- cast 3: ok in 218 s
   1 of 1 cast(s) processed
   ```

   (On your screen the line `== cast 3 (003) ==` appears at the start of the output, before step 1, and the last two lines at the end; they are shown together here.)

3. Check the exit code of the command you just ran.

   ```bash
   echo $?
   ```

   Expect:

   ```
   0
   ```

   0 means the cast was processed, 1 means a cast failed, 2 means the command refused to start (a mistake in the file, or Docker is not usable). See "If something goes wrong".

4. See the one-line summary of the cast.

   ```bash
   ldeo-ix report
   ```

   It needs no Docker, because it only reads the record each run leaves. Expect:

   ```
   cast  stn  status  finished (UTC)        warnings  image         upstream
   003   3    ok      2026-12-01T02:38:08Z  4         8f1907d8ceab  ecfda32
   ```

   The `warnings` column is a rough count of warning lines in LDEO_IX's own log (not a score), and `image` and `upstream` say which image and which LDEO_IX version made the cast. [check-the-results.md](check-the-results.md) explains how to read them.

5. Look at what was written.

   ```bash
   ls results/003 results/003/V7
   ```

   Expect:

   ```
   results/003:
   checkpoints  job.json  provenance.json  run-info.json  run.log  set_cast_params.m  V7

   results/003/V7:
   003.bot  003.lad  003.log  003.mat  003.txt
   ```

   `V7/003.lad` is the profile. `V7/003.log` is LDEO_IX's own record of the steps, and `V7/003.txt` a one-page summary. `provenance.json` records which image, which LDEO_IX version and which input files (as SHA-256 fingerprints) made the profile. [products.md](../products.md) describes every file.

6. (Optional.) Restart the cast from a late step, for example after a fix that only affects the last steps. `--from-step 16` restarts at step 16 from the checkpoint saved after step 15.

   ```bash
   ldeo-ix run --cast 3 --from-step 16
   ```

   It takes about 7 seconds and ends with:

   ```
   == cast 3 (003) ==
   -- cast 3: ok in 7 s
   1 of 1 cast(s) processed
   ```

   Five things to know before you use it:

   - It needs `results/003/checkpoints/` from an earlier full run, and specifically the checkpoint of the step before the one you ask for (for `--from-step 16`, `results/003/checkpoints/003_15.mat`). If it is missing, `ldeo-ix run` refuses with `cannot resume at step 16: results/003/checkpoints/003_15.mat does not exist (run the cast from step 1 first, and do not delete its checkpoints)` and exit code 2, and nothing is run. (LDEO_IX itself would quietly start again from step 1 in that case, with a record that still said step 16; the refusal prevents that.)
   - **The input files must be the ones the checkpoints were made from.** `ldeo-ix run --from-step` compares the SHA-256 of every input file with the hashes in the cast's `results/003/provenance.json`, and refuses (exit code 2, nothing run) with `cannot resume at step 16: the inputs have changed since the checkpoints were made (nav/003.navtable); run the cast from step 1` when a file differs, or when there is no readable `provenance.json` to compare with. Resuming would otherwise carry the old data forward while the new record listed the new hashes. After you change an input, run the cast from step 1.
   - **The logs are overwritten.** After the restart, `V7/003.log` and `results/003/run.log` cover only steps 16 to 17 (80 and 150 lines instead of about 26,900 and 28,300), and the `warnings` column of `ldeo-ix report` shows 0. Judge a cast from a full run, or copy the logs first: `cp results/003/V7/003.log results/003/V7/003.full.log`.
   - The `Start_Time` line of the `.lad` header changes (here from `18: 0:45` to `17:36:23.313`); the profile itself is the same.
   - `provenance.json` describes only the last attempt. It records `from_step` and a summary of the earlier run in `resumed_from`.

7. (Optional.) Free the disk space when you are sure you will not restart this cast from a middle step. The checkpoints are about 1.1 GB for each cast, and nothing deletes them. This removes only them.

   ```bash
   rm -r results/003/checkpoints
   ```

   No output. Then check the size:

   ```bash
   du -sh results/003
   ```

   Expect a few hundred kilobytes to a few megabytes (492K here). The profile, the logs and `provenance.json` are untouched, and `ldeo-ix report` shows the same line. **Do not do this before you have reviewed the cast** ([check-the-results.md](check-the-results.md)) **if you may need to restart from a step**, and do not delete anything else in `results/003/`. A later `ldeo-ix run` for this cast makes new checkpoints.

## If something goes wrong

| What you see | Cause and fix |
|---|---|
| `error: no cast 99 in the cruise file; the casts are 3` (exit 2) | `--cast` named a station that is not in `cruise.yaml`. Use one of the stations it lists. |
| `error: --from-step must be between 1 and 17` (exit 2) | Give a step number from 1 to 17. |
| Lines starting `error:` or `warning:` and then `nothing was run: fix the errors above (see 'ldeo-ix check')` (exit 2) | `ldeo-ix run` found an error in the same check as step 1 and started nothing. Fix each error; [prepare-your-data.md](prepare-your-data.md) lists them. |
| `error: Docker is not usable: ...` or `error: the image ldeo-ix-octave:ix15 was not found; build it with 'ldeo-ix build' (or pull it with 'ldeo-ix pull')` (exit 2) | Docker is not running or not allowed for you, or the image is not built. See [install.md](install.md). |
| `-- cast 3: FAILED (exit 1); see /path/to/results/003/run.log in 91 s` and the last line `0 of 1 cast(s) processed; failed: 3` (exit 1) | LDEO_IX stopped with an error, or finished without writing its result. Open the log and read the last 30 lines: `tail -n 30 results/003/run.log`. Ignore the lower-case `warning:` lines; the cause is the line that starts `error:`, and the step heading `################ [003] step N: ...` above it says which step failed. For example, a CTD file whose `header_lines` was set to 30000, more than the file has lines, ended the log with `LOADCTD: load CTD time series /cruise/ctd/003.2Hz` and `error: A(1,_): out of bound 0 (dimensions are 0x1)` at `loadctd`: the CTD column numbers in `cruise.yaml` did not match the file. This run made no profile, though it may leave a partial `V7/003.log`. Fix the cause and run again. |
| `error: process_cast finished but .../V7/003.mat was not written; see run.log` | Octave ended normally but wrote no result. Read the end of `results/003/run.log`. |
| `error: process_cast was stopped after 14400 s (LDEO_IX_RUN_TIMEOUT)` | The cast ran for four hours and was stopped. Something is wrong with it; read `run.log`. To allow longer, set `LDEO_IX_RUN_TIMEOUT` (seconds) in the terminal before `ldeo-ix run`; it is passed into the container. |
| `-- cast 3: FAILED (exit 2); see .../run.log` | The container refused the cast before Octave started: the job was wrong or a conversion failed. The reason is the `error:` line printed on your screen near the `== cast 3 (003) ==` line, for example `error: could not convert cast012.hex: ...` (see [convert-ctd-and-sadcp.md](convert-ctd-and-sadcp.md)). There is no `run.log` in this case. `ldeo-ix report` shows `FAILED (exit 2)`. |
| `error: cast 3 (003) not run: image ldeo-ix-octave:ix15 has no id (is Docker running and the image built?)` | Docker stopped answering after the check. Start it and run again. |
| `error: cast 3 (003) could not be run: ...` | The package could not start the container or write its files; the text after the colon says why (a full disk, for example). Fix that and run again. |
| `the cast that was running is recorded as interrupted in its provenance.json` | You pressed Ctrl-C (exit code 130), or the terminal closed. The container is stopped; `ldeo-ix report` shows `interrupted`. Run the cast again. |
| `ldeo-ix report` shows `FAILED (not started)` or `FAILED (no output)` | The record says no container started, or Octave ended without writing the result. Run the cast again and read the messages. |

## Related

- [Process a cruise](process-a-cruise.md): many casts at once.
- [Check the results](check-the-results.md): the review a cast needs before use.
- [quickstart.md](../quickstart.md): the example in full, with every `cruise.yaml` key.
- [products.md](../products.md): what every output file is.

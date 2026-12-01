# SOP: Process a whole cruise

## Who does this

The data officer responsible for the cruise's LADCP data. You have already processed and reviewed at least one cast by hand ([process-a-cast.md](process-a-cast.md), [check-the-results.md](check-the-results.md)).

## When

When you have the files for several casts, at sea or after the cruise, and want to process them all from one `cruise.yaml`. Also when you have to process the whole cruise again with a newer image.

Time: your attention for a few minutes per cast to add its entry (see [prepare-your-data.md](prepare-your-data.md)), then about 3.5 to 4.5 minutes of waiting per cast for the public example (casts run one after the other, one container each). Ten casts of that size take about 40 minutes. Reviewing each cast is separate ([check-the-results.md](check-the-results.md)).

## What done looks like

- `ldeo-ix run` ended with `N of N cast(s) processed`, with exit code 0, and `ldeo-ix report` shows `ok` for every cast.
- Every cast has a recorded review decision.
- The cruise's `cruise.yaml`, its `results/` folder (without the checkpoints) and the output of `ldeo-ix report` are archived together with your cruise notes.

## Before you start

- The package is installed and the image is built ([install.md](install.md)).
- One cruise folder holds every cast's files, laid out as in [prepare-your-data.md](prepare-your-data.md). You are in it, in the terminal with the virtual environment switched on.
- About 1.2 GB of free disk space per cast while processing (checkpoints are most of it; step 9 removes them).
- A **cast** is one CTD lowering with its LADCP file or files. **Station** is the whole number that identifies a cast in `cruise.yaml`.
- The casts of one cruise are normally described by the same column numbers and the same navigation layout, so `defaults:` holds them and each cast adds only its own files, times and position.

## Steps

1. Open `cruise.yaml`. Under `casts:` there is one list entry for each cast; each begins with `- station:`. Copy the last entry, paste it below, and change the station, the name, the file names, the times and the position. Keep the indentation. Both the station number and the name must be different from every other cast's (the name is the results folder; two names that differ only in upper and lower case are refused). A second cast looks like this:

   ```yaml
     - station: 4
       name: "004"
       ladcp: {down: ladcp/003DL000.000, up: ladcp/003UL000.000}
       ctd: {cnv: ctd/003.2Hz}
       nav: ctd/003.2Hz
       time: {start: "2015-04-11T17:36:23.312975Z", end: "2015-04-11T21:09:42.220459Z"}
       position: {lat: -15.498335, lon: -150.19699}
   ```

   To try this procedure without a second real cast, this entry reuses the example's own files under station 4; for a real cast, use that cast's own files, times and position. A column setting that differs for one cast goes in that cast's own `ctd:`, for example `ctd: {cnv: ctd/004.2Hz, header_lines: 12}`; it overrides `defaults:` for that cast alone.

2. Check every cast.

   ```bash
   ldeo-ix check
   ```

   It prints one line for each problem of any cast, each starting `error: cast N:` or `warning: cast N:`, and a final line that counts them. For the two-cast file:

   ```
   warning: cast 3: the LADCP down-looker file does not cover the whole cast (2015-04-11 17:39:40 to 2015-04-11 21:16:41 UTC)
   warning: cast 3: the LADCP up-looker file does not cover the whole cast (2015-04-11 17:39:39 to 2015-04-11 21:16:38 UTC)
   warning: cast 4: the LADCP down-looker file does not cover the whole cast (2015-04-11 17:39:40 to 2015-04-11 21:16:41 UTC)
   warning: cast 4: the LADCP up-looker file does not cover the whole cast (2015-04-11 17:39:39 to 2015-04-11 21:16:38 UTC)
   checked 2 cast(s): 0 error(s), 4 warning(s)
   ```

   The exit code is 0 when no cast has an error and 2 otherwise. Fix every error ([prepare-your-data.md](prepare-your-data.md)) before you go on.

3. If one cast was changed, check only that one.

   ```bash
   ldeo-ix check --cast 4
   ```

   Expect a final line that counts one cast:

   ```
   warning: cast 4: the LADCP down-looker file does not cover the whole cast (2015-04-11 17:39:40 to 2015-04-11 21:16:41 UTC)
   warning: cast 4: the LADCP up-looker file does not cover the whole cast (2015-04-11 17:39:39 to 2015-04-11 21:16:38 UTC)
   checked 1 cast(s): 0 error(s), 2 warning(s)
   ```

4. Process everything. This starts one container after another and shows each cast's Octave output (about 28,000 lines for the example), so it scrolls for a long time. Each cast is announced.

   ```bash
   ldeo-ix run
   ```

   For each cast the output has a heading at the start of the cast, `== cast 3 (003) ==`, and a result line at the end: `-- cast 3: ok in 218 s`. When all casts are done it prints the total.

5. Read the last lines, and the exit code.

   ```bash
   echo $?
   ```

   | Exit code | Meaning |
   |---|---|
   | 0 | Every cast was processed. |
   | 1 | At least one cast failed. A failed cast does not stop the others: the last line names the failures, for example `1 of 2 cast(s) processed; failed: 3`. |
   | 2 | Nothing was run: the file or an input is wrong (the check in step 2 would have said so), or Docker is not usable. |
   | 130 | You pressed Ctrl-C. The cast that was running is recorded as `interrupted`. |

6. Read the table of every cast. Keep its output with your cruise notes; it is the cruise's summary.

   ```bash
   ldeo-ix report
   ```

   It needs no Docker. A cruise with one failed cast looks like this:

   ```
   cast  stn  status           finished (UTC)        warnings  image         upstream
   003   3    FAILED (exit 1)  2026-12-01T02:46:25Z  4         d4ef88a3d74f  ecfda32
   004   4    ok               2026-12-01T02:50:10Z  4         d4ef88a3d74f  ecfda32
   ```

   `status` is `ok`, `not run`, `FAILED (exit N)`, `FAILED (not started)`, `FAILED (no output)`, `interrupted`, `unreadable record`, `ok (inputs changed)` (an input file changed during the run: run the cast again) or `stale (cruise.yaml changed)` (the cast's input files in `cruise.yaml` are not the ones in its record: run the cast again). The `warnings` column is blank for a cast that did not finish. `image` and `upstream` say which image and which LDEO_IX version processed the cast. Compare the `warnings` column across casts: a cast far from the others deserves a look.

7. For each failed cast, find the cause. Open its log and read the last lines (`results/<name>/run.log`; [process-a-cast.md](process-a-cast.md) lists what the messages mean).

   ```bash
   tail -n 30 results/003/run.log
   ```

   Ignore the lower-case `warning:` lines. Fix the cause, which is usually the cast's entry in `cruise.yaml`.

8. Process only the casts that failed. `--cast` repeats for several stations. The casts that were `ok` are not touched, and their results stay as they were.

   ```bash
   ldeo-ix run --cast 3
   ```

   Expect `1 of 1 cast(s) processed` and exit code 0, then run `ldeo-ix report` again and check that every cast shows `ok`.

9. Review every cast with [check-the-results.md](check-the-results.md), and write each decision in your cruise log. Do not archive a cast as final before that.

10. Free the disk space when you will not restart any cast from a middle step. This removes only the checkpoints, about 1.1 GB for each cast. Check first that you are in the cruise folder.

    ```bash
    rm -r results/*/checkpoints
    ```

    No output. `du -sh results` now shows a few megabytes for each cast.

11. Archive the cruise. This makes one compressed file with `cruise.yaml` and everything in `results/` except the checkpoints, so each cast's profile, logs and `provenance.json` are kept together.

    ```bash
    tar czf my_cruise_results.tar.gz --exclude=checkpoints cruise.yaml results
    ```

    No output, and a file of a few hundred kilobytes for each cast. List it to check:

    ```bash
    tar tzf my_cruise_results.tar.gz
    ```

    Expect `cruise.yaml`, then for each cast the files `job.json`, `provenance.json`, `run-info.json`, `run.log`, `set_cast_params.m` and `V7/<name>.lad`, `.bot`, `.log`, `.mat` and `.txt`, and no `checkpoints`. `provenance.json` holds the SHA-256 fingerprint of each input file, so keep the original input files as well: the record can only say which files made the result, not give them back.

12. Keep the output of `ldeo-ix report` (step 6) and the review decisions (from step 9) with the archive.

### Processing the cruise again with a newer image

Do this when the image has been rebuilt or updated (the update-the-image procedure, added in this folder) and you want the whole cruise processed with it.

13. Switch the virtual environment on, build or fetch the new image, and check the new image line.

    ```bash
    ldeo-ix version
    ```

    The second line shows the new image id and the upstream version. In the test for this page every rebuild gave a new image id, even with every layer cached and nothing changed in the code, so the id alone does not tell you whether the processing changed: read the `upstream` value and the changes in `CHANGES.md` of the repository.

14. Keep the earlier results. Move the whole folder out of the way, with the cruise's earlier archive, so the new run does not replace it.

    ```bash
    mv results results_before_new_image
    ```

    No output. The next run starts a new `results/`.

15. Process everything again.

    ```bash
    ldeo-ix run
    ```

    Wait for it to end, then read the table.

    ```bash
    ldeo-ix report
    ```

    The `image` and `upstream` columns now show the new image for every cast. If you reprocessed only some casts, the same table shows which casts were made with which image: casts left alone keep the old `image` value. **A cruise whose casts show more than one image id is a mixed cruise.** That is legitimate only if you meant it, and the table is how you see it.

16. Review the reprocessed casts again with [check-the-results.md](check-the-results.md), and compare each profile with the old one (for example with the `.lad` files in `results_before_new_image/`). Write a new decision line for each cast; do not edit the old ones.

## If something goes wrong

| What you see | Cause and fix |
|---|---|
| `error: station 3 appears twice` or `error: name '003' appears twice (names that differ only in case would overwrite each other on macOS)` | Two entries share a station or a name. Change one. |
| `error: cast 4: unknown key '...'` | A copy-and-paste slip in the new entry, or a misspelt key. Compare with the previous entry. |
| `error: cast 4: LADCP down-looker file not found: ladcp/004DL000.000` | Wrong path in the new entry, or the file is not in the folder yet. |
| `... is not valid YAML` | An indentation or quote slip when you pasted the entry. Each list entry starts with `- ` at the same indentation as the others, and its keys line up under the first key. |
| `error: no cast 5 in the cruise file; the casts are 3, 4` | `--cast` named a station that is not in the file. |
| Exit code 1, and `0 of 2 cast(s) processed; failed: 3, 4` | Every cast failed. If they fail alike, the cause is probably in `defaults:` (a column number or `badvals`) or in Docker; read the end of one `run.log`. |
| Exit code 1 and one `-- cast N: FAILED (exit 1); see .../run.log` | Step 7: read that cast's log. |
| `-- cast N: FAILED (exit 2)` | The container refused the cast: read the `error:` line on screen (there is no `run.log` for it). [process-a-cast.md](process-a-cast.md) lists the cases. |
| A cast shows `interrupted` | It was stopped by Ctrl-C or a closed terminal. Run it again with `--cast`. |
| `ldeo-ix report` shows `not run` for a cast | It has no `provenance.json`. It has not been run, or its results folder was removed. |
| `rm: cannot remove 'results/*/checkpoints': No such file or directory` | There are no checkpoints, or they are already deleted. Nothing is wrong. |

## Related

- [Process a cast](process-a-cast.md): one cast, restarts and failures.
- [Check the results](check-the-results.md): the review each cast needs.
- [Prepare your data](prepare-your-data.md): writing a cast's entry.
- [products.md](../products.md): what is in `results/`, and what `provenance.json` records.

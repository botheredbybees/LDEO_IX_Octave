# SOP: Check the results of a cast

## Who does this

A person who understands what a good ocean-current profile looks like, usually an oceanographer or an experienced data officer, together with whoever ran the cast. The package does not decide whether a cast is good. It processes and records; a person decides.

## When

For every cast, after `ldeo-ix run` ended with `ok` ([process-a-cast.md](process-a-cast.md)) and before anyone uses the profile for anything, including sending it to a colleague or an archive. Do it again for a cast you reprocess.

Time: about 20 minutes for the first casts, then less. (An estimate, not measured.) The commands take about a second each.

## What done looks like

You have written one decision for the cast in your own log: accepted, accepted with a note, or rejected, with the reasons, the date, your name and the image that made the cast (step 12). Every cast that leaves your hands has such a line.

**Never publish or hand over a cast that has no recorded decision.** A cast that `ldeo-ix` processed without an error is not a reviewed cast.

## Before you start

- The cast was processed by a **full** run, from step 1. If it was restarted with `--from-step`, the logs this procedure reads contain only the last steps and the `warnings` count is 0 ([process-a-cast.md](process-a-cast.md) explains why). Run the cast again in full first, or keep the log of the full run.
- You are in the cruise folder, in the terminal with the virtual environment switched on.
- You can read [products.md](../products.md), which describes the lines quoted here.
- **LADCP** is the lowered ADCP (Acoustic Doppler Current Profiler) on the CTD frame; **SADCP** is the ship's own ADCP; **u** and **v** are the east and north velocity in metres per second.

All commands below use the example, station 3, cast name `003`. The numbers quoted are what its full run printed; yours will differ, and the point is to compare yours with the limits LDEO_IX prints next to them.

## Steps

1. Look at the cast's row in the table and note the image and the LDEO_IX version.

   ```bash
   ldeo-ix report
   ```

   Expect `ok` in the `status` column:

   ```
   cast  stn  status  finished (UTC)        warnings  image         upstream
   003   3    ok      2026-12-01T02:38:08Z  4         8f1907d8ceab  ecfda32
   ```

   `warnings` is a rough count of LDEO_IX's own warning lines, not a score. A cast whose number is very different from the others of the cruise deserves a closer look.

2. List LDEO_IX's own warnings. The `grep -v` removes Octave's own lower-case `warning:` notices about the MATLAB code, which say nothing about the cast (this cast has about 9,000).

   ```bash
   grep -n -i warning results/003/V7/003.log | grep -v ':warning:'
   ```

   Expect for the example:

   ```
   36: WARNING WARNING WARNING WARNING WARNING WARNING WARNING WARNING 
   37: Warning: non-constant ping rate in downlooker data (staggered pinging?)
   41: WARNING WARNING WARNING WARNING WARNING WARNING WARNING WARNING 
   50:** WARNING  check ambiguity velocity setting in CMD-file   ** 
   26169:################ [003] step 16: PLOT RESULTS & SHOW WARNINGS #########
   ```

   That is two warnings (the first one framed by two banner lines) and one step heading, which only contains the word. Read each warning and decide whether it can affect the profile. Here it is the instrument's ping rate and the ambiguity setting: both say to look at the LADCP settings, and neither alone makes the profile wrong. Write down what you decide.

3. Check that the CTD and the LADCP agree in time. Step 6 matches the CTD's vertical motion to the LADCP's.

   ```bash
   grep -n 'BESTTLAG\|best lag W' results/003/V7/003.log
   ```

   Expect:

   ```
   3515: BESTTLAG:  lag is: 44  for which 77% of 44 lags agree
   3534: best lag W: 44 CTD scans ~ -22 seconds  corr:0.99109
   ```

   **Good:** a correlation close to 1 (0.99 here) and most of the lags agreeing (77% of 44). **Bad:** a correlation well below that, or very few lags agreeing, or a lag larger than the search range (then raise `ctdmaxlag`, see [quickstart.md](../quickstart.md)): the CTD time (`time.start` in `cruise.yaml`) is probably wrong, or the CTD column numbers are. Lines elsewhere in the log such as `not enough data to determine lag` for single windows do not matter by themselves.

4. Check that the two instruments agree on the depth reached.

   ```bash
   grep -n 'LADCP minus CTD depth\|maximum depth from int W\|should be  \|bottom found at' results/003/V7/003.log
   ```

   Expect:

   ```
   3977: LADCP minus CTD depth mean: -12.9697  std: 11.5139
   3984: maximum depth from int W is :4297
   3991: should be                   :4297
   4021:  bottom found at 4305 +/- 1 m
   ```

   **Good:** the two maximum depths agree (4297 and 4297 here), and the bottom LDEO_IX found is close to the water depth you know. **Bad:** the two depths differ by tens of metres or more, or the bottom found is far from the known water depth.

5. Check the solution against the bottom track and the ship's navigation.

   ```bash
   grep -n 'Velocity profile error\|Check bottom track rms\|Check SADCP\|GPS-LADCP' results/003/V7/003.log
   ```

   Expect for the example (it has no SADCP, so there is no `Check SADCP` line):

   ```
   5620: Velocity profile error:  0.088  should be about noise:  0.063
   5663: Check bottom track rms:  0.050  should be smaller than  0.149 /  1.000
   5706: GPS-LADCP ship spd diff: 0.000  should be smaller than  0.005 /  1.000
   ```

   **Good:** the value after `Check bottom track rms` is smaller than the number after `should be smaller than` (0.050 against 0.149), likewise for the SADCP line and the ship speed line, and `Velocity profile error` is close to the noise figure after it. **Bad:** a value above its limit. As an illustration of what bad looks like, a real cast in about 640 m of water printed `Check bottom track rms:  0.770  should be smaller than  0.344 / 1.000`. What the `/ 1.000` means is not interpreted by this package. For the example the ship speed is 0.000 because its navigation is one constant position; with real navigation, a large value means the navigation's time base or the cast start time should be re-checked.

6. If the cast used shipboard ADCP data, check that LDEO_IX found profiles.

   ```bash
   grep -n 'found .* SADCP\|can not find SADCP\|no SADCP' results/003/V7/003.log
   ```

   For the example, which has none, expect:

   ```
   5240: can not find SADCP data file: 
   5345: no SADCP data
   ```

   For a cast with SADCP data, expect `LOADSADCP: load SADCP data file sadcp_convert/codas.SADCP.mat` and `found N SADCP profiles` with N above 0, and a `Check SADCP rms` line within its limit (0.020 against 0.034 in one real cast). `can not find SADCP data file:` on a cast that was given SADCP data means the data were not used: find out why before accepting the cast.

7. Compare the solution with the one from the shear method, kept in the same result file. Neither LDEO_IX nor this package sets a limit for it; use it to compare the casts of one cruise with each other.

   ```bash
   docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/results/003:/d:ro" ldeo-ix-octave:ix15 octave-cli --eval "load('/d/V7/003.mat'); d = dr.u - dr.u_shear_method; d = d(isfinite(d)); printf('%d levels, rms u difference %.4f m/s\n', numel(d), sqrt(mean(d.^2)))"
   ```

   After two lines of Octave's own start-up notices (`warning: function /opt/stubs/pause.m shadows a built-in function` and one for `set.m`), expect:

   ```
   537 levels, rms u difference 0.0591 m/s
   ```

   A cast whose number is far larger than its neighbours' deserves a look.

8. Look at the numbers of the profile.

   ```bash
   awk 'NR>7{n++; if(min==""||$2<min)min=$2; if($2>max)max=$2; if(vmin==""||$3<vmin)vmin=$3; if($3>vmax)vmax=$3; z=$1} END{print n, "levels to", z, "m; u", min, "to", max, "; v", vmin, "to", vmax}' results/003/V7/003.lad
   ```

   The file `V7/003.lad` has a seven-line header and then one row per depth: depth in metres, east velocity, north velocity and an error estimate. Expect:

   ```
   537 levels to 4296.0 m; u -0.174 to 0.211 ; v -0.144 to 0.132
   ```

   **Good:** the profile reaches about the bottom depth from step 4, and velocities of a few tens of centimetres per second at most in the deep ocean. **Bad:** values of 1 m/s or more with no known cause, or a profile that stops far from the bottom.

9. Plot `u` and `v` against depth from `V7/003.lad` in your usual tool. This package draws no figures. **Good:** smooth profiles with the structure you expect. **Bad:** a step in a single bin, or spikes at a few depths. Trace each one back through the log of the step that made it.

10. Read the summary page for the bottom depth and the profile's start and end.

    ```bash
    grep -n 'bottom found\|maximum instr dep\|maximum prof dep\|Prof start\|Prof end' results/003/V7/003.txt
    ```

    Expect:

    ```
    11:Prof start (LADCP)   : 2015  4 11 18  0 45
    12:Prof end (LADCP)     : 2015  4 11 21  6 42
    31:bottom found at  (m) : 4304.958857 
    32:maximum instr dep(m) : 4297.220875 
    33:maximum prof dep (m) : 4296.000000 
    ```

    The profile start and end must lie inside the cast times you gave in `cruise.yaml`. The maximum profile depth must be close to the maximum depth of the CTD for the same cast.

11. Where you can, compare with a reference: a repeat cast, a neighbouring cast, the shipboard ADCP, or, for the public example only, LDEO's own published solution (the example's README gives the agreement).

12. Record the decision. First read the image that made the cast, and the LDEO_IX version.

    ```bash
    grep -A3 '"image"' results/003/provenance.json
    ```

    Expect the image tag and the image id, which is a long `sha256:` hash:

    ```
      "image": {
        "tag": "ldeo-ix-octave:ix15",
        "id": "sha256:8f1907d8ceabf0f62c3fb09ff83164565d43520b2e5697e1735a9292d2e83be5"
      },
    ```

    Then add one line to your cruise log (a text file you keep with the cruise; the package does not write it) with the date, the cruise, the cast, the decision and your reasons, the image id (the first 12 characters, as in `ldeo-ix report`) and the upstream version. For example:

    ```
    2026-12-02  P16N_2015  cast 003  ACCEPTED WITH A NOTE  image 8f1907d8ceab  upstream ecfda32  warnings: ping rate and ambiguity setting looked at, no sign in u or v; bottom track rms 0.050 (limit 0.149); reviewer: A. Reviewer
    ```

13. When the decision is to reprocess, fix the cause and run the cast again in full ([process-a-cast.md](process-a-cast.md)), then repeat this procedure. The usual causes are the CTD's `time.start` or column numbers, the LADCP clock, a navigation table that is too long or too short, and a `zbottom` that you set without an independent water depth. A new run replaces the profile; the log line for the earlier decision stays in your cruise log, so write the new one under it.

## If something goes wrong

| What you see | Cause and fix |
|---|---|
| `grep` in step 2 prints nothing, and `ldeo-ix report` shows 0 in `warnings` | The log is from a restarted run (steps 16 to 17 only), or there is no log. Run the cast again in full. |
| `grep: results/003/V7/003.log: No such file or directory` | The cast has not run, or is called something else. `ldeo-ix report` shows `not run` for a cast without a record. Use the cast name from `cruise.yaml`. |
| `can not find SADCP data file:` for a cast that was given shipboard ADCP data | The SADCP file was not found or not used. Check the `sadcp:` entry of the cast and the folder `results/003/sadcp_convert/` ([convert-ctd-and-sadcp.md](convert-ctd-and-sadcp.md)). |
| `ldeo-ix report` shows `unreadable record` | `provenance.json` is not valid. Run the cast again. |
| `ldeo-ix report` shows `ok (inputs changed)` or `stale (input files changed)` | An input file changed while the cast ran, or the cast's input files in `cruise.yaml` are no longer the ones its record lists. Do not judge the profile as the result of the files you have now: run the cast again. |
| The `.lad` header shows `Start_Time  = 17:36:23.313` while the profile starts later (here 18:00:45) | The cast was restarted with `--from-step`. The profile is the same, but judge the cast from a full run. |

## Related

- [products.md](../products.md): every output file and the same checks, in full.
- [Process a cast](process-a-cast.md): running and re-running.
- [Process a cruise](process-a-cruise.md): reviewing every cast of a cruise.
- [quickstart.md](../quickstart.md): the example's expected numbers.

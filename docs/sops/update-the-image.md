# SOP: Update the package and the image

## Who does this

Whoever looks after the processing machine and has done [install.md](install.md). You need to run commands in a terminal and read the output. For the last two steps you also need an oceanographer's eye (see [check-the-results.md](check-the-results.md)).

## When

When a new version of this repository has been published and you want to use it: the processing code (`ldeo_ix/`, `patches/`, `stubs/`), the `ldeo-ix` command or the Docker image changed. Do it **between cruises or between casts, not in the middle of a batch**: casts made with two different images are legitimate only when you meant it, and `ldeo-ix report` shows which cast used which image.

To move to a different upstream LDEO_IX release (for example a new IX or LDEO_XI), use [change-the-upstream-version.md](change-the-upstream-version.md) first; this procedure is for the repository's own new version.

Time: about 10 minutes of your attention. The rebuild takes seconds when only a few layers changed and several minutes when the base layers changed (a rebuild with every layer cached took 2 seconds). The example test of step 9 took 4 minutes 11 seconds. Checking your own casts takes another run of each (3.5 to 4.5 minutes a cast).

## What done looks like

- `ldeo-ix version` shows the image you meant to build, with the upstream version you expect.
- The example cast reproduces its reference profile (the test in step 9 says `1 passed`).
- At least one cast of your own, processed with the new image, agrees with the same cast processed with the old one (step 11), or the differences are explained by an entry in `CHANGES.md`.
- You have written down the new image id and upstream version, and **the old image is still on your machine under its own tag** until you accept the new one.

## Before you start

- The package is installed from a clone and the image is built ([install.md](install.md)). You are in the clone, with the virtual environment switched on (your prompt starts with `(.venv)`).
- No cast is running.
- About 10 GB of free disk space for the second image (the image is 9.7 GB; layers shared with the old one are stored once, but plan for the worst case).
- The public example unpacked somewhere ([README](../../README.md#five-minute-example); the example's README says where its files come from), for step 9.
- Terms. An **image** is the ready-made Linux environment holding Octave and LDEO_IX; a **tag** is a name for an image (`ldeo-ix-octave:ix15`); the **image id** is its fingerprint (`sha256:...`, shown as 12 characters in `ldeo-ix report`). One image can have several tags, and moving a tag to another image does not delete the old one.
- **Every `ldeo-ix build` gives the image a new id, even when nothing at all changed** and every layer comes from the cache. (This was seen on every rebuild; the build records a new creation time, which changes the id.) So a different id in `ldeo-ix report` does not by itself mean the processing changed. What identifies the processing is the `upstream` value (the first 7 characters of the LDEO_IX commit) and the series (`ix15`) in `ldeo-ix version`, together with the repository's commit and the entries in `CHANGES.md`.

## Steps

1. Write down what you have now.

   ```bash
   ldeo-ix version
   ```

   Expect, with your own image id:

   ```
   ldeo-ix-octave 0.1.0
   image ldeo-ix-octave:ix15 sha256:d4ef88a3d74f upstream ecfda32 series ix15
   ```

   `ldeo-ix version` always shows the tag `ldeo-ix-octave:ix15`. A cruise whose `cruise.yaml` has another `image:` is not described by it; `ldeo-ix report` shows the image each cast really used.

2. Keep the old image under a second name. This costs no disk space (it is the same image with one more name) and is what you roll back to ([rollback-and-uninstall.md](rollback-and-uninstall.md)). Choose a name that says what it is.

   ```bash
   docker tag ldeo-ix-octave:ix15 ldeo-ix-octave:ix15-before-update
   ```

   No output. Check:

   ```bash
   docker image ls ldeo-ix-octave:ix15-before-update
   ```

   Expect one line with the same id as in step 1:

   ```
   IMAGE                               ID             DISK USAGE   CONTENT SIZE   EXTRA
   ldeo-ix-octave:ix15-before-update   d4ef88a3d74f   9.74GB       4.54GB
   ```

3. Read what will change before you take it. `git fetch` downloads the new commits without applying them; `git log` lists them.

   ```bash
   git fetch && git log --oneline HEAD..origin/master
   ```

   Each line is one change. No output at all means you are up to date. Read the new entries at the top of [CHANGES.md](../../CHANGES.md) once you have pulled (step 4): they say whether the processing code changed.

4. Take the new version.

   ```bash
   git pull
   ```

   When there is nothing new, it prints:

   ```
   Already up to date.
   ```

   Otherwise it lists the files that changed. If it stops with a message about local changes, you edited a file in the clone; see "If something goes wrong".

5. Install the new package into the same virtual environment. This replaces the old one, even when the version number is the same.

   ```bash
   pip install .
   ```

   The last lines read:

   ```
       Uninstalling ldeo-ix-octave-0.1.0:
         Successfully uninstalled ldeo-ix-octave-0.1.0
   Successfully installed ldeo-ix-octave-0.1.0
   ```

6. Build the new image. Needs internet if a layer changed. The tag `ldeo-ix-octave:ix15` now moves to the new image; the old one keeps its second name from step 2.

   ```bash
   ldeo-ix build
   ```

   It prints Docker's build log, and when it works it ends with (the long hash will differ; the lines with `exporting` may be one or two more or fewer):

   ```
   #21 exporting manifest list sha256:754e1b1d1c24d07f1b01d88aeda197f8131ff43ff4dd8b6c43a9045e519a9507 0.0s done
   #21 naming to docker.io/library/ldeo-ix-octave:ix15 0.0s done
   #21 unpacking to docker.io/library/ldeo-ix-octave:ix15 0.2s done
   #21 DONE 0.8s
   ```

7. Check the new image.

   ```bash
   ldeo-ix version
   ```

   Expect the same upstream value and series as in step 1 (unless this update changed them on purpose), and a new image id:

   ```
   ldeo-ix-octave 0.1.0
   image ldeo-ix-octave:ix15 sha256:754e1b1d1c24 upstream ecfda32 series ix15
   ```

   Here the id changed from `d4ef88a3d74f` to `754e1b1d1c24`. A new id by itself says nothing about the processing (the build stamp changes it even when no file has changed); the labels and the upstream value do.

   If the build printed `WARNING: ldeo_ix/ differs from series ix15: the provenance of casts processed with this image will say modified`, the `ldeo_ix/` folder in your clone is not what upstream plus the patch series gives (someone edited it without remaking the series with `scripts/make_patches.py`). The image is then labelled `ldeo-ix.tree.matches-series=no`, every cast it processes records `tree_matches_series: false` in `provenance.json`, and `ldeo-ix report` shows `modified` after the upstream value. Do not release such an image: remake the series ([change-the-upstream-version.md](change-the-upstream-version.md), steps 6 to 9) or undo the edit, and build again.

   `ldeo-ix version` also says `image was built by version X, this is Y: rebuild with ldeo-ix build` when the package you have installed is not the one that built the image.

8. See both images side by side.

   ```bash
   docker image ls --filter reference='ldeo-ix-octave:ix15*'
   ```

   Expect your new tag and the old one under different ids (plus any other `ix15...` tags you made):

   ```
   IMAGE                               ID             DISK USAGE   CONTENT SIZE   EXTRA
   ldeo-ix-octave:ix15                 754e1b1d1c24   9.74GB       4.54GB
   ldeo-ix-octave:ix15-before-update   d4ef88a3d74f   9.74GB       4.54GB
   ```

9. Run the public example and compare it with the profile LDEO published. The repository's test does both: it processes the example cast with the image, checks that the profile equals `examples/p16n_2015_cast003/reference/003.lad` to within 0.005 m/s (the same code on the same inputs must give the same profile), and that it stays within the guard thresholds of LDEO's own solution (RMS 0.065 m/s in u, 0.040 in v). It needs the test tools, installed once with the first command, and about 4 minutes. Replace the path with where you unpacked the example (the folder that holds its `cruise.yaml`). The test works on a copy, so it leaves the example folder alone.

   ```bash
   pip install ".[dev]"
   LDEO_IX_EXAMPLE=$HOME/example/p16n_2015_cast003 python -m pytest tests/test_docker_end_to_end.py -m docker -q
   ```

   The second command prints a dot while it works and, when it passes, ends with:

   ```
   .                                                                        [100%]
   1 passed in 251.29s (0:04:11)
   ```

   A failure prints the line that failed (see the table). **Do not use the new image for real work if this fails.** Go to [rollback-and-uninstall.md](rollback-and-uninstall.md).

10. Process one or two of your own casts with the new image, into a clean results folder, and keep the old results. In your cruise folder (the one with your `cruise.yaml`):

    ```bash
    mv results results_before_update
    ldeo-ix run --cast 12
    ```

    The run ends as in [process-a-cast.md](process-a-cast.md) (`-- cast 12: ok in ... s`). `12` is your own station. Then:

    ```bash
    ldeo-ix report
    ```

    The `image` column shows the new id for the cast you re-ran. (Casts you did not re-run show `not run` in this table, because their results are in `results_before_update/`.)

11. Compare the new profile with the old one. This prints the number of depth levels and the largest differences in u and v between the old and the new `.lad` file (the first name in the command is the old file, the second the new; change both to your own cast name). Both files must have the same depths.

    ```bash
    paste -d' ' results_before_update/myvessel_012/V7/myvessel_012.lad results/myvessel_012/V7/myvessel_012.lad | awk 'NR>7{ if($1!=$5){bad++}; du=$2-$6; dv=$3-$7; if(du<0)du=-du; if(dv<0)dv=-dv; if(du>mu)mu=du; if(dv>mv)mv=dv; n++} END{printf "%d levels, %d depth mismatches, largest u difference %.3f m/s, largest v difference %.3f m/s\n", n, bad, mu, mv}'
    ```

    For a rebuild of the same code the result is no difference (checked here on the example cast's reference profile against a fresh run):

    ```
    537 levels, 0 depth mismatches, largest u difference 0.000 m/s, largest v difference 0.000 m/s
    ```

    A cast processed by changed processing code may differ; `CHANGES.md` says by how much in the entry for that change. A difference nobody can explain from `CHANGES.md` is a reason to stop and not to use the new image. Repeat with at least one more cast, preferably one with shipboard ADCP data and one from a different part of the cruise.

12. Decide, and write the decision in your notes with the date, the new image id and upstream value, and the cast names you compared. **Accepted:** keep going; keep `ldeo-ix-octave:ix15-before-update` at least until the cruise's data are archived. **Not accepted:** put the old results back (`rm -r results && mv results_before_update results`) and follow [rollback-and-uninstall.md](rollback-and-uninstall.md); until you have, point the cruise at the old image with `image: ldeo-ix-octave:ix15-before-update` in `cruise.yaml`.

## If something goes wrong

| What you see | Cause and fix |
|---|---|
| `git pull` stops with `error: Your local changes to the following files would be overwritten by merge:` (git's own text; not provoked here) | You edited a file in the clone. Look at it with `git status` and `git diff`. Move your change aside (`git stash`) or undo it, then pull again. Do not edit files in the clone; keep your own scripts outside it. |
| `ldeo-ix: command not found` after `pip install .` | The virtual environment is not switched on in this terminal. Run `. .venv/bin/activate` from the clone. |
| `error: ldeo-ix build needs the repository clone (the folder with the Dockerfile and ldeo_ix/): run it from the clone, or pass --context PATH` | You are not in the clone. `cd` to it. |
| A Docker error during the build about a download or a name that cannot be resolved | No internet. Reconnect and run `ldeo-ix build` again; finished layers are kept. |
| `ldeo-ix version` shows `image ldeo-ix-octave:ix15: not found (build it with 'ldeo-ix build', or fetch it with 'ldeo-ix pull')` | The build did not finish. Read the last lines of step 6. Your old image is still there under its second name (`docker image ls ldeo-ix-octave`). |
| `ldeo-ix version` shows a new image id but the same upstream value | Expected: every build gives a new id (see "Before you start"). Read `CHANGES.md` and `git log` to see what changed. |
| `.../python: No module named pytest` in step 9 | The test tools are not installed. Run `pip install ".[dev]"` from the clone. |
| The test prints `s` and `1 skipped in 0.08s` | `LDEO_IX_EXAMPLE` is not set for that command. Put the variable in front of `python`, on the same line. |
| Step 9 fails with `assert got.shape == want.shape` or an `abs(...) < 0.005` assertion | The new image does not give the example's reference profile. The new processing differs from the old one. Do not use the image; keep the old tag, and ask whoever published the new version why (see [troubleshoot.md](troubleshoot.md) for what to send). |
| Step 9 fails with an `rms_u` or `rms_v` assertion | The profile is further from LDEO's own solution than the guard allows. Same action as the line above. |
| `E       FileNotFoundError: [Errno 2] No such file or directory: '/nonexistent'` (with your own path) | `LDEO_IX_EXAMPLE` is not the folder that holds the example's `cruise.yaml`. |
| In step 10, `mv: cannot stat 'results': No such file or directory` | You are not in the cruise folder, or there is no `results/` yet. Skip the `mv` and run the cast. |
| `awk` in step 11 prints `0 levels` | A path in the `paste` command is wrong. Check the two `.lad` files exist. |
| The two profiles have different numbers of levels | The `paste` command pairs lines, so a different number of levels or depths means a real change in the profile. Look at `V7/<name>.log` of each and at `CHANGES.md`. |

## Related

- [install.md](install.md): the first install and build.
- [Rollback and uninstall](rollback-and-uninstall.md): going back to the old image, and removing things.
- [Change the upstream version](change-the-upstream-version.md): moving to a new LDEO_IX release.
- [Process a cruise](process-a-cruise.md): processing a whole cruise again with a newer image.
- [CHANGES.md](../../CHANGES.md): what changed, release by release.

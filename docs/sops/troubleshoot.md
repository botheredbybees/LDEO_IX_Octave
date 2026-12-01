# SOP: Troubleshoot a failed check, run or build

## Who does this

Whoever ran the command that failed: a data officer, or the maintainer. You need to read a terminal and a text file. You do not need to understand LDEO_IX.

## When

When `ldeo-ix` printed `error:` or a line that says `FAILED`, when its exit code was not 0, when a cast's row in `ldeo-ix report` shows anything but `ok`, or when a build or the web form did not start. Also when a cast ran without an error but its profile looks wrong (the last rows of the table at the end).

Time: 5 to 15 minutes to find the message in the table and fix the cause; about 5 minutes more to collect what a maintainer needs (steps 8 to 10) if you have to ask for help.

## What done looks like

You know which of these it was: the file `cruise.yaml` or one of the files it names (the usual cause), Docker or the image, the machine (disk, a container that could not start), or LDEO_IX itself. You have either fixed it and run the command again with the expected result, or you have a small bundle of files (step 10) that lets someone else see what you saw.

## Before you start

- The terminal in which it failed, with the message still on screen (or copy it). **Copy the first `error:` line exactly**: the table below matches on it.
- You are in the cruise folder, in the terminal with the virtual environment switched on.
- **Exit codes** (they are also in the [README](../../README.md)): `0` done; `1` a cast failed, or a Docker command (build, pull, the form) failed; `2` the command refused to start (a mistake in `cruise.yaml`, a failed check, a bad argument, Docker unusable); `130` you pressed Ctrl-C; `143` and `129` the command was stopped by a termination signal or a closed terminal. An unexpected Python error prints a long `Traceback` and exits 1: that is a defect in the package, not in your data, and goes to the maintainer (step 10).
- **Do not delete things to make an error go away.** `results/<cast>/` is replaced by the next run of that cast; the files in your cruise folder are never changed by the package. Deleting checkpoints or `provenance.json` removes what you need to find the cause.

## Steps

1. See the exit code of the command that failed. Do it straight away, before another command replaces it.

   ```bash
   echo $?
   ```

   `2` means it refused to start: go to step 3. `1` after `ldeo-ix run` means a cast failed: go to step 5. `127` and a message `ldeo-ix: command not found` mean the virtual environment is not switched on (`. .venv/bin/activate` from the clone).

2. Find the first line that starts `error:` in what was printed, and look it up in the table below. Most lines name the file or setting that is wrong, and the table gives the fix.

3. Run the check again. It reads `cruise.yaml` and every file it names, lists **every** problem and starts nothing, so it is the quickest way to see whether the cause is in your files.

   ```bash
   ldeo-ix check
   ```

   It ends with a line like `checked 1 cast(s): 0 error(s), 2 warning(s)`. Fix each `error:` line, then run it again until it says `0 error(s)`. `ldeo-ix check --cast 12` checks one station.

4. Check the tool and the image.

   ```bash
   ldeo-ix version
   ```

   Expect two lines, the second naming the image (`image ldeo-ix-octave:ix15 sha256:... upstream ecfda32 series ix15`). `docker: ...` or `image ...: not found` in the second line is a Docker or image problem: see the table and [install.md](install.md). Note that `ldeo-ix version` always asks about the tag `ldeo-ix-octave:ix15`; if your `cruise.yaml` has an `image:` line, `ldeo-ix check` is the one that tests that tag.

5. See what the cast records say.

   ```bash
   ldeo-ix report
   ```

   Read the `status` column: `ok`; `not run` (no record: it has not been run, or its results folder was removed); `FAILED (exit N)`; `FAILED (not started)` (no container started: Docker or the files); `FAILED (no output)` (Octave ended without writing its result); `interrupted` (Ctrl-C or a closed terminal); `unreadable record` (`provenance.json` is damaged: run the cast again); `ok (inputs changed)` (an input file changed while the cast ran: run it again); `stale (input files changed)` (the cast's input files in `cruise.yaml` differ from those in its record: run it again).

6. For a cast that is `FAILED (exit 1)` or `FAILED (no output)`, read the end of its log. The cause is the last line that starts `error:`, not the lines starting `warning:` (Octave prints thousands of those and they are normal). The line `################ [003] step N: ...` above the `error:` line says which of the 17 steps failed.

   ```bash
   tail -n 30 results/003/run.log
   ```

   In the real case where `header_lines` for the CTD file was set larger than the file, the log ended with:

   ```
   LOADCTD: load CTD time series /cruise/ctd/003.2Hz
   error: A(1,_): out of bound 0 (dimensions are 0x1)
   ```

   (`loadctd` is the step that reads the CTD file.) An `error:` in the CTD or navigation steps is almost always a wrong column number, a wrong number of header lines, or `time.start`: compare `cruise.yaml` with the real file ([prepare-your-data.md](prepare-your-data.md), step 4). A cast that is `FAILED (exit 2)` has no `run.log`: the reason is the `error:` line printed on your screen when it ran.

7. Fix the cause and run the cast again (`ldeo-ix run --cast 3`). A new run replaces that cast's records.

8. If it still fails and you need help, collect what a maintainer needs. They need to see the same messages you saw, so send these, not a description. First, the versions:

   ```bash
   ldeo-ix version
   docker --version
   python3 --version
   git log --oneline -1
   ```

   The last command must be run in the clone (not in the cruise folder); it names the repository version. The package version, the image id and the upstream commit are also in `provenance.json`.

9. Then the record of the failed cast and the end of its log, in a folder called `support`. `provenance.json` holds the image (tag and id), the upstream commit and series, the fingerprint of every input file, the exact `set_cast_params.m`, the exit code and times; `run.log` holds everything Octave printed. Send only the last 30 lines of the log (they hold the `error:` line); send the whole file if asked.

   ```bash
   mkdir -p support
   ldeo-ix version > support/version.txt
   ldeo-ix report > support/report.txt
   tail -n 30 results/003/run.log > support/run.log.tail
   cp results/003/provenance.json cruise.yaml support/
   ```

   No output. (Use your own cast name in place of `003`. If the cast has no `run.log`, leave that line out and copy the `error:` line from your screen into a file `support/screen.txt`.)

10. Make one file to send.

    ```bash
    tar czf support_003.tar.gz support
    tar tzf support_003.tar.gz
    ```

    Expect the list of the files you put in (about 3 kilobytes in the test):

    ```
    support/
    support/report.txt
    support/run.log.tail
    support/provenance.json
    support/cruise.yaml
    support/version.txt
    ```

    **Read it before you send it.** `cruise.yaml` and `provenance.json` hold your cruise's cast times and positions and the names of your files (not the data). Send them only to people who may see that. Do not send the raw LADCP or CTD files unless you are asked and are allowed to.

## If something goes wrong

The table is in the order you meet the problems: starting the command, the file, Docker and the image, the run, the build and the form. Messages that start with `error:` come from `ldeo-ix`; the cast's own failures come from LDEO_IX through `run.log`. `...` stands for text that differs each time. Every line marked "(seen)" was printed by a real run of this package; the others are quoted from the code and not provoked.

| What you see | Cause and fix |
|---|---|
| `ldeo-ix: command not found` (seen; exit 127) | The virtual environment is not switched on in this terminal. From the clone: `. .venv/bin/activate`. |
| `error: cannot read cruise.yaml: No such file or directory` (seen; exit 2) | You are not in the cruise folder, or the file has another name. `cd` there, or give it with `-c FILE`. |
| `error: cruise.yaml is not valid YAML: while parsing a block collection ...` followed by a few lines that quote the file with a `^` under the place (seen, with another file name; exit 2) | An indentation or quote slip. Each cast starts with `- ` and its keys line up under the first key. The line number in the message is the line of the file. |
| `error: defaults.ctd.badvals: must be a number (YAML reads -9e99 as text: write -9.0e+99)` (seen; exit 2) | Write the number with a dot: `-9.0e+99`. |
| `error: cast 3: unknown key 'colour'` or `error: cast 3: drot is not allowed; ...` | A key the file does not use, or `drot`, which is refused on purpose. Compare with [quickstart.md](../quickstart.md); delete `drot`. |
| `error: cast 3: LADCP down-looker file not found: ladcp/003DL001.000` (seen; exit 2) | The path is wrong or the file is not there. Paths are relative to `root:` in `cruise.yaml`. The same form is used for the up-looker, CTD, navigation and shipboard ADCP files. |
| `error: cast 3: the LADCP down-looker file covers 2015-04-11 17:39:40 to 2015-04-11 21:16:41 UTC, which does not overlap the cast (2015-04-12 17:36:23 to 2015-04-12 21:09:42): wrong file, or a clock that is not UTC?` (seen; exit 2) | The date in `time:` or the file is wrong, or the instrument clock is not UTC. See [prepare-your-data.md](prepare-your-data.md). |
| `error: no cast 99 in the cruise file; the casts are 3` (seen; exit 2) | `--cast` named a station that is not in `cruise.yaml`. Use one the message lists. |
| `error: the folder /home/me/a:b has a colon or a comma in its path, which Docker cannot mount safely; move or rename it so the path has neither` (seen; exit 2) | A colon or comma in the path of the cruise folder or a folder above it. Move the cruise folder. |
| `nothing was run: fix the errors above (see 'ldeo-ix check')` (seen; exit 2) | `ldeo-ix run` found an error in the check and started nothing. Fix the errors printed above that line. |
| `error: --from-step must be between 1 and 17` (seen; exit 2) | Give a step number from 1 to 17. |
| `error: cast 3: cannot resume at step 16: the inputs have changed since the checkpoints were made (nav/003.navtable); run the cast from step 1` (exit 2) | An input file differs from the one the checkpoints were made from, or `results/003/provenance.json` is missing or unreadable. Run the cast in full, without `--from-step`. |
| `error: cast 3: cannot resume at step 16: results/003/checkpoints/003_15.mat does not exist (run the cast from step 1 first, and do not delete its checkpoints)` (seen; exit 2) | There is no checkpoint from an earlier full run (or you deleted it to save disk). Run the cast in full, without `--from-step`. |
| `error: Docker is not usable: docker: the 'docker' command was not found; install Docker` | Docker is not installed or not on the path. See [install.md](install.md). |
| `error: Docker is not usable: docker: Docker is installed but not answering: permission denied while trying to connect to the docker API at unix:///var/run/docker.sock` | Your user may not use Docker (on Linux, add it to the `docker` group and log in again). See [install.md](install.md). |
| `error: Docker is not usable: docker: Docker is installed but not answering: failed to connect to the docker API at unix:///var/run/docker.sock; check if the path is correct and if the daemon is running: ...` | The Docker service is not running. Start it (on Linux `sudo systemctl start docker`; on macOS or WSL2, start Docker Desktop). |
| `error: the image ldeo-ix-octave:nope was not found; build it with 'ldeo-ix build' (or pull it with 'ldeo-ix pull')` (seen; exit 2) | The image is not built, or `image:` in `cruise.yaml` names a tag that does not exist. `docker image ls ldeo-ix-octave` lists the tags you have. |
| `error: cast 3 (003) not run: image ldeo-ix-octave:ix15 has no id (is Docker running and the image built?)` | Docker stopped answering after the check. Start it and run again. |
| `error: cast 3 (003) could not be run: ...` | The package could not start the container or write its files; the text after the colon says why (a full disk is the usual cause: `df -h .`). Fix that and run again. |
| `-- cast 3: FAILED (exit 1); see /path/to/results/003/run.log in 91 s` and `0 of 1 cast(s) processed; failed: 3` (seen; exit 1) | LDEO_IX stopped with an error. Do steps 5 and 6. |
| `-- cast 3: FAILED (exit 2); see the error message above` | The container refused the cast before Octave started: the job was wrong or a file conversion failed. The `error:` line on your screen says which (for example `error: could not convert cast012.hex: ...`, see [convert-ctd-and-sadcp.md](convert-ctd-and-sadcp.md)). There is no `run.log`. |
| `error: process_cast finished but .../V7/003.mat was not written; see run.log` | Octave ended normally but wrote no result. Read the end of `results/003/run.log`. |
| `error: process_cast was stopped after 14400 s (LDEO_IX_RUN_TIMEOUT)` | The cast ran for four hours and was stopped. Something is wrong with the cast; read `run.log`. To allow longer, set `LDEO_IX_RUN_TIMEOUT` (seconds) in the terminal before `ldeo-ix run`; it is passed into the container. |
| `the cast that was running is recorded as interrupted in its provenance.json`, then `interrupted (Ctrl-C)` (seen; exit 130) | You pressed Ctrl-C. The container was stopped (`docker ps` shows none left; seen). `ldeo-ix report` shows `interrupted`. Run the cast again. |
| `terminated by a signal` (exit 143 or 129) | The command was stopped by a termination signal or a closed terminal. The cast is recorded as interrupted. Run it again. |
| `LOADCTD can not find ...` followed by a path, in a `run.log` or in the output of a file written by the web form (seen), and the run goes on | The CTD file was not found, and LDEO_IX carries on without CTD data, which gives a wrong profile. With `ldeo-ix run` the check refuses a missing file, so this points to a `set_cast_params.m` from the web form: the path in the form is wrong, the file is not under the cruise folder, or (an image built from an older version) the `f.ctd` line has no `/cruise/` in front. See [use-the-web-form.md](use-the-web-form.md). |
| `ldeo-ix report` shows `not run` for a cast (seen) | It has no `provenance.json`: not run yet, or its results folder was removed. |
| `ldeo-ix report` shows `unreadable record` (seen) | `provenance.json` is damaged. Run the cast again. |
| `ldeo-ix report` shows `FAILED (not started)` | No container started: Docker or a file problem. Run `ldeo-ix check`. |
| `error: ldeo-ix build needs the repository clone (the folder with the Dockerfile and ldeo_ix/): run it from the clone, or pass --context PATH` (seen; exit 2) | You are not in the clone. `cd` to it. |
| `error: the patches do not apply to this upstream version: ...` (seen; exit 2) | You built from another upstream ref and the series does not fit it. See [change-the-upstream-version.md](change-the-upstream-version.md). |
| `error: could not fetch https://github.com/athurnherr/LDEO_IX at IX_99: ...` (seen; exit 2) | The ref does not exist, or there is no internet. |
| `Error response from daemon: pull access denied for ldeo-ix-octave, repository does not exist or may require 'docker login'` (seen; `ldeo-ix pull`, exit 1) | No such image is published under that name. There is no public image: build it yourself with `ldeo-ix build`. |
| `docker: Error response from daemon: ... Bind for 127.0.0.1:8080 failed: port is already allocated` (seen; `ldeo-ix form`, exit 1) | The port is in use. Use `ldeo-ix form --port 8090`. |
| A cast is `ok` but the profile looks wrong (a step in one bin, velocities of 1 m/s or more, a profile that stops far from the bottom, a `warnings` count far from the other casts) | Nothing failed, so no message. The usual causes are a wrong CTD column number, a wrong `time.start`, an LADCP clock that is not UTC, a navigation table that is too long or too short, or a `zbottom` that was not an independent water depth. Follow [check-the-results.md](check-the-results.md), then fix `cruise.yaml` and run the cast again in full. |
| The `image` column of `ldeo-ix report` differs between casts, and you did not mean it | The casts were made with different images (after a rebuild, every build has a new id). Reprocess the older ones, or write down that the cruise is mixed ([process-a-cruise.md](process-a-cruise.md)). |

## Related

- [Install](install.md): Docker and image problems.
- [Prepare your data](prepare-your-data.md): the messages of `ldeo-ix check` in full.
- [Process a cast](process-a-cast.md) and [Process a cruise](process-a-cruise.md): the messages of a run.
- [Check the results](check-the-results.md): a cast that ran but looks wrong.
- [Rollback and uninstall](rollback-and-uninstall.md): going back to an earlier image.
- [quickstart.md](../quickstart.md): every `cruise.yaml` key and check message.

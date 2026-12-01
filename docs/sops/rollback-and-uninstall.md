# SOP: Roll back to an earlier image, and remove what you no longer need

## Who does this

Whoever looks after the processing machine. You need to run commands in a terminal and to be sure which cruise's results you are looking at before you delete anything.

## When

- A new image or a new version of the package gave results you do not accept ([update-the-image.md](update-the-image.md), [change-the-upstream-version.md](change-the-upstream-version.md)), and you want to process with the earlier image again.
- A cruise is archived and its results, or the whole installation, are no longer needed.

Time: about 5 minutes for each part. Processing a cast again after a rollback takes 3.5 to 4.5 minutes.

## What done looks like

- **Rolling back:** `ldeo-ix report` shows the earlier image's id for the casts you processed again, and `provenance.json` of each of them names the earlier tag.
- **Deleting results:** the cast's row in `ldeo-ix report` reads `not run`, and the files you started with are still where they were.
- **Uninstalling:** `docker image ls ldeo-ix-octave` lists no image you did not choose to keep, `ldeo-ix` is `command not found`, and the clone is gone.

## Before you start

- **Rollback only works if you kept the old image.** [update-the-image.md](update-the-image.md) step 2 makes a second tag (`docker tag ldeo-ix-octave:ix15 ldeo-ix-octave:ix15-before-update`) before it builds. If you did not and the old image is now unnamed, it may still be on your machine without a tag: `docker image ls --filter dangling=true` lists images that lost their tag (a dangling image can be tagged again with `docker tag <id> <name>`). If it has been deleted, the old image can only be rebuilt from the old commit ([step 6](#steps)).
- The terminal is in the cruise folder with the virtual environment switched on.
- **What is where.** Everything the package writes for a cast is under `results/<cast>/` in the cruise folder. **Your input files are never changed**: the container sees the cruise folder read-only, and `provenance.json` holds a SHA-256 fingerprint of each input file from before and after the run. The image and the package are on your machine but separate from every cruise.
- A **tag** is a name for an image (`ldeo-ix-octave:ix15`); one image can have several, and removing one name does not delete the image while another name points to it.
- Deleting a `results/` folder cannot be undone. Archive what you need first ([process-a-cruise.md](process-a-cruise.md), step 11).

## Steps

### Part 1: Process with the earlier image again

1. List the images you have.

   ```bash
   docker image ls --filter reference='ldeo-ix-octave:ix15*'
   ```

   Expect your current tag and the one you kept, with different ids (the other lines are other tags you made):

   ```
   IMAGE                               ID             DISK USAGE   CONTENT SIZE   EXTRA
   ldeo-ix-octave:ix15                 3a1cc772d8c2   9.74GB       4.54GB
   ldeo-ix-octave:ix15-before-update   d4ef88a3d74f   9.74GB       4.54GB
   ldeo-ix-octave:ix15-staged          10f44de32267   9.74GB       4.54GB
   ```

2. Tell the cruise to use the earlier image. Open `cruise.yaml` and add one line at the top level (not inside a cast), at the left margin like `cruise:` and `root:`; the end of the file is a good place. A cruise without this line uses `ldeo-ix-octave:ix15`.

   ```yaml
   image: ldeo-ix-octave:ix15-before-update
   ```

   Check it. The check also tests that the image exists, so a misspelt tag is caught here:

   ```bash
   ldeo-ix check
   ```

   The last line says `0 error(s)`. With `ix15-befor-update` it printed:

   ```
   error: the image ldeo-ix-octave:ix15-befor-update was not found; build it with 'ldeo-ix build' (or pull it with 'ldeo-ix pull')
   checked 1 cast(s): 1 error(s), 2 warning(s)
   ```

3. Process the cast again with the earlier image. Move the results you do not accept aside first, so they are not replaced ([process-a-cruise.md](process-a-cruise.md) steps 14 and 15).

   ```bash
   mv results results_not_accepted
   ldeo-ix run --cast 3
   ```

   Wait for `-- cast 3: ok in 225 s` and `1 of 1 cast(s) processed` (the time in the run this page was checked against).

4. Check which image made the cast. `ldeo-ix version` is no help here: it always reports the tag `ldeo-ix-octave:ix15` and never reads your `image:` line. The report and the cast's own record do.

   ```bash
   ldeo-ix report
   ```

   Expect the earlier image's id in the `image` column (here `d4ef88a3d74f`, the id seen in step 1):

   ```
   cast  stn  status  finished (UTC)        warnings  image         upstream
   003   3    ok      2026-12-01T03:10:28Z  4         d4ef88a3d74f  ecfda32
   ```

   ```bash
   grep -A3 '"image"' results/003/provenance.json
   ```

   ```
     "image": {
       "tag": "ldeo-ix-octave:ix15-before-update",
       "id": "sha256:d4ef88a3d74f225d9c598ab1b3b91ad05b931567dee3487974f156456fb21cbf"
     },
   ```

5. (Optional.) To make **every** cruise use the earlier image without editing each `cruise.yaml`, move the default tag back to it. This changes what `ldeo-ix-octave:ix15` means for everyone who uses this machine, and `ldeo-ix report` will then show the earlier id for casts made from now on. Check that nobody is running a cast first.

   ```bash
   docker tag ldeo-ix-octave:ix15-before-update ldeo-ix-octave:ix15
   ```

   No output. (Tried here with a spare name, `ldeo-ix-octave:rb-demo`, instead of `ix15`: `docker image ls` then showed that name with the id `d4ef88a3d74f`.) Take the `image:` line out of `cruise.yaml` again when you no longer need it.

6. (Optional.) Roll back the package itself, not only the image. Use this when the repository's code (the `ldeo-ix` command) is what you do not accept. In the clone, list the last commits, choose the one you want, switch to it and install it:

   ```bash
   git log --oneline -4
   git checkout 038cbd8
   pip install .
   ```

   Each log line is a commit id and its subject. `git checkout` prints a note that you are in "detached HEAD" state (you are looking at an old version, not on your branch); that is expected. `pip install .` ends with `Successfully installed ldeo-ix-octave-0.1.0.dev0`, and `ldeo-ix version` answers. To rebuild the old image from that version, run `ldeo-ix build --tag ldeo-ix-octave:ix15-old` (it takes the tag you give, so the current one is not moved; this build was not run for this page). To come back to the newest version:

   ```bash
   git checkout master
   pip install .
   ```

   `git checkout master` prints `Switched to branch 'master'` and `Your branch is up to date with 'origin/master'.`

### Part 2: Delete results

7. Decide what to delete, and look at what it holds. Only `results/` is the package's own output. In the cruise folder:

   ```bash
   du -sh results
   ```

   Expect about 1.1 GB for each cast that still has its checkpoints (`1.1G	results` for one), a few hundred kilobytes without them. **To free the space and keep the results**, delete only the checkpoints: `rm -r results/*/checkpoints` ([process-a-cast.md](process-a-cast.md), step 7).

8. Delete one cast's results. Use the cast's folder name, as in `cruise.yaml`.

   ```bash
   rm -r results/003
   ```

   No output. To delete every cast's results, `rm -r results` (a cruise's results folder is the only thing it removes). Then:

   ```bash
   ldeo-ix report
   ```

   Expect `not run` for the cast you removed:

   ```
   cast  stn  status   finished (UTC)        warnings  image  upstream
   003   3    not run
   ```

9. Check that your input files are as they were. The public example comes with a list of fingerprints; `--quiet` prints only the files that do not match.

   ```bash
   sha256sum -c MANIFEST.sha256 --quiet
   ```

   No output when every file matches. (Here it printed `./cruise.yaml: FAILED` and `sha256sum: WARNING: 1 computed checksum did NOT match`, because step 2 had added the `image:` line to `cruise.yaml`; that is the only file that differs and the expected one.) For your own cruise the fingerprints are in each `provenance.json` before you delete it. `ls ladcp ctd` shows the folders still hold their files.

### Part 3: Remove the image and the package

10. Remove an image tag you no longer need. **Do this only for tags you made and that no cruise names in `image:`**, and never for a tag another person on the machine uses. First see what a removal does, with a spare name (the same image under a second name):

    ```bash
    docker tag ldeo-ix-octave:ix15-before-update ldeo-ix-octave:throwaway
    docker rmi ldeo-ix-octave:throwaway
    ```

    Expect:

    ```
    Untagged: ldeo-ix-octave:throwaway
    ```

    Only the name was removed; the image is still there under its other name. When the **last** name of an image is removed, Docker prints `Untagged:` and then `Deleted: sha256:...` and the disk space is freed. Now remove the tag you decided on:

    ```bash
    docker rmi ldeo-ix-octave:ix15-before-update
    ```

    Do **not** run `docker rmi` on the tag your current work uses (`ldeo-ix-octave:ix15`), and do not use `docker image prune -a` or `docker system prune -a` on a shared machine: they remove images that other people and other projects use. `docker image ls --filter dangling=true` lists images that have no name; remove those one at a time with `docker rmi <id>` when you are sure.

11. Uninstall the package. In the virtual environment of the clone:

    ```bash
    pip uninstall ldeo-ix-octave
    ```

    It lists the files it will remove and asks:

    ```
    Found existing installation: ldeo-ix-octave 0.1.0.dev0
    Uninstalling ldeo-ix-octave-0.1.0.dev0:
      Would remove:
        /home/me/software/LDEO_IX_Octave/.venv/bin/ldeo-ix
        /home/me/software/LDEO_IX_Octave/.venv/lib/python3.12/site-packages/ldeo_ix_octave-0.1.0.dev0.dist-info/*
        /home/me/software/LDEO_IX_Octave/.venv/lib/python3.12/site-packages/ldeo_ix_octave/*
    Proceed (Y/n)?
    ```

    Answer `y`. It ends with `Successfully uninstalled ldeo-ix-octave-0.1.0.dev0`. Check:

    ```bash
    ldeo-ix version
    ```

    ```
    bash: ldeo-ix: command not found
    ```

12. Delete the clone, and the virtual environment inside it. Go to the folder above it first, look at what is there, and delete only the clone. Your cruise folders are somewhere else and are not touched; the clone holds no data of yours (about 28 MB, plus the virtual environment).

    ```bash
    cd ~/software
    ls
    rm -r LDEO_IX_Octave
    ```

    `ls` lists the clone's folder name among others; the `rm` prints nothing. Docker's own build cache is separate; `docker builder prune` removes it if you want that space back (it also removes other projects' cache on this machine; ask first on a shared one).

## If something goes wrong

| What you see | Cause and fix |
|---|---|
| `error: the image ldeo-ix-octave:ix15-before-update was not found; build it with 'ldeo-ix build' (or pull it with 'ldeo-ix pull')` | The old tag was never made, was misspelt, or was removed. `docker image ls ldeo-ix-octave` lists what exists. Look for a dangling image (see "Before you start"), or rebuild from the old commit (step 6). |
| `ldeo-ix report` still shows the new image id after step 3 | The cast was not run again, or `image:` is inside a cast entry, not at the top level. Move the line to the left margin, run `ldeo-ix check`, and run the cast again. |
| `ldeo-ix version` shows the new image id although `cruise.yaml` has `image: ...` | Expected: `ldeo-ix version` only describes `ldeo-ix-octave:ix15`. Read `ldeo-ix report`. |
| `mv: cannot stat 'results': No such file or directory` | No `results/` folder yet, or you are not in the cruise folder. Skip the `mv`. |
| `rm: cannot remove 'results/003': No such file or directory` | The name does not match. `ls results` lists the cast folders. |
| `rm: cannot remove ...: Permission denied` | The results folder is owned by another user (it was made by someone else, or by a container started as root). Ask the owner, or use `ls -l results`. Do not use `sudo rm -r` without knowing whose files they are. |
| `Error response from daemon: conflict: unable to delete ... (must be forced) - image is being used by stopped container ...` (Docker's wording; not provoked on the test machine) | A container (usually an old one that stopped) still uses the image. `docker ps -a` lists them; remove the stopped ones you know are yours with `docker rm`, then repeat. Do not use `-f` unless you know what the container is. |
| `Error response from daemon: conflict: unable to remove repository reference ... - container ... is using its referenced image ...` (Docker's wording; not provoked) | A cast or the web form is running with that image. Wait for it, or stop it, and repeat. |
| `Error response from daemon: No such image: ldeo-ix-octave:throwaway` | The name was already removed, or never made. Nothing to do. |
| `WARNING: Skipping ldeo-ix-octave as it is not installed.` from `pip uninstall` | This environment does not have the package. Switch on the environment you installed it in (`. .venv/bin/activate` from the clone). |
| `git checkout` refuses with `error: Your local changes to the following files would be overwritten by checkout` (git's own text; not provoked) | You changed a file in the clone. Look at `git status`, move your change aside (`git stash`), and repeat. |

## Related

- [update-the-image.md](update-the-image.md): the procedure that makes the second tag, and the comparison.
- [process-a-cruise.md](process-a-cruise.md): reprocessing a cruise with another image, and archiving.
- [troubleshoot.md](troubleshoot.md): when a cast fails.
- [install.md](install.md): starting again after an uninstall.

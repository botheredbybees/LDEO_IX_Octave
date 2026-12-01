# SOP: Change the upstream LDEO_IX version

## Who does this

The maintainer of this package's copy of the processing code: someone who can read a short code diff, use `git`, and run the package's tests. You do not need to be an oceanographer, but you need an oceanographer (or yourself, with [check-the-results.md](check-the-results.md)) to judge the comparison in step 12.

## When

When the LDEO_IX authors publish a new release (the next IX release, or LDEO_XI) and you want the image to process with it. Never to "keep up" without a reason: the image today is built from IX_15 (commit `ecfda32`), which has been compared with MATLAB and with LDEO's own solution ([CHANGES.md](../../CHANGES.md)); a new release has not been, until you do steps 11 and 12.

Time: step 4 (trying the build) takes about 10 seconds. Remaking the patches takes from half an hour to a day, depending on how much upstream changed. Every cast you compare takes 3.5 to 4.5 minutes of processing and your time to read the result.

## What done looks like

- `ldeo-ix build --upstream-ref <ref> --tag ldeo-ix-octave:test` ends without an error, **or** you have remade the patch series for the new baseline (steps 6 to 9) and it does.
- The example and at least three casts of your own were processed with the test image, compared with the same casts processed with the current image, and every difference is explained.
- `CHANGES.md` has an entry that names the new upstream commit, what changed, and the comparison.
- Nobody uses the new tag for real work before the above is true.

## Before you start

- The package is installed from a clone and works ([install.md](install.md)); the current image is built ([update-the-image.md](update-the-image.md)). Keep the current image under its own second tag until you accept the new one.
- `git`, internet access, and the `patch` command (GNU patch; on macOS it is there already).
- Know what the build does. `ldeo-ix build --upstream-ref REF` downloads upstream LDEO_IX at `REF`, applies the **patch series** (`patches/<series>/`: for each changed file, the whole replacement file and a record of the SHA-256 of the upstream file it replaces), and builds the image from the result, labelled with the full commit hash that `REF` resolved to (a tag or branch name you typed is replaced by the commit it points to) and with the hash of the resulting `ldeo_ix/` tree. Before it changes anything it checks that each upstream file the series touches is byte for byte the version the series was made for; if not, it **refuses**.
- **What that check covers, and what it does not.** The series for IX_15 touches nine files: six replaced (`end_processing_step.m`, `getinv.m`, `loadnav.m`, `loadrdi.m`, `magdev.m`, `plotraw.m`) and three deleted (`.hgignore`, `.hgtags`, `geomag/.hgignore`). Only those nine are checked. **A new upstream version in which those nine files are unchanged builds without complaint, however much any other file changed.** So a successful build is not evidence that the new version processes the same way. Only the IX_15 commit `ecfda32` has the whole-tree guarantee: a test (`tests/test_stage.py`, marker `network`) rebuilds the tree from upstream and the series and compares it with `ldeo_ix/` file by file.
- Clone upstream with `core.autocrlf=false`. The hashes are of exact bytes; git on Windows, or a git configured with `core.autocrlf=true`, changes line endings on checkout, and then every hash differs. `git config --get core.autocrlf` should print nothing or `false`. (`ldeo-ix build --upstream-ref` forces `core.autocrlf=false` for its own clone, whatever your git settings are.)
- A **ref** is anything git can check out: a tag (`IX_15`), a branch or a full commit hash. For a record that cannot change use the full hash.

## Steps

1. See which releases exist. Needs internet.

   ```bash
   git ls-remote --tags https://github.com/athurnherr/LDEO_IX
   ```

   Each line is a commit hash and a tag. On 1 December 2026 the newest was `IX_15`, which is the one this image is built from (the output is longer; these are two of its ten lines):

   ```
   09044e6d8ef89a8ae7944646828b1ea79447743e	refs/tags/IX_14
   ecfda32c8760d017cb17803db884d62f965c07ac	refs/tags/IX_15
   ```

   Pick the ref you want, and note its full hash.

2. Clone upstream next to your clone of this repository (not inside it), without line-ending conversion.

   ```bash
   cd ..
   git clone -c core.autocrlf=false https://github.com/athurnherr/LDEO_IX upstream
   ```

   It takes a few seconds (about 7). Check that the setting stuck:

   ```bash
   git -C upstream config core.autocrlf
   ```

   Expect:

   ```
   false
   ```

3. Read what upstream says changed. Its `HISTORY` file lists each release; the log lists each commit since the one you have.

   ```bash
   git -C upstream log --oneline ecfda32..IX_16
   ```

   (`IX_16` stands for the ref you picked.) Read both before you go on. For the baseline, `git -C upstream checkout --detach ecfda32c8760d017cb17803db884d62f965c07ac` gives the tree this image is built from, and `git -C upstream log --oneline -1` prints `ecfda32 cleaned up for gitHub release`.

4. Go back to your clone of this repository, with the virtual environment switched on, and try to build the new ref under a test tag. This does not touch your working tag `ldeo-ix-octave:ix15`.

   ```bash
   cd LDEO_IX_Octave
   ldeo-ix build --upstream-ref IX_16 --tag ldeo-ix-octave:test
   ```

   Three outcomes. **(a) It builds**: Docker's build log ends with `naming to docker.io/library/ldeo-ix-octave:test done`, and you go to step 10. This was tried here with the baseline ref, `--upstream-ref ecfda32c8760d017cb17803db884d62f965c07ac --tag ldeo-ix-octave:ix15-staged` (9 seconds with the layers cached; exit code 0). **(b) It refuses**: it prints one line starting `error: the patches do not apply to this upstream version:` and the command ends with exit code 2 (read it in step 5, then go to step 6). **(c) It cannot fetch the ref**: `error: could not fetch https://github.com/athurnherr/LDEO_IX at IX_99: ...` (exit code 2); check the spelling and your internet.

5. Read the refusal. Here is the real one for `IX_14`, the release before the one in the image (tried here; it took 6 seconds; the lines are one line on screen):

   ```
   error: the patches do not apply to this upstream version: .hgignore: differs from the version the patches were made for; loadrdi.m: differs from the version the patches were made for; magdev.m: differs from the version the patches were made for
   ```

   It names every file that does not fit, each with one of these reasons:

   | Reason after the file name | Meaning |
   |---|---|
   | `differs from the version the patches were made for` | The file exists upstream but its content is not what the series expected: upstream changed it since IX_15 (here, three files differ in IX_14). Your patch for that file may need to be made again. |
   | `not in this upstream version` | The file the series replaces or deletes does not exist in that release. |
   | `already exists upstream` | A file the series adds is now there upstream. |
   | `the replacement file is missing from the series` or `the replacement file does not match its recorded hash` | The series itself is damaged (a file under `patches/<series>/files/` is missing or was edited). Restore it from git. |

   Nothing was built and nothing in your clone was changed. A refusal does not mean the new version is bad: it means the patches need to be made again for it.

6. Make `ldeo_ix/` the new upstream tree. In your clone, with the new ref checked out in `../upstream`:

   ```bash
   git -C ../upstream checkout --detach IX_16
   git rm -rq ldeo_ix
   mkdir ldeo_ix
   cp -a ../upstream/. ldeo_ix/
   rm -r ldeo_ix/.git
   git add -A ldeo_ix
   ```

   No output. This replaces the folder with a plain copy of upstream. `git status --short` now shows a modified file for each place where the old patched tree differed from upstream, and nothing else; for the IX_15 baseline it showed exactly these nine lines (the three `A` lines are the Mercurial files the patches delete), which is a useful check that you copied the right tree:

   ```
   A  ldeo_ix/.hgignore
   A  ldeo_ix/.hgtags
   M  ldeo_ix/end_processing_step.m
   A  ldeo_ix/geomag/.hgignore
   M  ldeo_ix/getinv.m
   M  ldeo_ix/loadnav.m
   M  ldeo_ix/loadrdi.m
   M  ldeo_ix/magdev.m
   M  ldeo_ix/plotraw.m
   ```

   (With a new upstream you will see more lines than that.)

7. Apply the package's own changes to the new tree again. First delete the three Mercurial files (if they exist in the new release), then apply the saved diff of each replaced file with `patch`. The diffs are in `patches/ix15/diffs/`; [CHANGES.md](../../CHANGES.md) says what each change is for.

   ```bash
   rm -f ldeo_ix/.hgignore ldeo_ix/.hgtags ldeo_ix/geomag/.hgignore
   for f in end_processing_step.m getinv.m loadnav.m loadrdi.m magdev.m plotraw.m; do patch ldeo_ix/$f patches/ix15/diffs/$f.diff; done
   ```

   When upstream did not change the lines around a patch, each file prints one line:

   ```
   patching file ldeo_ix/end_processing_step.m
   patching file ldeo_ix/getinv.m
   patching file ldeo_ix/loadnav.m
   patching file ldeo_ix/loadrdi.m
   patching file ldeo_ix/magdev.m
   patching file ldeo_ix/plotraw.m
   ```

   (On the baseline tree the result is byte-for-byte the file in `patches/ix15/files/`.) If a hunk does not fit, `patch` says `Hunk #1 FAILED` and leaves a `.rej` file. Then open the `.rej` file and the file, and make the same change by hand. First check whether upstream has already made the change itself: the `CHANGES.md` entries for IX_15 say which patches were also sent upstream. Delete patches that upstream now has; keep the ones it does not. If a change is no longer needed, say so in `CHANGES.md`.

   Also look for new problems: the new release may use Octave-incompatible syntax that IX_15 did not. Step 11 finds those, because the cast then fails.

8. Remake the series for the new baseline. Use a new series name, for example `ix16`, so the old series stays in the repository for the old image.

   ```bash
   python3 scripts/make_patches.py ../upstream ix16
   ```

   It prints how many files differ and where it wrote them:

   ```
   9 file(s) differ from upstream; wrote /home/me/LDEO_IX_Octave/patches/ix16
   ```

   (On the IX_15 baseline it printed the same line for `ix15` and left `git status` clean, which shows the script is repeatable.) Read each new diff in `patches/ix16/diffs/` once: each is the whole change made to an upstream file. Anything in them you do not recognise is a mistake.

9. Point the build at the new series and check it. Edit `image.yaml` (`series:` and `upstream: ref:` to the full commit hash) and the two `ARG` lines in the `Dockerfile` that must match it (`LDEO_IX_UPSTREAM_REF` and `LDEO_IX_SERIES`; a test fails if they differ). Search the repository for every other place that names the old series or ref:

   ```bash
   grep -rn 'ix15\|ecfda32' src tests Dockerfile image.yaml README.md NOTICE.md docs/*.md
   ```

   Most hits are wording in documents; the tests in `tests/test_build.py` use `ix15` only as made-up fixture values and need no change. Two places need real code changes: `DEFAULT_TAG` in `src/ldeo_ix_octave/docker.py` (the tag `ldeo-ix run` and `ldeo-ix version` use) and the network test in `tests/test_stage.py` (copy `test_upstream_ix15_plus_the_series_equals_ldeo_ix` for the new ref and series, so the whole-tree guarantee covers the new release). Then:

   ```bash
   python -m pytest tests -q
   python -m pytest tests/test_stage.py -m network -q
   ```

   The first prints `.....` and a last line such as `330 passed` (the number changes); the second (it downloads upstream) takes about 6 seconds and ends with a line such as `1 passed, 332 deselected in 6.28s`. A test that still names `ecfda32` fails until you update it.

10. Build and check the test image, whichever way you got here.

    ```bash
    ldeo-ix build --tag ldeo-ix-octave:test
    docker image inspect ldeo-ix-octave:test --format '{{json .Config.Labels}}'
    ```

    The labels must show the commit and series you meant (`ldeo-ix.upstream.ref` and `ldeo-ix.series`), and `ldeo-ix.tree.matches-series` must be `yes`: the `ldeo_ix/` in the image is what upstream plus the series gives. `ldeo-ix.tree.sha256` is the hash of that folder (the same value as `patches/<series>/tree.sha256`, which `scripts/make_patches.py` writes in step 8 and which the network test checks). An image built with `--upstream-ref` is always `yes`; an image built from your clone without it is `no`, and `ldeo-ix build` prints a `WARNING` on stderr, when `ldeo_ix/` was edited after the series was made.

    For the baseline, you can also prove that the image's copy of LDEO_IX is the one in the repository: list the SHA-256 of every file in both and compare. This printed `IDENTICAL` here (86 files); for a new release, expect differences only in the files that really changed.

    ```bash
    docker run --rm ldeo-ix-octave:test sh -c 'cd /opt/ldeo_ix && find . -type f -exec sha256sum {} + | LC_ALL=C sort -k2' > image.sums
    (cd ldeo_ix && find . -type f -exec sha256sum {} + | LC_ALL=C sort -k2) > repo.sums
    diff image.sums repo.sums && echo IDENTICAL
    ```

11. Process the example with the test image and look at the difference from the profile the current image makes. Unpack the example into a new folder ([README](../../README.md#five-minute-example)), add one line at the end of its `cruise.yaml` to select the test image, and run it:

    ```bash
    echo 'image: ldeo-ix-octave:test' >> cruise.yaml
    ldeo-ix run
    ```

    Then compare `results/003/V7/003.lad` with the reference profile the current image makes, `examples/p16n_2015_cast003/reference/003.lad` in your clone, with the command in [update-the-image.md](update-the-image.md) (step 11). **Do not use the repository's Docker test here**: it requires the upstream commit `ecfda32` and a profile within 0.005 m/s of the reference, so it fails by design for a new release. Update it (and the thresholds, with a reason) only when you adopt the release.

    Expect the difference to be explained by what upstream changed. A run that stops with an Octave `error:` is a real incompatibility: read the end of `results/003/run.log` ([process-a-cast.md](process-a-cast.md)) and fix it with a new patch.

12. Process at least three of your own casts the same way, with `image: ldeo-ix-octave:test` in their `cruise.yaml` (use a copy of the cruise folder, so that the results of the current image stay as they are). Choose casts that differ: shallow and deep, with and without shipboard ADCP data, one with an LADCP up-looker and one without. Compare each profile with the one the current image made (the awk command from the update procedure), and read each `V7/<name>.log` the way [check-the-results.md](check-the-results.md) says. Write down, for each cast, the largest differences and your explanation. **Keep the comparison for the record.**

13. Record the decision and the exact upstream commit.

    - Add an entry at the top of [CHANGES.md](../../CHANGES.md): the date, the full upstream commit hash (`git -C ../upstream rev-parse HEAD`) and release name, the files patched and why, and the comparison of step 12 (casts, differences, explanation), in the style of the IX_15 entry.
    - Update the places that name the old version: the `README`, `NOTICE.md`, the example's `reference/003.lad` only if you decided the new profile is the right reference.
    - Commit `ldeo_ix/`, `patches/`, `image.yaml`, `Dockerfile`, the tests and `CHANGES.md` **together**, so that the repository never says one thing and builds another. Then follow [release.md](release.md).
    - Tell every user to follow [update-the-image.md](update-the-image.md). The image tag changes (`ix16`), so a cruise started with `ix15` keeps using the old image until its `image:` line is changed: that is intended.

## If something goes wrong

| What you see | Cause and fix |
|---|---|
| `error: the patches do not apply to this upstream version: ...` | Read step 5, then remake the series (steps 6 to 9). |
| `error: could not fetch https://github.com/athurnherr/LDEO_IX at IX_99: fatal: git checkout: --detach does not take a path argument 'IX_99'` (exit 2; the text after the last colon is git's own and unhelpful) | git cannot find the ref `IX_99`: a misspelt tag or branch. List the tags with step 1. |
| `error: could not fetch ...` with a network message | No internet, or the repository moved. Test with `git ls-remote --tags <the repository address>`. |
| `error: cannot run git (...); install git to build from another upstream ref` | `git` is not installed or not on your path. |
| Every file in the refusal is `differs from the version the patches were made for`, even for the baseline | Your git changed the line endings (`core.autocrlf=true`). Set it to `false` and run the build again. |
| `error: ldeo-ix build needs the repository clone (...)` | Run it from the clone (step 4). |
| `Hunk #1 FAILED at ...` from `patch` | The lines around the patch changed upstream. Make the change by hand as step 7 says. |
| The build works but `ldeo-ix run` fails in step 11 with an Octave `error:` | The new release uses something Octave 9.2 does not support. Make a new patch for it, record it in `CHANGES.md`, and go back to step 8. |
| The build works and every profile is the same as before although upstream changed a lot | Possible, if the changes are outside the processing path of your casts. Do not assume it: read upstream's `HISTORY` for what changed. |
| `python -m pytest tests -q` fails in `test_stage.py` or `test_build.py` after you edit `image.yaml` | A test still names the old ref or series. Update it as step 9 says. |

## Related

- [update-the-image.md](update-the-image.md): taking a new version of this repository, and the comparison command.
- [release.md](release.md): publishing a version once the comparison is done.
- [rollback-and-uninstall.md](rollback-and-uninstall.md): going back to the old image.
- [CHANGES.md](../../CHANGES.md): the current patch list and every earlier comparison.
- [NOTICE.md](../../NOTICE.md): provenance and licence of the upstream code. Read it before you distribute anything built from a new release.

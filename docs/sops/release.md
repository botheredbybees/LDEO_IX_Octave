# SOP: Release a new version

## Who does this

A maintainer of this repository: someone who can run its tests, edit `CHANGES.md` and the version number, and who has permission to push to the repository and create a release on GitHub. This procedure is not for users.

## When

When the repository holds a change that users should take: a fix, a new patch, a new upstream version ([change-the-upstream-version.md](change-the-upstream-version.md)), or documentation they rely on. **Before every release.** Never release on the strength of "the unit tests pass": the Docker test, the network test and a walk through every procedure are part of the release.

Time: about 10 minutes for the tests (the Docker test alone took 4 minutes 11 seconds), 5 minutes for the tarball, and the walk through the procedures, which is most of the work: set aside half a day to a day (an estimate; the times in each procedure add up to about that, and fixing what you find takes the rest).

## What done looks like

- Every test passes, including the Docker test and the network test.
- You followed every procedure in this folder once, as written, on the release candidate, and corrected each one whose steps or outputs did not match.
- `__version__`, `CHANGES.md`, the version shown in the documents and the example tarball's SHA-256 agree with each other.
- The commit is tagged, the tag is pushed, and the release on GitHub carries the example tarball. Downloading it gives a file with the SHA-256 the documents state.
- Nothing was published to an image registry, unless the upstream maintainer gave a go-ahead for that publication (step 15).

## Before you start

- A clone of the repository on the branch you release from (`master`), with no uncommitted changes: `git status` prints `nothing to commit, working tree clean`.
- Python 3.12 (the web form's libraries need it), Docker, `git`, internet access, and for step 13 the `gh` command (GitHub's command line) or access to the repository's web page.
- The four public input files for the example, in the folder layout the example's `files.txt` lists (the README's section "Five-minute example" says where they come from and how to get them).
- Terms. A **tag** here is a git tag, a fixed name for one commit (`v0.1.0`); not to be mixed up with a Docker image tag. A **release** is the page on GitHub for a tag, with files attached.
- The decision whether to publish a Docker image is not yours alone: see step 15.

## Steps

1. Make sure you are on the right commit and have everything.

   ```bash
   git switch master
   git pull
   git status
   ```

   `git pull` should print `Already up to date.` or list what it took; `git status` ends with `nothing to commit, working tree clean`.

2. Make a test environment (once; about 1 minute) with everything the three test suites need.

   ```bash
   python3.12 -m venv .venv312 && . .venv312/bin/activate && pip install ".[dev]" -r webapp/requirements-dev.txt -r magdec/requirements.txt
   ```

   It ends with a `Successfully installed ...` line that lists many packages (`ldeo-ix-octave-0.1.0.dev0` among them). If `.venv312` exists, `. .venv312/bin/activate` and run `pip install ".[dev]"` again.

3. Build the image from this commit.

   ```bash
   ldeo-ix build
   ldeo-ix version
   ```

   The build ends as in [install.md](install.md) step 10, and `ldeo-ix version` names the upstream commit you expect (`upstream ecfda32 series ix15` for IX_15).

4. Run the three test suites (the default run skips the Docker and network tests).

   ```bash
   python -m pytest tests webapp/tests magdec/test_magdec.py -q
   ```

   It takes about 7 seconds and ends with a line like the following (the counts grow as tests are added):

   ```
   461 passed, 2 skipped, 2 deselected, 1 warning in 5.75s
   ```

   `2 skipped` are two tests in `webapp/tests/test_quick_convert.py` that need a `test_data/` folder that is not in a clean clone; `2 deselected` are the Docker and network tests, which come next. A failure here stops the release.

5. Run the network test. It downloads upstream LDEO_IX and checks that upstream plus the patch series equals `ldeo_ix/` file by file.

   ```bash
   python -m pytest tests -m network -q
   ```

   It takes about 6 seconds and ends with `1 passed, ...` (the rest of the line counts the other tests, which it skips).

6. Make the example tarball and check its fingerprint. This uses the four public input files; `STAGING` is the folder that holds them in the layout of `examples/p16n_2015_cast003/files.txt` (`ladcp/003DL000.000`, `ladcp/003UL000.000`, `ctd/003.2Hz`, `reference_ldeo/003.nc`). It needs GNU tar and gzip (on macOS, `gnu-tar` first on the path).

   ```bash
   scripts/make_example.sh examples/p16n_2015_cast003 STAGING p16n_2015_cast003.tar.gz
   ```

   Expect two lines:

   ```
   wrote /home/me/LDEO_IX_Octave/p16n_2015_cast003.tar.gz (5.9M)
   6444488ba2b12168328f24f1e3400ffe8af4ae5fa4e875978c09bcecb42ce481  /home/me/LDEO_IX_Octave/p16n_2015_cast003.tar.gz
   ```

   The same inputs give the same tarball, so when the inputs have not changed the SHA-256 must equal the one in the README and in [the example's README](../../examples/p16n_2015_cast003/README.md). It did here (the run was made in a scratch folder, from an unpacked copy of an earlier tarball). If you changed the inputs on purpose, the SHA-256 is new: put it in both READMEs (step 10).

7. Run the Docker test on that tarball. Unpack it somewhere (the test copies the folder, so the unpacked one stays clean) and run the test as in [update-the-image.md](update-the-image.md) step 9.

   ```bash
   mkdir -p ~/release_check && tar -xzf p16n_2015_cast003.tar.gz -C ~/release_check
   LDEO_IX_EXAMPLE=$HOME/release_check/p16n_2015_cast003 python -m pytest tests/test_docker_end_to_end.py -m docker -q
   ```

   It ends with `1 passed in ...` after about 4 minutes. A failure stops the release: the new image does not give the example's reference profile.

8. Follow every procedure in this folder, once, as written, on the release candidate: [install](install.md), [prepare your data](prepare-your-data.md), [convert the CTD and SADCP data](convert-ctd-and-sadcp.md), [process a cast](process-a-cast.md), [check the results](check-the-results.md), [process a cruise](process-a-cruise.md), [use the web form](use-the-web-form.md), [update the image](update-the-image.md), [troubleshoot](troubleshoot.md), [roll back and uninstall](rollback-and-uninstall.md), and, if this release changes the upstream version, [change the upstream version](change-the-upstream-version.md). For [install](install.md) use a machine or user that has never had the package, with a fresh clone. At each step compare what you see with what the page says. **Where a step does not work or its output differs, correct the page** (not your way of reading it), then repeat that step. Write down which procedures you followed, on which machine, and the date. Numbers that differ only because your machine differs (image ids, times, sizes) are not errors.

9. Update the version and the change list.

   - `__version__` in `src/ldeo_ix_octave/__init__.py`: from `0.1.0.dev0` to the release number (here `0.1.0`).
   - `CHANGES.md`: add the entry for this release at the top (what changed, what was compared, and with what result), as for earlier ones. Every change to `ldeo_ix/` must be listed there.
   - Find where documents show the old version and change them, because the outputs they quote must be what users will see:

     ```bash
     grep -rn '0\.1\.0\.dev0' README.md docs src
     ```

     Each hit in `README.md`, `docs/quickstart.md` and `docs/sops/` is a quoted `ldeo-ix version` line or an install message.

10. If the example's inputs changed, put the new SHA-256 into `README.md` and `examples/p16n_2015_cast003/README.md`. Then build the image once more and repeat steps 4 and 7 on the final commit: the version number is part of what the Docker test and the documents quote.

    ```bash
    ldeo-ix build
    python -m pytest tests webapp/tests magdec/test_magdec.py -q
    ```

11. Commit and tag. Do not tag a commit that did not pass steps 4, 5 and 7. The tag names the commit users will build from.

    ```bash
    git add -A
    git commit -m "Release 0.1.0"
    git tag -a v0.1.0 -m "Release 0.1.0"
    ```

    (Check `git status` before `git add -A`, so that nothing you did not mean to add goes in.) No output from the tag command. `git log --oneline -1` shows the commit, `git tag` lists `v0.1.0`.

12. Push the commit and the tag. This is the step that makes the release public.

    ```bash
    git push origin master v0.1.0
    ```

13. Create the release on GitHub with the example tarball attached. With the GitHub command line (or on the repository's page: Releases, then "Draft a new release", choose the tag, attach the file):

    ```bash
    gh release create v0.1.0 p16n_2015_cast003.tar.gz --title "0.1.0" --notes-file release-notes.md
    ```

    `release-notes.md` is the entry you wrote in `CHANGES.md`, plus the SHA-256 of the tarball. The command prints the address of the release page. The README says the example is "meant to be a release asset of version 0.1.0": once it is attached, change that wording and the "Until the 0.1.0 release publishes that tarball" paragraph in `README.md` and `docs/quickstart.md` in a following commit, with the download address.

14. Check the release the way a user will. Download the tarball from the release page, check its fingerprint, unpack it and check the cast.

    ```bash
    sha256sum p16n_2015_cast003.tar.gz
    tar -xzf p16n_2015_cast003.tar.gz
    cd p16n_2015_cast003 && ldeo-ix check
    ```

    The first line must show the SHA-256 the documents state; the last line of the third command is `checked 1 cast(s): 0 error(s), 2 warning(s)`.

15. **Do not publish a Docker image to any registry unless the upstream maintainer has said, for this publication, that you may.** `ldeo_ix/` is third-party code with no licence granting redistribution ([NOTICE.md](../../NOTICE.md) has the exact position and names the maintainer), and an image on a registry is redistribution. This package ships no image: everyone builds their own with `ldeo-ix build`, and `ldeo-ix pull` only fetches an image someone else chose to publish. Approval given earlier, for another version or another registry, does not carry over: ask again, in writing, each time, and keep the answer with your release notes. If the answer is no, or you have none, do nothing here.

16. (Optional, for the maintainers at the Australian Antarctic Division only.) If you keep a copy of these procedures in the data officers' Confluence space, make it from the files in this folder after the tag exists, and never edit the copy by hand: the repository is the master. The data officers' workspace has a script for it, `.claude/scripts/confluence_publish_md.py`, which converts a folder of Markdown files to pages. It makes no change unless you give `--apply`: run it first without that flag, read what it says it will do, then run it again with `--apply`. Its own docstring lists the arguments (source folder `docs/sops`, the parent page, the repository name and the tag you just made). Anyone else leaves this step out.

## If something goes wrong

| What you see | Cause and fix |
|---|---|
| `git status` is not clean in step 1 | You have uncommitted work. Commit or stash it. A release is made from a clean tree only. |
| `python3.12: command not found` | Install Python 3.12 (the web form's libraries need it). `ctdam` and `seabirdscientific` do not install under older versions. |
| Step 4 fails in `webapp/tests` or `magdec/test_magdec.py` with an import error | The environment lacks `webapp/requirements-dev.txt` or `magdec/requirements.txt` (step 2). |
| Step 4: `2 skipped` | Normal on a clean clone (see step 4). More than two skipped is not normal; look at `-rs` output (`python -m pytest ... -q -rs`). |
| Step 5 fails with a `git clone` error | No internet, or GitHub unreachable. Run it again later; do not release without it. |
| Step 5 fails with a difference listed by `diff -r` | `ldeo_ix/` differs from upstream plus the series: someone edited `ldeo_ix/` without remaking the patches. Run `scripts/make_patches.py` ([change-the-upstream-version.md](change-the-upstream-version.md) step 8) and commit `ldeo_ix/`, `patches/` and `CHANGES.md` together. |
| Step 6: the SHA-256 differs from the one in the README although you changed nothing | A different `tar` or `gzip`, or an input file that is not the original. `tar --version` should say GNU tar (1.35 here). Check the inputs with `sha256sum -c MANIFEST.sha256` in an unpacked example. |
| Step 6: `cp: cannot stat ...` | `STAGING` does not hold the files in `files.txt`. |
| Step 7: `1 skipped` | `LDEO_IX_EXAMPLE` is not set on that line. |
| Step 7 fails with an `rms` or `abs(...) < 0.005` assertion | The profile moved. Find which change did it; do not release. |
| Step 8: a procedure does not work as written | Correct the procedure ([troubleshoot.md](troubleshoot.md) says what the messages mean), and repeat the step. If the code is wrong, not the page, fix the code and start again at step 3. |
| `git push` is rejected | Your branch is behind. Pull, repeat steps 4 and 7 on the merged result, and push again. Never force-push a tag that others may have fetched. |
| `gh: command not found` | Use the repository's web page for step 13. |
| The downloaded tarball's SHA-256 differs from the one you computed | The wrong file was attached, or it was changed in transit. Delete the attachment and upload the file you checked. |

## Related

- [update-the-image.md](update-the-image.md) and [change-the-upstream-version.md](change-the-upstream-version.md): the procedures that lead to a release.
- [README](README.md): the index of all procedures.
- [CHANGES.md](../../CHANGES.md): the list a release adds to.
- [NOTICE.md](../../NOTICE.md): the licence position that governs step 15.
- [The example's README](../../examples/p16n_2015_cast003/README.md): where the example's files come from.

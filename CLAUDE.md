# CLAUDE.md

This file provides guidance to Claude Code when working in this repository.

## What this project is

A Docker image that packages **LDEO_IX** (the LDEO/Columbia GO-SHIP LADCP
processing MATLAB software, by M. Visbeck / Gerd Krahmann / Frederic Marin /
Jacques Grelet) to run under **GNU Octave 9.2** instead of MATLAB. It's a
standalone packaging project. Since 2026-12-01 it also has an installable
command, `ldeo-ix` (`src/ldeo_ix_octave/`), that processes casts from one
`cruise.yaml` and writes a provenance record per cast, plus a documentation set
for data officers at other organisations (`README.md`, `docs/quickstart.md`,
`docs/adapters.md`, `docs/products.md`, `docs/sops/`). Most future sessions
here will be maintenance: upstream version changes (see "Working conventions"),
Octave version bumps, new patches when a user hits an incompatibility, or
documentation fixes.

This repo was spun out of a separate project (`LADCP`, a Python LADCP
toolkit) where the patched code lived under `octave_harness/ldeo_ix/` as a
differential-testing harness. That harness also had diagnostic/comparison
scripts (Python-side stage diffing against a from-scratch reimplementation)
which were **deliberately left behind** — this repo is the clean, general-
purpose runnable image only. Don't assume that harness exists or try to
recreate it here; if the user wants that comparison tooling, it lives in the
other project.

## Repository status (as of 2026-12-01)

- Public on GitHub: `github.com/botheredbybees/LDEO_IX_Octave`. Not yet
  published to Docker Hub — the image is built locally / in CI, not pulled
  from a registry.
- Actively used and extended well beyond the original Octave-compatibility
  patch set: a FastAPI web intake form (`webapp/`), a `magdec` CLI
  replacement (`magdec/`, no longer used since IX_15; see `CHANGES.md`), the
  `ldeo-ix` command (`src/ldeo_ix_octave/`), the older `scripts/process_cast.sh`
  driver (superseded by `ldeo-ix run`, still in the repository), and real fixes
  from processing actual Nuyina LADCP casts (see `HANDOVER.md` for the most
  recent real-cast fix history). The packaged upstream is IX_15 (commit
  `ecfda32`), set in `image.yaml`.
- Docker image builds (`ldeo-ix build`, tag `ldeo-ix-octave:ix15`) and has been
  run end to end on the public GO-SHIP P16N 2015 example
  (`examples/p16n_2015_cast003/`) and on Nuyina casts.

## Licensing — read `NOTICE.md` before touching anything redistribution-related

This is the one thing that actually matters in this repo. `ldeo_ix/` is
third-party scientific code with **no formal upstream license** — only a
"free, no warranty" disclaimer in the original author's readme. The user
chose to make this repo/image **public** with that risk explicitly
acknowledged. Implications for future work:

- Never add a blanket LICENSE claim over `ldeo_ix/`'s contents — the MIT
  `LICENSE` file in this repo covers only the packaging (`Dockerfile`,
  `stubs/`, docs), not `ldeo_ix/`. Keep that split intact in any doc edits.
  See `NOTICE.md` for the exact wording and reasoning.
  - `stubs/` is original code (headless plotting no-ops) written for this
    project, and *is* MIT-licensed.
- If a session's task involves adding more upstream LDEO_IX files (e.g. a
  user wants a function this image doesn't have), the same "no license,
  patches documented, provenance preserved" treatment applies — extend
  `CHANGES.md`, don't silently absorb new files without a note.
- Don't relicense, don't add a CLA, don't add telemetry/attribution
  stripping. If in doubt, ask the user before publishing further.

## Repo layout

| Path | Purpose |
|---|---|
| `ldeo_ix/` | LDEO_IX source, patched to run under Octave. Every patch is listed in `CHANGES.md` — don't make undocumented changes here. |
| `stubs/` | No-op replacements for plotting functions (`figure`, `plot`, `subplot`, ...) plus two genuinely missing/incompatible functions (`makebars`, `interp1q`). Needed because the Docker image is headless. `set.m` is the one stub with real logic (no-ops only on graphics-handle calls, falls through otherwise) — don't blanket-stub `set`/`get` further; that was a deliberate constraint carried over from the original harness work. |
| `examples/set_cast_params_P16N_example.m` | A worked example of the one file every LDEO_IX cruise/cast must supply. Cast-specific (hardcoded paths, lat/lon, timestamps for one real GO-SHIP cast) — a reference, not a default config. Don't "fix" it to be generic; if you want a generic template, add a second file rather than genericizing this one (it's deliberately a real worked example). |
| `webapp/` | Web intake form (FastAPI + Jinja2 + vanilla JS) that generates `set_cast_params.m`. No Node/build toolchain. Tests live in `webapp/tests/`, run via `python -m pytest webapp/tests`. |
| `magdec/` | `magdec.py`, the real `magdec` CLI replacement installed into the Docker image (see `CHANGES.md`'s "External tools added"), backed by `ppigrf` (IGRF-14). Tests are `magdec/test_magdec.py`, run via `python -m pytest magdec/test_magdec.py` — note `ppigrf` isn't in `webapp/requirements.txt`, so a `.venv312` provisioned from that file alone will fail these tests; also install `magdec/requirements.txt` (`pip install -r magdec/requirements.txt`). |
| `Dockerfile` | Builds `FROM docker.io/gnuoctave/octave:9.2.0`, copies `ldeo_ix/`, `stubs/`, `webapp/`, `magdec/` and `src/ldeo_ix_octave/` in, sets `OCTAVE_PATH` so stubs shadow real plotting builtins, and installs the in-image entrypoint `ldeo-ix-run`. The upstream ref and series are build arguments whose defaults must equal `image.yaml` (a test checks this). |
| `src/ldeo_ix_octave/` | The `ldeo-ix` command (`pip install .`). Host side: `cli.py`, `config.py` (`cruise.yaml`), `checks.py`, `runner.py`, `docker.py`, `provenance.py`, `report.py`, `build.py`/`stage.py` (image build and patch series), `jobspec.py` (writes `job.json`). Image side: `image_run.py` (the `ldeo-ix-run` entrypoint, standard library plus `webapp/` only) and `pd0.py`. Tests are in `tests/`. |
| `patches/<series>/` | The patch series that turns an upstream LDEO_IX checkout into `ldeo_ix/`: `series` (hash-guarded `replace`/`add`/`delete` lines), `files/` and `diffs/`. Generated by `scripts/make_patches.py` from an upstream clone and `ldeo_ix/`; applied by `ldeo-ix build`. |
| `image.yaml` | The upstream repository and ref the image is built from, and the patch series name. The one place the upstream version is set. |
| `docs/` | `quickstart.md`, `adapters.md`, `products.md`, `vessel-data-preparation.md`: the documents a data officer at another organisation reads. `tests/test_docs.py` checks that every `ldeo-ix` command they name (inline or in a code block) exists, that each `--flag` named on the same line exists in that command's own parser, and that their links resolve. |
| `docs/sops/` | One standard operating procedure per task, each with the same seven headings (`tests/test_docs.py` checks them), plus an index `README.md`. **Not written yet:** they are being added in Tasks 13 and 14 of the plan; until then the SOP-heading test is an expected failure (`xfail`, strict), and Task 14 removes that marker. |
| `examples/p16n_2015_cast003/` | The public example: GO-SHIP P16N 2015 station 3, with `cruise.yaml`, `prepare_ctd.py` (an adapter), LDEO's own solution as `reference/003.lad`, and a README with the numbers. The data are not committed; `scripts/make_example.sh` builds the tarball. `tests/test_docker_end_to_end.py` (marker `docker`) runs it. |
| `CHANGES.md` | The complete, authoritative patch list against upstream LDEO_IX. Update this any time `ldeo_ix/` changes — it's the thing that makes "patched, not silently forked" true. |
| `NOTICE.md` | Provenance and license status. |
| `README.md` | The front page for a data officer at another organisation: what this is and is not, licence position, install, the five-minute example, the commands. The older Docker and web-form usage text sits lower down. |

## Working conventions

- **Don't modify `ldeo_ix/` without adding an entry to `CHANGES.md`.** This
  mirrors the source project's rule about not silently diverging from
  upstream reference code — the whole point of this repo is a transparent,
  minimal patch set, not a fork.
- **`ldeo_ix/` is rebuilt from upstream by the patch series.** After any change
  to `ldeo_ix/`, run `scripts/make_patches.py` (usage in its docstring) and the
  network test (`.venv312/bin/python -m pytest tests/test_stage.py -m network`),
  which rebuilds the tree from upstream and compares it with `ldeo_ix/`. Commit
  `ldeo_ix/`, `patches/` and `CHANGES.md` together.
- **The in-image entrypoint `ldeo-ix-run` (`src/ldeo_ix_octave/image_run.py`) and
  `jobspec.job_for` are one schema** (`job.json`). Change both, and
  `tests/test_image_run.py`, in the same commit.
- **Run `tests/` from `.venv312`:** `.venv312/bin/python -m pytest tests -q`
  (the default run skips the `docker` and `network` markers; `-m docker` needs
  Docker, the built image and the unpacked example, see
  `examples/p16n_2015_cast003/README.md`).
- **Docs name only real commands and flags.** Every `` `ldeo-ix ...` `` in
  `README.md` and `docs/` must exist; `tests/test_docs.py` fails otherwise.
  Every example output quoted in a document must be output seen from a real run.
- Verify changes by actually building and running the image, not just
  reading the Dockerfile — Octave-vs-MATLAB incompatibilities are exactly
  the kind of thing that looks fine and isn't. Pattern used last session:
  ```bash
  docker build -t ldeo-ix-octave:local .
  docker run --rm ldeo-ix-octave:local --eval "f=struct();p=struct();ps=struct();att=struct();default; disp(p.software)"
  ```
  `which('process_cast')` / `which('plot')` is a fast way to confirm
  `ldeo_ix/` vs `stubs/` path resolution without a full cast run.
- This machine runs Linux (`uname -s` says `Linux`), and `docker build`/`docker run`
  work directly. An earlier version of this file said Windows with Git Bash. If
  you work on Windows, clone with `core.autocrlf=false` (the patch series
  hashes are byte-exact); otherwise expect `LF will be replaced by CRLF`
  warnings on `git add`.
- **Run `webapp/` tests from `.venv312/` (Python 3.12), not the machine's
  default `python3`.** The default `python3` on this machine resolves to
  an Anaconda install (Python 3.9.13) with a much older `fastapi`/
  `starlette` than `webapp/requirements.txt` pins — old enough that
  `templates.TemplateResponse(request, "index.html")`'s newer
  positional-request-arg call raises `ValueError: context must include a
  "request" key` on every route that calls it (`test_help_route.py`'s two
  tests, and in fact any page render). This machine (Mint 21.3, an
  Ubuntu-22.04/jammy base) had no system `python3.12` either, so the
  deadsnakes PPA was added (`sudo add-apt-repository ppa:deadsnakes/ppa`)
  to install a real one — Mint's `add-apt-repository` already resolves
  the correct underlying Ubuntu series on its own via
  `/etc/upstream-release/lsb-release`, so no manual series override was
  needed. `.venv312/` is a plain venv built from
  `/usr/bin/python3.12 -m venv .venv312`, no conda involved.
  `webapp/requirements.txt`'s full pinned set, `ctdam` included, installs
  cleanly under 3.12 (unlike under 3.10 — `ctdam`/`seabirdscientific`
  need Python ≥3.12, confirmed 2026-08-18 during the CTD quick-convert
  work), so this is the one venv that runs the complete suite with
  nothing skipped, matching the real Docker image's own interpreter
  (`gnuoctave/octave:9.2.0` is Ubuntu 24.04 / Python 3.12.3) more closely
  than any other option on this machine. Activate it or call
  `.venv312/bin/python -m pytest`/`.venv312/bin/pip` directly (call
  console-script shims like a bare `.venv312/bin/pytest` only after
  activating — their shebang lines are absolute paths baked in at
  creation time). Confirmed 2026-09-06:
  `.venv312/bin/python -m pytest webapp/tests` gives **105 passed, 0
  skipped, 0 failed**, vs. 100 passed/3 skipped/2 failed on the bare
  `python3`. One harmless `RuntimeWarning: numpy.ndarray size changed`
  shows up from `ctdam`/`seabirdscientific` (compiled against an older
  numpy ABI than the numpy 2.2.6 that `scipy==1.14.*` pulls in) — this
  reflects the real pinned `requirements.txt` as installed anywhere,
  Docker included, not something specific to this venv.
- Test suites: `tests/` (the `ldeo-ix` package, 327 tests pass in the default run, one more is an expected failure until the
  SOPs exist, and there are the `docker` and `network` ones), `webapp/tests/` (126) and
  `magdec/test_magdec.py` (6), all run from `.venv312`. The end-to-end check
  that matters most is the Docker test on the public example
  (`tests/test_docker_end_to_end.py`, about 4 minutes, compares with LDEO's own
  solution at a regression-guard threshold). For a change to `ldeo_ix/` or the
  image, also build the image and run a real cast; unit tests do not catch
  Octave-vs-MATLAB differences.
- Keep `examples/` and `README.md` in sync if you change how the image is
  invoked (entrypoint, `OCTAVE_PATH`, mount point).
- `webapp/` changes should keep the pure-logic modules (`paths.py`,
  `delimited_parser.py`, `ladcp_scan.py`, `netcdf_reader.py`,
  `template_gen.py`, `validation.py`) unit-tested; UI/route wiring is
  verified manually (`python -m uvicorn webapp.main:app` + browser, or a
  full `docker build`/`docker run`) per the pattern in
  `docs/superpowers/specs/2026-07-15-cruise-cast-intake-form-design.md`.

# `ldeo-ix` command and SOP set for data officers at other organisations — Design

Date: 2026-12-01
Status: Implemented in 0.1.0 (local; not yet released)

## Context

This repository packages the LDEO_IX LADCP processing software (upstream IX_15) to run under GNU Octave in a Docker image, with a
web form that writes `set_cast_params.m` and a bash driver, `scripts/process_cast.sh`
(`docs/superpowers/specs/2026-09-06-generic-cast-processing-script-design.md`). The driver processes one cast from one JSON file.
It needs `jq`, `curl` and a running web server inside a container, it ignores settings that real casts need (`extra_params`:
bottom depth `p.zbottom`, the CTD/LADCP lag limit `p.ctdmaxlag`), and nothing records which software version made which profile.

The sister project `free_underway_data` shows the shape wanted here: one installable command, one configuration file, a
"try it in five minutes" example, a documented place for the code that only one organisation needs (an adapter), and one
standard operating procedure (SOP) per task for a data officer who has never seen the project.

The upstream maintainer (A. Thurnherr, LDEO) is porting his newest version (LDEO_XI) to Octave himself, with command-line,
Makefile-driven processing, and plans to release it before the end of 2026. This package must therefore treat the upstream
version as a setting, not as something fixed in the code.

## Goal

A data officer at any research vessel installs one package, writes one `cruise.yaml`, and runs `ldeo-ix check` and
`ldeo-ix run`. Every cast processed this way leaves a provenance record saying exactly which code and inputs made it.
The documentation lets that person do all of it without help from the authors.

## Non-goals

- Replacing or modifying LDEO_IX itself. `ldeo_ix/` stays patched only as the patch series and `CHANGES.md` record.
- Running Octave natively without Docker (a reserved config field, not built in v1).
- Any vessel-specific code in the package: fetching from a ship's data systems, report layouts, archive packaging.
- Unattended publication. The tool processes and flags; a person decides whether a cast is good.
- Mooring or long-term time series processing.

## Users

1. A data officer or scientist at another organisation with LADCP casts, a CTD and ship navigation. They know their own data
   layout and nothing about this repository.
2. The authors, running the tool on their own ship (Phase 2 below).

## Architecture

Package `ldeo_ix_octave` in `src/`, installed from this repository with `pip install .` (and from PyPI later if wanted). It
provides one command, `ldeo-ix`. The host-side code needs only Python, PyYAML and the Docker command; it does not need `jq`,
`curl` or bash.

- **Host side (`ldeo-ix`)**: reads `cruise.yaml`, checks it and the files it names, mounts the data into the image, runs one
  container per cast, and writes the provenance record. All path handling stays under the mounted roots (the rule that every
  file access resolves its path and asserts it is under its mount root applies here too).
- **Image side (`ldeo-ix-run`, a new entrypoint inside the image)**: for one cast, runs CTD conversion if asked, SADCP
  conversion if asked, generates `set_cast_params.m` with the existing generator (`webapp.template_gen`), then runs the 17-step
  `process_cast`. It calls the webapp's Python modules directly, so no HTTP server and no port are needed. The web form is
  unchanged and remains available as `ldeo-ix form`.
- **Image**: built from this repository with `ldeo-ix build` (Docker and internet at build time). The upstream source is a build
  setting: `upstream: {repo: github.com/athurnherr/LDEO_IX, ref: ecfda32}` in `image.yaml`, defaulting to IX_15. The patches for
  each upstream series are a byte-exact patch series, `patches/<series>/series`, listing `replace|add|delete <path> <base sha256>
  <new sha256>` with the replacement files beside it. The build applies the series to the upstream checkout and refuses a ref whose
  files do not match the recorded base hashes: it fails with a message, it is not built partly patched. `CHANGES.md` stays the
  human-readable list and is not parsed. `ldeo-ix pull IMAGE` is a plain `docker pull` of an image someone has published; no image is
  published by this plan.

## `cruise.yaml`

One file per cruise, with defaults and a list of casts. It replaces the per-cast `cast-config.json` and keeps its field
meaning (see the earlier spec for the CTD and nav rules).

```yaml
cruise: IN2026_V01
root: /data/in2026_v01          # everything below is relative to this folder
image: ldeo-ix-octave:ix15      # optional; default is the tag `ldeo-ix build` makes
defaults:
  ctd:  {header_lines: 0, time_field: 1, pressure_field: 2, temperature_field: 3, salinity_field: 4, badvals: -9.99e-29}
  nav:  {time_field: 1, lat_field: 2, lon_field: 3}
casts:
  - station: 4
    name: IN2026_V01_004
    ladcp: {down: ladcp/004dn.000, up: ladcp/004up.000}        # up is optional
    ctd:   {hex: ctd/004.hex, xmlcon: ctd/004.XMLCON}          # or {cnv: ctd/004.cnv}
    nav:   nav/004.navtable                                    # elapsed s, lat, lon
    sadcp: {contour_dir: codas/os150nb/contour}                # or {mat: sadcp/os150.mat}; optional
    time:  {start: 2026-06-17T01:10:00Z, end: 2026-06-17T01:55:00Z}
    position: {lat: -63.512, lon: 141.234}
    extra: {zbottom: 646, ctdmaxlag: 300}                      # named, documented p.* settings
```

- `extra` takes a short list of named settings (`zbottom`, `ctdmaxlag`, others added as real casts need them), each validated and
  documented. It is not a free-form pass-through. A setting that LDEO_IX documents but the list lacks is added, with a test.
- `drot` (magnetic declination) is refused in the file, as today: with real navigation it must be computed in `process_cast`
  step 3 (see `docs/vessel-data-preparation.md`).
- Times are ISO 8601 in the file; the generator converts them to the `[Y M D h m s]` vector.
- The up-looker is optional (down-looker-only casts are supported, as in webapp commit 934b610).

## Commands

| Command | What it does |
|---|---|
| `ldeo-ix check [--cast N]` | Validates the file and every input before anything runs: files exist and are readable, the CTD source is one of the allowed forms, nav is all-numeric and covers the cast (elapsed seconds from `time.start`, when `nav.time_base` is 0), the LADCP up and down files come from the stated deployment (PD0 clock check against the cast window, since a file name is not evidence), Docker and the image are present. CTD time coverage is not checked in v1, because the CTD time base varies between formats. Prints every problem, not only the first. |
| `ldeo-ix run [--cast N] [--from-step K]` | Processes the selected casts (default all), one container each, in order. Output goes to `<root>/results/<cast name>/`. A failed cast does not stop the others; the exit code is 1 if any failed. Root-owned files from container failures are avoided by running the container as the calling user. |
| `ldeo-ix report` | One table per cruise: cast, status, finish time, warning count, image id and upstream ref, read from the provenance records. Bottom depth and the solution's headline numbers are left out of v1 (no verified parse of the result files yet). |
| `ldeo-ix build` / `pull IMAGE` | `build` builds the image and needs a clone of this repository (the Dockerfile and `ldeo_ix/` are not in the pip package): `pip install .` from the clone gives the command, and `ldeo-ix build` finds the clone. `pull IMAGE` is a plain `docker pull`. |
| `ldeo-ix form` | Starts the web form (the existing web application). |
| `ldeo-ix version` | Package version, image tag and digest, upstream ref. |

Exit codes: 0 all good, 1 one or more casts failed, 2 the configuration or an input is wrong (nothing was run).

## Provenance record

For every cast `run` writes `results/<cast name>/provenance.json`: package version, image digest, upstream repository and commit,
the patch series applied (its `series` file lines, each with the hashes of the file it replaced and the file it made), the generated `set_cast_params.m`, a SHA-256 for every input file, the start and end
time, and the Octave version. `ldeo-ix report` reads these. This is the record of "what code produced each profile" that a
continuous multi-ship, multi-software time series needs.

## Documentation (the part another organisation reads)

Modelled on `free_underway_data`. All in this repository; the SOP copies are published to Confluence from a release tag.

- `README.md`: what it is and is not, the licence position, install, a five-minute example.
- `docs/quickstart.md`: the example in full, using `examples/p16n_2015_cast003` (GO-SHIP P16N 2015 station 3, the public cast this
  project was developed and validated against). The data are a release asset, not committed, and LDEO's own archived solution
  (`003.nc`) is the external reference the result is compared with. The example also lists the Python/Docker versions that have been
  tried.
- `docs/vessel-data-preparation.md` (kept, updated): the input contract.
- `docs/adapters.md`: how an organisation feeds its own data in, with the Nuyina scripts, and the example's `prepare_ctd.py` (a binary 24 Hz Sea-Bird file turned into the 2 Hz ASCII file the package reads), as worked examples.
- `docs/products.md`: what each output file and figure means and how to judge a cast.
- `docs/sops/` (one task each, each starting with who does it, when, and what done looks like):
  `install`, `prepare-your-data`, `convert-ctd-and-sadcp`, `process-a-cast`, `check-the-results`, `process-a-cruise`,
  `use-the-web-form`, `update-the-image`, `change-the-upstream-version`, `troubleshoot`, `rollback-and-uninstall`, `release`.

## Verification

- Unit tests for the configuration (valid files, each refusal), the checks, the command line and the provenance record, run
  without Docker.
- A Docker test, marked so it is skipped without Docker: `examples/p16n_2015_cast003` processed end to end, compared with LDEO's
  archived solution as the reference numbers (not byte equality, since plotting stubs and Octave versions differ).
- The existing comparison against the seven validated Nuyina casts and the 2019 solutions stays a manual check recorded in
  `CHANGES.md`; its inputs are not public.
- Each SOP is followed once, as written, on a clean machine before release.
- The result of `ldeo-ix run` for a cast must equal that of the current `process_cast.sh` path for the same inputs (same
  numbers); the old script is removed only after that is shown.

## Release and licence

- Version 0.1.0 tagged from `master`, as `free_underway_data` was.
- Licence position: `ldeo_ix/` is third-party code. The upstream maintainer has agreed to release as open source; this is
  recorded here as agreed by email, to be quoted in `NOTICE.md` with his consent. `NOTICE.md` is updated at the same time, and a
  licence line in the upstream repository would remove the question altogether. The MIT licence continues to cover only the
  packaging. Nothing in this spec relicenses `ldeo_ix/`.
- Publishing the image to a registry is a separate step needing the maintainer's explicit go-ahead at that time. Until then every
  user builds locally.

## Phases

1. **This spec:** package, command, in-image entrypoint, provenance, documentation, release 0.1.0.
2. **Ship automation (own spec, own ticket):** an adapter that stages inputs on the ship by itself (raw LADCP files, CTD, nav
   table, bottom depth, shipboard ADCP), runs `ldeo-ix run` after each cast, and raises "processed, needs review" for a person.
   It depends on where the raw LADCP files arrive and on Docker and the image being on the ship's script host; neither is
   assumed here.
3. **LDEO_XI:** a build setting change plus a comparison run when the maintainer releases it.

## Open questions

- Package name on PyPI, if it is ever published (`ldeo-ix-octave` is free at the time of writing, unchecked). **Outcome (2026-12-01): still unchecked; 0.1.0 is not published to PyPI.**
- Whether the web form's own tests move under `tests/` or stay in `webapp/tests/` (stay, unless the move is free). **Outcome: they stayed in `webapp/tests/`.**
- Further `extra` settings beyond `zbottom` and `ctdmaxlag` are added as real casts need them, each with a test (see "`cruise.yaml`"). **Outcome: the `extra` list in 0.1.0 is `zbottom` and `ctdmaxlag`.**
- The example cruise. **Outcome: `examples/p16n_2015_cast003` (GO-SHIP P16N 2015 station 3, with LDEO's archived solution as the reference), not a synthetic `examples/fake_cruise`.**

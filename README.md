# ldeo-ix-octave

Process LADCP casts with the LDEO_IX software, without a MATLAB licence.

**LADCP** is a Lowered Acoustic Doppler Current Profiler: an instrument (or two, one looking down and one up) lowered on the CTD frame, which records the water's velocity relative to the instrument all the way down and back. **LDEO_IX** is the processing software the GO-SHIP community uses to turn those raw files, together with the CTD, the ship's navigation and (optionally) the ship's own ADCP, into one profile of the ocean's east and north velocity (u and v) against depth. It is written for MATLAB. This package runs it under [GNU Octave](https://octave.org/) in a Docker container, and adds one command, `ldeo-ix`, that takes a single configuration file (`cruise.yaml`), checks it, processes every cast in it, and leaves a record of exactly which code and inputs made each profile.

## What it is, and what it is not

**It is** the LDEO_IX 17-step `process_cast` pipeline (upstream release IX_15, commit `ecfda32`) plus the small patches in [CHANGES.md](CHANGES.md) that make it run under Octave, a set of empty plotting functions so it runs without a display, and the `ldeo-ix` command. Everything runs in Docker; the host needs Python and the `docker` command only.

**It is not MATLAB-identical.** Octave is not MATLAB. Two casts that were processed in 2019 with IX_13 under MATLAB and re-run here with IX_15 differ from the MATLAB profiles by 0.35 to 1.1 cm/s RMS below 60 m, with single-depth differences up to about 4 cm/s, and seven Nuyina casts processed on an older snapshot of this package and on IX_15 differ from each other by 0.4 to 1.1 cm/s RMS (both comparisons, and what is known about the cause, are in [CHANGES.md](CHANGES.md)). For the public example below, the difference from LDEO's own published solution is about 6 cm/s in u and 3.5 cm/s in v; [the example's README](examples/p16n_2015_cast003/README.md) lists the known differences and says which have not been tested.

**It is not a decision.** The package processes and flags. A person decides whether a cast is good ([docs/products.md](docs/products.md) says how to judge one). It does not process moorings or long time series.

**It does not fetch your data or know your ship.** You supply the files; see [docs/adapters.md](docs/adapters.md). It does not publish an image to a registry: you build the image on your own machine.

## Licence position

The packaging (the `src/` package, `Dockerfile`, `stubs/`, the scripts and the documentation) is MIT-licensed; see [LICENSE](LICENSE). `ldeo_ix/` is **third-party code, and the MIT licence does not cover it.** Its upstream distribution has no licence file and no explicit redistribution grant, only a statement that the software is provided at no cost and without guarantees. [NOTICE.md](NOTICE.md) has the exact wording, the authors and the one exception inside the packaged code (`webapp/sadcp_convert.py`). Read it before you redistribute the image or this repository. `patches/<series>/files` and `patches/<series>/diffs` hold modified copies of LDEO_IX files and carry the same status as `ldeo_ix/` (see [patches/README.md](patches/README.md)).

## Install

You need:

- Linux or macOS (Windows through WSL2),
- Docker (the `docker` command must work for your user),
- Python 3.11 or newer,
- git, to clone the repository,
- internet access to install PyYAML, and once more to build the image (the build installs an Octave package and Python libraries).

The example in this page has been run on Linux only. macOS and WSL2 should work, because the tool needs nothing but Python and the `docker` command, but they have not been tried.

Tried with:

```
$ docker --version
Docker version 29.10.1, build c48360f
$ python3 --version
Python 3.12.3
```

No other versions of either have been tried.

```bash
git clone https://github.com/botheredbybees/LDEO_IX_Octave.git
cd LDEO_IX_Octave
python3 -m venv .venv && . .venv/bin/activate && pip install .
ldeo-ix build
ldeo-ix version
```

`ldeo-ix build` needs the clone: the Dockerfile and `ldeo_ix/` are not part of the installed package. It builds the image `ldeo-ix-octave:ix15` on your machine and takes several minutes the first time. No ready-made image exists, so everyone builds their own. `ldeo-ix version` prints the package version and the image it found, for example:

```
ldeo-ix-octave 0.1.0
image ldeo-ix-octave:ix15 sha256:754e1b1d1c24 upstream ecfda32 series ix15
```

(The image id on your machine will differ.)

`ldeo-ix build --upstream-ref REF` builds from another upstream LDEO_IX commit by applying the same patch series. It refuses a ref the patches do not apply to. Only IX_15 (`ecfda32`) has been checked file by file against a full upstream tree; for any other ref only the nine files the series touches (six replaced, three deleted) are hash-checked.

## Five-minute example

The repository ships one public example: station 3 of GO-SHIP cruise P16N 2015, with LDEO's own published solution for the same cast as the reference. The data are not in the repository. They are a tarball (about 6 MB) meant to be a release asset of version 0.1.0, with this SHA-256:

```
6444488ba2b12168328f24f1e3400ffe8af4ae5fa4e875978c09bcecb42ce481
```

**Until the 0.1.0 release publishes that tarball, getting the example takes extra steps** (no download address is given here because none exists yet). Do these once, in order:

1. Download the four files from the public sources named in [the example's README](examples/p16n_2015_cast003/README.md): `003DL000.000` and `003UL000.000` (the LADCP files), `003_01.cnv` (the CTD) and `003.nc` (LDEO's solution).
2. Install numpy for the helper script: `pip install numpy`.
3. Make the CTD and navigation file with the example's adapter: `python3 examples/p16n_2015_cast003/prepare_ctd.py 003_01.cnv ctd/003.2Hz` (it creates the folder `ctd/` and prints the `time.start` and `time.end` that `cruise.yaml` carries).
4. Arrange the files in one folder as listed in `examples/p16n_2015_cast003/files.txt`: `ladcp/003DL000.000`, `ladcp/003UL000.000`, `ctd/003.2Hz`, `reference_ldeo/003.nc`.
5. Pack them: `scripts/make_example.sh examples/p16n_2015_cast003 <that folder> p16n_2015_cast003.tar.gz`. The script needs GNU tar and gzip; on macOS install `gnu-tar` and put it first on your path (the script's own header comment says "Needs GNU tar"). It prints the SHA-256 of the tarball it made; it should equal the one above.

**Once the release exists**, the five-minute path is just this:

```bash
tar -xzf p16n_2015_cast003.tar.gz
cd p16n_2015_cast003
ldeo-ix check
```

`ldeo-ix check` reads `cruise.yaml` in the current folder and every file it names, and starts no container:

```
warning: cast 3: the LADCP down-looker file does not cover the whole cast (2015-04-11 17:39:40 to 2015-04-11 21:16:41 UTC)
warning: cast 3: the LADCP up-looker file does not cover the whole cast (2015-04-11 17:39:39 to 2015-04-11 21:16:38 UTC)
checked 1 cast(s): 0 error(s), 2 warning(s)
```

The two warnings are expected here (the LADCP started recording about three minutes after the first CTD scan). Now process the cast:

```bash
ldeo-ix run
```

This takes about 4 to 5 minutes on a laptop (227 seconds were measured in the last check; 213 to 267 seconds earlier). `ldeo-ix run` checks again, then starts one container per cast and shows everything Octave prints (about 28,000 lines; the same text is kept in `results/003/run.log`). It ends with:

```
== cast 3 (003) ==
-- cast 3: ok in 227 s
1 of 1 cast(s) processed
```

Last, the table of every cast in the file:

```bash
ldeo-ix report
```

```
cast  stn  status  finished (UTC)        warnings  image         upstream
003   3    ok      2026-12-01T04:00:46Z  4         754e1b1d1c24  ecfda32
```

The `warnings` column counts the lines of the cast's log that LDEO_IX marked as its own warnings: lines with the capitalised word `WARNING` (a banner counts as two lines) and lines starting `Warning:`. Octave's own lower-case `warning:` notices about the MATLAB code (about 9,000 for this cast) are not counted. So it is a rough count of warning lines, not of distinct warnings (this cast has two warnings, which give 4 lines). Use it to spot a cast that differs a lot from the others, not as a quality score; [docs/products.md](docs/products.md) says how to read the warnings. After a run resumed with `--from-step`, the log and so this number cover only the steps that were run again.

The profile is `results/003/V7/003.lad`, and `results/003/provenance.json` records the code and inputs that made it. [docs/quickstart.md](docs/quickstart.md) goes through the example step by step and explains every file.

## Your own cruise

You write one `cruise.yaml`. This is the smallest useful one: one cast, hex CTD file, no shipboard ADCP.

```yaml
cruise: myvessel_2024
root: .
defaults:
  ctd: {header_lines: 283, fields_per_line: 19, time_field: 11, pressure_field: 2, temperature_field: 3, salinity_field: 5, badvals: -9.0e+99, time_base: 0}
  nav: {header_lines: 0, fields_per_line: 3, time_field: 1, lat_field: 2, lon_field: 3, time_base: 0}
casts:
  - station: 12
    name: myvessel_012
    ladcp: {down: ladcp/myvessel_012_down.000, up: ladcp/myvessel_012_up.000}
    ctd: {hex: ctd/myvessel_012.hex, xmlcon: ctd/myvessel_012.XMLCON}
    nav: nav/myvessel_012.navtable
    time: {start: "2024-06-17T03:43:15Z", end: "2024-06-17T04:24:28.917Z"}
    position: {lat: -42.559128, lon: 148.490637}
```

All paths are relative to `root:` (here, the folder holding the file). Times are UTC. The column numbers under `ctd:` (`header_lines: 283` and so on) are what one instrument's quick-converted file looked like; they are not defaults to copy. Read yours from your own converted file (`grep -n '^# name\|^\*END\*' results/<cast>/quick_convert/<name>.UNVALIDATED_QUICKCONVERT.cnv`, as described in [docs/vessel-data-preparation.md](docs/vessel-data-preparation.md)). The navigation columns count from 1 as well. [docs/quickstart.md](docs/quickstart.md) lists every key, and [docs/vessel-data-preparation.md](docs/vessel-data-preparation.md) says what each input file must look like. The navigation table is the part you usually have to make yourself; [docs/adapters.md](docs/adapters.md) shows how.

## Exit codes

| Command | 0 | 1 | 2 | Other |
|---|---|---|---|---|
| `check` | no errors (warnings are allowed) | | at least one error | |
| `run` | every cast processed | at least one cast failed | refused: nothing was run | 130 Ctrl-C; 143 and 129 SIGTERM and SIGHUP |
| `report` | always (it is not a gate) | | the file cannot be read | |
| `form` | stopped with Ctrl-C | Docker failed | refused | |
| `build`, `pull` | done | Docker failed | refused | |

A bug in the tool itself (an unexpected exception) prints a Python traceback and exits 1.

## Commands

| Command | What it does |
|---|---|
| `ldeo-ix check` | Validates `cruise.yaml` and every file it names (including the LADCP clock against the cast times, the navigation coverage, and that Docker and the image are there). Runs nothing. Prints every problem. |
| `ldeo-ix run` | Runs `ldeo-ix check`, then processes the casts, one container each, and writes `results/<cast>/provenance.json`. `--cast N` (repeatable) selects stations; `--from-step K` resumes at `process_cast` step K from the earlier checkpoints (refused when an input file has changed since they were made; the cast's `V7/<name>.log` and `run.log` then cover only steps K to 17, so judge a cast from a full run or keep a copy of the earlier log). |
| `ldeo-ix report` | One table of every cast and its provenance record. Needs no Docker. |
| `ldeo-ix build` | Builds the image from the repository clone. `--tag` names it; `--upstream-ref` builds another upstream commit. |
| `ldeo-ix pull IMAGE` | A plain `docker pull`, for an image someone else has published. |
| `ldeo-ix form` | Starts the web form on `127.0.0.1` (`--port`, default 8080); see below. |
| `ldeo-ix version` | The package version and the image found (the tag from `image.yaml` of the clone, or `-c cruise.yaml` to use that file's `image:`). It says so when the image was built by another package version than the one installed. |

`check`, `run`, `report` and `form` read `cruise.yaml` from the current folder unless you give `-c FILE`.

## Documents

- [docs/quickstart.md](docs/quickstart.md): the example in full, every `cruise.yaml` key, every check message, the results.
- [docs/vessel-data-preparation.md](docs/vessel-data-preparation.md): what each input file must look like, and moving from the old `scripts/process_cast.sh` (removed in 0.1.0).
- [docs/adapters.md](docs/adapters.md): getting your own ship's data into that shape, with two worked examples.
- [docs/products.md](docs/products.md): what each output file is and how to judge a cast.
- [docs/sops/](docs/sops/README.md): step-by-step procedures, one per task (install, prepare your data, process a cast, check the results, update the image and so on).
- [CHANGES.md](CHANGES.md): every change made to LDEO_IX, and how the result compares with MATLAB.
- [NOTICE.md](NOTICE.md): provenance and licence status of the third-party code.

---

# Without the command: the web form and the old script

The rest of this page is the way the image was used before `ldeo-ix` existed. It still works. Use it if you want to build `set_cast_params.m` through a form, or to work in Octave by hand.

## What's in the repository

- `src/ldeo_ix_octave/` is the `ldeo-ix` command. `tests/` tests it.
- `ldeo_ix/` is the LDEO_IX source (IX_15), patched to run under Octave 9.2 (see
  `CHANGES.md` for every change). `patches/` is the same set of changes as a
  patch series that rebuilds `ldeo_ix/` from an upstream checkout, and
  `image.yaml` names the upstream commit.
- `stubs/` are no-op replacements for plotting functions (`figure`, `plot`,
  `subplot`, ...) and a few genuinely missing or incompatible functions, so the
  pipeline runs headless.
- `examples/p16n_2015_cast003/` is the public example above.
  `examples/set_cast_params_P16N_example.m` is a worked example of the one file
  every cruise or cast must supply when you work by hand (see below). It is
  cast-specific: copy and edit it, don't run it as-is.
- `webapp/` is the web intake form (FastAPI + vanilla JS) that generates
  `set_cast_params.m`; see `docs/superpowers/specs/2026-07-15-cruise-cast-intake-form-design.md`
  for its design.
- `scripts/process_cast.sh`, the older one-cast driver, was replaced by `ldeo-ix run`
  in 0.1.0 and removed (a copy is in git history). The key-by-key migration table is in
  [docs/vessel-data-preparation.md](docs/vessel-data-preparation.md#upgrading-from-process_castsh).
- `Dockerfile` builds the image from `docker.io/gnuoctave/octave:9.2.0`.

## Build

`ldeo-ix build` is the usual way. The plain Docker command builds the same image
(the Dockerfile's defaults are the upstream commit in `image.yaml`):

```bash
docker build -t ldeo-ix-octave:ix15 .
```

The commands below use the tag `ldeo-ix-octave:ix15`.

## Usage

### Web intake form (default)

`docker run ldeo-ix-octave:ix15` starts a web server on port 8080 for building
`set_cast_params.m` through a form instead of hand-editing it. `ldeo-ix form`
does the same from your `cruise.yaml`: it mounts the cruise folder read-only,
writes into `form_work/` inside it, and publishes the port on `127.0.0.1` only.
The commands below show the plain Docker way. Mount your
working directory at `/data`, plus whichever source-data directories you
have, then open the form in a browser:

```bash
docker run --rm -p 8080:8080 \
  -v "$(pwd)/my_cruise:/data" \
  -v "$(pwd)/my_cruise/raw:/ladcp_data" \
  -v "$(pwd)/my_cruise/ctd:/ctd_data" \
  -v "$(pwd)/my_cruise/sadcp:/sadcp_data" \
  -v "$(pwd)/my_cruise/nav:/navigation_data" \
  -v "$(pwd)/my_cruise/codas:/codas_data" \
  ldeo-ix-octave:ix15
```

(Omit the `codas` mount line if your voyage has no CODAS output — Docker
would otherwise auto-create an empty `codas` directory, and the
"Convert CODAS SADCP data" UI section only appears when this mount is
actually configured.)

Open `http://localhost:8080/` and add each cast — the form suggests raw
LADCP file pairs, lets you preview and column-map CTD/nav files, and can
clone a previous cast (in this session, or from a prior processed cast's
output `.nc`) as a starting point. Generating writes `/data/set_cast_params.m`
(backing up any existing file first).

A day-to-day **user guide** for the form itself (adding casts, file
requirements, troubleshooting) lives at
[`webapp/docs/user-guide.md`](webapp/docs/user-guide.md) and is also
served in the running app at `http://localhost:8080/help`.

**CTD input must already be converted.** The form's CTD field expects an
already-converted, decimated ASCII/`.cnv` time series (the standard
output of Sea-Bird's own SBE Data Processing software) — not a raw
`.hex` file. If your voyage's CTD data was never run through that
conversion step, see "Quick-convert" below for a fallback; for anyone
who does have Sea-Bird's software, that's still the right way to get a
science-grade converted file.

**No authentication:** the web form has no login and anyone who can reach
the port can browse the mounted directories and overwrite
`set_cast_params.m`. It's built for a single trusted operator — only
publish `-p 8080:8080` on a network you trust (e.g. bind to `127.0.0.1`
instead of all interfaces, or don't publish the port at all and use
`docker exec`/an SSH tunnel).

### Quick-convert (unvalidated)

For voyages with no CTD processing at all, the CTD fieldset has a
"Quick-convert raw hex" option that turns a raw `.hex`+`.XMLCON` pair
into a usable `.cnv` file automatically, using the open-source `ctdam`
library. **This is not Sea-Bird-equivalent and its output should never
be treated as publication-grade without independent verification** —
it exists purely so a cast with no other CTD conversion available isn't
a hard blocker. Converted files are written under `data/quick_convert/`
— the `data` mount must be writable for this feature to work, unlike
the read-only-safe default flow. Quick-converted files are always named
`<original>.UNVALIDATED_QUICKCONVERT.cnv` so the provenance travels with
the file even outside this tool.

### SADCP conversion from CODAS output

If your voyage ran the University of Hawaii's UHDAS/CODAS shipboard-ADCP
processing (e.g. via the `nuyina_uhdas_codas` sister project), mount that
instrument's CODAS output at `/codas_data` and the SADCP fieldset gets a
**Convert CODAS SADCP data** option. Point it at the instrument's
`contour/` output directory (containing `contour_xy.mat` and
`contour_uv.mat`) and it produces the `.mat` file `loadsadcp.m` expects —
a direct port of `ldeo_ix/mkSADCP.m`, the same conversion LDEO_IX's own
maintainer has always used for this. Unlike Quick-convert above, this
performs no calibration of its own and carries no "unvalidated" caveat —
it only reformats an already-processed CODAS product.

Run it once per voyage (or again after CODAS reprocessing); the same
converted file works for every cast — LDEO_IX picks the relevant time
window out of it at processing time via `p.sadcp_dtok`. Converted files
are written to `data/sadcp_convert/<instrument>.SADCP.mat` — as with
Quick-convert above, the `data` mount must be writable for this feature
to work.

### Direct Octave CLI

The original CLI workflow (LDEO_IX expects one `set_cast_params.m` per cast,
plus the cast's raw data, in your current working directory —
`process_cast.m` loads it automatically) is still available:

```bash
docker run --rm -it -v "$(pwd)/my_cast:/data" ldeo-ix-octave:ix15 octave-cli
```

This drops you into `octave-cli` with `ldeo_ix/` and `stubs/` already on
the path. Process a cast:

```octave
process_cast(3)              % process station/cast 3, all 17 steps
process_cast(3, 1, 0)        % same, explicit: stop=0 means "don't pause"
```

`stop=2` pauses after **every** step awaiting an interactive `return` — it
will hang a non-interactive `--eval` run, not run it to completion.

See the docstring in `ldeo_ix/process_cast.m` for the full step list,
checkpoint/resume behavior, and `begin_step`/`stop` arguments. You can also
run a script non-interactively:

```bash
docker run --rm -v "$(pwd)/my_cast:/data" ldeo-ix-octave:ix15 octave-cli --eval "process_cast(3,1,0)"
```

## Why Octave instead of MATLAB

MATLAB licensing is a real barrier for many oceanographers, especially
outside institutions with a site license. Octave is free and largely
source-compatible; the patches in `CHANGES.md` close the small remaining
gaps (a couple of reserved-keyword collisions, one missing builtin, and
headless plotting).

## Magnetic declination

`loadnav.m` needs the magnetic declination at the cast's position and date.
LDEO_IX IX_15 computes it with its own built-in IGRF13 code (`p.magdec_source = 2`),
which reads `IGRF13coeffs.xlsx` through the Octave Forge `io` package that the
image installs. The position it uses is the median of the whole navigation table,
so keep the table to the cast (see `docs/vessel-data-preparation.md`).

The image also contains a `magdec` command-line tool (`magdec/`, built on the
`ppigrf` library, IGRF-14), written because the original tool's distribution is
unreachable. IX_15 no longer calls it by default; it is used only if you set
`p.magdec_source = 1`. On seven Nuyina casts the two sources differ by 0.013 to
0.021 degrees in declination (IX_15's built-in IGRF13 is the lower); `CHANGES.md` has
the details.

## License

See "Licence position" at the top of this page, `LICENSE` (MIT, for the packaging)
and `NOTICE.md` (third-party code).

# Patches applied to LDEO_IX for Octave compatibility

`ldeo_ix/` is the LDEO_IX LADCP processing source (see `NOTICE.md` for
provenance), patched only where needed to run under GNU Octave 9.2 instead
of MATLAB. Every change is listed here; nothing else was touched.

## ldeo-ix command (0.1.0)

Added around `ldeo_ix/`, which this release does not change by a single byte.

- **New package `src/ldeo_ix_octave/`** (installed with `pip install .`; command `ldeo-ix`): `check`, `run`, `report`, `form`, `build`, `pull` and `version`, driven by a `cruise.yaml`. It writes one `job.json` per cast, runs one container per cast, and records `provenance.json` for each run. `ldeo-ix build --upstream-ref` clones the upstream with `core.autocrlf` off. Docs: `docs/quickstart.md`, `docs/sops/`.
- **Dockerfile additions**: build arguments `LDEO_IX_UPSTREAM_REPO`, `LDEO_IX_UPSTREAM_REF` (default `ecfda32c8760d017cb17803db884d62f965c07ac`) and `LDEO_IX_SERIES` (default `ix15`); the same three as `ENV`; the image `LABEL`s `ldeo-ix.upstream.repo`, `ldeo-ix.upstream.ref` and `ldeo-ix.series`; the package copied to `/opt/ldeo_ix_octave/`; the in-image entrypoint `ldeo-ix-run` (`/usr/local/bin/ldeo-ix-run`); and the patch list `/opt/patches/series`. `image.yaml` holds the same defaults.
- **`.dockerignore`** now also excludes `test_data/`, `nuyina_data/`, virtual environments, `results/`, `__pycache__/`, `.pytest_cache/`, `.superpowers/`, `*.egg-info/` and `docs/` (build context 1.8 MB).
- **`patches/ix15/`**: the patch series for the IX_15 baseline (`series`, whole-file replacements in `files/`, readable diffs in `diffs/`). Each step is guarded by the SHA-256 of the upstream file it replaces. Upstream `ecfda32` plus this series reproduces `ldeo_ix/` byte for byte; the test is `tests/test_stage.py` (marked `network`, it clones the upstream). `scripts/make_patches.py` regenerates the series.
- **Web app (`webapp/`)**: `set_cast_params.m` can carry named extra settings (`extra_params`, written as `p.<name>`; the names must be plain identifiers and the values finite numbers). `ldeo-ix` uses it for `p.zbottom` and `p.ctdmaxlag` (`extra:` in `cruise.yaml`, which accepts only those two). A CTD or SADCP file picked with Browse in the web form is now written with its mount in front; before this the path was written bare and LDEO_IX ran without the CTD data and said nothing.
- **Equivalence check, 2026-12-01**: `ldeo-ix run` and the old `scripts/process_cast.sh` gave an identical `.lad` and `.bot` for the same inputs and the same image (a Nuyina 202324050 cast, 006, run without `zbottom`, which the script cannot pass). `scripts/process_cast.sh` is removed in this release.
- **Example agreement, 2026-12-01**: the public GO-SHIP P16N 2015 cast 003 (`examples/p16n_2015_cast003/`) differs from LDEO's archived solution by an RMS of 0.064 m/s in u and 0.036 m/s in v (535 of 537 levels). This is a regression guard, not an accuracy claim; the end-to-end test fails if a change moves it beyond 0.065 and 0.040 m/s.

## Current baseline: upstream LDEO_IX IX_15 (2026-10-30, NDO-1116)

`ldeo_ix/` is now the upstream tree at `athurnherr/LDEO_IX` commit `ecfda32` (release IX_15,
25 June 2024; published 23 August 2024), copied unchanged except for the files below and with the
Mercurial metadata (`.hgignore`, `.hgtags` and `geomag/.hgignore`) removed. It replaces the older snapshot described in
"Baseline provenance and comparison with upstream IX_15" further down. Patches applied on top of
IX_15, all in `ldeo_ix/`:

| File | Change | Why |
|---|---|---|
| `getinv.m` | `do=d;` and `de.do=do;` use `d_orig` instead | `do` is an Octave keyword. Portability only. Upstream PR 5. |
| `plotraw.m` | `checkbeam(t,ax,do)` parameter renamed `is_bottom` | Same. Upstream PR 5. |
| `end_processing_step.m` | checkpoint `save` writes `%s_%d.mat` | MATLAB appends `.mat`, Octave does not. Upstream PR 5. |
| `loadnav.m` | `nav_time_base` default is set on `f`, which is where the code reads it | Genuine upstream bug. Upstream PR 6. |
| `loadrdi.m` | no-flow-gradient test checks `drv` instead of `dru` twice (two places) | Genuine upstream bug. Upstream PR 6. |
| `magdev.m` | `xlsread` is given the full path found with `file_in_loadpath` (Octave only) | Octave's `xlsread` looks only in the current directory, so the IGRF13 coefficient file is not found from `/data`. |

Also changed outside `ldeo_ix/`:
- `stubs/rmmissing.m` (new, original code): the numeric-matrix subset of MATLAB's `rmmissing`, which
  `loadctd.m` calls as `rmmissing(A,2)` and Octave 9.2 does not implement.
- `Dockerfile`: installs the Octave Forge `io` package (version 2.7.2 at the time of this change; needs
  network at build time) because IX_15's `magdev.m` reads `IGRF13coeffs.xlsx` with `xlsread`, and loads it
  for every session through `OCTAVE_SITE_INITFILE`.
- `magdec/magdec.py` is still installed but is no longer used: IX_15 defaults to its built-in declination code
  (`p.magdec_source = 2`, IGRF13). Set `p.magdec_source = 1` to use it.

Dropped because IX_15 already has the fix: the `f.IGRF` argument, the up-looker bottom-track check
(NDO-786) and the `geterr.m` `btmi` fallback, so those three patches in the list below no longer apply.
Also gone with the older snapshot: `IGRF00.m`, `IGRF95.m`. Added by IX_15: `IGRF13coeffs.xlsx`, `geomag/`
(C source, not used at run time), `HISTORY`, `Processing_HowTo.pdf`, `ldeo_to_cdf.py`, `calc_shear3.m`.

Validation (NDO-1116): seven Nuyina casts (voyage 202324050 casts 004 to 006 and voyage 202324060 casts
003 to 006) were processed on the old snapshot (with the IGRF-14 `magdec`) and on IX_15, with the same inputs and
cast settings. The declination differs by 0.013 to 0.021 degrees (IX_15's built-in IGRF13 is lower). The profiles
differ by 0.4 to 1.1 cm/s RMS, with single-depth differences up to 3.3 cm/s on the shallow casts and 8.1 cm/s on a
3.7 km cast. On cast 202324050_005, putting the old versions of `loadctd.m`, `prepinv.m`, `getinv.m` and `loadnav.m`
back into IX_15 reproduces the old result exactly; `loadctd.m` and `prepinv.m` alone come within 0.07 cm/s.
`prepinv.m` carries the upstream fix of 4 Sep 2019 ("superens std was calculated without removing means"), and
`loadctd.m` the changes of 28 Jan 2020, 29 Apr 2021 and 3 May 2023, so casts processed with versions before those dates
differ slightly from the same casts processed today. The test suites pass (webapp 109, magdec 6). The tables and the
file-by-file comparison are in NDO-1116's comments. The Investigator IN2021_V04 test cast in `test_data` could not be
used: its navigation files do not cover the cast time (the Seapath log ends 8 hours before it).

Against the original MATLAB results: RV Investigator IN2019_V05 casts 004 and 027, processed in 2019 with IX_13 under
MATLAB, were re-run with the same raw files, CTD files and declination. For both casts the cast start and end times, the
number of ship's-ADCP profiles and the SADCP weights match the 2019 logs, and the older snapshot reproduces the MATLAB
profiles to 0.3 to 0.75 cm/s RMS below 60 m (largest single difference about 3 cm/s); IX_15 gives 0.35 to 1.1 cm/s
(largest about 4 cm/s). The port is therefore close to, but not bit-for-bit identical with, MATLAB, and the difference is
about as large as the difference between IX_13 and IX_15. Two steps are very sensitive to small changes and are the likely
sources: the "non-pinging ensemble" test compares quantised velocity differences with exactly 0.005 m/s, so rounding noise
decides it (values of 0.0049999999999998934 and 0.0050000000000000044 both occur), and the outlier rejection works in
blocks of about five minutes, where changing the block length by one ensemble changes the discarded bins by about 50 on
cast 027 (2562 for 288 ensembles, 2618 for 289; MATLAB's log shows 2585). A third cast (016) cannot be used as a test: the
CTD file and `sadcp.mat` on the drive were rewritten after the 2019 results were produced, and its cast end time and SADCP
profile count differ for that reason. Cast 001 could not be reproduced because its 2019 run used per-cast parameters that are
not in `set_cast_params.m`. The IN2019_V05 data are not in this repository.

## Superseded: patches against the earlier IX_14beta snapshot

The numbered list below describes the earlier snapshot. Items 1, 2, 3 (as the `f.nav_time_base` workaround),
4 and 5 carry over to IX_15 as the table above. Items 6, 7 and 8 and the `magdev` year-2000 fallback do not,
because IX_15 already fixes them.

## Genuine bugs fixed to get the pipeline running

1. **`getinv.m`**: `do` used as a plain variable name (`do=d;` / `de.do=do;`).
   `do` is a reserved keyword in Octave (`do ... until`), a valid identifier
   in MATLAB. Renamed the *variable* to `d_orig` (the struct field name
   `de.do` is untouched — field names aren't keyword-restricted). Two-line
   change, no behavior difference.

2. **`plotraw.m`**: same class of bug — `function checkbeam(t,ax,do)` uses
   `do` as a function parameter. Renamed to `is_bottom` (call sites use
   positional args only, so this is a safe, local rename).

3. **`loadnav.m`**: a real, pre-existing bug, not introduced here. Its own
   `setdefv()` call (line 72) defaults `nav_time_base` onto the `p` struct,
   but the `switch` that consumes it (line 137) reads `f.nav_time_base` —
   with only `p.nav_time_base` set, this dies with "structure has no member
   'nav_time_base'". `loadctd.m`'s changelog (line 85) shows the *identical*
   `ctd_time_base` bug was fixed on 2014-03-21 (default moved from `p` to
   `f`); the fix was apparently never ported to `loadnav.m`. **Not patched
   in `loadnav.m` itself** — set `f.nav_time_base` directly in your own
   `set_cast_params.m` (see `examples/`) as a workaround.

4. **`loadrdi.m`**: a real, pre-existing bug, not introduced here. The
   no-flow-gradient ("dead instrument") check in both the down-looker and
   up-looker branches computed `dru` and `drv` correctly but then tested
   `dru` twice, never `drv` — so a cast with a genuinely dead v-component
   would pass the check unnoticed. Originally left unpatched here so this
   image's output could be diff-checked against published data processed
   with the unmodified upstream MATLAB version; that comparison is long
   done, and leaving the bug in was an oversight rather than a deliberate
   choice. Now patched (two occurrences, around lines 478 and 500):

   ```
   -nbad=find(abs(drw)<0.005 & abs(dru)<0.005 & abs(dru)<0.005);
   +nbad=find(abs(drw)<0.005 & abs(dru)<0.005 & abs(drv)<0.005);
   ```

5. **`end_processing_step.m`**: the original checkpoint-save idiom
   (`eval(sprintf('save %s_%d', f.checkpoints, pcs.cur_step))`) has no
   `.mat` extension. MATLAB's `save name` auto-appends `.mat`; Octave's does
   not. `begin_processing_step.m`'s `load(sprintf('%s_%d.mat', ...))`
   expects the extension, so checkpoint resume silently failed until this
   was fixed to `save %s_%d.mat`.

6. **`loadnav.m`**: a real, pre-existing bug, not introduced here. The
   `magdec`-not-found fallback branch (around line 269, `if ~isfinite(p.drot)`)
   builds a warning message with
   `sprintf('"magdec" not found; using old magdev code with IGRF00',f.IGRF)`
   — `f.IGRF` is never assigned anywhere in `default.m` or any
   `set_cast_params.m`, and the format string has no `%s` placeholder for it
   anyway (so the argument was always dead, never actually used even when it
   existed). Referencing the unset field crashes Octave
   (`error: structure has no member 'IGRF'`) before ever reaching the very
   next line, the actually-working fallback
   `p.drot = magdev(medianan(d.slat),medianan(d.slon));`. This is not merely
   theoretical: it crashed step 3 (LOAD GPS DATA) of a real Nuyina LADCP cast
   005 processing run on 2026-09-06 (this Docker image ships no `magdec`
   binary, so any cast whose `set_cast_params.m` doesn't already set a finite
   `p.drot` hits this path) — see
   `.superpowers/sdd/2026-09-06-nuyina-ladcp-cast-processing/task-3-report.md`
   and `task-4-report.md`. Fixed by removing the dead `, f.IGRF` argument —
   behavior-preserving, since the format string never consumed it. (The
   sibling `if s == 1` branch, taken when `magdec` *is* found, calls
   `geomag(...)` — a local subfunction defined further down in this same
   file, not a missing `geomag.m`, so it resolves fine; it would still fail
   in this image, but via `geomag`'s own `error(['cannot execute <' CMD
   '>'])` when it re-invokes the missing `magdec` binary, not via an
   undefined-function/undefined-field error.) **No longer true as of the
   `magdec` tool added below** (see "External tools added") — this image now
   ships a real `magdec` binary, so both "this Docker image ships no
   `magdec` binary" above and the "via `geomag`'s own `error(...)` when it
   re-invokes the missing `magdec` binary" description just above describe
   the pre-fix state only, not the current one.

7. **`loadrdi.m`** (NDO-786, 2026-09-13): `l.btrk_used` (around line 764) was set to `1`
   whenever any finite bottom-track value was present in the RDI file, with no check on
   whether the primary/down instrument (`dd`, from `rditype(fdown)` a few lines above) is
   actually down-looking. Bottom track only makes physical sense from a down-looking
   instrument -- it tracks the seafloor below. For a UL-only cast (or any do-file that's
   actually up-looking, `dd.Up==1`), whatever the file reports as "bottom track" has no
   seafloor in view and is not a real seafloor-referenced velocity -- previously fed into
   the inverse solve as if it were valid, silently "good" bad data. Found in a 2026-09-12
   workspace code review; current upstream LDEO_IX (per that review) has an equivalent fix
   dated 2024-06-25. Fixed by requiring `dd.Up==0` alongside the existing finite-value check.
   Reused the `dd` struct already computed at line ~708 (`[dummy,dd]=rditype(fdown);`) for
   the beam-coordinate check just above -- no new `rditype()` call needed, `dd` doesn't
   change in between. Verified by rebuilding this image and running a real cast: see the
   HANDOVER.md entry for this fix's live-verification detail.

   **Not attempted, flagged instead:** the review also raised a broader concern -- the
   packaged `loadnav.m`/`loadrdi.m` baseline is 2016/2018 vintage vs upstream's 2020/2024, so
   this file's own "complete, authoritative patch list" framing may not hold if other undated
   upstream fixes are missing. A genuine re-diff against current upstream needs a real current
   source; the only one found (`ldeo.columbia.edu`'s own hgweb Mercurial CGI, discovered via
   web search) returned a 500 Internal Server Error on every path tried. **Corrected
   2026-10-30:** the `athurnherr/LDEO_IX` GitHub repo (IX_15, commit `ecfda32`) is the current
   source and is newer than this image's `ldeo_ix/`, which is not "the same commit" as an earlier
   version of this note claimed; the re-diff has now been done, see "Baseline provenance and
   comparison with upstream IX_15" below. This
   specific fix (`db.Up` check) was actionable from the review's own precise description
   without needing that source; a full re-diff is not, and would need either that server
   coming back or direct contact with Andreas Thurnherr (see "Upstream contact" below -- he's
   already a known, responsive contact from a prior round of this exact kind of fix).

8. **`geterr.m`** (2026-10-15, found processing a ~4.5 km cast, voyage 202425030 cast 104): inside the
   `if iplot` diagnostic-figure block, `btmi` (the super-ensemble index that splits down- from
   up-cast in the error plots) is computed from the last row of `l.u_oce`, with an upstream fallback
   (Dec 2017, P6 station 94) to the last row of `l.ru_err`. For a very deep cast both rows are
   entirely NaN, `btmi` stays NaN, and `l.ru_err(:,1:btmi)` dies with
   `error: l(_,nan): subscripts must be either integers 1 to (2^63)-1 or logicals`, aborting the
   whole run after the inversion had already completed. Added a third fallback,
   `btmi = max(1, fix(lt/2))` (midpoint of the super-ensembles). `btmi` is used only in the
   diagnostic plot calls below it (which are no-op stubs in this image), so results are unaffected;
   the same code path ran, unmodified, for all other casts of that voyage. Same style as the
   2017 upstream fix.

## Upstream contact

The `loadnav.m` (`nav_time_base`) and `loadrdi.m` (`drv`) bugs above were
reported to Andreas Thurnherr, the current maintainer of LDEO_IX, on
2026-09-03. He confirmed on 2026-09-04 that both are real and will be
folded into upstream — including a successor version he is developing,
tentatively named LDEO_XI, not yet published. Nothing here depends on that
future release; noted so a later session doesn't have to re-derive whether
these were genuine bugs from scratch.

On 2026-09-11 he added that LDEO_XI drops the external `magdec` call and goes back to
the built-in MATLAB declination code, which he has used rather than `magdec` for years.
Both bugs are pull request 6 on `athurnherr/LDEO_IX`, and the Octave changes (items 1, 2
and 5) are pull request 5; both were still open on 2026-10-30.

## Baseline provenance and comparison with upstream IX_15 (2026-10-30)

`ldeo_ix/` is not the current upstream release. Its `default.m` reports `Version IX_14beta`
and its header says `dlm: Fri Sep 14 18:19:40 2018`. Compared file by file with the tagged
upstream versions, it is closest to IX_13 (17 Jan 2018): for example `magdev.m` is identical to
IX_13's. It lacks the declination rewrite of 4 Sep 2019 and everything in IX_14 (June 2021) and
IX_15 (25 June 2024, upstream `master` `ecfda32`, 23 Aug 2024). Eighteen files differ from
IX_15: `add_struct`, `checkbtrk`, `default`, `edit_data`, `end_processing_step`, `getbtrack`,
`getdpth`, `getdpthi`, `geterr`, `getinv`, `loadctd`, `loadnav`, `loadrdi`, `magdev`, `plotraw`,
`prepinv`, `process_cast` and `savearch`. Where the snapshot was obtained is not recorded.

How each item above stands against IX_15:

| Item | In IX_15? |
|---|---|
| 1, 2 (`do` is an Octave keyword) | Still present. Octave portability only; not a MATLAB bug. |
| 3 (`nav_time_base` set on `p`, read from `f`) | Still present (`loadnav.m` lines 82 and 147). |
| 4 (`dru` tested twice, `drv` never) | Still present (`loadrdi.m` lines 479 and 501). |
| 5 (checkpoint `save` without `.mat`) | Still present. Octave portability only. |
| 6 (dead `f.IGRF` argument) | Fixed; the warning no longer references it. |
| 7 (up-looker bottom track used, NDO-786) | Fixed upstream (`db.Up` check, warning and ignore). |
| 8 (`geterr.m` `btmi` NaN) | Fixed upstream 27 Jan 2020 (sub-plots skipped when `btmi` is not finite); our third fallback is redundant. |
| `magdev` year-2000 fallback | Fixed upstream: `magdev.m` is IGRF13-based (adapted May 2023) and takes the cast year, and `loadnav.m` defaults to it (`magdec_source=2`). |

So items 3 and 4 are bugs in the current release; items 6 to 8 and the year-2000 fallback
affect only this older snapshot. The statement above that no live source for `magdec` exists is
also not right for the GitHub release: IX_15 ships `geomag/` (C source `magdec.c`,
`IGRF11.COF`, `WMM2010.COF`). The dead links were the old SOEST and LDEO servers.

The rebase onto IX_15 and the validation casts are NDO-1116 (done on branch `ndo-1116-rebase-ix15`);
see "Current baseline" above.

## Missing/incompatible functions — fixed via `stubs/`

The upstream source does not contain `makebars.m` anywhere (genuinely
missing, not an Octave/MATLAB API difference) — used by `plotraw.m` for a
diagnostic bar overlay. Stubbed with harmless placeholder output.

`interp1q` is a MATLAB builtin not implemented in Octave (confirmed against
`gnuoctave/octave:9.2.0`) — stubbed as a thin wrapper over
`interp1(..., 'linear')`.

All other stubs are pure no-op plotting functions, since this image has no
display: `figure`, `plot`, `subplot`, `hold`, `axis`, `title`, `xlabel`,
`ylabel`, `text`, `legend`, `colorbar`, `pcolor`, `contourf`, `streamer`,
`orient`, `print`, `pause`, `clf`, `gca`, `grid`, `colormap`, `imagesc`,
`shading`, `fill`, `caxis`, `bar`, `axes`. `set.m` is the one exception with
real logic: it no-ops only when called on a numeric (graphics-handle) first
argument, falling through to `builtin('set', ...)` otherwise — so
non-graphics uses of `set()` still work.

None of these stubs change any numerical result — they only silence a
diagnostic-plotting subsystem that needs a display MATLAB would have and
this headless image doesn't.

## External tools added

**`magdec` command** (`/usr/local/bin/magdec`, implemented as `magdec/magdec.py`) — a
real magnetic-declination calculator backed by `ppigrf` (IGRF-14), installed in
the Docker image to provide the tool that `loadnav.m` expects. Without it, the
pipeline silently fell back to a hardcoded year-2000 magnetic model (from the
`magdev()` function) for every cast, resulting in inaccurate current profiles. (This
describes this image's older `ldeo_ix/` snapshot. Current upstream IX_15 uses a newer,
IGRF13-based `magdev.m` that takes the cast year, and ships the `magdec` source under
`geomag/`; see "Baseline provenance and comparison with upstream IX_15" below.)
Verified live on 2026-09-06 by re-running real Nuyina LADCP cast 005 (station
5, 2024-06-17): the real `geomag()` branch in unmodified `ldeo_ix/loadnav.m`
picked up the new tool, reporting `corrected for magnetic declination of 15.9
deg`, and the processed output `p.drot = 15.890600` matched the expected IGRF-14
declination — clearly different from the old fallback value `15.057159` that
had been observed identically across all three test casts prior to the fix.

## Version note

`ldeo_ix/default.m` reports `Version IX_14beta`. This is the upstream
version as received; it has not been changed here.

# SOP: Prepare your data and check it

## Who does this

The data officer or technician who looks after one cruise's LADCP, CTD and navigation files. You need to be able to copy files and edit a text file. No programming is needed unless your navigation or CTD data is in a format the package cannot read (then see [adapters.md](../adapters.md)).

## When

Before the first `ldeo-ix run` of a cruise, and again for every cast you add. Run the check (steps 12 to 14) each time you change anything.

Time: 15 to 30 minutes for the first cast, once you know where your files are, and about 5 minutes for each later cast. `ldeo-ix check` itself takes under a second.

## What done looks like

`ldeo-ix check` ends with a line that says `0 error(s)`, for example:

```
checked 1 cast(s): 0 error(s), 2 warning(s)
```

Warnings may remain, and you have read each one (step 13 says what they mean).

## Before you start

- The package is installed and the image is built: `ldeo-ix version` prints an `image` line (see [install.md](install.md)).
- For each cast you have these, and you know where each came from:
  - the LADCP down-looker file, and the up-looker file if you used two instruments (**LADCP** is the Lowered Acoustic Doppler Current Profiler lowered on the CTD frame; each instrument writes one binary file per cast);
  - a CTD file for the same cast;
  - the ship's navigation for the time of the cast;
  - the cast's start and end time in UTC, and one latitude and longitude;
  - optionally, the ship's own current profiler data (**SADCP**, the shipboard ADCP) processed with CODAS (the University of Hawaii's processing software for it), as a `contour/` folder.
- A text editor.

## Steps

1. Make one folder for the cruise. Everything the package reads must be inside it. This folder is the **root**.

   ```bash
   mkdir -p my_cruise/ladcp my_cruise/ctd my_cruise/nav
   ```

   No output. The sub-folder names are yours to choose; `ladcp`, `ctd` and `nav` are used here. Give the folder a path with no colon and no comma in it, because Docker cannot mount such a path.

2. Copy the files in. For each cast, copy the LADCP files into `my_cruise/ladcp/`, the CTD files into `my_cruise/ctd/`, and the navigation table (step 6) into `my_cruise/nav/`. Copy the originals: the package never changes the files it reads, and keeps a SHA-256 fingerprint of each in the record of the run.

   ```bash
   ls -l my_cruise/ladcp
   ```

   Expect your files with their sizes. A cast's LADCP file is typically a few megabytes. The example's two files are 6.6 MB each:

   ```
   -rw-rw-r-- 1 me me 6646770 Dec  1 12:43 003DL000.000
   -rw-rw-r-- 1 me me 6645288 Dec  1 12:43 003UL000.000
   ```

3. Check that each LADCP file is a PD0 file. **PD0** is the binary format Teledyne RDI instruments write; every PD0 ensemble starts with the two bytes `7F 7F`. This shows the first two bytes.

   ```bash
   xxd -l 2 my_cruise/ladcp/003DL000.000
   ```

   Expect:

   ```
   00000000: 7f7f                                     ..
   ```

   Anything else means the file is not a raw PD0 file: it may be a converted, text or compressed file. Use the instrument's original file.

4. Check the CTD file. What to look for depends on its format.

   - A Sea-Bird **hex** file (raw CTD data in hexadecimal text, with a header of lines starting `*`). It must come with its `.XMLCON` file, which describes the sensors. Look for the line that gives the time of the first data scan; you need it in step 9:

     ```bash
     grep -a 'System UTC' my_cruise/ctd/cast012.hex
     ```

     Expect one line like `* System UTC = Jun 17 2024 08:08:07`.
   - An **ASCII** file of columns of numbers (already converted). Look at its first lines and count its lines:

     ```bash
     head -3 my_cruise/ctd/003.2Hz
     wc -l my_cruise/ctd/003.2Hz
     ```

     Expect numbers only, and as many columns on each line as you will give in `fields_per_line`. For the example:

     ```
     0.00000000 0.02057188 29.19248543 0.02196477 0.00000000 0.00000000 0.00000000 0.00000000 0.00000000 -15.49833500 -150.19699000
     0.43946654 0.01682130 29.19403059 0.02197223 0.00000000 0.00000000 0.00000000 0.00000000 0.00000000 -15.49833500 -150.19699000
     0.93385130 0.00932016 29.19611773 0.02197971 0.00000000 0.00000000 0.00000000 0.00000000 0.00000000 -15.49833500 -150.19699000
     25599 my_cruise/ctd/003.2Hz
     ```

     Here the columns are time (1), pressure (2), temperature (3), salinity (4), and, in columns 10 and 11, latitude and longitude. If the file has text lines at the top, count them: that is `header_lines`. If it is a binary file, it cannot be read; see [adapters.md](../adapters.md).

5. Decide where the navigation comes from. The package needs a **navigation table**: a plain text file with one row per GPS fix and no header, three numbers on each row: elapsed seconds since the cast start, latitude and longitude (decimal degrees, south and west negative). The table must cover the cast and about an hour on each side, not the whole day. The package does not make this table: your own script or spreadsheet does ([adapters.md](../adapters.md) describes one that does). If your CTD file already has latitude and longitude columns, as the example's does, the CTD file can serve as the navigation table and no separate file is needed.

6. Look at the table once it exists. Its first and last rows show how far it reaches, and the first column must be seconds from the cast start.

   ```bash
   head -n 3 my_cruise/nav/cast012.navtable
   tail -n 1 my_cruise/nav/cast012.navtable
   ```

   Expect three numbers per row, with the first column increasing and negative for fixes before the cast start. In a table made for a cast that lasted 52 minutes, with an hour of fixes before and after, it looks like this:

   ```
   -7199.536 -42.559642 148.487475
   -7198.538 -42.559645 148.487470
   -7198.105 -42.559645 148.487463
   7199.454 -42.550533 148.503632
   ```

   The first value is about -7200 (two hours before the start) and the last about +7200 (two hours after the end of a short cast): the table must at least run from 0 to the cast length in seconds.

7. Find the cast's start and end times, in UTC (Coordinated Universal Time). Read them from one place and write them down: they must be the same everywhere you use them. Usual sources are the LADCP deployment log, the CTD acquisition log and the electronic event log. For a hex file, use the `System UTC` line from step 4 as the start time. The times must be on the same clock as the LADCP files: an LADCP clock set to local time shows up in the check as "wrong file, or a clock that is not UTC?". A CTD time that is a few seconds off does not show up in the check at all (LDEO_IX corrects part of it silently), so take the times from one trusted log, not from memory.

8. Find one latitude and longitude for the cast, in decimal degrees (south and west negative): the ship's position at the start of the cast, from the same log. It is the one position `cruise.yaml` gives for the cast (the magnetic declination is computed from the navigation table, not from this).

9. Find the water depth (bottom depth) if you know it independently of the LADCP, from the ship's echosounder. **Leave it out if you do not.** You give it in the cast's entry as `extra: {zbottom: 640.8}` (metres, positive), and it is not cosmetic: on a test cast, setting it changed the profile's end depth from 690 m to 620 m and moved the velocities by up to 6.6 cm/s below 500 m. [products.md](../products.md) and [quickstart.md](../quickstart.md) have the numbers.

10. Write `my_cruise/cruise.yaml`, the one file that describes the cruise. Start from this, which is one cast with a hex CTD file, and change every value. [quickstart.md](../quickstart.md) lists every key.

    ```yaml
    cruise: myvessel_2024
    root: .
    defaults:
      ctd: {header_lines: 283, fields_per_line: 19, time_field: 11, pressure_field: 2, temperature_field: 3, salinity_field: 5, badvals: -9.0e+99, time_base: 0}
      nav: {header_lines: 0, fields_per_line: 3, time_field: 1, lat_field: 2, lon_field: 3, time_base: 0}
    casts:
      - station: 12
        name: myvessel_012
        ladcp: {down: ladcp/cast012_down.000, up: ladcp/cast012_up.000}
        ctd: {hex: ctd/cast012.hex, xmlcon: ctd/cast012.XMLCON}
        nav: nav/cast012.navtable
        time: {start: "2024-06-17T08:08:07Z", end: "2024-06-17T09:00:57Z"}
        position: {lat: -42.559713, lon: 148.487358}
    ```

    Points that matter:

    - Every path is relative to `root:`; `root: .` means "the folder this file is in".
    - The CTD column numbers (`header_lines: 283` and so on) belong to one instrument's output. Yours will differ. Take them from your own file: [convert-ctd-and-sadcp.md](convert-ctd-and-sadcp.md) shows how for a hex file, and for an ASCII file you count them as in step 4.
    - `badvals: -9.0e+99` needs the dot: YAML reads `-9e99` as text.
    - `name` becomes the name of the results folder.
    - Add `sadcp: {contour_dir: codas/contour}` to a cast to use SADCP data (put the CODAS `contour/` folder under `codas/`), and leave it out otherwise.

11. Save the file. Go into the cruise folder, because `ldeo-ix` looks for `cruise.yaml` in the current folder.

    ```bash
    cd my_cruise
    ```

    No output.

12. Run the check. It reads `cruise.yaml` and every file it names and starts no container. It lists every problem it finds, not only the first.

    ```bash
    ldeo-ix check
    ```

    On the example it prints:

    ```
    warning: cast 3: the LADCP down-looker file does not cover the whole cast (2015-04-11 17:39:40 to 2015-04-11 21:16:41 UTC)
    warning: cast 3: the LADCP up-looker file does not cover the whole cast (2015-04-11 17:39:39 to 2015-04-11 21:16:38 UTC)
    checked 1 cast(s): 0 error(s), 2 warning(s)
    ```

    The exit code is 0 when there are no errors (warnings do not count) and 2 when there is any error. With more than one cast, `ldeo-ix check --cast 12` checks only that station.

13. Read each message. Each line starts with `error:` or `warning:`. Fix every error and re-run step 12 until the last line says `0 error(s)`. For each warning, decide whether it matters; the table in "If something goes wrong" says what each one means. A warning that the LADCP file "does not cover the whole cast" by a few minutes is normal, because the instrument is switched on at the surface.

14. Keep a copy of `cruise.yaml` and of the check output with your notes for the cruise.

## If something goes wrong

Every message below is printed by `ldeo-ix check` (the same checks run again at the start of `ldeo-ix run`). `...` stands for text that differs each time.

| What you see | Cause and fix |
|---|---|
| `error: defaults.ctd.badvals: must be a number (YAML reads -9e99 as text: write -9.0e+99)` | Write the number with a dot: `-9.0e+99`. |
| `error: cast 3: drot is not allowed; with real navigation the declination is computed in process_cast step 3 (docs/vessel-data-preparation.md)` | Delete the `drot` line. LDEO_IX computes the magnetic declination itself, and setting it by hand gives a wrong solution. |
| `error: cast 3: unknown key 'colour'` | A key the file does not use. Compare the spelling with the keys in [quickstart.md](../quickstart.md). |
| `error: cast 3: ctd.cnv: must be a relative path inside the root folder, not '/etc/passwd'` | A path starts with `/`, contains `..`, or leaves the root folder. Put the file under the root folder and write the path relative to it. |
| `error: cast 3: LADCP down-looker file not found: ladcp/003DL001.000` | The path is wrong or the file is not there. The same message form exists for `LADCP up-looker file`, `CTD hex file`, `CTD XMLCON file`, `CTD cnv file`, `navigation table` and `shipboard ADCP mat file`. Paths are relative to `root:`. |
| `error: cast 3: the LADCP down-looker file is not RDI PD0 data (no valid RDI PD0 ensembles found): ladcp/003DL000.000` | The file is not a raw PD0 file: it may be text, converted or the wrong file. Repeat step 3, and use the instrument's original file. |
| `error: cast 3: the LADCP down-looker file covers 2015-04-11 17:39:40 to 2015-04-11 21:16:41 UTC, which does not overlap the cast (2015-04-12 17:36:23 to 2015-04-12 21:09:42): wrong file, or a clock that is not UTC?` | The file's time range and the cast's do not meet. Compare the two ranges. Either the file belongs to another cast, the date in `time:` is wrong, or the instrument clock is not UTC (then convert the cast times to the instrument's clock, or set `skip_clock_check: true` under `ladcp:` if you know the clock was off: the error then becomes a warning). |
| `warning: cast 3: the LADCP down-looker file does not cover the whole cast (... to ... UTC)` | The file starts after the cast start or ends before the cast end. A few minutes is usually harmless. A gap of many minutes is not: check the times from step 7. |
| `error: cast 3: the down and up LADCP files do not overlap in time: they are not from the same deployment` | The two instruments' files are from different casts. Use the pair from the same cast. |
| `error: cast 3: the navigation table nav/n.txt has 1 row(s) that are not all-numeric or are out of range, the first at line 1` | A row is not all numbers, or has a latitude outside -90 to 90, or a row's column count differs from `fields_per_line`. Line 1 usually means a header: remove it, or set `header_lines` under `defaults.nav`. |
| `error: cast 3: the navigation table ... needs at least two good fixes` | The table is empty or almost. Rebuild it. |
| `error: cast 3: navigation covers 0 to 12799 s from time.start but the cast needs 0 to 19999 s` | The table is too short, or its seconds are counted from a different instant than `time.start`. Rebuild it with the same start time as in `cruise.yaml`. |
| `warning: cast 3: the navigation table spans ... h; more than four hours either side of the cast is too much; ...` | The table is much longer than the cast. Cut it to the cast plus an hour or two each side, because the magnetic declination uses the median position of the whole table. |
| `warning: cast 3: navigation time coverage was not checked because nav time_base is not 0` | Your `nav` has `time_base` other than 0, so coverage is not tested. Check it yourself. |
| `error: cast 3: shipboard ADCP file not found or unreadable: codas/contour/contour_xy.mat` | The CODAS `contour/` folder must hold both `contour_xy.mat` and `contour_uv.mat`. The message names the one that is missing. |
| `error: Docker is not usable: ...` | Docker is not installed, not running, or not allowed for your user. See [install.md](install.md). |
| `error: the image ldeo-ix-octave:ix15 was not found; build it with 'ldeo-ix build' (or pull it with 'ldeo-ix pull')` | The image is missing. Build it as in [install.md](install.md). |
| `error: the folder ... has a colon or a comma in its path, which Docker cannot mount safely; move or rename it so the path has neither` | The root folder, or a folder under it, has a colon or comma in its full path. Move the cruise folder. |
| `error: no cast 99 in the cruise file; the casts are 3` | `--cast` named a station that is not in the file. |

## Related

- [vessel-data-preparation.md](../vessel-data-preparation.md): the input contract in full.
- [adapters.md](../adapters.md): turning your own navigation or CTD files into what the package reads.
- [quickstart.md](../quickstart.md): every `cruise.yaml` key.
- [Convert the CTD and SADCP data](convert-ctd-and-sadcp.md): the next procedure.
- [Process a cast](process-a-cast.md): after the check passes.

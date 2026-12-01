# Adapters: getting your own data into the package

`ldeo-ix` never fetches data. It reads the files named in your `cruise.yaml` from one folder on disk (the `root:` folder) and writes its results into `results/` inside that folder. Everything that happens before that point is yours: copying the raw files off the ship's data system, converting a navigation log into a table, converting a CTD file the package cannot read.

An **adapter** is whatever you write for that step. It can be a shell script, a Python script, a cron job or a person with a USB stick. The package does not care. This page says what an adapter has to produce, and shows two real ones.

Both examples below are examples, not part of the package. Neither is installed by `pip install .`, and neither is tested against your data. Copy the idea, not the code.

## The contract

An adapter has finished its job when the `root:` folder holds, for each cast:

| Input | What the package needs | Required |
|---|---|---|
| LADCP down-looker file | The instrument's raw RDI PD0 file. `ldeo-ix check` reads its first and last ensemble times (a PD0 file is the binary ensemble file a Teledyne RDI Workhorse ADCP writes). | yes |
| LADCP up-looker file | The same, from the second instrument. | no |
| CTD | Either a raw Sea-Bird `.hex` file with its `.XMLCON` (the image converts it for you, see [the quick-convert note](#ctd-hex-files-and-the-quick-convert-caveat)), or an ASCII file of columns of numbers with a time, a pressure, a temperature and a salinity column (you tell `cruise.yaml` which column is which). | yes |
| Navigation table | A plain text table, one fix per row: numbers separated by spaces, no text. It needs a time column, a latitude column and a longitude column. The columns are named in `defaults.nav:` in `cruise.yaml`. | yes |
| Shipboard ADCP (SADCP) | A converted `.mat` file, or a CODAS `contour/` folder holding `contour_xy.mat` and `contour_uv.mat`. | no |
| Cast times and position | Start time, end time (ISO 8601, UTC) and one latitude and longitude, written into `cruise.yaml`. | yes |

`docs/vessel-data-preparation.md` has the full description of each file, including the `cruise.yaml` keys that describe it.

Two rules decide most failures:

1. **The navigation time and the CTD time must be on the same clock as `time.start`.** With `time_base: 0` (the usual case), the first column of the CTD file and the first column of the navigation table are both **elapsed seconds counted from `time.start`**. The rows may be negative (before the cast start). If your navigation table counts from a different instant, LDEO_IX puts the navigation and the CTD on different absolute clocks. `ldeo-ix check` tests the navigation coverage and refuses a table that does not cover `0` to the cast duration (one second of slack). It does not test CTD coverage (for a hex file it only warns when the `* System UTC` header time differs from `time.start` by more than 10 seconds), so a wrong `time.start` for the CTD does not stop the run: LDEO_IX estimates a CTD-to-LADCP time offset and shifts the CTD and navigation time by it, without a warning. For a Sea-Bird `.hex` file, the one case that was checked is that `time.start` equalled the header line `* System UTC = ...` (in a converted `.cnv`, the `# start_time = ...` line), and the log then showed an offset of 3 seconds; the first data row of that file was at 262 s, not 0. Read the instant from your own file (`grep -a 'System UTC' file.hex`), see "`time.start` for hex input" in [quickstart.md](quickstart.md), and for any other CTD software find out what instant its time column counts from.
2. **Keep the navigation table to the cast, not the day.** LDEO_IX computes the magnetic declination from the median position of every row in the table. `ldeo-ix check` warns when the table's total span is longer than the cast duration plus eight hours. An hour or two on each side of the cast is enough.

The package does not interpret the LADCP data. `ldeo-ix check` only checks that each file is PD0 data and that its first and last ensemble times overlap the cast window (a clock set to local time instead of UTC shows up here). Set `ladcp.skip_clock_check: true` to turn that error into a warning when you know the instrument clock was off.

## Is your data like this?

Go through this list before you write anything.

- [ ] Do you have one PD0 file per LADCP instrument per cast (not one file for the whole cruise)? If one file covers several casts, an adapter has to cut it, and this package has no tool for that.
- [ ] Is the LADCP clock UTC, or do you know its offset from UTC?
- [ ] Is your CTD data a Sea-Bird `.hex` file with its `.XMLCON`, or already converted to ASCII columns? A binary converted file (like a 24 Hz `.cnv` in Sea-Bird binary format) is neither: it needs an adapter (see the second example below).
- [ ] If you have an ASCII CTD file, does it hold pressure, temperature and salinity (not only conductivity)? The package reads a salinity column from it; it does not compute one. (The `.hex` route computes salinity inside the conversion.)
- [ ] Can you produce latitude and longitude in decimal degrees (not NMEA `ddmm.mmmm`) with a time for each fix?
- [ ] Do you know the cast start and end times to the nearest few seconds, and one latitude and longitude for the cast?
- [ ] Is your SADCP data already converted to a CODAS `contour/` folder or a `.mat` file the package reads? If not, leave it out: processing works without it.

If every box is ticked, no adapter is needed beyond copying the files into the `root:` folder and writing the navigation table.

## CTD hex files and the quick-convert caveat

If your CTD data is a raw `.hex` file with its `.XMLCON`, give both under `ctd:` in `cruise.yaml`. The image converts them with the open-source `ctdam` library and writes the result to `results/<cast>/quick_convert/<name>.UNVALIDATED_QUICKCONVERT.cnv`. That conversion has not been checked against Sea-Bird's own software. Do not treat it as a substitute for Sea-Bird's SBE Data Processing if you have it. If you do, convert the file there and give the ASCII result as `ctd: {cnv: ...}`.

## Worked example 1: the Nuyina navigation table

RSV *Nuyina* (Australian Antarctic Division, AAD) logs the ship's GPS sentences as a comma-separated file with an ISO 8601 timestamp, a latitude and longitude in NMEA degrees-and-minutes, and a hemisphere letter. LDEO_IX needs none of that. `scripts/gngga_to_navtable.py` in this repository is the small converter AAD uses. It is an example of the shape of an adapter, not a general tool.

What it reads:

- A comma-separated file with a header row, and these columns: `datetime` (ISO 8601), `latitude_dgps_gga`, `n_or_s_dgps_gga`, `longitude_dgps_gga` and `e_or_w_dgps_gga`. This is the format of AAD's own export of the ship's differential GPS (GGA) sentence.

What it writes:

- A plain text table, one row per fix, no header: `elapsed_seconds latitude longitude`, with latitude and longitude in decimal degrees (south and west negative). For example `0.000 -42.559128 148.490637`.

How it is called:

```bash
python3 scripts/gngga_to_navtable.py gga.csv cast.navtable --cast-start 2024-06-17T03:43:15Z --window-hours 3
```

- `--cast-start` is required. It sets the zero of the elapsed-seconds column. **It must be the same instant as `time.start` of that cast in `cruise.yaml`.** A time without a timezone is read as UTC.
- `--window-hours` is optional. It drops every fix more than that many hours from `--cast-start` on either side. Without it, every row of the input goes into the table. Use it, for the declination reason in rule 2 above.

On Nuyina the inputs for one cast are: the raw LADCP down and up files, the CTD's `.hex` and `.XMLCON` files, the navigation table made by the script above, and shipboard ADCP data processed by UHDAS/CODAS (University of Hawaii's shipboard ADCP software). A script stages them into one folder for the cruise. That script fetches from AAD's own private archive, so it is not part of this repository; yours will look different, and that is the point.

### The lesson of the nav-time mismatch

The converter's own docstring says it in one sentence: `--cast-start` has to equal the cast's start time in the configuration, because LDEO_IX turns both the CTD column and the navigation column into absolute time by adding `time.start`. If the table was made with a different `--cast-start`, the two series sit on different absolute clocks and nothing in the output says so. `ldeo-ix check` catches the gross case (a table that does not cover the cast), but not a small shift. Make the adapter take the cast start from one place, the same place `cruise.yaml` is written from.

The input contract and the staging layout the old Nuyina driver used are described in `docs/vessel-data-preparation.md`.

## Worked example 2: a binary 24 Hz Sea-Bird `.cnv` file

The public P16N 2015 example (`examples/p16n_2015_cast003/`) has a CTD problem that is the opposite of the Nuyina one. The public archive holds that cast's CTD only as `003_01.cnv`, a binary 24 Hz Sea-Bird file with no latitude, no longitude and no salinity column. The package reads ASCII only. `examples/p16n_2015_cast003/prepare_ctd.py` turns the binary file into the 11-column, about 2 Hz ASCII CTD and navigation file that `cruise.yaml` in that folder describes.

```bash
python3 examples/p16n_2015_cast003/prepare_ctd.py 003_01.cnv ctd/003.2Hz
```

It needs numpy and nothing else outside the Python standard library. At the end it prints `time.start` and `time.end` (ISO 8601, UTC) for the file it wrote: the times of the first and last scan. Those are the values the example's `cruise.yaml` carries, which is the point of the first rule above: the adapter writes the clock and the configuration copies it.

What it had to assume (also stated in the example's README):

- **Salinity is computed by PSS-78 (the Practical Salinity Scale 1978 formula), because the file has no salinity column.** Temperature is converted from ITS-90 to IPTS-68 first.
- **Latitude and longitude are one constant position, the position recorded for the cast, not a fix per scan.** The file has no navigation, so there is nothing else to use.
- **Each row averages 12 consecutive scans.** The rows are 2 Hz on average but 0.44 to 0.66 s apart, because the file's time column is stored in single precision.
- **The file starts at the first CTD scan, not at the cast.** The cast starts about 24 minutes later. That is allowed: field 1 is elapsed seconds since the file's own first scan, and `time.start` is that scan's time.

The result is not the file LDEO used for its own solution, so it is not a test of how a real GPS-merged navigation file changes the profile. The example's README says how large the difference from LDEO's published solution is and what is known about it.

If your CTD data is in another binary or proprietary format, an adapter like this is what you write. Keep it short, make it print the `time.start` it chose, and keep it out of the package.

## Related

- `docs/quickstart.md`: the example in full and every `cruise.yaml` key.
- `docs/vessel-data-preparation.md`: the input contract in detail, and how to move from the old `process_cast.sh` driver (removed in 0.1.0; the migration table is there).
- `docs/products.md`: what comes out.

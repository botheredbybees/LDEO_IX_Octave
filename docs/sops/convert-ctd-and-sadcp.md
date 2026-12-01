# SOP: Convert the CTD and shipboard ADCP data

## Who does this

The data officer who prepared the cruise folder ([prepare-your-data.md](prepare-your-data.md)). No programming is needed. You do this step by hand only when your CTD data is a Sea-Bird hex file (to find the column numbers) or when you want to use a conversion you made yourself.

## When

- Before the first run of a cruise whose CTD data is a Sea-Bird hex file, to find the column numbers `cruise.yaml` needs.
- When you want to use your own converted CTD file or SADCP file instead of the package's conversion.
- When a run stops with a conversion error (see the end of this page).

Time: a few seconds for each conversion (the hex file of a 53-minute cast converted in about 7 seconds, including starting the container), and 10 to 15 minutes of your time the first time you find the column numbers.

## What done looks like

- For a hex CTD file: you have the six column numbers (`header_lines`, `fields_per_line`, `time_field`, `pressure_field`, `temperature_field`, `salinity_field`) and they are written under `defaults: ctd:` in `cruise.yaml`.
- `ldeo-ix check` reports `0 error(s)`.
- After a run, the converted files exist: `results/<cast>/quick_convert/<name>.UNVALIDATED_QUICKCONVERT.cnv` (CTD) and, if you gave a CODAS folder, `results/<cast>/sadcp_convert/<instrument>.SADCP.mat`.

## Before you start

You need the cruise folder from [prepare-your-data.md](prepare-your-data.md), with the CTD hex file and its `.XMLCON` (the Sea-Bird file that describes the sensors) in it, and the image built ([install.md](install.md)).

What the two conversions are, so you know what you are looking at:

- **CTD conversion.** A Sea-Bird CTD writes raw counts into a `.hex` file. LDEO_IX needs physical values (pressure, temperature, salinity, in columns of text). If you give `ctd: {hex: ..., xmlcon: ...}` the image converts the file for you, using the open-source library `ctdam`. The result is named `...UNVALIDATED_QUICKCONVERT.cnv` because it is a quick conversion that has **not** been checked against Sea-Bird's own software. Treat it as a real but unvalidated conversion. If you have Sea-Bird's SBE Data Processing, convert there instead and give the ASCII result as `ctd: {cnv: ...}`.
- **SADCP conversion.** CODAS (the University of Hawaii's shipboard ADCP processing software) writes a `contour/` folder holding `contour_xy.mat` and `contour_uv.mat`. LDEO_IX reads a single `.mat` file of a different shape. If you give `sadcp: {contour_dir: ...}` the image converts the folder for you, with a Python port of LDEO_IX's own `mkSADCP.m`; it does no calibration of its own.

`ldeo-ix run` does both conversions for you at the start of each cast, before Octave starts. You never have to run them by hand, except to find the column numbers (steps 1 to 4).

## Steps

1. Make a scratch folder for the converted file, away from your cruise folder.

   ```bash
   mkdir -p convert_test
   ```

   No output.

2. Convert the hex file with the same converter the image uses, without processing a cast. Replace the file names and the two folders as needed; `--user` makes the output belong to you. The container sees your CTD folder as `/in` (read-only) and writes into `/out`.

   ```bash
   docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD/my_cruise/ctd:/in:ro" -v "$PWD/convert_test:/out" --entrypoint python3 ldeo-ix-octave:ix15 -c "from pathlib import Path; from webapp import quick_convert; print(quick_convert.convert(Path('/in/cast012.hex'), Path('/in/cast012.XMLCON'), Path('/out')))"
   ```

   It takes about 7 seconds and prints one line (with your file's name):

   ```
   quick_convert/cast012.UNVALIDATED_QUICKCONVERT.cnv
   ```

3. List the columns and the end of the header in the converted file.

   ```bash
   grep -n '^# name\|^\*END\*' convert_test/quick_convert/cast012.UNVALIDATED_QUICKCONVERT.cnv
   ```

   Expect one `# name` line for each column, then the `*END*` line. The output for one real hex file (yours will differ):

   ```
   26:# name 0 = depSM: Depth [salt water, m]
   27:# name 1 = prDM: Pressure, Digiquartz [db]
   28:# name 2 = t090C: Temperature [ITS-90, deg C]
   29:# name 3 = t190C: Temperature, 2 [ITS-90, deg C]
   30:# name 4 = sal00: Salinity, Practical [PSU]
   31:# name 5 = sal11: Salinity, Practical, 2 [PSU]
   32:# name 6 = sbox0Mm/Kg: Oxygen, SBE 43 [umol/kg]
   33:# name 7 = flECO-AFL: Fluorescence, WET Labs ECO-AFL/FL [mg/m^3]
   34:# name 8 = sbeox0Mm/L: Oxygen, SBE 43 [umol/l]
   35:# name 9 = FluoroWetlabECO_AFL_FL2: FluoroWetlabECO_AFL_FL2
   36:# name 10 = timeS: Time, Elapsed [seconds]
   37:# name 11 = gsw_densityA0: density, TEOS-10 [density, kg/m^3]
   38:# name 12 = gsw_saA0: Absolute Salinity [g/kg]
   39:# name 13 = gsw_ctA0: Conservative Temperature [ITS-90, deg C]
   40:# name 14 = sbeox0ML/L: Oxygen, SBE 43 [ml/l]
   41:# name 15 = c0mS/cm: Conductivity [mS/cm]
   42:# name 16 = c1mS/cm: Conductivity, 2 [mS/cm]
   43:# name 17 = latitude: Latitude [deg]
   44:# name 18 = longitude: Longitude [deg]
   283:*END*
   ```

4. Turn those lines into the six numbers. The `# name` lines count the columns from 0; `cruise.yaml` counts from 1, so each column number is the `name` number plus 1.

   | Key in `cruise.yaml` | How to read it | Value for the output above |
   |---|---|---|
   | `fields_per_line` | the number of `# name` lines | 19 |
   | `header_lines` | the line number of `*END*` | 283 |
   | `time_field` | the name with `timeS` (elapsed seconds), plus 1 | 11 (name 10) |
   | `pressure_field` | the name with `prDM`, plus 1 | 2 (name 1) |
   | `temperature_field` | the name with `t090C`, plus 1 | 3 (name 2) |
   | `salinity_field` | the name with `sal00`, plus 1 | 5 (name 4) |

   Where your file has two sensors (`t090C` and `t190C`; `sal00` and `sal11`) choose the pair your cruise treats as primary (usually the first sensor, here `t090C` and `sal00`). Write the numbers under `defaults: ctd:` in `cruise.yaml`, with `badvals: -9.0e+99` and `time_base: 0`, as in the example in [prepare-your-data.md](prepare-your-data.md). **These numbers belong to one instrument's configuration.** Do not copy another ship's.

5. Check the file reads.

   ```bash
   ldeo-ix check
   ```

   Expect `0 error(s)` on the last line. The check does not open the CTD file, so it cannot tell you the column numbers are right: a wrong number gives a run that fails or a profile that is wrong. Read the CTD lines of the first log ([check-the-results.md](check-the-results.md), step on the CTD and LADCP depth).

6. Process the cast ([process-a-cast.md](process-a-cast.md)). The run repeats the conversions inside the container and keeps their results.

7. After the run, look at the converted CTD file.

   ```bash
   ls results/cast012/quick_convert
   ```

   Expect one file, `<hex file name without extension>.UNVALIDATED_QUICKCONVERT.cnv`. If you gave a CODAS folder, also:

   ```bash
   ls results/cast012/sadcp_convert
   ```

   Expect `codas.SADCP.mat`. The log of the cast then says `LOADSADCP: load SADCP data file sadcp_convert/codas.SADCP.mat` and `found 2 SADCP profiles` (the number depends on how many profiles fall in the cast).

8. (Only if you want to use your own converted CTD file.) Convert the hex file in your own way into an ASCII file of columns of numbers. Put it in the cruise folder. In `cruise.yaml` replace the two lines `hex:` and `xmlcon:` with `cnv: ctd/cast012.cnv`, and set the column numbers for that file as in steps 3 and 4. A cast may give `hex` with `xmlcon`, or `cnv`, not both.

9. (Only if you want to use your own SADCP file.) Replace `contour_dir:` by `mat: sadcp/my_sadcp.mat` under the cast's `sadcp:`. A cast may give one of the two, not both. The `.mat` file must be of the shape LDEO_IX's `mkSADCP.m` writes: the converted file in step 7 holds the variables `tim_sadcp`, `lat_sadcp`, `lon_sadcp`, `u_sadcp`, `v_sadcp` and `z_sadcp`.

10. Run `ldeo-ix check` again and read the last line.

    ```bash
    ldeo-ix check
    ```

    Expect `0 error(s)`.

## If something goes wrong

| What you see | Cause and fix |
|---|---|
| `error: could not convert cast012.hex: invalid literal for int() with base 16: ''` (the part after the colon is the converter's own text and may differ) | The hex file is damaged or cut short (this exact text was produced by a hex file cut off after 3,000 bytes), or it does not belong to the XMLCON. Copy the file again from the instrument's computer and compare the size. |
| `error: could not read /cruise/codas/contour/contour_uv.mat: index out of range` (the reason after the colon varies) | The `.mat` file is damaged or is not a CODAS contour file. Copy it again from the SADCP computer. The same form, `could not read .../contour_xy.mat: ...`, appears for the other file. |
| `error: /cruise/codas/contour/contour_xy.mat is missing expected variable(s): ...` or `error: .../contour_uv.mat is missing expected variable(s): ...` | The file is not a CODAS contour file (the converter needs `xyt`, `zc` and `year_base` in `contour_xy.mat` and `uv` in `contour_uv.mat`). Use CODAS's own `contour/` folder. |
| `error: no valid SADCP time/position entries found in /cruise/codas/contour` | The file is readable but every position or time in it is missing. Check the CODAS processing. |
| The run prints `-- cast 12: FAILED (exit 2); see .../run.log`, and `run.log` does not exist | Exit 2 means the container refused the cast before Octave started: a conversion error or a mistake in the job. The reason is the `error:` line printed on your screen just before or after the `== cast ... ==` line; it is not in `run.log`, because the log is only written once Octave starts. Fix what the `error:` line names and run again. |
| `error: ladcpdo: 'ladcp/cast012_down.000' escapes mount root /cruise` | The file in the cruise folder is a symbolic link that points outside the folder, and the container cannot follow it. Copy the real file into the cruise folder. |
| The run stops in the CTD steps and the `.cnv` file is not ASCII text | A binary Sea-Bird `.cnv` file is not read by this package, and `ldeo-ix check` does not open the CTD file to notice. Test with `file cast012.cnv`: a readable file says `ASCII text`. A binary file will not say `ASCII text`: convert it to ASCII columns in SBE Data Processing, or write a small adapter as in [adapters.md](../adapters.md) (the example's `prepare_ctd.py` is one). |
| The profile looks wrong although nothing failed | The most likely cause is a wrong CTD column number or a wrong `time.start`. Repeat steps 3 and 4 against your own converted file, and read [check-the-results.md](check-the-results.md). |

## Related

- [vessel-data-preparation.md](../vessel-data-preparation.md): the CTD and SADCP rules in full.
- [adapters.md](../adapters.md): the hex quick-convert caveat, and an adapter for a binary `.cnv`.
- [Prepare your data](prepare-your-data.md): the procedure before this one.
- [Process a cast](process-a-cast.md): the procedure after it.

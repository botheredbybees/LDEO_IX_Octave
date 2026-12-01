# SOP: Use the web form

## Who does this

Someone who wants to describe one cast by filling in a web page instead of writing `cruise.yaml`: a person learning how LDEO_IX is configured, or a data officer with a single one-off cast. You need to use a terminal and a web browser. You do not need to know how LDEO_IX works.

## When

When you want to try the package on a cast without writing `cruise.yaml` first, or to see what LDEO_IX's own per-cast settings file looks like.

**Use `cruise.yaml` instead ([prepare-your-data.md](prepare-your-data.md)) for real work.** `cruise.yaml` is checked before anything runs, handles many casts, and is the only route that leaves a `provenance.json` record of what made each profile. **The form is not connected to `ldeo-ix run`**: nothing you enter in the form reaches `ldeo-ix check`, `ldeo-ix run` or `ldeo-ix report`, and nothing in `cruise.yaml` fills in the form. The form writes one file, `set_cast_params.m`, which LDEO_IX itself reads; the package does not check it, process it or record it for you.

Time: about 10 seconds to start the form; 10 to 15 minutes to fill in one cast the first time (an estimate); about 4 minutes to process the file the form wrote (step 12, optional; about 4 minutes in the run this page was checked against).

## What done looks like

- The page showed `Written to /data/set_cast_params.m` after you pressed **Generate set_cast_params.m**.
- On your machine the file is `form_work/set_cast_params.m` inside your cruise folder.
- You stopped the form with Ctrl-C: it printed `form stopped` and the command ended with exit code 0, and `docker ps` shows no container whose name starts `ldeo-ix-form-`.

## Before you start

- The package is installed and the image is built ([install.md](install.md)); `ldeo-ix version` prints an `image` line.
- A cruise folder with your files in it, and the terminal in that folder with the virtual environment switched on ([prepare-your-data.md](prepare-your-data.md), steps 1 and 2).
- A `cruise.yaml` in that folder. **`ldeo-ix form` reads the whole file, so it must be a valid one**, even though the form takes only two things from it: the `root:` folder and the `image:` tag. If you have none yet, write the smallest valid file, with one placeholder cast (the files named in it do not have to exist, and the form does not look at the cast):

  ```yaml
  cruise: form_test
  root: .
  defaults:
    ctd: {header_lines: 0, fields_per_line: 4, time_field: 1, pressure_field: 2, temperature_field: 3, salinity_field: 4}
    nav: {header_lines: 0, fields_per_line: 3, time_field: 1, lat_field: 2, lon_field: 3}
  casts:
    - station: 1
      name: placeholder
      ladcp: {down: ladcp/none.000}
      ctd: {cnv: ctd/none.cnv}
      nav: ctd/none.cnv
      time: {start: "2015-04-11T17:36:23Z", end: "2015-04-11T21:09:42Z"}
      position: {lat: -15.5, lon: -150.2}
  ```

- **Mounts.** The form offers a **Browse** button wherever it asks for a file. Each one looks at a **mount**: a folder of your machine that Docker makes visible inside the container. `ldeo-ix form` makes your cruise folder visible, read-only, under the five names `ladcp`, `ctd`, `nav`, `sadcp` and `codas` (each of them shows the same cruise folder), and a folder called `form_work` inside it, which can be written to, as the sixth, `data`. The form can read your files and can change nothing outside `form_work`.
- The form has **no login**. `ldeo-ix form` publishes it on your own machine only (`127.0.0.1`), not on the network. Do not change that.

## Steps

1. Start the form from the cruise folder.

   ```bash
   ldeo-ix form
   ```

   The command stays running, so the prompt does not come back; leave this terminal alone. It prints the address, the folder the form writes to, and then the form's own start-up lines (the last one speaks of `0.0.0.0:8080`, which is the address inside the container; on your machine the form is on `127.0.0.1` only):

   ```
   the form will be at http://localhost:8080/ ; it writes into /home/me/my_cruise/form_work; stop it with Ctrl-C
   INFO:     Started server process [7]
   INFO:     Waiting for application startup.
   INFO:     Application startup complete.
   INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
   ```

   The command made the folder `form_work` inside the cruise folder if it was not there. If port 8080 is in use, see "If something goes wrong"; `ldeo-ix form --port 8090` uses another, and then every address below changes to `8090`.

2. In a second terminal, check that the form answers. (Or skip to step 3 and look at the browser.)

   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8080/
   ```

   Expect:

   ```
   200
   ```

   The folders the form can see:

   ```bash
   curl -s http://localhost:8080/api/mounts
   ```

   ```
   {"mounts":["codas","ctd","data","ladcp","nav","sadcp"]}
   ```

3. Open `http://localhost:8080/` in a browser. The tab is called "LDEO_IX Cruise/Cast Intake". It shows a **Cruise ID** box, a list of casts (empty at first) and the buttons **Add cast** and **Generate set_cast_params.m**. A **Help** link at the top opens the form's own user guide, [webapp/docs/user-guide.md](../../webapp/docs/user-guide.md).

4. Type a **Cruise ID** (a name for the cruise, for example `P16N_2015`), then press **Add cast**. A card called "(unnamed cast)" appears with `Station ? · ?, ?`, and the **Edit cast** form opens under it.

5. Fill in the **Raw LADCP files** box. **Name** is the cast name (it names the output files, `003` here); **Station** and **Cast** are numbers. **Down file** and **Up file** are the two LADCP files: press **Browse**, click folders to open them (`ldeo-ix form` shows your cruise folder, with `ladcp/`, `ctd/` and `form_work/` in it for the example), and click the file. The box then holds a path such as `ladcp/003DL000.000`. Leave **Up file** empty if you had one instrument.

6. Fill in the **CTD** box. **File** takes the CTD file (an ASCII file of columns, already converted; see [convert-ctd-and-sadcp.md](convert-ctd-and-sadcp.md) for the hex route). Press **Preview / map columns** to see the first lines of the file with their column numbers (`col 1` and so on), then type the numbers: **Header lines** (0 if the file starts with data), **Fields per line** (11 for the example), **Time field**, **Pressure field**, **Temperature field** and **Salinity field** (1, 2, 3 and 4). Leave **Bad value** as it is unless your file marks missing data with another number.

7. Fill in the **Nav** box in the same way: **File** with **Browse** (for the example, the CTD file serves as the navigation file, because it carries latitude and longitude in columns 10 and 11), then **Header lines** 0, **Fields per line** 11, **Time field** 1, **Lat field** 10, **Lon field** 11. The **SADCP** box can stay empty.

8. Fill in the last box, **Position / time / bottom-tracking**: **Lat** and **Lon** in decimal degrees (south and west negative), and **Time start** and **Time end** as six numbers separated by spaces: year month day hour minute second, in UTC, for example `2015 4 11 17 36 23.312975`. **Leave the "Magnetic deviation (drot)" box empty.** The form still shows it, although `cruise.yaml` refuses a `drot` setting: with real navigation LDEO_IX computes the declination itself, and setting it by hand gives a wrong solution. Leave the bottom-track boxes as they are (3 and 1).

9. Press **Save cast**. The card in the list now reads, for the example, `003` and `Station 3 · -15.498335, -150.19699`. Press **Add cast** again for another cast, or **Clone** on a card to copy it as a start.

10. Press **Generate set_cast_params.m**. The page shows:

    ```
    Written to /data/set_cast_params.m
    ```

    (`/data` is `form_work` as the container sees it.) If a field is missing the page lists the errors instead and writes nothing; see the table below.

11. Look at what the form wrote. In the cruise folder:

    ```bash
    ls -a form_work
    ```

    Expect these names (the list shows the hidden file `.cruise_intake_session.json` only because of `-a`):

    ```
    .
    ..
    checkpoints
    .cruise_intake_session.json
    set_cast_params.m
    V7
    ```

    `set_cast_params.m` is LDEO_IX's own per-cast settings file. `.cruise_intake_session.json` is the form's saved list of casts, so the casts are still there when you start the form again. `checkpoints` and `V7` are empty folders LDEO_IX needs. Each later **Generate** keeps the previous file next to it as `set_cast_params.m.bak.<time>`, so nothing is lost; delete the `.bak` files when you do not need them. Then read the file:

    ```bash
    cat form_work/set_cast_params.m
    ```

    The first lines for the example:

    ```
    cruise_id = 'P16N_2015';
    p.cruise_id = cruise_id;

    switch stn
      case 3
        f.ladcpdo = '/cruise/ladcp/003DL000.000';
        f.ladcpup = '/cruise/ladcp/003UL000.000';
        p.ladcp_station = 3;
        p.ladcp_cast = 1;
        p.name = '003';
        f.ctd = '/cruise/ctd/003.2Hz';
        f.nav = '/cruise/ctd/003.2Hz';
    ```

    `/cruise` is your cruise folder as the container sees it, so a file you picked with **Browse** is written as `/cruise/` plus its path, for the LADCP, CTD and navigation files alike. **Check that the `f.ctd` line starts with `/cruise/`, as above.** If it reads `f.ctd = 'ctd/003.2Hz';` with no `/cruise/`, the image was built from an older version of this repository: LDEO_IX then looks for the CTD file in `form_work`, does not find it, prints `LOADCTD can not find ctd/003.2Hz` in its log and carries on **without CTD data**, which gives a wrong profile without stopping. Update the package and rebuild the image ([update-the-image.md](update-the-image.md)), then start the form again and generate the file again. (A CTD file made by the form's own Quick-convert is written under `form_work` and its path is relative to it; that is right.)

12. (Optional.) Process the file the form wrote. This is **not** `ldeo-ix run`: it starts Octave directly, makes no `provenance.json`, runs no check, and prints to the screen only. Run it in the cruise folder, in the terminal that is not running the form (the form may stay open or be stopped first). `3` is the station number from the file.

    ```bash
    docker run --rm --init --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/cruise:ro" -v "$PWD/form_work:/data" ldeo-ix-octave:ix15 octave-cli --eval "process_cast(3,1,0)"
    ```

    About 28,000 lines of Octave output scroll past in about 4 minutes. The profile is `form_work/V7/003.lad`, with the same files `ldeo-ix run` makes in `V7/` (`.bot`, `.log`, `.mat`, `.txt`), and `form_work/checkpoints/` holds about 1.1 GB. For the example, the `.lad` file equals the one `ldeo-ix run` makes, to the last printed digit. Read the result with [check-the-results.md](check-the-results.md), using `form_work/V7/003.log` in place of the paths there.

13. Stop the form: in the terminal where `ldeo-ix form` is running, press Ctrl-C. It prints:

    ```
    form stopped
    ```

    and the prompt comes back. Check the exit code and that the container is gone:

    ```bash
    echo $?
    docker ps --format '{{.Names}}' | grep ldeo-ix-form
    ```

    Expect `0` and no other output. Closing the terminal or sending the command a termination signal also stops the container, but the command then ends with `terminated by a signal` and a code above 128.

## If something goes wrong

| What you see | Cause and fix |
|---|---|
| `docker: Error response from daemon: failed to set up container networking: ... Bind for 127.0.0.1:8080 failed: port is already allocated` (the command ends, exit code 1) | Another program, or another form, is using port 8080. Stop it, or start this one on a free port: `ldeo-ix form --port 8090`. |
| `error: --port must be between 1 and 65535` (exit 2) | Give a port in that range. |
| `error: cannot read cruise.yaml: No such file or directory` (exit 2) | You are not in the cruise folder, or it has no `cruise.yaml`. Use the small file in "Before you start", or `ldeo-ix form -c path/to/file.yaml`. |
| Lines starting `error:` that name a key of `cruise.yaml` (for example `unknown key`) (exit 2) | The form reads the whole file and it is not valid; fix it as in [prepare-your-data.md](prepare-your-data.md). |
| `error: the root folder /home/me/nosuchdir does not exist or is not a folder` (exit 2) | `root:` in `cruise.yaml` is wrong. Fix the path. |
| `error: the image ldeo-ix-octave:nope was not found; build it with 'ldeo-ix build' (or pull it with 'ldeo-ix pull')` (exit 2), or `error: Docker is not usable: ...` | The image is missing (or `image:` names the wrong tag), or Docker is not running or not allowed for you. See [install.md](install.md). |
| `error: the folder ... has a colon or a comma in its path, which Docker cannot mount safely; ...` (exit 2) | The cruise folder, or a folder above it, has a colon or comma in its name. Move it. |
| The browser cannot connect, or shows a different page | The form is not running, or you used another port than the one printed, or another program answers on that port. Read the first line the command printed. |
| The **Browse** dialog lists no files, or only `form_work/` | Your cruise folder (`root:` in `cruise.yaml`) is empty or is not the folder you meant. In the **data** dialog, an empty list is normal until something is generated. |
| Pressing **Generate** shows a list of errors such as `ladcpdo is required`, `ladcp_station is required`, `lat is required`, `time_start is required` | A cast is missing a required value (each line names the field, in the order the form's cast is stored). Press **Edit** on the cast, fill it in, **Save cast**, and generate again. No file is written until there are no errors. |
| The log of step 12 has `LOADCTD can not find ...` (followed by the path) | LDEO_IX did not find the CTD file and went on without it. Read the path in the message and the `f.ctd` line of `form_work/set_cast_params.m`. Causes: the path is wrong (misspelt, or the file you meant is another one: pick it again with **Browse**); the file is not under the cruise folder, so the container cannot see it (copy it into the cruise folder); or the line has no `/cruise/` in front, which means an image built from an older version (step 11: update and rebuild). Then generate the file again and repeat step 12. |
| `terminated by a signal` | The form was stopped by a signal, not by Ctrl-C. The container is stopped too. Start the form again. |

## Related

- [webapp/docs/user-guide.md](../../webapp/docs/user-guide.md): the form's own guide (also in the form's **Help** link).
- [Prepare your data](prepare-your-data.md): the `cruise.yaml` route, which you should use for real work.
- [Process a cast](process-a-cast.md) and [Check the results](check-the-results.md): the procedures that `ldeo-ix run` follows.
- [README](../../README.md): the older web-form and Docker usage, without `ldeo-ix form`.

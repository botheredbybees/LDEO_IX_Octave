# patches/

One folder per patch series, for example `patches/ix15/`. A series turns a checkout of upstream LDEO_IX at a given commit into the `ldeo_ix/` folder of this repository. `ldeo-ix build --upstream-ref REF` applies it to a fresh clone of upstream.

## Licence status

`files/` and `diffs/` hold **modified copies of LDEO_IX files**: whole replacement files in `files/`, and the same changes as unified diffs in `diffs/`. They are third-party code and carry exactly the status of `ldeo_ix/`: no licence is granted or claimed for them, the MIT `LICENSE` of this repository does not cover them, and `NOTICE.md` is the place that says what is known about their origin and terms. Read it before you redistribute this repository or an image built from it.

## What is in a series folder

| Path | Content |
|---|---|
| `series` | One line per changed file, tab separated: `replace`, `add` or `delete`, the path relative to the upstream root, the SHA-256 of the upstream file (`-` for `add`) and the SHA-256 of the new file (`-` for `delete`). The build checks every upstream file against its recorded hash before it changes anything, and refuses a ref the series was not made for. |
| `files/` | The new content of each `replace` and `add` file, byte for byte (line endings included). |
| `diffs/` | The same changes as unified diffs, for people to read. Nothing reads them. |
| `tree.sha256` | The hash of the whole `ldeo_ix/` folder that upstream plus this series gives (the SHA-256 of the sorted lines `<relative path> <sha256 of the file>` of every file). `ldeo-ix build` compares it with the `ldeo_ix/` it copies into the image, and the image says whether they match. |

Make or remake a series with `python3 scripts/make_patches.py UPSTREAM_DIR SERIES` (usage in its docstring), then run the network test (`python -m pytest tests/test_stage.py -m network`). The procedure is [docs/sops/change-the-upstream-version.md](../docs/sops/change-the-upstream-version.md).

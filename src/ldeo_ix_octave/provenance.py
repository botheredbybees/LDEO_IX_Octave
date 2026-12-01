"""The record of what code and inputs made each profile."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

from ldeo_ix_octave import __version__

SCHEMA = 1


def sha256_file(path, chunk=1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def input_paths(cast) -> list:
    paths = [cast.ladcp_down]
    if cast.ladcp_up:
        paths.append(cast.ladcp_up)
    if cast.ctd_hex:
        paths += [cast.ctd_hex, cast.ctd_xmlcon]
    if cast.ctd_cnv:
        paths.append(cast.ctd_cnv)
    paths.append(cast.nav)
    if cast.sadcp_mat:
        paths.append(cast.sadcp_mat)
    if cast.sadcp_contour_dir:
        paths += [f"{cast.sadcp_contour_dir}/contour_xy.mat", f"{cast.sadcp_contour_dir}/contour_uv.mat"]
    return paths


def _read_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _iso(when):
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def _hash_or_none(path):
    try:
        return sha256_file(path) if path.is_file() else None
    except OSError:
        return None


def hash_inputs(cruise, cast) -> dict:
    """{relative path: sha256, or None when the file is missing or unreadable} for every file the cast reads."""
    return {rel: _hash_or_none(Path(cruise.root) / rel) for rel in input_paths(cast)}


def read_record(results):
    """The provenance.json in a results folder, or None when it is absent or unreadable."""
    data = _read_json(Path(results) / "provenance.json")
    return data or None


def _usable(old, cast_name):
    return isinstance(old, dict) and bool(old) and (cast_name is None or old.get("cast") == cast_name)


def _depth(old):
    """How many earlier runs this record itself resumed from. Anything malformed counts as a lost predecessor (1)."""
    if "resumed_from" not in old:
        return 0
    chain = old["resumed_from"]
    if isinstance(chain, dict):
        n = chain.get("resume_depth")
        return (n if isinstance(n, int) and not isinstance(n, bool) and 0 <= n < 10_000 else 0) + 1
    return 1                            # it was a resume whose own predecessor was lost


def resumed_summary(old, cast_name=None):
    """The compact part of an earlier record that a resumed run carries, or None when there is no usable earlier record.

    Only the immediately previous run is kept; resume_depth says how many runs that one had itself resumed from.
    Never raises: a malformed field is dropped to None. A record for a different cast is unusable."""
    if not _usable(old, cast_name):
        return None
    params = old.get("set_cast_params")
    params = params if isinstance(params, dict) else {}
    text = params.get("text")
    return {
        "image": old.get("image"),
        "upstream": old.get("upstream"),
        "octave": old.get("octave"),
        "set_cast_params_sha256": params.get("sha256"),
        "set_cast_params_text": text if isinstance(text, str) else None,
        "started": old.get("started"),
        "ended": old.get("ended"),
        "exit_code": old.get("exit_code"),
        "from_step": old.get("from_step"),
        "inputs": old.get("inputs"),
        "error": old.get("error"),
        "resume_depth": _depth(old),
    }


def _never_started(old):
    if old.get("container_started") is False:
        return True
    image = old.get("image")                       # records written before container_started existed
    return "container_started" not in old and bool(old.get("error")) and not (isinstance(image, dict) and image.get("id"))


def resume_link(old, cast_name=None):
    """What a run resumed from step 2 or later records as resumed_from.

    An attempt that never started a container (refused, or failed before it) did not change the profile, so it must not
    break the lineage: its own resumed_from is carried forward instead of summarising it."""
    if not _usable(old, cast_name):
        return None
    if _never_started(old):
        carried = old.get("resumed_from")
        return carried if isinstance(carried, dict) else None
    return resumed_summary(old, cast_name)


def build_record(cruise, cast, results, started, ended, exit_code, image, from_step,
                 inputs_before=None, inputs_after=None, resumed_from=None, error=None, container_started=True) -> dict:
    """inputs_before/inputs_after: hash_inputs() taken before and after the run (hashed now when not given).
    resumed_from: resume_link() of the earlier record; None means there was none. It is recorded when from_step > 1.
    container_started False: no container ran, so run-info.json and set_cast_params.m in the folder are not this run's and are not read."""
    results = Path(results)
    info = _read_json(results / "run-info.json") if container_started else {}
    params = results / "set_cast_params.m"
    inputs = inputs_before if inputs_before is not None else hash_inputs(cruise, cast)
    record = {
        "schema": SCHEMA,
        "cruise": cruise.cruise,
        "cast": cast.name,
        "station": cast.station,
        "package_version": __version__,
        "image": {"tag": image.get("tag", ""), "id": image.get("id", "")},
        "upstream": {"repo": info.get("upstream_repo", ""), "ref": info.get("upstream_ref", ""),
                     "tree_sha256": info.get("tree_sha256", "") if isinstance(info.get("tree_sha256"), str) else "",
                     "tree_matches_series": info.get("tree_matches_series") if isinstance(info.get("tree_matches_series"), bool) else None},
        "patches": info.get("patches", []),
        "octave": info.get("octave", ""),
        "in_image_package_version": info.get("package_version", ""),
        "from_step": from_step,
        "exit_code": exit_code,
        "container_started": bool(container_started),
        "started": _iso(started),
        "ended": _iso(ended),
        "seconds": int(round((ended - started).total_seconds())),
        "inputs": inputs,
    }
    if inputs_after is not None:
        record["inputs_changed_during_run"] = [rel for rel in inputs if inputs[rel] != inputs_after.get(rel)]
    if from_step > 1:
        record["resumed_from"] = resumed_from
    if error:
        record["error"] = error
    try:
        text = params.read_text(encoding="utf-8", errors="replace") if container_started and params.is_file() else None
    except OSError:
        text = None
    if text is not None:
        record["set_cast_params"] = {"sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "text": text}
    return record


def write_record(results, record) -> Path:
    """Write results/provenance.json through a temporary file and a rename, so it is whole or absent."""
    path = Path(results) / "provenance.json"
    body = json.dumps(record, indent=2) + "\n"          # serialise first: a bad record must not touch the old file
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".provenance-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(body)
        umask = os.umask(0)
        os.umask(umask)
        os.chmod(tmp, 0o666 & ~umask)                    # mkstemp makes it 0600; the other result files follow the umask
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return path

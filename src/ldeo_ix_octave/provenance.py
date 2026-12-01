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


def build_record(cruise, cast, results, started, ended, exit_code, image, from_step) -> dict:
    results = Path(results)
    info = _read_json(results / "run-info.json")
    params = results / "set_cast_params.m"
    inputs = {rel: _hash_or_none(Path(cruise.root) / rel) for rel in input_paths(cast)}
    record = {
        "schema": SCHEMA,
        "cruise": cruise.cruise,
        "cast": cast.name,
        "station": cast.station,
        "package_version": __version__,
        "image": {"tag": image.get("tag", ""), "id": image.get("id", "")},
        "upstream": {"repo": info.get("upstream_repo", ""), "ref": info.get("upstream_ref", "")},
        "patches": info.get("patches", []),
        "octave": info.get("octave", ""),
        "in_image_package_version": info.get("package_version", ""),
        "from_step": from_step,
        "exit_code": exit_code,
        "started": _iso(started),
        "ended": _iso(ended),
        "seconds": int(round((ended - started).total_seconds())),
        "inputs": inputs,
    }
    try:
        text = params.read_text(encoding="utf-8", errors="replace") if params.is_file() else None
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
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return path

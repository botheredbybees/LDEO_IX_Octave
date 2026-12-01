"""One container per cast, in order. A failed cast does not stop the others."""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path

from ldeo_ix_octave import jobspec, provenance

# Files a run leaves in results/<cast>; removed before the next run so a record never describes an earlier one.
STALE = ("provenance.json", "run-info.json", "set_cast_params.m", "run.log")


@dataclass(frozen=True)
class CastResult:
    name: str
    station: int
    exit_code: int
    seconds: int
    results: Path


def _now():
    return dt.datetime.now(dt.timezone.utc)


def _remove_profile(results: Path, name: str) -> None:
    """Delete V7/<name>.<ext> (.mat, .lad, .bot, .log, ...) but not another cast's files, such as V7/<name>.1.mat of a cast called <name>.1."""
    folder = results / "V7"
    if not folder.is_dir():
        return
    for path in folder.iterdir():
        if path.name.startswith(name + ".") and "." not in path.name[len(name) + 1:] and path.is_file():
            path.unlink(missing_ok=True)


def run_cast(cruise, cast, docker, tag, from_step=1, out=print) -> CastResult:
    results = Path(cruise.root) / "results" / cast.name
    started = _now()
    code, error, interrupt = 1, None, None
    image = {"tag": tag, "id": ""}
    before = None
    resumed = None
    container_started = False
    try:
        results.mkdir(parents=True, exist_ok=True)
        old = provenance.read_record(results)                # read the earlier record before it is removed; never raises
        if from_step > 1:
            resumed = provenance.resume_link(old, cast.name)   # tolerant and pure, so worked out before anything can fail
        for name in STALE:
            (results / name).unlink(missing_ok=True)
        if from_step == 1:                                   # a failed rerun must not leave an old good profile beside a FAILED record
            _remove_profile(results, cast.name)
        (results / "job.json").write_text(json.dumps(jobspec.job_for(cruise, cast, from_step), indent=2) + "\n", encoding="utf-8")
        image["id"] = docker.image_id(tag)
        if not image["id"]:
            error = f"image {tag} has no id (is Docker running and the image built?)"
            out(f"error: cast {cast.station} ({cast.name}) not run: {error}")
        else:
            before = provenance.hash_inputs(cruise, cast)
            started = _now()
            container_started = True
            code = docker.run_cast(image["id"], cruise.root, results)   # by id: the record names the image that really ran
    except Exception as exc:                                 # one cast's failure must not abort the batch
        code, error = 1, f"{type(exc).__name__}: {exc}"
        container_started = False                            # docker.run_cast only raises when the client could not be started
        out(f"error: cast {cast.station} ({cast.name}) could not be run: {error}")
    except BaseException as exc:                             # Ctrl-C: record it, then let it stop the batch
        code, error, interrupt = 130, "interrupted", exc
    ended = _now()
    after = None
    if before is not None:
        try:
            after = provenance.hash_inputs(cruise, cast)
        except Exception:
            after = None
    seconds = 0
    try:
        record = provenance.build_record(cruise, cast, results, started, ended, code, image, from_step,
                                         inputs_before=before, inputs_after=after, resumed_from=resumed, error=error,
                                         container_started=container_started)
        seconds = record["seconds"]
        provenance.write_record(results, record)
    except Exception as exc:
        try:                                                 # never leave an old record that claims an old result
            (results / "provenance.json").unlink(missing_ok=True)
        except OSError:
            pass
        if interrupt is None:
            out(f"error: cast {cast.station} ({cast.name}): could not write provenance.json: {exc}")
            code = code or 1
    if interrupt is not None:
        raise interrupt
    return CastResult(cast.name, cast.station, code, seconds, results)


def run_cruise(cruise, docker, tag, stations=None, from_step=1, out=print):
    done = []
    for cast in cruise.select(stations):
        out(f"== cast {cast.station} ({cast.name}) ==")
        result = run_cast(cruise, cast, docker, tag, from_step, out)
        done.append(result)
        if result.exit_code == 0:
            verdict = "ok"
        else:
            where = f"see {result.results}/run.log" if (result.results / "run.log").is_file() else "see the error message above"
            verdict = f"FAILED (exit {result.exit_code}); {where}"
        out(f"-- cast {cast.station}: {verdict} in {result.seconds} s")
    failed = [r for r in done if r.exit_code != 0]
    out(f"{len(done) - len(failed)} of {len(done)} cast(s) processed" + (f"; failed: {', '.join(str(r.station) for r in failed)}" if failed else ""))
    return (1 if failed else 0), done

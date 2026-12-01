"""One container per cast, in order. A failed cast does not stop the others."""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path

from ldeo_ix_octave import jobspec, provenance


@dataclass(frozen=True)
class CastResult:
    name: str
    station: int
    exit_code: int
    seconds: int
    results: Path


def run_cast(cruise, cast, docker, tag, from_step=1, out=print) -> CastResult:
    results = Path(cruise.root) / "results" / cast.name
    results.mkdir(parents=True, exist_ok=True)
    (results / "provenance.json").unlink(missing_ok=True)   # a record from an earlier run must not pass for this one
    (results / "job.json").write_text(json.dumps(jobspec.job_for(cruise, cast, from_step), indent=2) + "\n", encoding="utf-8")
    started = dt.datetime.now(dt.timezone.utc)
    error = None
    try:
        code = docker.run_cast(tag, cruise.root, results)
    except Exception as exc:                                 # one cast's failure must not abort the batch
        code, error = 1, f"{type(exc).__name__}: {exc}"
        out(f"error: cast {cast.station} ({cast.name}) could not be run: {error}")
    ended = dt.datetime.now(dt.timezone.utc)
    image = {"tag": tag, "id": docker.image_id(tag)}
    record = provenance.build_record(cruise, cast, results, started, ended, code, image, from_step)
    if error:
        record["error"] = error
    provenance.write_record(results, record)
    return CastResult(cast.name, cast.station, code, record["seconds"], results)


def run_cruise(cruise, docker, tag, stations=None, from_step=1, out=print):
    done = []
    for cast in cruise.select(stations):
        out(f"== cast {cast.station} ({cast.name}) ==")
        result = run_cast(cruise, cast, docker, tag, from_step, out)
        done.append(result)
        out(f"-- cast {cast.station}: {'ok' if result.exit_code == 0 else f'FAILED (exit {result.exit_code}); see {result.results}/run.log'} in {result.seconds} s")
    failed = [r for r in done if r.exit_code != 0]
    out(f"{len(done) - len(failed)} of {len(done)} cast(s) processed" + (f"; failed: {', '.join(str(r.station) for r in failed)}" if failed else ""))
    return (1 if failed else 0), done

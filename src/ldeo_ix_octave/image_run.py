"""Runs INSIDE the image: one cast from one job.json. Standard library plus the webapp modules. No HTTP, no PyYAML.

Do not import config.py, checks.py or yaml here: the image has no PyYAML.

Exit codes: 0 processed, 1 Octave failed or wrote no output, 2 the job is wrong (nothing was run).
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

from ldeo_ix_octave import __version__

SUPPORTED_SCHEMA = 1
_SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class JobError(Exception):
    pass


def _text(value, what: str) -> str:
    """A string that will reach a file path or Octave source: no control characters (newline, NUL, ...)."""
    if not isinstance(value, str):
        raise JobError(f"{what} must be text, not {value!r}")
    if any(unicodedata.category(ch) == "Cc" for ch in value):
        raise JobError(f"{what} contains a control character")
    return value


def _number_list(value, what: str):
    if value is None:
        return
    if not isinstance(value, list) or not all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value):
        raise JobError(f"{what} must be a list of finite numbers")


def prepare(job: dict, data_root: Path) -> str:
    from webapp import config, paths, quick_convert, sadcp_convert, template_gen, validation
    from webapp.models import CastEntry, CruiseSession

    data_root = Path(data_root)

    def within(mount, relative, what):
        _text(relative, what)
        try:
            return paths.resolve_within(config.MOUNTS[mount], relative)
        except paths.PathOutsideMountError as exc:
            raise JobError(f"{what}: {exc}") from exc

    if not isinstance(job, dict) or job.get("schema") != SUPPORTED_SCHEMA:
        raise JobError(f"job.json has schema {job.get('schema') if isinstance(job, dict) else None!r}; this image reads schema {SUPPORTED_SCHEMA}")
    try:
        fields = dict(job["fields"])
        ctd, sadcp = job["ctd"], job.get("sadcp")
        station, from_step, cruise_id = job["station"], job["from_step"], job["cruise"]
    except (KeyError, TypeError, ValueError) as exc:
        raise JobError(f"job.json is missing {exc}") from exc
    for what, number in (("station", station), ("from_step", from_step)):
        if isinstance(number, bool) or not isinstance(number, int) or number < 1:
            raise JobError(f"{what} must be a whole number of 1 or more, not {number!r}")
    if fields.get("ladcp_station") != station:
        raise JobError(f"station {station} does not match fields.ladcp_station {fields.get('ladcp_station')!r}")
    _text(cruise_id, "cruise")                                # goes into the Octave source as cruise_id = '...'
    name = _text(fields.get("cast_name"), "cast_name")
    if not _SAFE_NAME.fullmatch(name):
        raise JobError(f"cast_name {name!r} must be letters, digits, '.', '_' or '-' (it names the output file)")
    for key in ("ladcpdo", "ladcpup", "nav"):                 # written into the Octave source under their mount
        if fields.get(key):
            within("nav" if key == "nav" else "ladcp", fields[key], key)
    _number_list(fields.get("time_start"), "time_start")
    _number_list(fields.get("time_end"), "time_end")

    try:
        if not isinstance(ctd, dict) or (sadcp is not None and not isinstance(sadcp, dict)):
            raise JobError("ctd and sadcp must be objects")
        if "hex" in ctd:
            fields["ctd"] = quick_convert.convert(within("ctd", ctd["hex"], "ctd.hex"), within("ctd", ctd["xmlcon"], "ctd.xmlcon"), data_root)
        else:
            fields["ctd"] = str(within("ctd", ctd["cnv"], "ctd.cnv"))
        if sadcp and "contour_dir" in sadcp:
            fields["sadcp"] = sadcp_convert.convert(within("codas", sadcp["contour_dir"], "sadcp.contour_dir"), data_root)
        elif sadcp:
            fields["sadcp"] = str(within("sadcp", sadcp["mat"], "sadcp.mat"))
    except KeyError as exc:
        raise JobError(f"job.json is missing {exc}") from exc
    except (quick_convert.QuickConvertError, sadcp_convert.SadcpConvertError) as exc:
        raise JobError(str(exc)) from exc

    try:
        cast = CastEntry(**fields)
    except (TypeError, ValueError) as exc:                    # pydantic's ValidationError is a ValueError
        raise JobError(f"fields: {exc}") from exc
    cast.checkpoints_file = f"checkpoints/{cast.cast_name}"
    cast.res_file = f"V7/{cast.cast_name}"
    session = CruiseSession(cruise_id=cruise_id, casts=[cast])
    result = validation.validate_session(session)
    if not result.is_valid:
        raise JobError("; ".join(m for messages in result.errors.values() for m in messages))
    # file existence was checked on the host by `ldeo-ix check`; the web form's warnings do not apply here

    try:
        text = template_gen.render_set_cast_params(session)
    except ValueError as exc:                                 # a bad extra setting
        raise JobError(str(exc)) from exc
    (data_root / "set_cast_params.m").write_text(text, encoding="utf-8")
    for relative in (cast.res_file, cast.checkpoints_file):
        (data_root / relative).parent.mkdir(parents=True, exist_ok=True)
    return text


def _echo(raw: bytes) -> None:
    out = getattr(sys.stdout, "buffer", None)
    if out is not None:
        out.write(raw)                                        # bytes as they are: no encoding error on odd Octave output
    else:
        sys.stdout.write(raw.decode("utf-8", "replace"))
    sys.stdout.flush()


def run_octave(station, from_step, data_root, log_path) -> int:
    command = ["octave-cli", "--no-gui", "--eval", f"process_cast({int(station)},{int(from_step)},0)"]
    with open(log_path, "wb") as log:
        try:
            proc = subprocess.Popen(command, cwd=data_root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except OSError as exc:
            message = f"error: could not start octave-cli: {exc}\n"
            sys.stderr.write(message)
            log.write(message.encode())
            return 1
        try:
            for raw in proc.stdout:                           # stderr is merged into stdout: one pipe, nothing to deadlock on
                log.write(raw)
                log.flush()
                _echo(raw)
        except BaseException:
            proc.kill()
            raise
        finally:
            proc.stdout.close()
        return proc.wait()


def octave_version() -> str:
    try:
        out = subprocess.run(["octave-cli", "--version"], capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.splitlines()[0] if out else ""


def _patches() -> list:
    path = Path(os.environ.get("LDEO_IX_PATCH_LIST", "/opt/patches/series"))
    try:
        return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError:
        return []


def _mtime(path: Path):
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return None


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: ldeo-ix-run /data/job.json", file=sys.stderr)
        return 2
    from webapp import config

    data_root = config.MOUNTS["data"]
    try:
        job = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
        prepare(job, data_root)
    except (OSError, ValueError, KeyError, JobError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:                                  # a conversion error is still a job error
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    info = {"package_version": __version__, "octave": octave_version(),
            "upstream_repo": os.environ.get("LDEO_IX_UPSTREAM_REPO", ""),
            "upstream_ref": os.environ.get("LDEO_IX_UPSTREAM_REF", ""), "patches": _patches()}
    try:
        (data_root / "run-info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    except OSError as exc:
        print(f"error: could not write run-info.json: {exc}", file=sys.stderr)
        return 1

    output = data_root / "V7" / f"{job['fields']['cast_name']}.mat"
    before = _mtime(output)                                   # a result left by an earlier run must not count as this run's
    code = run_octave(job["station"], job["from_step"], data_root, data_root / "run.log")
    if code == 0 and (not output.is_file() or _mtime(output) == before):
        print(f"error: process_cast finished but {output} was not written; see run.log", file=sys.stderr)
        return 1
    return 0 if code == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

import copy
import os
import signal
from pathlib import Path

import pytest

from fakes import FakeDocker
from ldeo_ix_octave import build as build_mod, cli
from pd0_fixtures import write_pd0
import datetime as dt
import yaml


def ctx(tmp_path):
    """A minimal repository clone for `ldeo-ix build --context`."""
    c = tmp_path / "ctx"
    (c / "ldeo_ix").mkdir(parents=True)
    (c / "Dockerfile").write_text("FROM x\n")
    (c / "image.yaml").write_text("series: ix15\nupstream:\n  repo: https://example/ldeo\n  ref: abc123\n")
    return c


def make_cruise(tmp_path, ctd_present=True):
    root = tmp_path / "data"
    write_pd0(root / "ladcp" / "d.000", dt.datetime(2026, 6, 17, 1, 5), 3300)
    (root / "ctd").mkdir()
    if ctd_present:
        (root / "ctd" / "4.cnv").write_text("x")
    (root / "nav").mkdir()
    (root / "nav" / "4.tab").write_text("\n".join(f"{t} -63.5 141.2" for t in range(-100, 2800, 10)) + "\n")
    doc = {"cruise": "X", "root": "data", "defaults": {"ctd": {"header_lines": 0, "fields_per_line": 4, "time_field": 1, "pressure_field": 2, "temperature_field": 3, "salinity_field": 4}, "nav": {"time_field": 1, "lat_field": 2, "lon_field": 3, "header_lines": 0, "fields_per_line": 3}},
           "casts": [{"station": 4, "name": "c4", "ladcp": {"down": "ladcp/d.000"}, "ctd": {"cnv": "ctd/4.cnv"}, "nav": "nav/4.tab",
                      "time": {"start": "2026-06-17T01:10:00Z", "end": "2026-06-17T01:55:00Z"}, "position": {"lat": -63.5, "lon": 141.2}}]}
    path = tmp_path / "cruise.yaml"
    path.write_text(yaml.safe_dump(doc))
    return path


def test_check_ok_exits_0(tmp_path, capsys):
    assert cli.main(["check", "-c", str(make_cruise(tmp_path))], docker=FakeDocker()) == 0
    assert "0 error(s)" in capsys.readouterr().out


def test_check_with_a_problem_exits_2_and_lists_it(tmp_path, capsys):
    assert cli.main(["check", "-c", str(make_cruise(tmp_path, ctd_present=False))], docker=FakeDocker()) == 2
    assert "ctd/4.cnv" in capsys.readouterr().out


def test_a_bad_config_exits_2_naming_each_problem(tmp_path, capsys):
    bad = tmp_path / "cruise.yaml"
    bad.write_text("cruise: X\nroot: .\ncasts: []\n")
    assert cli.main(["check", "-c", str(bad)], docker=FakeDocker()) == 2
    assert "casts:" in capsys.readouterr().err


def test_run_refuses_to_start_when_check_fails_and_runs_nothing(tmp_path):
    fake = FakeDocker()
    assert cli.main(["run", "-c", str(make_cruise(tmp_path, ctd_present=False))], docker=fake) == 2
    assert fake.runs == []


def test_run_processes_and_report_shows_it(tmp_path, capsys):
    fake = FakeDocker()
    path = make_cruise(tmp_path)
    assert cli.main(["run", "-c", str(path)], docker=fake) == 0 and fake.runs == ["c4"]
    assert cli.main(["report", "-c", str(path)], docker=fake) == 0
    assert "c4" in capsys.readouterr().out


def test_run_exits_1_when_a_cast_fails(tmp_path):
    assert cli.main(["run", "-c", str(make_cruise(tmp_path))], docker=FakeDocker(exit_codes={"c4": 1})) == 1


def test_an_unknown_cast_exits_2(tmp_path):
    assert cli.main(["check", "-c", str(make_cruise(tmp_path)), "--cast", "99"], docker=FakeDocker()) == 2


def test_from_step_is_limited_to_1_to_17(tmp_path):
    assert cli.main(["run", "-c", str(make_cruise(tmp_path)), "--from-step", "18"], docker=FakeDocker()) == 2


def test_form_starts_the_container_on_localhost(tmp_path):
    fake = FakeDocker()
    assert cli.main(["form", "-c", str(make_cruise(tmp_path)), "--port", "8099"], docker=fake) == 0
    assert "127.0.0.1:8099:8080" in fake.calls[0]


def test_pull_calls_docker_pull(tmp_path):
    fake = FakeDocker()
    assert cli.main(["pull", "example/ldeo-ix-octave:ix15"], docker=fake) == 0
    assert fake.calls == [["docker", "pull", "example/ldeo-ix-octave:ix15"]]


def test_version_shows_the_image_when_there_is_one(tmp_path, capsys):
    assert cli.main(["version"], docker=FakeDocker()) == 0
    out = capsys.readouterr().out
    assert "ldeo-ix-octave" in out and "ecfda32" in out


# ---- additions: the carry-over notes and the review of the draft ----

class Sub(FakeDocker):
    """A FakeDocker whose run_cast and run_form can be replaced by a function."""
    def __init__(self, on_run=None, on_form=None, **kw):
        super().__init__(**kw)
        self.on_run, self.on_form = on_run, on_form

    def run_cast(self, tag, root, results):
        if self.on_run:
            self.on_run()
        return super().run_cast(tag, root, results)

    def run_form(self, tag, root, work, port):
        if self.on_form:
            self.on_form()
        return super().run_form(tag, root, work, port)


class NoImageId(FakeDocker):
    def image_id(self, tag):
        return ""


class NoDockerAtAll:
    """Any use is a failure: report must not touch Docker."""
    exe = "docker"

    def __getattr__(self, name):
        raise AssertionError(f"Docker was used: {name}")


def test_no_arguments_prints_help_and_exits_2(capsys):
    assert cli.main([], docker=FakeDocker()) == 2
    out = capsys.readouterr()
    assert "usage: ldeo-ix" in out.out + out.err and "check" in out.out + out.err


def test_help_exits_0_and_an_unknown_command_exits_2(capsys):
    assert cli.main(["--help"]) == 0
    assert cli.main(["nonsense"]) == 2
    assert cli.main(["run", "--from-step", "x"]) == 2


def test_check_counts_errors_and_warnings_separately(tmp_path, capsys):
    path = make_cruise(tmp_path, ctd_present=False)
    assert cli.main(["check", "-c", str(path)], docker=FakeDocker()) == 2
    out = capsys.readouterr().out
    assert "checked 1 cast(s): 1 error(s), 0 warning(s)" in out


def _warning_only_cruise(tmp_path):
    """The LADCP file starts 5 minutes after the cast does: a warning, not an error."""
    path = make_cruise(tmp_path)
    (tmp_path / "data" / "nav" / "4.tab").write_text("\n".join(f"{t} -63.5 141.2" for t in range(-100, 3200, 10)) + "\n")
    doc = yaml.safe_load(path.read_text())
    doc["casts"][0]["time"] = {"start": "2026-06-17T01:00:00Z", "end": "2026-06-17T01:50:00Z"}
    path.write_text(yaml.safe_dump(doc))
    return path


def test_check_with_only_warnings_exits_0_and_prints_them(tmp_path, capsys):
    assert cli.main(["check", "-c", str(_warning_only_cruise(tmp_path))], docker=FakeDocker()) == 0
    out = capsys.readouterr().out
    assert "warning: cast 4: the LADCP down-looker file does not cover the whole cast" in out
    assert "checked 1 cast(s): 0 error(s), 1 warning(s)" in out


def test_run_prints_warnings_then_runs_when_there_are_no_errors(tmp_path, capsys):
    fake = FakeDocker()
    assert cli.main(["run", "-c", str(_warning_only_cruise(tmp_path))], docker=fake) == 0
    assert "warning: cast 4:" in capsys.readouterr().out and fake.runs == ["c4"]


def test_run_prints_the_problems_before_refusing(tmp_path, capsys):
    fake = FakeDocker()
    assert cli.main(["run", "-c", str(make_cruise(tmp_path, ctd_present=False))], docker=fake) == 2
    out = capsys.readouterr()
    assert "ctd/4.cnv" in out.out and "nothing was run" in out.err and fake.runs == []


@pytest.mark.parametrize("step", ["0", "-1", "18", "99"])
def test_from_step_outside_1_to_17_runs_nothing(tmp_path, step, capsys):
    fake = FakeDocker()
    assert cli.main(["run", "-c", str(make_cruise(tmp_path)), "--from-step", step], docker=fake) == 2
    assert fake.runs == [] and "--from-step" in capsys.readouterr().err


def test_from_step_17_is_accepted_when_the_checkpoint_exists(tmp_path, capsys):
    fake, path = FakeDocker(), make_cruise(tmp_path)
    assert cli.main(["run", "-c", str(path), "--from-step", "17"], docker=fake) == 2 and fake.runs == []
    assert "cannot resume at step 17" in capsys.readouterr().out
    checkpoints = tmp_path / "data" / "results" / "c4" / "checkpoints"
    checkpoints.mkdir(parents=True)
    (checkpoints / "c4_16.mat").write_text("x")
    assert cli.main(["run", "-c", str(path), "--from-step", "17"], docker=fake) == 2 and fake.runs == []   # no provenance.json yet
    assert "inputs have changed" in capsys.readouterr().out
    assert cli.main(["run", "-c", str(path)], docker=fake) == 0 and fake.runs == ["c4"]               # a full run writes the record
    fake.runs.clear()
    assert cli.main(["run", "-c", str(path), "--from-step", "17"], docker=fake) == 0 and fake.runs == ["c4"]


def test_a_repeated_cast_runs_once(tmp_path):
    fake = FakeDocker()
    assert cli.main(["run", "-c", str(make_cruise(tmp_path)), "--cast", "4", "--cast", "4"], docker=fake) == 0
    assert fake.runs == ["c4"]


def test_an_unknown_cast_gives_the_message_and_runs_nothing(tmp_path, capsys):
    fake, path = FakeDocker(), make_cruise(tmp_path)
    for cmd in ("check", "run"):
        assert cli.main([cmd, "-c", str(path), "--cast", "99"], docker=fake) == 2
        assert "no cast 99" in capsys.readouterr().err
    assert fake.runs == []


def test_docker_not_usable_is_reported_before_the_image_is_called_missing(tmp_path, capsys):
    fake = FakeDocker(available="Docker is installed but not answering", image=False)
    assert cli.main(["run", "-c", str(make_cruise(tmp_path))], docker=fake) == 2
    out = capsys.readouterr().out
    assert "Docker is not usable: Docker is installed but not answering" in out and "was not found" not in out
    assert fake.runs == []


def test_a_missing_image_is_reported_when_docker_works(tmp_path, capsys):
    fake = FakeDocker(image=False)
    assert cli.main(["run", "-c", str(make_cruise(tmp_path))], docker=fake) == 2
    assert "was not found" in capsys.readouterr().out and fake.runs == []


def test_an_image_with_no_id_gives_one_message_up_front_and_runs_nothing(tmp_path, capsys):
    fake, path = NoImageId(), make_cruise(tmp_path)
    assert cli.main(["run", "-c", str(path)], docker=fake) == 2
    out = capsys.readouterr().out
    assert out.count("has no id") == 1 and fake.runs == []
    assert cli.main(["check", "-c", str(path)], docker=NoImageId()) == 2


def test_a_cruise_folder_that_docker_cannot_mount_is_refused_up_front(tmp_path, capsys):
    odd = tmp_path / "a:b"
    odd.mkdir()
    path = make_cruise(odd)
    fake = FakeDocker()
    assert cli.main(["run", "-c", str(path)], docker=fake) == 2
    assert "colon or a comma" in capsys.readouterr().out and fake.runs == []
    assert cli.main(["check", "-c", str(path)], docker=fake) == 2
    assert cli.main(["form", "-c", str(path)], docker=fake) == 2 and fake.calls == []


def test_a_missing_cruise_file_exits_2_with_a_message(tmp_path, capsys):
    for cmd in ("check", "run", "report", "form"):
        assert cli.main([cmd, "-c", str(tmp_path / "nope.yaml")], docker=FakeDocker()) == 2
        assert "cannot read" in capsys.readouterr().err


def test_ctrl_c_during_a_run_exits_130_with_a_short_message(tmp_path, capsys):
    def boom():
        raise KeyboardInterrupt
    assert cli.main(["run", "-c", str(make_cruise(tmp_path))], docker=Sub(on_run=boom)) == 130
    err = capsys.readouterr().err
    assert "interrupted (Ctrl-C)" in err and "recorded as interrupted" in err
    import json
    record = json.loads((tmp_path / "data" / "results" / "c4" / "provenance.json").read_text())
    assert record["error"] == "interrupted"


def test_sigterm_and_sighup_end_the_run_through_the_interrupted_path_and_are_restored(tmp_path):
    before = (signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP))
    for sig, code in ((signal.SIGTERM, 143), (signal.SIGHUP, 129)):
        path = make_cruise(tmp_path / str(code))
        assert cli.main(["run", "-c", str(path)], docker=Sub(on_run=lambda s=sig: os.kill(os.getpid(), s))) == code
        import json
        record = json.loads((tmp_path / str(code) / "data" / "results" / "c4" / "provenance.json").read_text())
        assert record["error"] == "interrupted"
    assert (signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP)) == before


def test_signal_handlers_are_restored_after_a_normal_run_and_a_refused_one(tmp_path):
    before = signal.getsignal(signal.SIGTERM)
    cli.main(["run", "-c", str(make_cruise(tmp_path))], docker=FakeDocker())
    assert signal.getsignal(signal.SIGTERM) == before
    cli.main(["run", "-c", str(make_cruise(tmp_path / "x", ctd_present=False))], docker=FakeDocker())
    assert signal.getsignal(signal.SIGTERM) == before


def test_report_needs_no_docker_and_survives_a_half_run_cruise(tmp_path, capsys):
    path = make_cruise(tmp_path)
    assert cli.main(["report", "-c", str(path)], docker=NoDockerAtAll()) == 0
    assert "not run" in capsys.readouterr().out


def test_report_shows_a_corrupt_record_as_unreadable(tmp_path, capsys):
    path = make_cruise(tmp_path)
    folder = tmp_path / "data" / "results" / "c4"
    folder.mkdir(parents=True)
    (folder / "provenance.json").write_text("{broken")
    assert cli.main(["report", "-c", str(path)], docker=NoDockerAtAll()) == 0
    assert "unreadable record" in capsys.readouterr().out


def test_the_form_gets_a_check_and_a_work_folder(tmp_path, capsys):
    path = make_cruise(tmp_path)
    assert cli.main(["form", "-c", str(path), "--port", "8099"], docker=FakeDocker(image=False)) == 2
    assert "was not found" in capsys.readouterr().out
    assert cli.main(["form", "-c", str(path), "--port", "8099"], docker=FakeDocker(available="down")) == 2
    assert cli.main(["form", "-c", str(path), "--port", "0"], docker=FakeDocker()) == 2
    assert cli.main(["form", "-c", str(path), "--port", "70000"], docker=FakeDocker()) == 2
    assert not (tmp_path / "data" / "form_work").exists()
    assert cli.main(["form", "-c", str(path), "--port", "8099"], docker=FakeDocker()) == 0
    assert (tmp_path / "data" / "form_work").is_dir()


def test_ctrl_c_stops_the_form_normally_and_sigterm_exits_143(tmp_path, capsys):
    def boom():
        raise KeyboardInterrupt
    path = make_cruise(tmp_path)
    assert cli.main(["form", "-c", str(path)], docker=Sub(on_form=boom)) == 0
    assert "form stopped" in capsys.readouterr().out
    before = signal.getsignal(signal.SIGTERM)
    assert cli.main(["form", "-c", str(path)], docker=Sub(on_form=lambda: os.kill(os.getpid(), signal.SIGTERM))) == 143
    assert signal.getsignal(signal.SIGTERM) == before


class Failing(FakeDocker):
    def call(self, argv):
        super().call(argv)
        return 125


def test_a_failing_docker_pull_or_build_exits_1(tmp_path):
    assert cli.main(["pull", "x/y:1"], docker=Failing()) == 1
    assert cli.main(["build", "--context", str(ctx(tmp_path)), "--tag", "t:1"], docker=Failing()) == 1


def test_pull_refuses_an_option_and_an_unusable_docker(tmp_path, capsys):
    fake = FakeDocker()
    assert cli.main(["pull", "--", "--help"], docker=fake) == 2 and fake.calls == []
    assert cli.main(["pull", "a b"], docker=fake) == 2 and fake.calls == []
    down = FakeDocker(available="not found")
    assert cli.main(["pull", "x/y:1"], docker=down) == 2 and down.calls == []
    assert "not found" in capsys.readouterr().err


def test_version_works_without_docker(capsys):
    assert cli.main(["version"], docker=FakeDocker(available="the 'docker' command was not found")) == 0
    out = capsys.readouterr().out
    assert out.startswith("ldeo-ix-octave ") and "not found" in out
    assert cli.main(["version"], docker=FakeDocker(image=False)) == 0
    assert "image ldeo-ix-octave:ix15: not found" in capsys.readouterr().out


def test_upstream_ref_stages_the_context_builds_from_it_and_removes_the_temp_folder(tmp_path, monkeypatch):
    c = ctx(tmp_path)
    seen = {}

    def fake_stage(context, settings, workdir, runner=None):
        seen.update(context=context, settings=settings, workdir=Path(workdir))
        staged = Path(workdir) / "context"
        staged.mkdir()
        (staged / "marker").write_text("x")
        (staged / "ldeo_ix").mkdir()
        return staged, "c" * 40

    monkeypatch.setattr(build_mod, "stage_context", fake_stage)
    fake = FakeDocker()
    assert cli.main(["build", "--context", str(c), "--tag", "t:1", "--upstream-ref", "deadbee"], docker=fake) == 0
    argv = fake.calls[0]
    assert argv[:4] == ["docker", "build", "-t", "t:1"]
    assert f"LDEO_IX_UPSTREAM_REF={'c' * 40}" in argv and "LDEO_IX_UPSTREAM_REF=deadbee" not in argv and "LDEO_IX_UPSTREAM_REPO=https://example/ldeo" in argv and "LDEO_IX_SERIES=ix15" in argv
    assert argv[-1] == str(seen["workdir"] / "context") and argv[-1] != str(c)
    assert seen["settings"].ref == "deadbee" and str(seen["context"]) == str(c)
    assert not seen["workdir"].exists()                      # the temporary folder is gone after the build


def test_upstream_ref_cleans_up_when_staging_fails(tmp_path, monkeypatch):
    c = ctx(tmp_path)
    work = []

    def fake_stage(context, settings, workdir, runner=None):
        work.append(Path(workdir))
        raise build_mod.BuildError("the patches do not apply")

    monkeypatch.setattr(build_mod, "stage_context", fake_stage)
    fake = FakeDocker()
    assert cli.main(["build", "--context", str(c), "--upstream-ref", "x1"], docker=fake) == 2
    assert fake.calls == [] and not work[0].exists()


def test_every_command_has_a_handler_and_the_other_way_round():
    assert set(cli._HANDLERS) == set(cli.COMMANDS)


def test_the_form_does_not_need_the_casts_files_but_does_need_docker_and_the_image(tmp_path):
    path = make_cruise(tmp_path, ctd_present=False)           # a missing input must not stop the form
    assert cli.main(["form", "-c", str(path)], docker=FakeDocker()) == 0
    assert cli.main(["form", "-c", str(path)], docker=NoImageId()) == 2

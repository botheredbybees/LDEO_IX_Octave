import json
from pathlib import Path

from fakes import FakeDocker
from ldeo_ix_octave import runner
from ldeo_ix_octave.config import parse_cruise
from test_jobspec import DOC


def two_cast_cruise(tmp_path):
    import copy
    doc = copy.deepcopy(DOC)
    second = copy.deepcopy(doc["casts"][0])
    second.update({"station": 5, "name": "c5"})
    doc["casts"].append(second)
    return parse_cruise(doc, tmp_path)


def test_each_cast_gets_a_job_and_a_provenance_record(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    fake = FakeDocker()
    code, results = runner.run_cruise(cruise, fake, "img", out=lambda *_: None)
    assert code == 0 and fake.runs == ["c4", "c5"]
    for name in ("c4", "c5"):
        folder = cruise.root / "results" / name
        assert json.loads((folder / "job.json").read_text())["fields"]["cast_name"] == name
        rec = json.loads((folder / "provenance.json").read_text())
        assert rec["exit_code"] == 0 and rec["image"]["id"] == "sha256:feedface"


def test_a_failed_cast_does_not_stop_the_others_and_the_exit_code_is_1(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    fake = FakeDocker(exit_codes={"c4": 1})
    code, results = runner.run_cruise(cruise, fake, "img", out=lambda *_: None)
    assert code == 1 and fake.runs == ["c4", "c5"]
    assert [r.exit_code for r in results] == [1, 0]
    assert json.loads((cruise.root / "results" / "c4" / "provenance.json").read_text())["exit_code"] == 1


def test_only_selected_casts_run_and_from_step_reaches_the_job(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    fake = FakeDocker()
    runner.run_cruise(cruise, fake, "img", stations=[5], from_step=7, out=lambda *_: None)
    assert fake.runs == ["c5"]
    assert json.loads((cruise.root / "results" / "c5" / "job.json").read_text())["from_step"] == 7


class CrashingDocker(FakeDocker):
    """run_cast raises for the casts named, as a vanished docker binary or a killed daemon would."""

    def __init__(self, crash, **kw):
        super().__init__(**kw)
        self.crash = crash

    def run_cast(self, tag, root, results):
        if Path(results).name in self.crash:
            self.runs.append(Path(results).name)
            raise OSError("docker went away")
        return super().run_cast(tag, root, results)


def test_an_exception_from_docker_is_a_failed_cast_not_an_aborted_batch(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    lines = []
    code, results = runner.run_cruise(cruise, CrashingDocker({"c4"}), "img", out=lines.append)
    assert code == 1 and [r.exit_code for r in results] == [1, 0]
    assert any("docker went away" in line for line in lines)
    rec = json.loads((cruise.root / "results" / "c4" / "provenance.json").read_text())
    assert rec["exit_code"] == 1 and "docker went away" in rec["error"]


def test_a_stale_provenance_does_not_survive_a_crashed_run(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    folder = cruise.root / "results" / "c4"
    folder.mkdir(parents=True)
    (folder / "provenance.json").write_text(json.dumps({"exit_code": 0, "stale": True}))

    class Boom(FakeDocker):
        def image_id(self, tag):
            raise RuntimeError("no id")

        def run_cast(self, tag, root, results):
            assert not (Path(results) / "provenance.json").exists()   # gone before the container starts
            raise KeyboardInterrupt

    try:
        runner.run_cast(cruise, cruise.casts[0], Boom(), "img")
    except KeyboardInterrupt:
        pass
    assert not (folder / "provenance.json").exists()


def test_exit_code_and_seconds_are_recorded(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    result = runner.run_cast(cruise, cruise.casts[0], FakeDocker(exit_codes={"c4": 3}), "img")
    assert result.exit_code == 3 and result.seconds >= 0 and result.name == "c4" and result.station == 4
    rec = json.loads((result.results / "provenance.json").read_text())
    assert rec["exit_code"] == 3 and rec["seconds"] == result.seconds


def test_the_summary_names_the_failed_stations(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    lines = []
    runner.run_cruise(cruise, FakeDocker(exit_codes={"c5": 1}), "img", out=lines.append)
    assert "1 of 2 cast(s) processed; failed: 5" in lines[-1]

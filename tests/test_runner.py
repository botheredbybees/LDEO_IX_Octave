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


def test_a_stale_provenance_does_not_survive_a_run_that_is_refused(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    folder = cruise.root / "results" / "c4"
    folder.mkdir(parents=True)
    (folder / "provenance.json").write_text(json.dumps({"exit_code": 0, "stale": True}))

    class NoId(FakeDocker):
        def image_id(self, tag):
            return ""

    fake = NoId()
    result = runner.run_cast(cruise, cruise.casts[0], fake, "img", out=lambda *_: None)
    assert fake.runs == [] and result.exit_code == 1                       # no container was started
    rec = json.loads((folder / "provenance.json").read_text())
    assert "stale" not in rec and rec["error"] == "image img has no id (is Docker running and the image built?)"


def test_an_image_id_lookup_that_raises_is_a_failed_cast_and_no_container_starts(tmp_path):
    cruise = two_cast_cruise(tmp_path)

    class Boom(FakeDocker):
        def image_id(self, tag):
            raise RuntimeError("no id")

    fake = Boom()
    code, results = runner.run_cruise(cruise, fake, "img", out=lambda *_: None)
    assert code == 1 and fake.runs == [] and [r.exit_code for r in results] == [1, 1]


def test_the_container_is_started_by_the_id_that_is_recorded(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    seen = []

    class Spy(FakeDocker):
        def run_cast(self, tag, root, results):
            seen.append(tag)
            return super().run_cast(tag, root, results)

    runner.run_cast(cruise, cruise.casts[0], Spy(), "img:ix15", out=lambda *_: None)
    assert seen == ["sha256:feedface"]
    rec = json.loads((cruise.root / "results" / "c4" / "provenance.json").read_text())
    assert rec["image"] == {"tag": "img:ix15", "id": "sha256:feedface"}


def test_stale_run_files_do_not_describe_a_run_that_wrote_nothing(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    folder = cruise.root / "results" / "c4"
    folder.mkdir(parents=True)
    (folder / "run-info.json").write_text(json.dumps({"octave": "old octave", "upstream_ref": "oldref", "patches": ["old"]}))
    (folder / "set_cast_params.m").write_text("p.old = 1;\n")
    (folder / "run.log").write_text("old log")

    class Silent(FakeDocker):
        def run_cast(self, tag, root, results):
            self.runs.append(Path(results).name)
            return 2

    result = runner.run_cast(cruise, cruise.casts[0], Silent(), "img", out=lambda *_: None)
    rec = json.loads((folder / "provenance.json").read_text())
    assert result.exit_code == 2 and rec["exit_code"] == 2
    assert rec["upstream"]["ref"] == "" and rec["octave"] == "" and rec["patches"] == [] and "set_cast_params" not in rec
    assert not (folder / "run.log").exists()


def _record(cruise, name="c4"):
    return json.loads((cruise.root / "results" / name / "provenance.json").read_text())


def test_a_first_run_has_no_resumed_from(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    runner.run_cast(cruise, cruise.casts[0], FakeDocker(), "img", out=lambda *_: None)
    assert "resumed_from" not in _record(cruise)


def test_a_resume_carries_the_previous_record(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    fake = FakeDocker()
    runner.run_cast(cruise, cruise.casts[0], fake, "img", out=lambda *_: None)
    first = _record(cruise)
    runner.run_cast(cruise, cruise.casts[0], fake, "img", from_step=7, out=lambda *_: None)
    rec = _record(cruise)
    old = rec["resumed_from"]
    assert rec["from_step"] == 7 and old["from_step"] == 1 and old["exit_code"] == 0 and old["resume_depth"] == 0
    assert old["image"] == first["image"] and old["upstream"] == first["upstream"] and old["octave"] == first["octave"]
    assert old["started"] == first["started"] and old["ended"] == first["ended"] and old["inputs"] == first["inputs"]
    assert old["set_cast_params_sha256"] == first["set_cast_params"]["sha256"]
    assert old["set_cast_params_text"] == "p.x = 1;\n" and old["error"] is None
    assert set(old) == {"image", "upstream", "octave", "set_cast_params_sha256", "set_cast_params_text", "started", "ended",
                        "exit_code", "from_step", "inputs", "error", "resume_depth"}


def test_a_resume_with_no_previous_record_says_so(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    runner.run_cast(cruise, cruise.casts[0], FakeDocker(), "img", from_step=7, out=lambda *_: None)
    assert _record(cruise)["resumed_from"] is None


def test_a_resume_with_an_unreadable_previous_record_says_so(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    folder = cruise.root / "results" / "c4"
    folder.mkdir(parents=True)
    (folder / "provenance.json").write_text("{not json")
    runner.run_cast(cruise, cruise.casts[0], FakeDocker(), "img", from_step=7, out=lambda *_: None)
    assert _record(cruise)["resumed_from"] is None


def test_a_resume_of_a_resume_keeps_only_the_last_one_and_counts_the_chain(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    fake = FakeDocker()
    for step in (1, 7, 9):
        runner.run_cast(cruise, cruise.casts[0], fake, "img", from_step=step, out=lambda *_: None)
    rec = _record(cruise)
    assert rec["from_step"] == 9 and rec["resumed_from"]["from_step"] == 7 and rec["resumed_from"]["resume_depth"] == 1
    assert "resumed_from" not in rec["resumed_from"]
    runner.run_cast(cruise, cruise.casts[0], fake, "img", from_step=10, out=lambda *_: None)
    assert _record(cruise)["resumed_from"]["resume_depth"] == 2


def test_an_oserror_before_the_run_is_one_failed_cast_not_an_aborted_batch(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    (cruise.root / "results").mkdir(parents=True)
    (cruise.root / "results" / "c4").write_text("a file where the folder should be")
    lines = []
    fake = FakeDocker()
    code, results = runner.run_cruise(cruise, fake, "img", out=lines.append)
    assert code == 1 and [r.exit_code for r in results] == [1, 0] and fake.runs == ["c5"]
    assert any("could not be run" in line for line in lines)


def test_inputs_are_hashed_before_the_run_and_a_change_during_it_is_recorded(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    (cruise.root / "ladcp").mkdir(parents=True)
    down = cruise.root / "ladcp" / "d.000"
    down.write_bytes(b"before")

    class Rewriter(FakeDocker):
        def run_cast(self, tag, root, results):
            down.write_bytes(b"after")
            (Path(root) / "ladcp" / "u.000").write_bytes(b"appeared")   # a file that appears counts as changed
            return super().run_cast(tag, root, results)

    runner.run_cast(cruise, cruise.casts[0], Rewriter(), "img", out=lambda *_: None)
    rec = _record(cruise)
    import hashlib
    assert rec["inputs"]["ladcp/d.000"] == hashlib.sha256(b"before").hexdigest() and rec["inputs"]["ladcp/u.000"] is None
    assert rec["inputs_changed_during_run"] == ["ladcp/d.000", "ladcp/u.000"]


def test_no_change_gives_an_empty_list(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    runner.run_cast(cruise, cruise.casts[0], FakeDocker(), "img", out=lambda *_: None)
    assert _record(cruise)["inputs_changed_during_run"] == []


def test_ctrl_c_writes_an_interrupted_record_and_stops_the_batch(tmp_path):
    cruise = two_cast_cruise(tmp_path)

    class Stopped(FakeDocker):
        def run_cast(self, tag, root, results):
            self.runs.append(Path(results).name)
            raise KeyboardInterrupt

    fake = Stopped()
    try:
        runner.run_cruise(cruise, fake, "img", out=lambda *_: None)
        raise AssertionError("KeyboardInterrupt was swallowed")
    except KeyboardInterrupt:
        pass
    rec = _record(cruise)
    assert rec["exit_code"] == 130 and rec["error"] == "interrupted" and fake.runs == ["c4"]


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


def _stale_run_files(folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "run-info.json").write_text(json.dumps({"octave": "old octave", "upstream_ref": "oldref", "patches": ["old"]}))
    (folder / "set_cast_params.m").write_text("p.old = 1;\n")


def _assert_nothing_stale(rec):
    assert rec["octave"] == "" and rec["upstream"]["ref"] == "" and rec["patches"] == []
    assert "set_cast_params" not in rec and rec["container_started"] is False


def test_a_malformed_resume_depth_in_the_old_record_is_survived_and_the_record_is_truthful(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    folder = cruise.root / "results" / "c4"
    _stale_run_files(folder)
    (folder / "provenance.json").write_text(json.dumps({"cast": "c4", "exit_code": 0, "image": {"id": "sha256:a"},
                                                        "resumed_from": {"resume_depth": "x"}, "set_cast_params": "junk"}))
    result = runner.run_cast(cruise, cruise.casts[0], FakeDocker(), "img", from_step=7, out=lambda *_: None)
    rec = _record(cruise)
    assert result.exit_code == 0 and rec["resumed_from"]["resume_depth"] == 1 and rec["resumed_from"]["set_cast_params_sha256"] is None


def test_a_failure_before_the_removals_does_not_use_stale_run_files(tmp_path, monkeypatch):
    cruise = two_cast_cruise(tmp_path)
    folder = cruise.root / "results" / "c4"
    _stale_run_files(folder)

    def boom(results):
        raise RuntimeError("cannot read the old record")
    monkeypatch.setattr(runner.provenance, "read_record", boom)
    fake = FakeDocker()
    result = runner.run_cast(cruise, cruise.casts[0], fake, "img", out=lambda *_: None)
    rec = _record(cruise)
    assert result.exit_code == 1 and fake.runs == [] and "cannot read the old record" in rec["error"]
    _assert_nothing_stale(rec)


def test_ctrl_c_while_reading_the_old_record_is_recorded_without_stale_data(tmp_path, monkeypatch):
    cruise = two_cast_cruise(tmp_path)
    folder = cruise.root / "results" / "c4"
    _stale_run_files(folder)
    monkeypatch.setattr(runner.provenance, "read_record", lambda results: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        runner.run_cast(cruise, cruise.casts[0], FakeDocker(), "img", out=lambda *_: None)
        raise AssertionError("not re-raised")
    except KeyboardInterrupt:
        pass
    rec = _record(cruise)
    assert rec["exit_code"] == 130 and rec["error"] == "interrupted"
    _assert_nothing_stale(rec)


def test_an_unlink_that_fails_leaves_the_stale_files_unused(tmp_path, monkeypatch):
    cruise = two_cast_cruise(tmp_path)
    folder = cruise.root / "results" / "c4"
    _stale_run_files(folder)
    (folder / "run.log").mkdir()                              # unlink of a directory raises
    monkeypatch.setattr(runner, "STALE", ("run.log", "run-info.json", "set_cast_params.m", "provenance.json"))
    fake = FakeDocker()
    result = runner.run_cast(cruise, cruise.casts[0], fake, "img", out=lambda *_: None)
    assert result.exit_code == 1 and fake.runs == []
    _assert_nothing_stale(_record(cruise))


def test_when_the_new_record_cannot_be_written_the_old_one_does_not_survive(tmp_path, monkeypatch):
    cruise = two_cast_cruise(tmp_path)
    folder = cruise.root / "results" / "c4"
    folder.mkdir(parents=True)
    (folder / "provenance.json").write_text(json.dumps({"cast": "c4", "exit_code": 0}))
    (folder / "run.log").mkdir()
    monkeypatch.setattr(runner, "STALE", ("run.log", "provenance.json"))   # the removal of the old record never happens
    monkeypatch.setattr(runner.provenance, "write_record", lambda *a: (_ for _ in ()).throw(OSError("read-only")))
    lines = []
    result = runner.run_cast(cruise, cruise.casts[0], FakeDocker(), "img", out=lines.append)
    assert result.exit_code == 1 and not (folder / "provenance.json").exists()
    assert any("could not write provenance.json" in line for line in lines)


def test_a_refused_attempt_does_not_break_the_resume_lineage(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    runner.run_cast(cruise, cruise.casts[0], FakeDocker(), "img", out=lambda *_: None)

    class NoId(FakeDocker):
        def image_id(self, tag):
            return ""

    runner.run_cast(cruise, cruise.casts[0], NoId(), "img", from_step=7, out=lambda *_: None)
    refused = _record(cruise)
    assert refused["container_started"] is False and refused["resumed_from"]["image"]["id"] == "sha256:feedface"
    runner.run_cast(cruise, cruise.casts[0], FakeDocker(), "img", from_step=7, out=lambda *_: None)
    rec = _record(cruise)
    assert rec["container_started"] is True and rec["resumed_from"]["image"]["id"] == "sha256:feedface"
    assert rec["resumed_from"]["from_step"] == 1 and rec["resumed_from"]["exit_code"] == 0


def test_a_refused_first_attempt_leaves_a_gap_that_is_visible(tmp_path):
    cruise = two_cast_cruise(tmp_path)

    class NoId(FakeDocker):
        def image_id(self, tag):
            return ""

    runner.run_cast(cruise, cruise.casts[0], NoId(), "img", from_step=7, out=lambda *_: None)
    runner.run_cast(cruise, cruise.casts[0], FakeDocker(), "img", from_step=7, out=lambda *_: None)
    assert _record(cruise)["resumed_from"] is None


def test_a_record_for_another_cast_is_not_used_as_the_previous_one(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    folder = cruise.root / "results" / "c4"
    folder.mkdir(parents=True)
    (folder / "provenance.json").write_text(json.dumps({"cast": "c9", "exit_code": 0, "image": {"id": "sha256:other"}}))
    runner.run_cast(cruise, cruise.casts[0], FakeDocker(), "img", from_step=7, out=lambda *_: None)
    assert _record(cruise)["resumed_from"] is None


def test_a_docker_client_that_cannot_start_does_not_break_the_resume_lineage(tmp_path):
    import json

    class NoDocker(FakeDocker):
        def run_cast(self, tag, root, results):
            raise FileNotFoundError("docker")

    cruise = two_cast_cruise(tmp_path)
    runner.run_cruise(cruise, FakeDocker(), "img", stations=[4], out=lambda *_: None)
    first_id = json.loads((cruise.root / "results" / "c4" / "provenance.json").read_text())["image"]["id"]
    runner.run_cruise(cruise, NoDocker(), "img", stations=[4], from_step=7, out=lambda *_: None)
    record = json.loads((cruise.root / "results" / "c4" / "provenance.json").read_text())
    assert record["container_started"] is False and "FileNotFoundError" in record["error"]
    runner.run_cruise(cruise, FakeDocker(), "img", stations=[4], from_step=7, out=lambda *_: None)
    record = json.loads((cruise.root / "results" / "c4" / "provenance.json").read_text())
    assert record["resumed_from"]["image"]["id"] == first_id and record["resumed_from"]["from_step"] == 1


def test_a_refused_cast_without_a_run_log_does_not_point_to_one(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    lines = []

    class Refuses(FakeDocker):
        def run_cast(self, tag, root, results):
            return 2                                   # refused: the image wrote nothing

    runner.run_cruise(cruise, Refuses(), "img", stations=[4], out=lines.append)
    failed = [l for l in lines if "FAILED" in l][0]
    assert "see the error message above" in failed and "run.log" not in failed


def _v7(results, *names):
    (results / "V7").mkdir(parents=True, exist_ok=True)
    for n in names:
        (results / "V7" / n).write_text("old")


def test_a_run_from_step_1_removes_the_cast_s_old_profile_files_and_no_one_else_s(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    results = Path(cruise.root) / "results" / "c4"
    _v7(results, "c4.mat", "c4.lad", "c4.bot", "c4.log", "c4.txt", "c4.1.mat", "c40.mat", "other.mat")
    runner.run_cast(cruise, cruise.casts[0], FakeDocker(exit_codes={"c4": 1}), "img")
    assert sorted(p.name for p in (results / "V7").iterdir()) == ["c4.1.mat", "c40.mat", "other.mat"]     # a failed rerun leaves no old profile


def test_a_resume_keeps_the_old_profile_files(tmp_path):
    cruise = two_cast_cruise(tmp_path)
    results = Path(cruise.root) / "results" / "c4"
    _v7(results, "c4.mat", "c4.lad")
    runner.run_cast(cruise, cruise.casts[0], FakeDocker(exit_codes={"c4": 1}), "img", from_step=16)
    assert (results / "V7" / "c4.mat").read_text() == "old" and (results / "V7" / "c4.lad").is_file()

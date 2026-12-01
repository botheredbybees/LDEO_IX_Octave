import os
import subprocess

import pytest

from pathlib import Path

from ldeo_ix_octave import docker
from ldeo_ix_octave.errors import ConfigError


def test_the_run_argv_runs_as_the_user_with_a_read_only_cruise_and_a_writable_data_folder():
    argv = docker.run_argv("docker", "img:ix15", Path("/d/cruise"), Path("/d/cruise/results/c4"), 1000, 1001)
    assert argv[:2] == ["docker", "run"] and "--rm" in argv
    assert argv[argv.index("--user") + 1] == "1000:1001"
    assert "/d/cruise:/cruise:ro" in argv and "/d/cruise/results/c4:/data" in argv
    for var in docker.MOUNT_ENV:
        assert f"{var}=/cruise" in argv
    assert argv[-3:] == ["img:ix15", "ldeo-ix-run", "/data/job.json"]
    assert "HOME=/tmp" in argv


def test_the_form_argv_binds_to_localhost_only():
    argv = docker.form_argv("docker", "img", Path("/d/c"), Path("/d/c/form_work"), 8080, 1000, 1000)
    assert "127.0.0.1:8080:8080" in argv and argv[-1] == "img" and "/d/c/form_work:/data" in argv


def test_available_reports_a_missing_command():
    assert "not found" in docker.Docker(exe="definitely-not-docker-xyz").available()


def test_relative_paths_are_made_absolute_because_docker_rejects_them(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    argv = docker.run_argv("docker", "img", Path("cruise"), Path("cruise/results/c4"), 1, 1)
    assert f"{tmp_path}/cruise:/cruise:ro" in argv and f"{tmp_path}/cruise/results/c4:/data" in argv


@pytest.mark.parametrize("bad", ["/d/my,cruise", "/d/my:cruise"])
def test_a_comma_or_colon_in_a_mounted_path_is_refused_with_a_clear_message(bad):
    with pytest.raises(ConfigError) as err:
        docker.run_argv("docker", "img", Path(bad), Path("/d/r"), 1, 1)
    assert "comma" in str(err.value) and bad in str(err.value)
    with pytest.raises(ConfigError):
        docker.run_argv("docker", "img", Path("/d/c"), Path(bad + "/results"), 1, 1)
    with pytest.raises(ConfigError):
        docker.form_argv("docker", "img", Path("/d/c"), Path(bad), 8080, 1, 1)


def _raise(exc):
    def fake(*a, **k):
        raise exc
    return fake


def test_available_does_not_hang_or_raise_when_the_daemon_is_down(monkeypatch):
    seen = {}

    def fake_run(argv, **kw):
        seen.update(kw)
        raise subprocess.TimeoutExpired(argv, kw["timeout"])
    monkeypatch.setattr(docker.shutil, "which", lambda exe: "/usr/bin/docker")
    monkeypatch.setattr(docker.subprocess, "run", fake_run)
    message = docker.Docker().available()
    assert seen["timeout"] and "not answering" in message


def test_available_reports_an_oserror_from_the_command(monkeypatch):
    monkeypatch.setattr(docker.shutil, "which", lambda exe: "/usr/bin/docker")
    monkeypatch.setattr(docker.subprocess, "run", _raise(PermissionError("denied")))
    assert "not answering" in docker.Docker().available()


@pytest.mark.parametrize("exc", [FileNotFoundError("x"), PermissionError("x"), subprocess.TimeoutExpired("docker", 1)])
def test_image_queries_never_raise(monkeypatch, exc):
    monkeypatch.setattr(docker.subprocess, "run", _raise(exc))
    d = docker.Docker(exe="docker")
    assert d.has_image("t") is False and d.image_id("t") == "" and d.image_labels("t") == {}


def test_image_queries_with_a_missing_binary():
    d = docker.Docker(exe="definitely-not-docker-xyz")
    assert d.has_image("t") is False and d.image_id("t") == "" and d.image_labels("t") == {}


def test_run_cast_uses_the_calling_user(monkeypatch, tmp_path):
    d = docker.Docker()
    got = []
    monkeypatch.setattr(d, "call", lambda argv: got.append(argv) or 0)
    assert d.run_cast("img", tmp_path, tmp_path / "results" / "c4") == 0
    assert got[0][got[0].index("--user") + 1] == f"{os.getuid()}:{os.getgid()}"


def test_the_container_has_an_init_and_a_name_so_it_can_be_stopped():
    argv = docker.run_argv("docker", "img", Path("/d/c"), Path("/d/c/r"), 1, 1, name="ldeo-ix-c4-ab12cd34")
    assert "--init" in argv and argv[argv.index("--name") + 1] == "ldeo-ix-c4-ab12cd34"
    assert "--name" not in docker.run_argv("docker", "img", Path("/d/c"), Path("/d/c/r"), 1, 1)
    assert "--init" in docker.run_argv("docker", "img", Path("/d/c"), Path("/d/c/r"), 1, 1)
    form = docker.form_argv("docker", "img", Path("/d/c"), Path("/d/c/w"), 8080, 1, 1, name="n")
    assert "--init" in form and form[form.index("--name") + 1] == "n" and form[-1] == "img"


def test_run_cast_names_the_container_and_kills_it_on_ctrl_c(monkeypatch, tmp_path):
    ran, killed = [], []

    def fake_call(argv):
        ran.append(argv)
        raise KeyboardInterrupt

    def fake_run(argv, **kw):
        killed.append((argv, kw))
        return subprocess.CompletedProcess(argv, 0, "", "")
    monkeypatch.setattr(docker.subprocess, "call", fake_call)
    monkeypatch.setattr(docker.subprocess, "run", fake_run)
    with pytest.raises(KeyboardInterrupt):
        docker.Docker().run_cast("img", tmp_path, tmp_path / "results" / "c4")
    name = ran[0][ran[0].index("--name") + 1]
    assert name.startswith("ldeo-ix-c4-") and len(name) == len("ldeo-ix-c4-") + 8
    assert len(killed) == 1 and killed[0][0] == ["docker", "kill", name] and killed[0][1]["timeout"] == 20


def test_a_failing_kill_does_not_hide_the_interrupt(monkeypatch, tmp_path):
    monkeypatch.setattr(docker.subprocess, "call", _raise(KeyboardInterrupt()))
    monkeypatch.setattr(docker.subprocess, "run", _raise(subprocess.TimeoutExpired("docker", 20)))
    with pytest.raises(KeyboardInterrupt):
        docker.Docker().run_cast("img", tmp_path, tmp_path / "results" / "c4")


def test_a_normal_run_does_not_kill(monkeypatch, tmp_path):
    killed = []
    monkeypatch.setattr(docker.subprocess, "call", lambda argv: 3)
    monkeypatch.setattr(docker.subprocess, "run", lambda *a, **k: killed.append(a))
    assert docker.Docker().run_cast("img", tmp_path, tmp_path / "results" / "c4") == 3 and killed == []


def test_check_mount_path_is_public_and_returns_the_absolute_path(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert docker.check_mount_path("x/y") == f"{tmp_path}/x/y"
    for bad in ("/a:b", "/a,b"):
        with pytest.raises(ConfigError):
            docker.check_mount_path(bad)


def test_a_bad_path_starts_nothing_and_kills_nothing(monkeypatch, tmp_path):
    killed = []
    monkeypatch.setattr(docker.subprocess, "run", lambda *a, **k: killed.append(a))
    monkeypatch.setattr(docker.subprocess, "call", lambda argv: killed.append(argv))
    with pytest.raises(ConfigError):
        docker.Docker().run_cast("img", tmp_path / "a,b", tmp_path / "a,b" / "results" / "c4")
    assert killed == []


def test_run_form_names_the_container_binds_localhost_and_kills_it_on_ctrl_c(monkeypatch, tmp_path):
    ran, killed = [], []

    def fake_call(argv):
        ran.append(argv)
        raise KeyboardInterrupt

    def fake_run(argv, **kw):
        killed.append((argv, kw))
        return subprocess.CompletedProcess(argv, 0, "", "")
    monkeypatch.setattr(docker.subprocess, "call", fake_call)
    monkeypatch.setattr(docker.subprocess, "run", fake_run)
    with pytest.raises(KeyboardInterrupt):
        docker.Docker().run_form("img", tmp_path, tmp_path / "form_work", 8099)
    argv = ran[0]
    name = argv[argv.index("--name") + 1]
    assert name.startswith("ldeo-ix-form-") and len(name) == len("ldeo-ix-form-") + 8
    assert "127.0.0.1:8099:8080" in argv and argv[-1] == "img"
    assert killed[0][0] == ["docker", "kill", name]


def test_run_form_kills_on_a_termination_signal_and_not_on_a_normal_stop(monkeypatch, tmp_path):
    killed = []
    monkeypatch.setattr(docker.subprocess, "run", lambda argv, **kw: killed.append(argv))
    monkeypatch.setattr(docker.subprocess, "call", lambda argv: 0)
    assert docker.Docker().run_form("img", tmp_path, tmp_path / "w", 8080) == 0 and killed == []
    monkeypatch.setattr(docker.subprocess, "call", _raise(SystemExit(143)))
    with pytest.raises(SystemExit):
        docker.Docker().run_form("img", tmp_path, tmp_path / "w", 8080)
    assert len(killed) == 1 and killed[0][:2] == ["docker", "kill"]


def test_run_form_with_a_bad_path_starts_nothing(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(docker.subprocess, "call", lambda argv: seen.append(argv))
    monkeypatch.setattr(docker.subprocess, "run", lambda *a, **k: seen.append(a))
    with pytest.raises(ConfigError):
        docker.Docker().run_form("img", tmp_path, tmp_path / "a:b", 8080)
    assert seen == []


def test_the_run_timeout_is_forwarded_only_when_it_is_set_on_the_host(monkeypatch):
    monkeypatch.delenv("LDEO_IX_RUN_TIMEOUT", raising=False)
    assert not any(a.startswith("LDEO_IX_RUN_TIMEOUT") for a in docker.run_argv("docker", "img", Path("/d/c"), Path("/d/c/r"), 1, 1))
    monkeypatch.setenv("LDEO_IX_RUN_TIMEOUT", "")
    assert not any(a.startswith("LDEO_IX_RUN_TIMEOUT") for a in docker.run_argv("docker", "img", Path("/d/c"), Path("/d/c/r"), 1, 1))
    monkeypatch.setenv("LDEO_IX_RUN_TIMEOUT", "600")
    argv = docker.run_argv("docker", "img", Path("/d/c"), Path("/d/c/r"), 1, 1)
    assert argv[argv.index("LDEO_IX_RUN_TIMEOUT=600") - 1] == "-e"
    assert argv[-3:] == ["img", "ldeo-ix-run", "/data/job.json"]

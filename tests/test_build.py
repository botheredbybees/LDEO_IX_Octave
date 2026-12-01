import re
from pathlib import Path

import pytest

from ldeo_ix_octave import build
from ldeo_ix_octave.errors import BuildError


def ctx(tmp_path, image_yaml=None):
    c = tmp_path / "ctx"
    (c / "ldeo_ix").mkdir(parents=True)
    (c / "Dockerfile").write_text("FROM x\n")
    (c / "image.yaml").write_text(image_yaml or "series: ix15\nupstream:\n  repo: https://example/ldeo\n  ref: abc123\n")
    return c


def test_settings_come_from_image_yaml(tmp_path):
    s = build.load_image_settings(ctx(tmp_path))
    assert (s.series, s.repo, s.ref, s.tag) == ("ix15", "https://example/ldeo", "abc123", "ldeo-ix-octave:ix15")


def test_a_bad_image_yaml_is_refused(tmp_path):
    with pytest.raises(BuildError):
        build.load_image_settings(ctx(tmp_path, "series: ix15\n"))


def test_the_build_argv_passes_the_upstream_as_build_args(tmp_path):
    c = ctx(tmp_path)
    s = build.load_image_settings(c)
    argv = build.build_argv("docker", c, s.tag, s)
    assert argv[:2] == ["docker", "build"] and argv[argv.index("-t") + 1] == "ldeo-ix-octave:ix15"
    assert "LDEO_IX_UPSTREAM_REF=abc123" in argv and "LDEO_IX_SERIES=ix15" in argv and argv[-1] == str(c)


def test_find_context_refuses_a_folder_that_is_not_the_repository(tmp_path):
    with pytest.raises(BuildError, match="clone"):
        build.find_context(tmp_path)
    assert build.find_context(ctx(tmp_path)) == tmp_path / "ctx"


def test_the_repository_itself_is_a_valid_context():
    assert (build.find_context() / "Dockerfile").is_file()


# stage_context: the copy leaves out the big folders, swaps ldeo_ix/ for patched upstream, and refuses what does not apply
import hashlib
import subprocess


def _h(data):
    return hashlib.sha256(data).hexdigest()


def staging_ctx(tmp_path):
    c = ctx(tmp_path)
    (c / "ldeo_ix" / "mine.m").write_text("local copy")
    for junk in ("nuyina_data", "test_data", ".venv312", "results", ".git", ".superpowers"):
        (c / junk).mkdir()
        (c / junk / "big.bin").write_text("x")
    (c / "src").mkdir()
    (c / "src" / "keep.py").write_text("keep")
    (c / "patches" / "ix15" / "files").mkdir(parents=True)
    (c / "patches" / "ix15" / "files" / "a.m").write_bytes(b"patched")
    (c / "patches" / "ix15" / "series").write_text(f"replace\ta.m\t{_h(b'upstream')}\t{_h(b'patched')}\n")
    return c


def fake_git(content=b"upstream", fail=None):
    calls = []

    def run(argv, **kw):
        calls.append(argv)
        if fail and fail in argv:
            return subprocess.CompletedProcess(argv, 128, "", "fatal: no such ref")
        if "rev-parse" in argv:
            return subprocess.CompletedProcess(argv, 0, "a" * 40 + "\n", "")
        if "clone" in argv:
            dest = Path(argv[-1])
            (dest / ".git" / "objects").mkdir(parents=True)
            (dest / "a.m").write_bytes(content)
        return subprocess.CompletedProcess(argv, 0, "", "")
    run.calls = calls
    return run


def test_stage_context_copies_without_the_big_folders_and_patches_upstream(tmp_path):
    c = staging_ctx(tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    s = build.load_image_settings(c)
    staged, _ = build.stage_context(c, s, work, runner=fake_git())
    assert (staged / "ldeo_ix" / "a.m").read_bytes() == b"patched"
    assert not (staged / "ldeo_ix" / "mine.m").exists() and not (staged / "ldeo_ix" / ".git").exists()
    assert (staged / "src" / "keep.py").read_text() == "keep" and (staged / "Dockerfile").is_file()
    for junk in ("nuyina_data", "test_data", ".venv312", "results", ".git", ".superpowers"):
        assert not (staged / junk).exists(), junk
    assert not (work / "upstream").exists()                   # moved into the staged context, nothing left behind
    assert (c / "ldeo_ix" / "mine.m").read_text() == "local copy"   # the source clone is untouched


def test_stage_context_refuses_when_the_patches_do_not_apply(tmp_path):
    c = staging_ctx(tmp_path)
    s = build.load_image_settings(c)
    with pytest.raises(BuildError, match="do not apply"):
        build.stage_context(c, s, tmp_path, runner=fake_git(content=b"older upstream"))


def test_stage_context_refuses_when_the_ref_cannot_be_fetched(tmp_path):
    c = staging_ctx(tmp_path)
    s = build.load_image_settings(c)
    with pytest.raises(BuildError, match="could not fetch"):
        build.stage_context(c, s, tmp_path, runner=fake_git(fail="abc123"))


def test_stage_context_refuses_a_series_with_no_patches(tmp_path):
    c = staging_ctx(tmp_path)
    s = build.ImageSettings("ix99", "https://example/ldeo", "abc123")
    with pytest.raises(BuildError, match="no patch series"):
        build.stage_context(c, s, tmp_path, runner=fake_git())


@pytest.mark.parametrize("series,repo,ref", [("../x", "r", "a"), ("ix15", "-oupload-pack=x", "a"), ("ix15", "r", "--help"), ("ix15", "r", "a b"), ("ix15", "r", "")])
def test_settings_that_could_act_as_options_or_paths_are_refused(series, repo, ref):
    with pytest.raises(BuildError):
        build.ImageSettings(series, repo, ref)


class FakeDocker:
    exe = "docker"

    def __init__(self, problem=None):
        self.problem, self.calls = problem, []

    def available(self):
        return self.problem

    def call(self, argv):
        self.calls.append(argv)
        return 0


def test_cli_build_calls_docker_build_and_reports_a_missing_docker(tmp_path, capsys):
    from ldeo_ix_octave import cli
    c = ctx(tmp_path)
    fake = FakeDocker()
    assert cli.main(["build", "--context", str(c), "--tag", "t:1"], docker=fake) == 0
    assert fake.calls[0][:4] == ["docker", "build", "-t", "t:1"] and fake.calls[0][-1] == str(c)
    down = FakeDocker("the 'docker' command was not found; install Docker")
    assert cli.main(["build", "--context", str(c)], docker=down) == 2 and not down.calls
    assert "install Docker" in capsys.readouterr().err
    assert cli.main(["build", "--context", str(tmp_path)], docker=fake) == 2


def test_the_dockerfile_defaults_match_image_yaml():
    # `ldeo-ix build` always passes build args, but a bare `docker build .` must label the image truthfully too
    repo = build.find_context()
    text = (repo / "Dockerfile").read_text(encoding="utf-8")
    defaults = {k: v for k, v in re.findall(r"^ARG (LDEO_IX_[A-Z_]+)=(\S+)$", text, re.M)
                if k in ("LDEO_IX_UPSTREAM_REPO", "LDEO_IX_UPSTREAM_REF", "LDEO_IX_SERIES")}
    s = build.load_image_settings(repo)
    assert defaults == {"LDEO_IX_UPSTREAM_REPO": s.repo, "LDEO_IX_UPSTREAM_REF": s.ref, "LDEO_IX_SERIES": s.series}


def test_a_missing_git_is_a_build_error_not_a_traceback(tmp_path):
    c = ctx(tmp_path)
    (c / "patches" / "ix15").mkdir(parents=True)
    (c / "patches" / "ix15" / "series").write_text("")

    def no_git(*a, **k):
        raise FileNotFoundError(2, "No such file or directory")

    with pytest.raises(BuildError, match="git"):
        build.stage_context(c, build.load_image_settings(c), tmp_path / "work", runner=no_git)


# the image says whether its ldeo_ix/ is what upstream plus the series gives
def series_with_tree(c, text=b"mine"):
    (c / "ldeo_ix" / "mine.m").write_bytes(text)
    (c / "patches" / "ix15").mkdir(parents=True, exist_ok=True)
    (c / "patches" / "ix15" / "tree.sha256").write_text(build.stage.tree_sha256(c / "ldeo_ix") + "\n")


def test_a_plain_build_passes_the_tree_hash_and_whether_it_matches_the_series(tmp_path):
    from ldeo_ix_octave import __version__
    c = ctx(tmp_path)
    series_with_tree(c)
    s = build.load_image_settings(c)
    got, matches = build.tree_state(c, s)
    assert matches == "yes" and got == build.stage.tree_sha256(c / "ldeo_ix")
    argv = build.build_argv("docker", c, s.tag, s, got, matches)
    assert f"LDEO_IX_TREE_SHA256={got}" in argv and "LDEO_IX_TREE_MATCHES_SERIES=yes" in argv
    assert f"LDEO_IX_PACKAGE_VERSION={__version__}" in argv
    (c / "ldeo_ix" / "mine.m").write_bytes(b"edited")
    assert build.tree_state(c, s)[1] == "no"
    (c / "patches" / "ix15" / "tree.sha256").unlink()
    assert build.tree_state(c, s)[1] == "unknown"


def test_cli_build_warns_on_stderr_when_ldeo_ix_differs_from_the_series(tmp_path, capsys):
    from ldeo_ix_octave import cli
    c = ctx(tmp_path)
    series_with_tree(c)
    fake = FakeDocker()
    assert cli.main(["build", "--context", str(c)], docker=fake) == 0
    assert "WARNING" not in capsys.readouterr().err and "LDEO_IX_TREE_MATCHES_SERIES=yes" in fake.calls[0]
    (c / "ldeo_ix" / "mine.m").write_bytes(b"edited")
    assert cli.main(["build", "--context", str(c)], docker=fake) == 0
    err = capsys.readouterr().err
    assert "WARNING: ldeo_ix/ differs from series ix15: the provenance of casts processed with this image will say modified" in err
    assert "LDEO_IX_TREE_MATCHES_SERIES=no" in fake.calls[1]


def test_a_staged_build_records_the_resolved_commit_and_says_the_series_was_applied(tmp_path, monkeypatch):
    from ldeo_ix_octave import cli
    c = ctx(tmp_path)
    seen = {}

    def fake_stage(context, settings, work, runner=None):
        seen["ref"] = settings.ref
        staged = Path(work) / "context"
        (staged / "ldeo_ix").mkdir(parents=True)
        (staged / "ldeo_ix" / "a.m").write_bytes(b"patched")
        return staged, "f" * 40

    monkeypatch.setattr(build, "stage_context", fake_stage)
    fake = FakeDocker()
    assert cli.main(["build", "--context", str(c), "--upstream-ref", "v9"], docker=fake) == 0
    argv = fake.calls[0]
    assert seen["ref"] == "v9" and f"LDEO_IX_UPSTREAM_REF={'f' * 40}" in argv
    assert "LDEO_IX_TREE_MATCHES_SERIES=yes" in argv
    assert any(a.startswith("LDEO_IX_TREE_SHA256=") and len(a) == len("LDEO_IX_TREE_SHA256=") + 64 for a in argv)


def test_stage_context_returns_the_resolved_commit_of_the_ref(tmp_path):
    c = staging_ctx(tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    commit = "0123456789abcdef0123456789abcdef01234567"
    base = fake_git()

    def run(argv, **kw):
        if "rev-parse" in argv:
            assert "HEAD" in argv and argv[argv.index("-C") + 1].endswith("upstream")
            return subprocess.CompletedProcess(argv, 0, commit + "\n", "")
        return base(argv, **kw)

    staged, resolved = build.stage_context(c, build.load_image_settings(c), work, runner=run)
    assert resolved == commit and (staged / "ldeo_ix" / "a.m").read_bytes() == b"patched"


def test_an_unresolvable_ref_is_a_build_error(tmp_path):
    c = staging_ctx(tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    base = fake_git()

    def run(argv, **kw):
        return subprocess.CompletedProcess(argv, 0, "not a hash\n", "") if "rev-parse" in argv else base(argv, **kw)

    with pytest.raises(BuildError, match="resolve"):
        build.stage_context(c, build.load_image_settings(c), work, runner=run)


def test_the_dockerfile_has_the_tree_and_package_version_args_labels_and_env():
    text = (build.find_context() / "Dockerfile").read_text(encoding="utf-8")
    for arg, default in (("LDEO_IX_TREE_SHA256", ""), ("LDEO_IX_TREE_MATCHES_SERIES", "unknown"), ("LDEO_IX_PACKAGE_VERSION", "unknown")):
        assert re.search(rf"^ARG {arg}={default}$", text, re.M), arg
        assert f"{arg}=${{{arg}}}" in text, arg
    for label in ("ldeo-ix.tree.sha256", "ldeo-ix.tree.matches-series", "ldeo-ix.package.version"):
        assert f"{label}=" in text, label

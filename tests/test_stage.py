import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

from ldeo_ix_octave import stage
from ldeo_ix_octave.errors import BuildError


def h(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make(tmp_path, base=b"old\n"):
    up, series = tmp_path / "up", tmp_path / "series"
    (up / "sub").mkdir(parents=True)
    (up / "sub" / "a.m").write_bytes(base)
    (up / "gone.txt").write_bytes(b"bye")
    (series / "files" / "sub").mkdir(parents=True)
    (series / "files" / "sub" / "a.m").write_bytes(b"new\r\n")
    (series / "files" / "added.m").write_bytes(b"fresh")
    (series / "series").write_text("\n".join([
        f"replace\tsub/a.m\t{h(b'old' + chr(10).encode())}\t{h(b'new' + chr(13).encode() + chr(10).encode())}",
        f"add\tadded.m\t-\t{h(b'fresh')}",
        f"delete\tgone.txt\t{h(b'bye')}\t-",
    ]) + "\n")
    return up, series


def test_the_series_turns_upstream_into_the_patched_tree_byte_for_byte(tmp_path):
    up, series = make(tmp_path)
    lines = stage.apply_series(up, series)
    assert (up / "sub" / "a.m").read_bytes() == b"new\r\n" and (up / "added.m").read_bytes() == b"fresh"
    assert not (up / "gone.txt").exists() and len(lines) == 3


def test_a_ref_whose_file_differs_is_refused_and_nothing_is_changed(tmp_path):
    up, series = make(tmp_path, base=b"a different upstream\n")
    with pytest.raises(BuildError, match="sub/a.m"):
        stage.apply_series(up, series)
    assert (up / "sub" / "a.m").read_bytes() == b"a different upstream\n" and (up / "gone.txt").exists()


def test_a_missing_upstream_file_is_refused(tmp_path):
    up, series = make(tmp_path)
    (up / "gone.txt").unlink()
    with pytest.raises(BuildError, match="gone.txt"):
        stage.apply_series(up, series)


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_a_bad_replacement_file_is_refused_before_anything_is_changed(tmp_path):
    up, series = make(tmp_path)
    (series / "files" / "added.m").write_bytes(b"tampered")  # the 2nd step's hash no longer matches
    before = snapshot(up)
    with pytest.raises(BuildError, match="added.m"):
        stage.apply_series(up, series)
    assert snapshot(up) == before


def test_a_missing_replacement_file_is_refused_before_anything_is_changed(tmp_path):
    up, series = make(tmp_path)
    (series / "files" / "added.m").unlink()
    before = snapshot(up)
    with pytest.raises(BuildError, match="added.m"):
        stage.apply_series(up, series)
    assert snapshot(up) == before


@pytest.mark.parametrize("rel", ["../escape.m", "/etc/passwd", "sub/../../x.m", "./a.m", "a\\b.m", "sub//a.m"])
def test_an_unsafe_path_is_refused(tmp_path, rel):
    up, series = make(tmp_path)
    (series / "series").write_text(f"add\t{rel}\t-\t{h(b'fresh')}\n")
    with pytest.raises(BuildError, match="unsafe path"):
        stage.apply_series(up, series)
    assert not (tmp_path / "escape.m").exists()


@pytest.mark.parametrize("line", [
    "replace\tsub/a.m\tonly-three",
    "replace\tsub/a.m\ta\tb\tc",
    "rename\tsub/a.m\t-\t-",
    "add\tx.m\tnot-a-hash\tnor-this",
    "delete\tgone.txt\t-\t-",
    "add\tx.m\t-\t-",
    "\tsub/a.m\t-\t-",
])
def test_a_malformed_series_line_is_a_build_error(tmp_path, line):
    up, series = make(tmp_path)
    (series / "series").write_text(line + "\n")
    with pytest.raises(BuildError):
        stage.apply_series(up, series)


def test_the_same_path_twice_is_refused(tmp_path):
    up, series = make(tmp_path)
    text = (series / "series").read_text()
    (series / "series").write_text(text + text.splitlines()[0] + "\n")
    with pytest.raises(BuildError, match="more than once"):
        stage.apply_series(up, series)


def test_a_replaced_file_keeps_its_executable_bit_and_an_added_one_gets_the_series_files_mode(tmp_path):
    up, series = make(tmp_path)
    (up / "sub" / "a.m").chmod(0o755)
    (series / "files" / "added.m").chmod(0o755)
    stage.apply_series(up, series)
    assert (up / "sub" / "a.m").stat().st_mode & 0o777 == 0o755
    assert (up / "added.m").stat().st_mode & 0o111


def test_a_missing_series_file_or_upstream_folder_is_a_build_error(tmp_path):
    with pytest.raises(BuildError):
        stage.apply_series(tmp_path / "nope", tmp_path)
    (tmp_path / "up").mkdir()
    with pytest.raises(BuildError):
        stage.apply_series(tmp_path / "up", tmp_path / "no_series")


def test_a_replace_whose_target_is_a_symlink_to_outside_is_refused_and_the_outside_file_is_untouched(tmp_path):
    up, series = make(tmp_path)
    outside = tmp_path / "outside.m"
    outside.write_bytes(b"old\n")  # same bytes as the base, so only the symlink guard can stop it
    (up / "sub" / "a.m").unlink()
    (up / "sub" / "a.m").symlink_to(outside)
    before = snapshot(up)
    with pytest.raises(BuildError, match="sub/a.m.*symbolic link"):
        stage.apply_series(up, series)
    assert outside.read_bytes() == b"old\n" and snapshot(up) == before and (up / "sub" / "a.m").is_symlink()


def test_an_add_under_a_symlinked_folder_pointing_outside_is_refused_and_nothing_is_written_outside(tmp_path):
    up, series = make(tmp_path)
    outside = tmp_path / "outside_dir"
    outside.mkdir()
    (up / "link").symlink_to(outside, target_is_directory=True)
    (series / "files" / "link").mkdir()
    (series / "files" / "link" / "x.m").write_bytes(b"fresh")
    (series / "series").write_text(f"add\tlink/x.m\t-\t{h(b'fresh')}\nadd\tlink/deeper/y.m\t-\t{h(b'fresh')}\n")
    (series / "files" / "link" / "deeper").mkdir()
    (series / "files" / "link" / "deeper" / "y.m").write_bytes(b"fresh")
    with pytest.raises(BuildError, match="link/x.m.*leaves the upstream folder"):
        stage.apply_series(up, series)
    assert list(outside.iterdir()) == []


def test_a_replacement_source_that_is_a_symlink_is_refused_and_nothing_is_changed(tmp_path):
    up, series = make(tmp_path)
    real = tmp_path / "elsewhere.m"
    real.write_bytes(b"fresh")  # right bytes and right hash: only the symlink guard can stop it
    (series / "files" / "added.m").unlink()
    (series / "files" / "added.m").symlink_to(real)
    before = snapshot(up)
    with pytest.raises(BuildError, match="added.m.*replacement file is missing"):
        stage.apply_series(up, series)
    assert snapshot(up) == before


def _load_make_patches():
    import importlib.util
    path = Path(__file__).resolve().parents[1] / "scripts" / "make_patches.py"
    spec = importlib.util.spec_from_file_location("make_patches", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_make_patches_then_apply_series_rebuilds_mine_byte_for_byte_and_is_deterministic(tmp_path):
    make_patches = _load_make_patches()
    up, mine, out = tmp_path / "up", tmp_path / "mine", tmp_path / "out"
    (up / "sub").mkdir(parents=True)
    (mine / "sub").mkdir(parents=True)
    (up / ".git").mkdir()
    (up / ".git" / "HEAD").write_bytes(b"ref")  # must be ignored
    files_up = {
        "same.m": b"unchanged\r\n",
        "sub/crlf.m": b"a\nb\n",
        "sub/latin.m": b"caf\xe9 old\n",
        "only_upstream.txt": b"bye\n",
    }
    files_mine = {
        "same.m": b"unchanged\r\n",
        "sub/crlf.m": b"a\r\nb\r\nc\r\n",
        "sub/latin.m": b"caf\xe9 new\n",
        "only_mine.m": b"hello\n",
    }
    for root, files in ((up, files_up), (mine, files_mine)):
        for rel, data in files.items():
            (root / rel).write_bytes(data)
    make_patches.main(str(up), "t", mine=mine, out=out)
    ops = {line.split("\t")[1]: line.split("\t")[0] for line in (out / "t" / "series").read_text().splitlines()}
    assert ops == {"sub/crlf.m": "replace", "sub/latin.m": "replace", "only_mine.m": "add", "only_upstream.txt": "delete"}
    first = snapshot(out)
    make_patches.main(str(up), "t", mine=mine, out=out)
    assert snapshot(out) == first

    copy = tmp_path / "copy"
    shutil.copytree(up, copy, ignore=shutil.ignore_patterns(".git"))
    stage.apply_series(copy, out / "t")
    assert snapshot(copy) == snapshot(mine) == files_mine


def test_make_patches_refuses_an_empty_upstream_and_leaves_the_old_series_alone(tmp_path):
    make_patches = _load_make_patches()
    (tmp_path / "up").mkdir()
    (tmp_path / "mine").mkdir()
    (tmp_path / "mine" / "a.m").write_bytes(b"x")
    (tmp_path / "out" / "t").mkdir(parents=True)
    (tmp_path / "out" / "t" / "series").write_text("keep\n")
    with pytest.raises(SystemExit):
        make_patches.main(str(tmp_path / "up"), "t", mine=tmp_path / "mine", out=tmp_path / "out")
    assert (tmp_path / "out" / "t" / "series").read_text() == "keep\n"


def test_make_patches_warns_when_only_the_executable_bit_differs_even_if_bytes_differ(tmp_path, capsys):
    make_patches = _load_make_patches()
    up, mine = tmp_path / "up", tmp_path / "mine"
    up.mkdir()
    mine.mkdir()
    (up / "run.m").write_bytes(b"old")
    (mine / "run.m").write_bytes(b"new")
    (mine / "run.m").chmod(0o755)
    make_patches.main(str(up), "t", mine=mine, out=tmp_path / "out")
    assert "run.m" in capsys.readouterr().err


@pytest.mark.network
def test_upstream_ix15_plus_the_series_equals_ldeo_ix(tmp_path):
    repo = Path(__file__).resolve().parents[1]
    up = tmp_path / "up"
    subprocess.run(["git", "clone", "--quiet", "https://github.com/athurnherr/LDEO_IX", str(up)], check=True)
    subprocess.run(["git", "-C", str(up), "checkout", "--quiet", "ecfda32c8760d017cb17803db884d62f965c07ac"], check=True)
    subprocess.run(["rm", "-rf", str(up / ".git")], check=True)
    stage.apply_series(up, repo / "patches" / "ix15")
    done = subprocess.run(["diff", "-r", str(up), str(repo / "ldeo_ix")], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[:2000]
    assert (repo / "patches" / "ix15" / "tree.sha256").read_text().strip() == stage.tree_sha256(up)


def test_tree_sha256_is_the_hash_of_sorted_path_and_file_hash_lines(tmp_path):
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "z.m").write_bytes(b"zz\r\n")
    (tmp_path / "a.m").write_bytes(b"a")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "HEAD").write_bytes(b"ignored")
    want = hashlib.sha256((f"a.m {h(b'a')}\n" f"b/z.m {h(b'zz' + bytes([13, 10]))}\n").encode()).hexdigest()
    assert stage.tree_sha256(tmp_path) == want
    (tmp_path / "a.m").write_bytes(b"a\n")          # byte exact: a changed line ending changes the hash
    assert stage.tree_sha256(tmp_path) != want


def test_a_ds_store_file_does_not_change_the_tree_hash(tmp_path):
    (tmp_path / "a.m").write_text("x")
    before = stage.tree_sha256(tmp_path)
    (tmp_path / ".DS_Store").write_bytes(b"finder")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / ".DS_Store").write_bytes(b"finder")
    assert stage.tree_sha256(tmp_path) == before

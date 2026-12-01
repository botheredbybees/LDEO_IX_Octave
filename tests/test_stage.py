import hashlib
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

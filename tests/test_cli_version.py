import yaml

from fakes import FakeDocker
from ldeo_ix_octave import __version__, build, cli
from ldeo_ix_octave.docker import DEFAULT_TAG


def test_version_prints_the_package_version(capsys):
    assert cli.main(["version"], docker=FakeDocker(available="the 'docker' command was not found")) == 0
    assert __version__ in capsys.readouterr().out


def test_an_unknown_command_exits_2(capsys):
    assert cli.main(["nonsense"]) == 2


def test_version_says_so_when_the_image_was_built_by_another_package_version(capsys):
    assert cli.main(["version"], docker=FakeDocker(package_version=__version__)) == 0
    assert "image was built by" not in capsys.readouterr().out
    assert cli.main(["version"], docker=FakeDocker(package_version="0.0.9")) == 0
    out = capsys.readouterr().out
    assert f"image was built by version 0.0.9, this is {__version__}: rebuild with ldeo-ix build" in out


def test_version_says_nothing_about_a_package_version_for_an_image_without_the_label(capsys):
    class Old(FakeDocker):
        def image_labels(self, tag):
            return {"ldeo-ix.upstream.ref": "ecfda32", "ldeo-ix.series": "ix15"}

    assert cli.main(["version"], docker=Old()) == 0
    assert "image was built by" not in capsys.readouterr().out


def _clone(tmp_path, series="ix99"):
    c = tmp_path / "clone"
    (c / "ldeo_ix").mkdir(parents=True)
    (c / "Dockerfile").write_text("FROM x\n")
    (c / "image.yaml").write_text(f"series: {series}\nupstream:\n  repo: https://example/ldeo\n  ref: abc123\n")
    return c


def test_the_default_tag_comes_from_image_yaml_when_the_clone_is_found(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "find_context", lambda explicit=None: _clone(tmp_path))
    fake = FakeDocker()
    assert cli.main(["version"], docker=fake) == 0
    assert fake.tags_asked == ["ldeo-ix-octave:ix99"]


def test_the_default_tag_is_the_built_in_one_when_there_is_no_clone_or_it_is_unreadable(tmp_path, monkeypatch):
    def no_clone(explicit=None):
        raise build.BuildError("no clone")

    monkeypatch.setattr(build, "find_context", no_clone)
    fake = FakeDocker()
    assert cli.main(["version"], docker=fake) == 0
    assert fake.tags_asked == [DEFAULT_TAG]
    bad = _clone(tmp_path)
    (bad / "image.yaml").write_text("nonsense: 1\n")
    monkeypatch.setattr(build, "find_context", lambda explicit=None: bad)
    fake = FakeDocker()
    assert cli.main(["version"], docker=fake) == 0
    assert fake.tags_asked == [DEFAULT_TAG]


def test_version_reads_the_image_tag_from_the_cruise_file_when_given(tmp_path, monkeypatch):
    cruise = tmp_path / "cruise.yaml"
    cruise.write_text(yaml.safe_dump({
        "cruise": "X", "root": ".", "image": "my/image:7",
        "defaults": {"ctd": {"header_lines": 0, "fields_per_line": 4, "time_field": 1, "pressure_field": 2, "temperature_field": 3, "salinity_field": 4},
                     "nav": {"header_lines": 0, "fields_per_line": 3, "time_field": 1, "lat_field": 2, "lon_field": 3}},
        "casts": [{"station": 1, "name": "c1", "ladcp": {"down": "a.000"}, "ctd": {"cnv": "c.cnv"}, "nav": "n.txt",
                   "time": {"start": "2026-06-17T01:10:00Z", "end": "2026-06-17T01:55:00Z"}, "position": {"lat": -60, "lon": 140}}]}))
    fake = FakeDocker()
    assert cli.main(["version", "-c", str(cruise)], docker=fake) == 0
    assert fake.tags_asked == ["my/image:7"]
    # a cruise file that is not valid is an error, not a silent fallback to another image
    cruise.write_text("nonsense: [")
    assert cli.main(["version", "--cruise", str(cruise)], docker=fake) == 2

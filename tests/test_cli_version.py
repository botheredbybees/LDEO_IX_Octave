from ldeo_ix_octave import __version__, cli


def test_version_prints_the_package_version(capsys):
    assert cli.main(["version"]) == 0
    assert __version__ in capsys.readouterr().out


def test_an_unknown_command_exits_2(capsys):
    assert cli.main(["nonsense"]) == 2

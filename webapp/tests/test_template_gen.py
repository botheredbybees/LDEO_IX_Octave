from pathlib import Path

from webapp import config, template_gen
from webapp.models import CastEntry, CruiseSession


def _p16n_cast003():
    return CastEntry(
        cast_name="003",
        ladcp_station=3,
        ladcp_cast=1,
        ladcpdo="003DL000.000",
        ladcpup="003UL000.000",
        ctd="data/CTD/2Hz/003.2Hz",
        nav="003.2Hz",
        ctd_header_lines=0,
        ctd_fields_per_line=11,
        ctd_time_field=1,
        ctd_pressure_field=2,
        ctd_temperature_field=3,
        ctd_salinity_field=4,
        ctd_badvals=-999,
        ctd_time_base=0,
        nav_header_lines=0,
        nav_fields_per_line=11,
        nav_time_field=1,
        nav_lat_field=10,
        nav_lon_field=11,
        nav_time_base=0,
        nav_error=30,
        drot=12.318441,
        lat=-15.498335,
        lon=-150.19699,
        time_start=[2015, 4, 11, 17, 36, 23.312975],
        time_end=[2015, 4, 11, 21, 9, 42.220459],
        btrk_mode=3,
        btrk_used=1,
        checkpoints_file="checkpoints/003",
        res_file="V7/003",
        checkpoints_steps="1:16",
    )


def test_renders_switch_case_with_one_cast_per_station(monkeypatch):
    monkeypatch.setitem(config.MOUNTS, "ladcp", Path("/ladcp_data"))
    session = CruiseSession(cruise_id="P16N", casts=[_p16n_cast003()])

    output = template_gen.render_set_cast_params(session)

    assert "cruise_id = 'P16N';" in output
    assert "switch stn" in output
    assert "case 3" in output
    assert "f.ladcpdo = '/ladcp_data/003DL000.000';" in output
    assert "f.ladcpup = '/ladcp_data/003UL000.000';" in output
    assert "p.lat = -15.498335;" in output
    assert "p.time_start = [2015 4 11 17 36 23.312975];" in output
    assert "p.checkpoints = 1:16;" in output
    assert output.strip().endswith("end")


def test_ladcpdo_ladcpup_nav_are_mount_absolute_not_bare_filenames(monkeypatch):
    # ldeo_ix resolves f.ladcpdo/f.ladcpup/f.nav via exist(filename,'file'), which
    # only searches the /data working directory and Octave's path -- neither the
    # /ladcp_data nor /navigation_data mount is on either, so a bare filename
    # (the webapp's raw-file-scan convention) never resolves. Regression test for
    # the real "can not find ADCP data file"/silent-NaN-nav failure hit processing
    # a real Nuyina LADCP cast (task-3-report.md).
    monkeypatch.setitem(config.MOUNTS, "ladcp", Path("/ladcp_data"))
    monkeypatch.setitem(config.MOUNTS, "nav", Path("/navigation_data"))
    session = CruiseSession(cruise_id="P16N", casts=[_p16n_cast003()])

    output = template_gen.render_set_cast_params(session)

    assert "f.ladcpdo = '/ladcp_data/003DL000.000';" in output
    assert "f.ladcpup = '/ladcp_data/003UL000.000';" in output
    assert "f.nav = '/navigation_data/003.2Hz';" in output
    # and not the bare filenames alone
    assert "f.ladcpdo = '003DL000.000';" not in output
    assert "f.ladcpup = '003UL000.000';" not in output
    assert "f.nav = '003.2Hz';" not in output


def test_renders_multiple_casts_as_separate_cases():
    cast3 = _p16n_cast003()
    cast4 = _p16n_cast003()
    cast4.ladcp_station = 4
    cast4.cast_name = "004"

    session = CruiseSession(cruise_id="P16N", casts=[cast3, cast4])

    output = template_gen.render_set_cast_params(session)

    assert "case 3" in output
    assert "case 4" in output


def test_omits_sadcp_line_when_unset():
    cast = _p16n_cast003()
    session = CruiseSession(casts=[cast])

    output = template_gen.render_set_cast_params(session)

    assert "f.sadcp" not in output


def test_includes_sadcp_line_when_set():
    cast = _p16n_cast003()
    cast.sadcp = "data/sadcp/003.mat"
    session = CruiseSession(casts=[cast])

    output = template_gen.render_set_cast_params(session)

    # picked with Browse: relative to the SADCP mount, so it is written with the mount in front (like the LADCP and nav files)
    assert "f.sadcp = '/sadcp_data/data/sadcp/003.mat';" in output


def test_a_converted_sadcp_file_stays_relative_to_the_data_folder():
    cast = _p16n_cast003()
    cast.sadcp = "sadcp_convert/x.SADCP.mat"
    output = template_gen.render_set_cast_params(CruiseSession(casts=[cast]))
    assert "f.sadcp = 'sadcp_convert/x.SADCP.mat';" in output


def test_a_ctd_file_picked_with_browse_is_written_with_the_ctd_mount_but_a_quick_converted_one_is_not():
    picked = _p16n_cast003()
    picked.ctd = "ctd/003.2Hz"
    assert "f.ctd = '/ctd_data/ctd/003.2Hz';" in template_gen.render_set_cast_params(CruiseSession(casts=[picked]))
    converted = _p16n_cast003()
    converted.ctd = "quick_convert/003.UNVALIDATED_QUICKCONVERT.cnv"
    assert "f.ctd = 'quick_convert/003.UNVALIDATED_QUICKCONVERT.cnv';" in template_gen.render_set_cast_params(CruiseSession(casts=[converted]))


def test_quotes_are_escaped_in_string_fields():
    cast = _p16n_cast003()
    cast.cast_name = "o'brien"
    session = CruiseSession(casts=[cast])

    output = template_gen.render_set_cast_params(session)

    assert "p.name = 'o''brien';" in output


def test_unset_optional_fields_are_omitted_not_rendered_as_none():
    cast = CastEntry(
        cast_name="003",
        ladcpdo="003DL000.000",
        ladcpup="003UL000.000",
        ladcp_station=3,
        ladcp_cast=1,
        lat=-15.5,
        lon=-150.2,
        time_start=[2015, 4, 11, 17, 36, 23.0],
        time_end=[2015, 4, 11, 21, 9, 42.0],
    )
    session = CruiseSession(casts=[cast])

    output = template_gen.render_set_cast_params(session)

    assert "None" not in output
    assert "f.ctd_header_lines" not in output
    assert "p.drot" not in output


def test_empty_ladcpup_renders_as_empty_string_for_a_down_only_cast(monkeypatch):
    # loadrdi.m treats f.ladcpup = '' (or ' ') as "no up-looking instrument".
    cast = _p16n_cast003()
    cast.ladcpup = ""
    session = CruiseSession(cruise_id="x", casts=[cast])
    output = template_gen.render_set_cast_params(session)
    assert "f.ladcpup = '';" in output

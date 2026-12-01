import pytest

from webapp.models import CastEntry, CruiseSession
from webapp.template_gen import render_set_cast_params


def _text(**extra):
    cast = CastEntry(cast_name="c1", ladcp_station=4, ladcp_cast=4, extra_params=extra)
    return render_set_cast_params(CruiseSession(cruise_id="X", casts=[cast]))


def test_named_extras_become_p_assignments():
    text = _text(zbottom=646, ctdmaxlag=300)
    assert "    p.zbottom = 646;" in text
    assert "    p.ctdmaxlag = 300;" in text


def test_a_float_keeps_its_decimals():
    assert "    p.zbottom = 640.8;" in _text(zbottom=640.8)


def test_no_extras_writes_nothing_extra():
    assert "p.zbottom" not in _text()


@pytest.mark.parametrize("name", ["bad name", "x;system('id')", "1abc", "", "a\n", "\na", "caf\u00e9"])
def test_a_name_that_is_not_an_identifier_is_refused(name):
    with pytest.raises(ValueError):
        _text(**{name: 1})


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_a_non_finite_value_is_refused(value):
    with pytest.raises(ValueError):
        _text(zbottom=value)


def _bypass(value):
    """A cast whose extra_params skip the model's own coercion (model_construct), as a hostile caller could."""
    cast = CastEntry.model_construct(cast_name="c1", ladcp_station=4, ladcp_cast=4, extra_params={"zbottom": value},
                                     checkpoints_file="", res_file="", checkpoints_steps="1:16", btrk_mode=3, btrk_used=1,
                                     ctd_badvals=-9e99, ctd_time_base=0, nav_time_base=0, nav_error=30, ladcpdo="", ladcpup="",
                                     ctd="", nav="", sadcp="")
    return render_set_cast_params(CruiseSession(cruise_id="X", casts=[cast]))


@pytest.mark.parametrize("value", ["1;system('id')", True, None, [1], 10 ** 400])
def test_a_value_that_is_not_a_plain_number_is_refused_even_when_the_model_is_bypassed(value):
    with pytest.raises(ValueError):
        _bypass(value)

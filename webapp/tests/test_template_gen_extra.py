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


@pytest.mark.parametrize("name", ["bad name", "x;system('id')", "1abc", ""])
def test_a_name_that_is_not_an_identifier_is_refused(name):
    with pytest.raises(ValueError):
        _text(**{name: 1})


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_a_non_finite_value_is_refused(value):
    with pytest.raises(ValueError):
        _text(zbottom=value)

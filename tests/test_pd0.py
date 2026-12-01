import datetime as dt

import pytest

from ldeo_ix_octave import pd0
from pd0_fixtures import ensemble, write_pd0

T0 = dt.datetime(2026, 6, 17, 1, 5, 0)


def test_the_span_is_first_and_last_ensemble(tmp_path):
    write_pd0(tmp_path / "a.000", T0, seconds=120)
    assert pd0.time_span(tmp_path / "a.000") == (T0, T0 + dt.timedelta(seconds=120))


def test_a_truncated_last_ensemble_is_ignored(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(ensemble(T0) + ensemble(T0 + dt.timedelta(seconds=1)) + ensemble(T0 + dt.timedelta(seconds=2))[:40])
    assert pd0.time_span(f)[1] == T0 + dt.timedelta(seconds=1)


def test_garbage_before_the_first_ensemble_is_skipped(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(b"junk" + ensemble(T0))
    assert pd0.time_span(f) == (T0, T0)


def test_a_stray_header_marker_in_the_garbage_does_not_end_the_scan(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(b"\x7f\x7f\x00\x00junk" + ensemble(T0) + ensemble(T0 + dt.timedelta(seconds=1)))
    assert pd0.time_span(f) == (T0, T0 + dt.timedelta(seconds=1))


def test_a_file_that_is_not_pd0_is_refused(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(b"this is text, not an RDI file" * 20)
    with pytest.raises(pd0.Pd0Error):
        pd0.time_span(f)

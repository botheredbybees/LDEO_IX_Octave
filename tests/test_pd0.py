import datetime as dt
import time

import pytest

from ldeo_ix_octave import pd0
from pd0_fixtures import ensemble, frame, write_pd0

T0 = dt.datetime(2026, 6, 17, 1, 5, 0)


def at(s):
    return T0 + dt.timedelta(seconds=s)


def test_the_span_is_first_and_last_ensemble(tmp_path):
    write_pd0(tmp_path / "a.000", T0, seconds=120)
    assert pd0.time_span(tmp_path / "a.000") == (T0, T0 + dt.timedelta(seconds=120))


def test_a_truncated_last_ensemble_is_ignored(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(ensemble(T0) + ensemble(at(1)) + ensemble(at(2))[:40])
    assert pd0.time_span(f)[1] == at(1)


def test_garbage_before_the_first_ensemble_is_skipped(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(b"junk" + ensemble(T0))
    assert pd0.time_span(f) == (T0, T0)


def test_a_stray_header_marker_in_the_garbage_does_not_end_the_scan(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(b"\x7f\x7f\x00\x00junk" + ensemble(T0) + ensemble(at(1)))
    assert pd0.time_span(f) == (T0, at(1))


def test_a_stray_header_marker_with_a_huge_size_does_not_end_the_scan(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(b"\x7f\x7f\xff\xff" + ensemble(T0) + ensemble(at(1)))
    assert pd0.time_span(f) == (T0, at(1))


def test_a_size_field_that_lies_mid_file_skips_that_ensemble_only(tmp_path):
    f = tmp_path / "a.000"
    bad = bytearray(ensemble(at(1)))
    bad[2:4] = b"\xff\xff"
    f.write_bytes(ensemble(T0) + bytes(bad) + ensemble(at(2)))
    assert pd0.time_span(f) == (T0, at(2))


def test_an_ensemble_with_a_bad_checksum_is_skipped(tmp_path):
    f = tmp_path / "a.000"
    bad = bytearray(ensemble(at(2)))
    bad[40] ^= 0x01
    f.write_bytes(ensemble(T0) + ensemble(at(1)) + bytes(bad))
    assert pd0.time_span(f) == (T0, at(1))


def test_a_variable_leader_marker_near_the_end_of_an_ensemble_is_no_clock_not_a_crash(tmp_path):
    # one data type whose offset points at 80 00 with only 1 byte left inside the ensemble
    short = frame(b"\x00" + bytes([1]) + (11).to_bytes(2, "little") + bytes(3) + b"\x80\x00\x01")
    f = tmp_path / "a.000"
    f.write_bytes(ensemble(T0) + short)
    assert pd0.time_span(f) == (T0, T0)
    f.write_bytes(short)
    with pytest.raises(pd0.Pd0Error, match="usable clock"):
        pd0.time_span(f)


def test_a_variable_leader_marker_at_the_very_end_of_the_file_is_no_clock_not_a_crash(tmp_path):
    short = frame(b"\x00" + bytes([1]) + (11).to_bytes(2, "little") + bytes(3) + b"\x80\x00\x01")
    f = tmp_path / "a.000"
    f.write_bytes(short[:-2])        # checksum cut off as well
    with pytest.raises(pd0.Pd0Error):
        pd0.time_span(f)


def test_a_file_that_is_not_pd0_is_refused(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(b"this is text, not an RDI file" * 20)
    with pytest.raises(pd0.Pd0Error, match="no valid"):
        pd0.time_span(f)


def test_an_empty_file_is_refused(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(b"")
    with pytest.raises(pd0.Pd0Error, match="no valid"):
        pd0.time_span(f)


@pytest.mark.parametrize("clock", [
    bytes([26, 0, 17, 1, 5, 0, 0]),      # month 0
    bytes([26, 13, 17, 1, 5, 0, 0]),     # month 13
    bytes([26, 6, 17, 25, 5, 0, 0]),     # hour 25
    bytes([26, 6, 17, 1, 5, 0, 100]),    # hundredths 100
    bytes([200, 6, 17, 1, 5, 0, 0]),     # year 2200
    bytes(7),                            # all zero
])
def test_ensembles_with_no_valid_clock_are_reported_as_such(tmp_path, clock):
    f = tmp_path / "a.000"
    f.write_bytes(ensemble(T0, clock=clock) + ensemble(T0, clock=clock))
    with pytest.raises(pd0.Pd0Error, match="usable clock"):
        pd0.time_span(f)


def test_an_ensemble_with_an_invalid_clock_is_skipped_among_good_ones(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(ensemble(T0) + ensemble(at(1), clock=bytes(7)) + ensemble(at(2)))
    assert pd0.time_span(f) == (T0, at(2))


@pytest.mark.parametrize("blob", [b"\x7f\x7f\xff\xff" * 262144, b"\x7f" * 1048576], ids=["7f7fffff", "7f"])
def test_corrupt_megabyte_blobs_are_refused_quickly(tmp_path, blob):
    f = tmp_path / "a.000"
    f.write_bytes(blob)
    t = time.monotonic()
    with pytest.raises(pd0.Pd0Error):
        pd0.time_span(f)
    assert time.monotonic() - t < 5


def test_a_valid_ensemble_ending_exactly_at_the_end_of_the_file_counts(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(ensemble(T0) + ensemble(at(1)))
    assert pd0.time_span(f) == (T0, at(1))


def test_trailing_junk_after_the_last_ensemble_leaves_the_previous_one_as_last(tmp_path):
    f = tmp_path / "a.000"
    f.write_bytes(ensemble(T0) + ensemble(at(1)) + ensemble(at(2)) + b"abc")
    assert pd0.time_span(f) == (T0, at(1))


def test_a_real_shaped_tail_a_last_ensemble_with_a_bad_checksum_then_recorder_padding(tmp_path):
    # 3 of 557 real files end like this: the last ensemble fails its checksum and 683 bytes of padding follow.
    # The span then ends one ensemble earlier, which is harmless for choosing a time window.
    f = tmp_path / "a.000"
    bad = bytearray(ensemble(T0 + dt.timedelta(seconds=3)))
    bad[20] ^= 0xFF
    f.write_bytes(b"".join(ensemble(T0 + dt.timedelta(seconds=s)) for s in range(3)) + bytes(bad) + bytes(683))
    assert pd0.time_span(f) == (T0, T0 + dt.timedelta(seconds=2))

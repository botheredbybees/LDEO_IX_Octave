"""Read the first and last ensemble time of an RDI Workhorse PD0 file (variable leader real-time clock)."""
import datetime as dt
from pathlib import Path


class Pd0Error(Exception):
    pass


def _clock(data: bytes, pos: int, n_types: int):
    for i in range(n_types):
        at = 6 + 2 * i
        offset = int.from_bytes(data[pos + at:pos + at + 2], "little")
        if data[pos + offset:pos + offset + 2] == b"\x80\x00":     # variable leader
            y, mo, d, h, mi, s, hs = data[pos + offset + 4:pos + offset + 11]
            try:
                return dt.datetime(2000 + y, mo, d, h, mi, s, hs * 10000)
            except ValueError:
                return None
    return None


def time_span(path):
    data = Path(path).read_bytes()
    pos, first, last = 0, None, None
    while pos + 6 <= len(data):
        if data[pos] != 0x7F or data[pos + 1] != 0x7F:
            nxt = data.find(b"\x7f\x7f", pos + 1)
            if nxt < 0:
                break
            pos = nxt
            continue
        size = int.from_bytes(data[pos + 2:pos + 4], "little")
        if size < 8:                       # a stray 7F 7F, not a header: keep scanning
            pos += 1
            continue
        if pos + size + 2 > len(data):     # truncated last ensemble
            break
        when = _clock(data, pos, data[pos + 5])
        if when is not None:
            first = first or when
            last = when
        pos += size + 2
    if first is None:
        raise Pd0Error("no RDI PD0 ensembles found")
    return first, last

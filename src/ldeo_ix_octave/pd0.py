"""Read the first and last ensemble time of an RDI Workhorse PD0 file (variable leader real-time clock)."""
import datetime as dt
from array import array
from itertools import accumulate
from pathlib import Path


class Pd0Error(Exception):
    pass


def _clock(data: bytes, pos: int, size: int, n_types: int):
    """Real-time clock of the ensemble at `pos` (`size` bytes, checksum excluded), or None if it has none or an invalid one."""
    table_end = 6 + 2 * n_types
    for i in range(n_types):
        offset = int.from_bytes(data[pos + 6 + 2 * i:pos + 8 + 2 * i], "little")
        if offset < table_end or offset + 11 > size:      # the leader must lie inside the ensemble
            continue
        if data[pos + offset:pos + offset + 2] == b"\x80\x00":     # variable leader
            y, mo, d, h, mi, s, hs = data[pos + offset + 4:pos + offset + 11]
            if y > 99:
                return None
            try:
                return dt.datetime(2000 + y, mo, d, h, mi, s, hs * 10000)
            except ValueError:
                return None
    return None


def time_span(path):
    data = Path(path).read_bytes()
    pos, valid, first, last = 0, 0, None, None
    prefix = None   # running byte sums, built on first use, so a checksum costs O(1) however much junk there is
    while pos + 6 <= len(data):
        if data[pos] != 0x7F or data[pos + 1] != 0x7F:
            nxt = data.find(b"\x7f\x7f", pos + 1)
            if nxt < 0:
                break
            pos = nxt
            continue
        size = int.from_bytes(data[pos + 2:pos + 4], "little")
        n_types = data[pos + 5]
        # an ensemble is `size` bytes plus a 2-byte checksum (sum of those bytes mod 65536); anything else is a false
        # sync or a truncated tail, so resync from the next byte
        end = pos + size + 2
        # cheap test first, so corrupt input does not cost a checksum per byte: the next ensemble must start here or
        # the file must end here (fewer than 2 bytes left). A last ensemble followed by trailing junk is therefore not
        # accepted; that is the price of keeping resync linear.
        if (size < 6 + 2 * n_types or end > len(data)
                or (len(data) - end >= 2 and data[end:end + 2] != b"\x7f\x7f")):
            pos += 1
            continue
        if prefix is None:
            prefix = array("Q", accumulate(data, initial=0))
        if (prefix[pos + size] - prefix[pos]) & 0xFFFF != int.from_bytes(data[pos + size:end], "little"):
            pos += 1
            continue
        valid += 1
        when = _clock(data, pos, size, n_types)
        if when is not None:
            first = first or when
            last = when
        pos += size + 2
    if not valid:
        raise Pd0Error("no valid RDI PD0 ensembles found")
    if first is None:
        raise Pd0Error("PD0 ensembles found but none had a usable clock")
    return first, last

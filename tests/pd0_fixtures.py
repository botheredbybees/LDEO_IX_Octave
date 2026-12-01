import datetime as dt


def frame(rest: bytes) -> bytes:
    """Wrap `rest` (everything after the 2-byte id and 2-byte size) as a PD0 ensemble: size excludes the checksum."""
    body = bytes([0x7F, 0x7F]) + b"\x00\x00" + rest
    body = body[:2] + len(body).to_bytes(2, "little") + body[4:]
    return body + (sum(body) & 0xFFFF).to_bytes(2, "little")


def ensemble(when: dt.datetime, clock: bytes | None = None) -> bytes:
    """One ensemble. `clock` (7 raw bytes) overrides the real-time clock, to build invalid clocks."""
    if clock is None:
        clock = bytes([when.year - 2000, when.month, when.day, when.hour, when.minute, when.second, when.microsecond // 10000])
    fixed = b"\x00\x00" + bytes(57)
    var = b"\x80\x00" + (1).to_bytes(2, "little") + clock + bytes(20)
    header_len = 6 + 2 * 2
    offsets = [header_len, header_len + len(fixed)]
    return frame(b"\x00" + bytes([2]) + b"".join(o.to_bytes(2, "little") for o in offsets) + fixed + var)


def write_pd0(path, start: dt.datetime, seconds: int = 60):
    data = b"".join(ensemble(start + dt.timedelta(seconds=s)) for s in range(seconds + 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

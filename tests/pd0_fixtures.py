import datetime as dt


def ensemble(when: dt.datetime) -> bytes:
    fixed = b"\x00\x00" + bytes(57)
    var = (b"\x80\x00" + (1).to_bytes(2, "little")
           + bytes([when.year - 2000, when.month, when.day, when.hour, when.minute, when.second, when.microsecond // 10000])
           + bytes(20))
    header_len = 6 + 2 * 2
    offsets = [header_len, header_len + len(fixed)]
    body = bytes([0x7F, 0x7F]) + b"\x00\x00" + b"\x00" + bytes([2]) + b"".join(o.to_bytes(2, "little") for o in offsets) + fixed + var
    body = body[:2] + len(body).to_bytes(2, "little") + body[4:]
    return body + b"\x00\x00"


def write_pd0(path, start: dt.datetime, seconds: int = 60):
    data = b"".join(ensemble(start + dt.timedelta(seconds=s)) for s in range(seconds + 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

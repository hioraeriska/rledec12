import os

RUN_LEN = 20000
CHUNK = 3584
RUNS = tuple(bytes((97 + i,)) * RUN_LEN for i in range(26))
TO_S = bytes(115 if 97 <= i <= 122 else i for i in range(256))
TO_IDX = bytes(i - 97 if 97 <= i <= 122 else i for i in range(256))
PLUS_ONE = bytes((i + 1) & 255 for i in range(256))
DIGITS = b"0123456789"


def _tpl(pack):
    return pack(b"a")


_TPL_CODE = _tpl.__code__
_HEAD = _TPL_CODE.co_code[:6]
_LOAD_CONST = _TPL_CODE.co_code[6]
_CALL = _TPL_CODE.co_code[8]
_TAIL = _TPL_CODE.co_code[10:]
_EXTENDED = 71 if _LOAD_CONST == 83 else 144
_CONSTS = (None,) + RUNS
_big = {}


def _make_func(idx, consts):
    n = len(idx)
    body = bytearray(2 * n)
    body[0::2] = bytes((_LOAD_CONST,)) * n
    body[1::2] = idx.translate(PLUS_ONE)
    if n > 255:
        tail = bytes((_EXTENDED, n >> 8, _CALL, n & 255)) + _TAIL
    else:
        tail = bytes((_CALL, n)) + _TAIL
    code = _TPL_CODE.replace(
        co_code=_HEAD + bytes(body) + tail,
        co_consts=consts,
        co_stacksize=n + 4,
    )
    return _tpl.__class__(code, {})


def _decode_long(data):
    from _struct import Struct

    out = []
    pos = 0
    end_all = len(data)
    while pos < end_all:
        end = pos + CHUNK
        if end >= end_all:
            end = end_all
        else:
            while end < end_all and 48 <= data[end] <= 57:
                end += 1
        chunk = data[pos:end]
        pos = end
        fmt = chunk.translate(TO_S)[1:] + b"s"
        pack = Struct(fmt).pack
        idx = chunk.translate(TO_IDX, DIGITS)
        piece = _make_func(idx, _CONSTS)(pack)
        if b"\x00" in piece:
            consts = list(_CONSTS)
            for i in set(idx):
                big = _big.get(i)
                if big is None:
                    big = bytes((97 + i,)) * 1000000
                    _big[i] = big
                consts[i + 1] = big
            piece = _make_func(idx, tuple(consts))(pack)
        out.append(piece)
    return b"".join(out)


def _decode_short(data):
    letters = data.translate(TO_IDX, DIGITS)
    counts = data.translate(TO_S).split(b"s")
    parts = []
    for i, raw in zip(letters, counts[1:]):
        n = int(raw)
        if n <= RUN_LEN:
            parts.append(RUNS[i][:n])
        else:
            parts.append(bytes((97 + i,)) * n)
    return b"".join(parts)


def decode(data):
    if data.endswith(b"\n"):
        data = data[:-1]
    if not data:
        return b""
    if len(data) < 2048:
        return _decode_short(data)
    return _decode_long(data)


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    name = None
    data = None
    for i in range(1, 11):
        cand = "f%02d" % i
        try:
            fd = os.open(in_dir + "/" + cand + ".in", os.O_RDONLY)
        except OSError:
            continue
        name = cand
        data = os.read(fd, 1048576)
        os.close(fd)
        break
    if name is None:
        for entry in os.listdir(in_dir):
            if entry.endswith(".in"):
                name = entry[:-3]
                fd = os.open(in_dir + "/" + entry, os.O_RDONLY)
                data = os.read(fd, 1048576)
                os.close(fd)
                break
    result = decode(data or b"")
    fd = os.open(
        out_dir + "/" + name + ".out",
        os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
        0o644,
    )
    os.writev(fd, [result, b"\n"])
    os.close(fd)
    os._exit(0)


if __name__ == "__main__":
    main()

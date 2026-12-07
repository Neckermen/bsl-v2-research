"""BSL3 research codec: bounded streaming, multiscale reversible transforms."""
import argparse
import hashlib
import io
import os
import pathlib
import struct
import tempfile
import numpy as np
import bsl_v2 as v2

BLOCK = 1 << 20
HEADER = struct.Struct('<4sQ')
RECORD = struct.Struct('<BI')
MODES = tuple(v2.MODES) + tuple((f'delta{d}', w) for d in (2, 3) for w in (2, 4, 8))
NESTED, RAW = 254, 255
DEFAULT_LIMIT = 1 << 40


def transform(data, mode, inverse=False):
    kind, w = MODES[mode]
    if not kind.startswith('delta') or kind == 'deltashuffle':
        return v2.transform(data, (kind, w), inverse)
    n = len(data) // w * w
    if not n:
        return data
    d = int(kind[-1])
    if inverse:
        a = np.frombuffer(data[:n], np.uint8).reshape(w, -1).T.copy().reshape(-1).view(f'<u{w}')
        for _ in range(d):
            a = np.cumsum(a, dtype=a.dtype)
        return a.tobytes() + data[n:]
    a = np.frombuffer(data[:n], f'<u{w}').copy()
    for _ in range(d):
        a[1:] = a[1:] - a[:-1]
    return a.view(np.uint8).reshape(-1, w).T.tobytes() + data[n:]


def select(data, modes, top=4, sample=8192):
    if len(data) <= sample:
        return range(modes)
    start = ((len(data) - sample) // 2) // 4096 * 4096
    s = data[start:start + sample]
    return [0] + sorted(range(1, modes), key=lambda i: len(v2.zc(transform(s, i))))[:top-1]


def block_encode(data, modes, level, top):
    best = (RAW, data)
    for i in select(data, modes, top):
        p = v2.zc(transform(data, i), level)
        if len(p) < len(best[1]):
            best = (i, p)
    return best


def nested(data, level, top):
    out = bytearray(b'BSL2' + struct.pack('<Q', len(data)) + hashlib.sha256(data).digest())
    for i in range(0, len(data), v2.BLOCK):
        mode, p = block_encode(data[i:i+v2.BLOCK], len(v2.MODES), level, top)
        out += RECORD.pack(mode, len(p)) + p
    return bytes(out)


def encode_stream(src, dst, size, *, level=3, top=4, local=True):
    if not 0 <= size <= 2**64-1 or not 1 <= top <= len(MODES) or not 1 <= level <= 19:
        raise ValueError('parameters')
    dst.write(HEADER.pack(b'BSL3', size))
    h = hashlib.sha256()
    remaining = size
    while remaining:
        b = read_exact(src, min(BLOCK, remaining))
        h.update(b)
        mode, p = block_encode(b, len(MODES), level, top)
        if local and len(b) > v2.BLOCK:
            q = nested(b, level, top)
            if len(q) < len(p):
                mode, p = NESTED, q
        dst.write(RECORD.pack(mode, len(p)))
        dst.write(p)
        remaining -= len(b)
    if src.read(1):
        raise ValueError('input size changed')
    dst.write(h.digest())


def read_exact(src, n):
    result = bytearray()
    while len(result) < n:
        chunk = src.read(n - len(result))
        if not chunk:
            raise ValueError('truncated')
        result.extend(chunk)
    return bytes(result)


def decode_stream(src, dst, *, limit=DEFAULT_LIMIT):
    magic, size = HEADER.unpack(read_exact(src, HEADER.size))
    if magic != b'BSL3' or not 0 <= size <= limit:
        raise ValueError('header or limit')
    h = hashlib.sha256()
    remaining = size
    while remaining:
        n = min(BLOCK, remaining)
        mode, length = RECORD.unpack(read_exact(src, RECORD.size))
        if not 0 < length <= n:
            raise ValueError('record length')
        p = read_exact(src, length)
        if mode == RAW:
            if length != n:
                raise ValueError('raw length')
            b = p
        elif mode == NESTED:
            b = v2.decode(p, limit=n)
        elif mode < len(MODES):
            b = transform(v2.zd(p, n), mode, True)
        else:
            raise ValueError('mode')
        if len(b) != n:
            raise ValueError('decoded length')
        h.update(b)
        dst.write(b)
        remaining -= n
    if read_exact(src, 32) != h.digest() or src.read(1):
        raise ValueError('integrity')


def encode(data, **kw):
    dst = io.BytesIO()
    encode_stream(io.BytesIO(data), dst, len(data), **kw)
    return dst.getvalue()


def decode(data, **kw):
    dst = io.BytesIO()
    decode_stream(io.BytesIO(data), dst, **kw)
    return dst.getvalue()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=('encode', 'decode'))
    p.add_argument('input', type=pathlib.Path)
    p.add_argument('output', type=pathlib.Path)
    p.add_argument('--level', type=int, default=3)
    p.add_argument('--top', type=int, default=4)
    p.add_argument('--macro-only', action='store_true')
    p.add_argument('--limit', type=int, default=DEFAULT_LIMIT)
    a = p.parse_args()
    if a.output.exists():
        p.error('output already exists')
    # Publish only after digest verification; do not overwrite a concurrent output.
    fd, tmp = tempfile.mkstemp(prefix='.bsl3-', dir=a.output.parent)
    try:
        with os.fdopen(fd, 'wb') as dst, a.input.open('rb') as src:
            if a.mode == 'encode':
                encode_stream(src, dst, os.fstat(src.fileno()).st_size, level=a.level,
                              top=a.top, local=not a.macro_only)
            else:
                decode_stream(src, dst, limit=a.limit)
        os.link(tmp, a.output)
    finally:
        os.unlink(tmp)


if __name__ == '__main__':
    main()

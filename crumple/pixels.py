"""Pure-stdlib PNG decode + pixel diff, for the "default screen looks the same" guard."""
import struct
import zlib
from pathlib import Path

_SIG = b"\x89PNG\r\n\x1a\n"


def decode(path):
    """Decode an 8-bit non-interlaced RGB/RGBA PNG. Returns (w, h, bpp, pixel_bytes)."""
    data = Path(path).read_bytes()
    if data[:8] != _SIG:
        raise ValueError(f"{path}: not a PNG")
    pos, idat, w, h, ct = 8, bytearray(), None, None, None
    while pos < len(data):
        ln, typ = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, bd, ct, _, _, il = struct.unpack(">IIBBBBB", chunk)
            if bd != 8 or il != 0 or ct not in (2, 6):
                raise ValueError(f"{path}: unsupported PNG (bit depth {bd}, colour type {ct}, interlace {il})")
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            break
    if w is None:
        raise ValueError(f"{path}: no IHDR")
    bpp = 4 if ct == 6 else 3
    raw = zlib.decompress(bytes(idat))
    stride = w * bpp
    out, prev, p = bytearray(), bytearray(stride), 0
    for _ in range(h):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        out += line
        prev = line
    return w, h, bpp, bytes(out)


def diff_fraction(png_a, png_b, delta=8):
    """Fraction of pixels that differ by more than `delta` on any channel. Different sizes -> 1.0."""
    wa, ha, bpa, pa = decode(png_a)
    wb, hb, bpb, pb = decode(png_b)
    if (wa, ha) != (wb, hb):
        return 1.0
    # shortcut: compare the common channel count; simless always writes RGBA for both sides.
    n = wa * ha
    if pa == pb:
        return 0.0
    changed = 0
    step = bpa
    for i in range(0, len(pa), step):
        if any(abs(pa[i + c] - pb[i + c]) > delta for c in range(3)):
            changed += 1
    return changed / n if n else 0.0

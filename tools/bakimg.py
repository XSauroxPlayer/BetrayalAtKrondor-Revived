"""Betrayal at Krondor pictures: BMX image lists, SCX screens and PAL palettes.

BMX: uint16 0x1066, uint16 kind (0 = one LZW block), uint16 image count, uint16 packed size, uint32 unpacked size,
then per image uint16 size, uint16 flags, uint16 width, uint16 height; then uint8 method (2 = LZW), uint32 unpacked
size and the packed block holding the images one after the other. Flag 0x80: the image is RLE packed
(dynlzw.rle_*) and ends with a zero control byte; flag 0x20: stored column by column.
SCX: uint16 0x27b6, uint8 method (2), uint32 unpacked size, LZW data: a 320x200 screen, one byte per pixel.
PAL: chunk "PAL:" with a "VGA:" chunk of 256 RGB triplets, 6 bits each.
"""
import struct

import dynlzw


class Image:
    def __init__(self, flags, w, h, pixels):
        self.flags, self.w, self.h, self.pixels = flags, w, h, bytearray(pixels)

    def get(self, x, y):
        return self.pixels[y * self.w + x]

    def put(self, x, y, c):
        self.pixels[y * self.w + x] = c


def read_bmx(d):
    assert d[:2] == b"\x66\x10" and struct.unpack_from("<H", d, 2)[0] == 0, "unsupported BMX"
    n = struct.unpack_from("<H", d, 4)[0]
    infos = [struct.unpack_from("<HHHH", d, 12 + 8 * i) for i in range(n)]
    p = 12 + 8 * n
    assert d[p] == 2
    blob = dynlzw.lzw_decompress(d[p + 5:], struct.unpack_from("<I", d, p + 1)[0])
    images, q = [], 0
    for size, flags, w, h in infos:
        raw, q = blob[q:q + size], q + size
        pix = dynlzw.rle_decompress(raw, w * h)[:w * h] if flags & 0x80 else raw
        if flags & 0x20:
            pix = bytes(pix[x * h + y] for y in range(h) for x in range(w))
        images.append(Image(flags, w, h, pix))
    return images


def write_bmx(images):
    blob, infos = bytearray(), []
    for im in images:
        pix = bytes(im.pixels)
        if im.flags & 0x20:
            pix = bytes(pix[y * im.w + x] for x in range(im.w) for y in range(im.h))
        if im.flags & 0x80:
            pix = dynlzw.rle_compress(pix) + b"\0"  # the game stops at a zero control byte
        infos.append(struct.pack("<HHHH", len(pix), im.flags, im.w, im.h))
        blob += pix
    packed = dynlzw.lzw_compress(bytes(blob))
    assert len(packed) < 0x10000
    head = struct.pack("<HHHHI", 0x1066, 0, len(images), len(packed), len(blob))
    return head + b"".join(infos) + struct.pack("<BI", 2, len(blob)) + packed


def read_scx(d):
    assert d[:3] == b"\xb6\x27\x02"
    return bytearray(dynlzw.lzw_decompress(d[7:], struct.unpack_from("<I", d, 3)[0]))


def write_scx(pixels):
    return b"\xb6\x27\x02" + struct.pack("<I", len(pixels)) + dynlzw.lzw_compress(bytes(pixels))


def read_pal(d):
    """-> 768 bytes of 8-bit RGB."""
    for tag, off, size, container in dynlzw.chunks(d):
        if tag == b"VGA:":
            return bytes(min(255, c * 4 + c // 16) for c in d[off + 8:off + 8 + 768])
    raise ValueError("no VGA chunk")

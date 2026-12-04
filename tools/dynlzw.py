"""Dynamix resource chunks and their LZW compression (method 2), as used by SX.OVL / VMCODE.OVL.

Chunk: 4-byte tag ("ASB:"), uint32 size (bit 31 = container of chunks), then for a data chunk:
uint8 method (2 = LZW), uint32 unpacked size, compressed stream.
LZW: codes are read LSB first, 9 bits to start, at most 12; 256 = clear. The table starts at 257 entries.
After a clear the reader skips to the end of the current block of 8 codes (Dynamix quirk).
"""
import struct


def chunks(data, off=0, end=None):
    """Yields (tag, offset, size, is_container) for the chunks of data, recursively."""
    end = len(data) if end is None else end
    while off + 8 <= end:
        tag = data[off:off + 4]
        size = struct.unpack_from("<I", data, off + 4)[0]
        container = bool(size >> 31)
        size &= 0x7FFFFFFF
        yield tag, off, size, container
        if container:
            yield from chunks(data, off + 8, off + 8 + size)
        off += 8 + size


class _Bits:
    def __init__(self, data):
        self.data, self.pos, self.acc, self.n = data, 0, 0, 0

    def get(self, width):
        while self.n < width:
            if self.pos >= len(self.data):
                return None
            self.acc |= self.data[self.pos] << self.n
            self.pos += 1
            self.n += 8
        value = self.acc & ((1 << width) - 1)
        self.acc >>= width
        self.n -= width
        return value


def lzw_decompress(src, size):
    bits = _Bits(src)
    out = bytearray()

    def reset():
        return [bytes([i]) for i in range(256)] + [b""], 9, 0

    table, width, cached = reset()
    prev = b""
    while len(out) < size:
        code = bits.get(width)
        if code is None:
            break
        cached += 1
        if code == 256:
            # skip the rest of the current group of 8 codes
            if cached % 8:
                for _ in range(8 - cached % 8):
                    bits.get(width)
            table, width, cached = reset()
            prev = b""
            continue
        if code < len(table):
            entry = table[code]
        elif code == len(table) and prev:
            entry = prev + prev[:1]
        else:
            raise ValueError(f"bad LZW code {code} at output {len(out)}")
        out += entry
        if prev and len(table) < 4096:
            table.append(prev + entry[:1])
            if len(table) == (1 << width) and width < 12:
                width += 1
                cached = 0
        prev = entry
    return bytes(out[:size])


def lzw_compress(data):
    """Encoder matching lzw_decompress: no clear codes (the table just stops growing at 4096 entries)."""
    out, acc, n = bytearray(), 0, 0
    width, next_code = 9, 257
    table = {bytes([i]): i for i in range(256)}

    def emit(code):
        nonlocal acc, n
        acc |= code << n
        n += width
        while n >= 8:
            out.append(acc & 0xFF)
            acc >>= 8
            n -= 8

    w = b""
    for byte in data:
        wc = w + bytes([byte])
        if wc in table:
            w = wc
            continue
        emit(table[w])
        if next_code < 4096:
            table[wc] = next_code
            next_code += 1
            # the decoder adds this entry one code later, so its width grows one code later too
            if next_code - 1 == (1 << width) and width < 12:
                width += 1
        w = bytes([byte])
    if w:
        emit(table[w])
    if n:
        out.append(acc & 0xFF)
    return bytes(out)


def read_chunk(data, tag):
    for t, off, size, container in chunks(data):
        if t == tag and not container:
            method, unpacked = struct.unpack_from("<BI", data, off + 8)
            if method != 2:
                raise ValueError(f"{tag}: method {method}")
            return lzw_decompress(data[off + 13:off + 8 + size], unpacked)
    raise KeyError(tag)


def replace_chunk(data, tag, payload):
    """Returns data with chunk `tag` recompressed from payload; container sizes are fixed up."""
    for t, off, size, container in chunks(data):
        if t == tag and not container:
            body = struct.pack("<BI", 2, len(payload)) + lzw_compress(payload)
            new = bytearray(data[:off + 4] + struct.pack("<I", len(body)) + body + data[off + 8 + size:])
            delta = len(body) - size
            # fix the containers that enclose the chunk
            for ct, coff, csize, ccont in chunks(data):
                if ccont and coff < off < coff + 8 + csize:
                    struct.pack_into("<I", new, coff + 4, (csize + delta) | 0x80000000)
            return bytes(new)
    raise KeyError(tag)

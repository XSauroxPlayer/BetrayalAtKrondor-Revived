"""Betrayal at Krondor fonts (*.FNT) and the Italian letters added to them.

FNT: "FNT:", uint32 size, then uint8 0xff, max width, height, baseline, first char, char count, uint16 data size,
uint8 method (1 = RLE), uint32 unpacked size, packed data. Unpacked: uint16 offset per char (from the end of the
tables), uint8 width per char, then the glyphs: height rows of ceil(width / 8) bytes, most significant bit left.

The game prints bytes 0x20-0x7e. Characters the texts never use become accented letters (ACCENTS); tools/baktext.py
writes them with the same mapping.
"""
import struct

import dynlzw

# accented letter -> (byte it replaces, base letter, accent)
ACCENTS = {
    "à": ("{", "a", "grave"), "è": ("}", "e", "grave"), "é": ("|", "e", "acute"), "ì": ("[", "i", "grave"),
    "ò": ("]", "o", "grave"), "ù": ("\\", "u", "grave"), "È": ("^", "E", "grave"),
}
ENCODE = {k: v[0] for k, v in ACCENTS.items()}


class Font:
    def __init__(self, data):
        assert data[:4] == b"FNT:"
        self.head = bytearray(data[8:14])
        self.height, self.first, count = self.head[2], self.head[4], self.head[5]
        assert data[16] == 1
        size = struct.unpack_from("<I", data, 17)[0]
        raw = dynlzw.rle_decompress(data[21:], size)
        offs = struct.unpack_from("<%dH" % count, raw, 0)
        widths = raw[2 * count:3 * count]
        base = 3 * count
        self.glyphs = {}  # char code -> (width, list of rows as ints, bit 0 = leftmost pixel)
        for k in range(count):
            w = widths[k]
            bpr = (w + 7) // 8
            rows = []
            for y in range(self.height):
                v = int.from_bytes(raw[base + offs[k] + y * bpr:base + offs[k] + (y + 1) * bpr], "big")
                rows.append(sum(1 << x for x in range(w) if v >> (8 * bpr - 1 - x) & 1))
            self.glyphs[self.first + k] = (w, rows)

    def pack(self):
        count = len(self.glyphs)
        offs, widths, body = [], bytearray(), bytearray()
        for code in range(self.first, self.first + count):
            w, rows = self.glyphs[code]
            bpr = (w + 7) // 8
            offs.append(len(body))
            widths.append(w)
            for r in rows:
                v = sum(1 << (8 * bpr - 1 - x) for x in range(w) if r >> x & 1)
                body += v.to_bytes(bpr, "big")
        raw = struct.pack("<%dH" % count, *offs) + bytes(widths) + bytes(body)
        packed = dynlzw.rle_compress(raw)
        payload = bytes(self.head) + struct.pack("<HBI", len(raw), 1, len(raw)) + packed
        return b"FNT:" + struct.pack("<I", len(payload)) + payload

    def show(self, code):
        w, rows = self.glyphs[code]
        return "\n".join("".join("#" if r >> x & 1 else "." for x in range(w)) for r in rows)

    def add_accents(self):
        for letter, (slot, base, accent) in ACCENTS.items():
            w, rows = self.glyphs[ord(base)]
            rows = list(rows)
            if base == "i":
                # drop the dot (the rows above the first empty row under it)
                top = next(y for y, r in enumerate(rows) if r)
                gap = next((y for y in range(top, len(rows)) if not rows[y]), len(rows))
                if any(rows[gap:]):  # fonts with a dotless i keep the whole stem
                    rows[top:gap] = [0] * (gap - top)
                if all(r & 1 == 0 for r in rows) is False:
                    # the stem touches the left edge: move it right to leave room for the accent
                    rows = [r << 1 for r in rows]
                    w += 1
                w = max(w, 3)
            while next(y for y, r in enumerate(rows) if r) < 2:
                # a capital: make room for the accent by removing a lone top pixel row or a repeated row
                top = next(y for y, r in enumerate(rows) if r)
                if bin(rows[top]).count("1") == 1:
                    drop = top
                else:
                    drop = next(y for y in range(top, len(rows) - 1) if rows[y] and rows[y] == rows[y + 1])
                rows = [0] + rows[:drop] + rows[drop + 1:]
            top = next(y for y, r in enumerate(rows) if r)
            cols = [x for x in range(w) if any(r >> x & 1 for r in rows)]
            mid = (min(cols) + max(cols)) // 2
            a0, a1 = (top - 3, top - 2) if top >= 3 else (top - 2, top - 1)
            marks = [(a0, mid - 1), (a1, mid)] if accent == "grave" else [(a0, mid + 1), (a1, mid)]
            for y, x in marks:
                rows[y] |= 1 << x
            self.glyphs[ord(slot)] = (w, rows)

"""Interface text of Betrayal at Krondor: menus, labels, keywords, item, spell, monster and town names.

Each resource is a list of NUL-terminated strings. The unit id of a string is its offset in the original string area
(or its field offset for fixed-size names). Formats:

  REQ_*.DAT, *REQ.DAT  requester: 30-byte header (uint16 widget count at 0x1c), 33-byte widgets (int16 label and
                      alternate label at +21/+23, -1 = none), uint16 size (string area or whole file), strings.
  LBL_*.DAT           uint16 count, 10-byte labels (int16 string offset at +0), uint16 area size, strings.
  KEYWORD.DAT         uint16 file size, uint16 count, count x uint16 file offset, strings.
  MNAMES.DAT          uint16 count, count x uint16 offset, uint16 file size, strings.
  SPELLS.DAT          uint16 count, 22-byte spells (uint16 name offset at +0), uint16 file size, strings.
  SPELLDOC.DAT        uint16 count, count x uint32 offset, uint16 file size, strings.
  FMAP_TWN.DAT        6-byte header, towns (uint16 x, y, length with the NUL, name), 4 trailing bytes.
  OBJINFO.DAT         138 x 80-byte items, name in the first 30 bytes.
  INVSPELL.DAT        spell names in 24-byte fields.
"""
import re
import struct

REQUESTERS = ["REQ_OPT0.DAT", "REQ_OPT1.DAT", "REQ_PREF.DAT", "REQ_SAVE.DAT", "REQ_LOAD.DAT", "REQ_INV.DAT",
              "REQ_INV2.DAT", "REQ_INFO.DAT", "REQ_TELE.DAT", "REQ_HEAL.DAT", "REQ_GI.DAT", "SPELLREQ.DAT",
              "INFOREQ.DAT", "AROREQ.DAT", "POWEREQ.DAT"]
LABELS = ["LBL_LOAD.DAT", "LBL_OPT.DAT", "LBL_PREF.DAT", "LBL_SAVE.DAT"]
TABLES = ["KEYWORD.DAT", "MNAMES.DAT", "SPELLS.DAT", "SPELLDOC.DAT"]
OTHERS = ["FMAP_TWN.DAT", "OBJINFO.DAT", "INVSPELL.DAT"]
RESOURCES = REQUESTERS + LABELS + TABLES + OTHERS

# strings that are not text: width templates and arrows
KEEP = {b"1234567890123456789012345678901234567890", b"<", b">", b"<<", b">>"}
FIELD = {"OBJINFO.DAT": 30, "INVSPELL.DAT": 24}


def _layout(name, d):
    """-> (pointer fields [(position, size in bytes, base)], area start, size field position, size kind).
    A pointer holds an offset relative to its base; -1 (or 0xffff) means no string."""
    u16 = lambda p: struct.unpack_from("<H", d, p)[0]
    if name in REQUESTERS:
        n = u16(0x1C)
        end = 0x1E + 33 * n
        ptrs = [(0x1E + 33 * i + k, 2, 0) for i in range(n) for k in (21, 23)]
        kind = "area" if end + 2 + u16(end) == len(d) else "file"
        return ptrs, end + 2, end, kind
    if name in LABELS:
        n = u16(0)
        end = 2 + 10 * n
        return [(2 + 10 * i, 2, 0) for i in range(n)], end + 2, end, "area"
    if name == "KEYWORD.DAT":
        n = u16(2)
        start = 4 + 2 * n
        return [(4 + 2 * i, 2, -start) for i in range(n)], start, 0, "file"
    if name == "MNAMES.DAT":
        n = u16(0)
        return [(2 + 2 * i, 2, 0) for i in range(n)], 4 + 2 * n, 2 + 2 * n, "file"
    if name == "SPELLS.DAT":
        n = u16(0)
        return [(2 + 22 * i, 2, 0) for i in range(n)], 4 + 22 * n, 2 + 22 * n, "file"
    if name == "SPELLDOC.DAT":
        n = u16(0)
        return [(2 + 4 * i, 4, 0) for i in range(n)], 4 + 4 * n, 2 + 4 * n, "file"
    raise KeyError(name)


def _get(d, pos, size):
    v = struct.unpack_from("<H" if size == 2 else "<I", d, pos)[0]
    return None if v in (0xFFFF, 0xFFFFFFFF) else v


def _area_strings(area):
    out, p = [], 0
    while p < len(area):
        e = area.index(b"\0", p)
        out.append((p, area[p:e]))
        p = e + 1
    return out


def _fields(name, d):
    """Fixed-size name fields -> [(position, bytes)]."""
    if name == "OBJINFO.DAT":
        return [(i * 80, d[i * 80:i * 80 + 30].split(b"\0")[0]) for i in range(138)]
    if name == "INVSPELL.DAT":
        out = []
        for m in re.finditer(rb"[A-Z][\x20-\x7e]{2,22}\0", d):
            p = m.start()
            if p >= 4 and not any(d[p + len(m.group()):p + 24]):
                out.append((p, m.group()[:-1]))
        return out
    raise KeyError(name)


def _towns(d):
    out, p = [], 6
    while p + 6 <= len(d):
        x, y, n = struct.unpack_from("<HHH", d, p)
        if n == 0 or p + 6 + n > len(d) or d[p + 6 + n - 1] != 0:
            break
        out.append((p, x, y, d[p + 6:p + 6 + n - 1]))
        p += 6 + n
    return out, p


def strings(name, d):
    """-> [(unit id, bytes)] of the texts worth translating."""
    if name in FIELD:
        items = [(str(p), s) for p, s in _fields(name, d)]
    elif name == "FMAP_TWN.DAT":
        items = [(str(p), s) for p, _, _, s in _towns(d)[0]]
    else:
        _, start, _, _ = _layout(name, d)
        items = [(str(p), s) for p, s in _area_strings(d[start:])]
    return [(u, s) for u, s in items if s and s not in KEEP]


def rebuild(name, d, tr):
    """tr: {unit id: bytes}. Returns the resource with the translated strings."""
    if name in FIELD:
        size, out = FIELD[name], bytearray(d)
        for p, _ in _fields(name, d):
            t = tr.get(str(p))
            if t is not None:
                if len(t) >= size:
                    raise ValueError("%s @%d: longer than %d characters" % (name, p, size - 1))
                out[p:p + size] = t + b"\0" * (size - len(t))
        return bytes(out)
    if name == "FMAP_TWN.DAT":
        towns, end = _towns(d)
        out = bytearray(d[:6])
        for p, x, y, s in towns:
            t = tr.get(str(p), s) + b"\0"
            out += struct.pack("<HHH", x, y, len(t)) + t
        return bytes(out + d[end:])
    ptrs, start, size_pos, kind = _layout(name, d)
    area = b""
    remap = {}
    for p, s in _area_strings(d[start:]):
        remap[p] = len(area)
        area += tr.get(str(p), s) + b"\0"
    head = bytearray(d[:start])
    for pos, size, base in ptrs:
        v = _get(d, pos, size)
        if v is None:
            continue
        old = v + base
        if old not in remap:
            raise ValueError("%s: pointer at %d to %d is not a string" % (name, pos, old))
        struct.pack_into("<H" if size == 2 else "<I", head, pos, remap[old] - base)
    if name == "KEYWORD.DAT":
        # the pointers are file offsets: the area does not move, so -base stays right
        pass
    total = len(head) + len(area)
    struct.pack_into("<H", head, size_pos, total if kind == "file" else len(area))
    return bytes(head + area)


def widths(name, d):
    """Requester buttons: {unit id: width in pixels} of the widget showing the string."""
    if name not in REQUESTERS:
        return {}
    ptrs, start, _, _ = _layout(name, d)
    out = {}
    for pos, size, base in ptrs:
        v = _get(d, pos, size)
        if v is not None:
            rec = pos - (pos - 0x1E) % 33
            out[str(v)] = struct.unpack_from("<H", d, rec + 15)[0]
    return out

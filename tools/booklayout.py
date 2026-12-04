"""Where the game puts each line of a book (*.BOK), to keep its ornaments clear of a translated text.

Coordinates are the books' EGA space (640 x 350), as in the BOK file. The rules follow the game's own wrap and page
fill (RE by the bakagain project, sub_ovr148_51F / sub_ovr148_39):
- before a paragraph (not a continuation on a new page) y += field 3 + field 6 of its 0xf1 record;
- usable width = page width - field 0 (left offset) - field 1 (right margin), the first line also - field 4 (indent);
  a reserved area (x1, y1, x2, y2 of the page header) overlapping a line moves its left edge to x2 + 1;
- break after the last character before a space, or after '-' or '.' not followed by another of them;
- lines are field 2 high; a line fits while page height - y - 2 >= line height (one line always fits on an empty page).
Text runs from the first page with text onto the next pages of the book.
"""
import struct


def parse(data):
    """Returns (pages, paragraphs). pages: dicts with x, y, w, h, offset, images, areas.
    paragraphs: dicts with fields (8 ints) and text (bytes, style records removed), in reading order."""
    n = struct.unpack_from("<H", data, 4)[0]
    offs = struct.unpack_from("<%dI" % n, data, 6)
    pages, paras = [], []
    for p, o in enumerate(offs):
        s = 4 + o
        end = 4 + (offs[p + 1] if p + 1 < n else len(data) - 4)
        x, y, w, h = struct.unpack_from("<4h", data, s)
        ni, na = struct.unpack_from("<HH", data, s + 20)
        areas = [struct.unpack_from("<4h", data, s + 56 + 8 * k) for k in range(na)]
        images = [struct.unpack_from("<4h", data, s + 56 + 8 * (na + k)) for k in range(ni)]
        pages.append(dict(x=x, y=y, w=w, h=h, start=s, images=images, areas=areas, image_at=s + 56 + 8 * na))
        j = s + 56 + 8 * (na + ni)
        cur = None
        while j < end:
            c = data[j]
            if c == 0xF1:
                cur = dict(fields=struct.unpack_from("<8h", data, j + 1), text=bytearray(), page=p)
                paras.append(cur)
                j += 17
            elif c == 0xF4:
                j += 11
            elif c == 0xF0:
                j += 1
            else:
                cur["text"].append(c)
                j += 1
    return pages, paras


def _breakable(c):
    return c in b"-.\r"


def _left(page, f, sy, indent):
    left = f[0] + indent
    for x1, y1, x2, y2 in page["areas"]:
        if sy < y2 and sy + f[2] > y1:
            left = max(left, x2 + 1 - page["x"])
    return left


def layout(data, widths):
    """Yields (paragraph index, page index, y of each line) for the whole book. widths: char code -> advance."""
    pages, paras = parse(data)
    p, y = 0, 0
    for k, para in enumerate(paras):
        f, text = para["fields"], bytes(para["text"])
        page = pages[p]
        y += f[3] + f[6]
        lines, i, first = [], 0, True
        while i < len(text) or not lines:
            # fit the next line on this page or the next one
            if page["h"] - y - 2 < f[2] and y > 0:
                p += 1
                if p >= len(pages):
                    lines.append((None, None))
                    yield k, lines
                    return
                page, y = pages[p], 0
            sy = page["y"] + y
            width = page["w"] - _left(page, f, sy, f[4] if first else 0) - f[1]
            # one line: characters until the width is exceeded, then back to the last break point
            px, j, brk = 0, i, -1
            while j < len(text):
                c = text[j]
                if c == 10:
                    j += 1
                    brk = -2
                    break
                px += widths.get(c, 0)
                if px > width:
                    break
                if j + 1 < len(text):
                    nxt = text[j + 1]
                    if (nxt == 32 and c != 32) or (_breakable(c) and not _breakable(nxt)):
                        brk = j
                j += 1
            if brk == -2 or j >= len(text):
                nxt_i = j
            elif brk >= i:
                nxt_i = brk + 1
            else:
                nxt_i = max(j, i + 1)
            while nxt_i < len(text) and text[nxt_i] == 32:
                nxt_i += 1
            lines.append((p, page["y"] + y))
            y += f[2]
            i, first = nxt_i, False
            if not text:
                break
        yield k, lines


# ---------------------------------------------------------------------------------------------------------------
# keeping the ornaments next to the text they follow

ORNAMENTS = (12, 14)  # end of text, scene break
END_OF_BOOK = 0xFFFE


def split_pages(data):
    n = struct.unpack_from("<H", data, 4)[0]
    offs = struct.unpack_from("<%dI" % n, data, 6)
    pages = []
    for p, o in enumerate(offs):
        s = 4 + o
        end = 4 + (offs[p + 1] if p + 1 < n else len(data) - 4)
        ni, na = struct.unpack_from("<HH", data, s + 20)
        pages.append(dict(
            head=bytearray(data[s:s + 56]),
            areas=[data[s + 56 + 8 * k:s + 64 + 8 * k] for k in range(na)],
            images=[list(struct.unpack_from("<4h", data, s + 56 + 8 * (na + k))) for k in range(ni)],
            stream=data[s + 56 + 8 * (na + ni):end]))
    return pages


def join_pages(pages):
    blobs = []
    for pg in pages:
        head = bytearray(pg["head"])
        struct.pack_into("<HH", head, 20, len(pg["images"]), len(pg["areas"]))
        blobs.append(bytes(head) + b"".join(pg["areas"])
                     + b"".join(struct.pack("<4h", *img) for img in pg["images"]) + pg["stream"])
    n = len(blobs)
    offs, pos = [], 2 + 4 * n
    for b in blobs:
        offs.append(pos)
        pos += len(b)
    body = struct.pack("<H", n) + struct.pack("<%dI" % n, *offs) + b"".join(blobs)
    return struct.pack("<I", len(body)) + body


def _lines(data, widths):
    """Flat list of (paragraph, line, page, y); page None when the text runs past the last page."""
    out = []
    for k, lines in layout(data, widths):
        out += [(k, li, p, y) for li, (p, y) in enumerate(lines)]
    return out


def _add_page(pages):
    last = pages[-1]
    head = bytearray(last["head"])
    ids = [struct.unpack_from("<H", pg["head"], 10)[0] for pg in pages]
    new_id = max(i for i in ids if i < 0xFFF0) + 1
    number, last_id = struct.unpack_from("<HH", last["head"], 8)
    struct.pack_into("<HH", last["head"], 14, new_id, new_id)
    struct.pack_into("<HHHHH", head, 8, number + 1, new_id, last_id, END_OF_BOOK, 0xFFFF)
    pages.append(dict(head=head, areas=[], images=[], stream=b"\xf0"))


def fit(orig, new, widths, ornament_height=12):
    """Returns new (a translated book) with pages added if its text needs them and the ornaments moved
    as far as the line next to them in the original moved."""
    en = _lines(orig, widths)
    pages = split_pages(new)
    for _ in range(8):
        it = _lines(join_pages(pages), widths)
        if all(p is not None for _, _, p, _ in it):
            break
        _add_page(pages)
    by_para = {}
    for k, li, p, y in it:
        by_para.setdefault(k, []).append((p, y))
    moves = []
    for pi, pg in enumerate(pages[:len(split_pages(orig))]):
        for img in list(pg["images"]):
            if img[2] not in ORNAMENTS:
                continue
            on_page = [l for l in en if l[2] == pi]
            before = [l for l in on_page if l[3] < img[1]]
            after = [l for l in on_page if l[3] >= img[1]]
            anchor = before[-1] if before else after[0] if after else None
            if anchor is None:
                continue  # an ornament on a page without text: leave it
            k, li, _, ay = anchor
            en_count = sum(1 for l in en if l[0] == k)
            it_lines = by_para[k]
            target = it_lines[-1] if li == en_count - 1 else it_lines[0] if li == 0 else it_lines[min(li, len(it_lines) - 1)]
            p, y = target
            pg["images"].remove(img)
            moves.append((p, [img[0], y + img[1] - ay, img[2], img[3]]))
    for p, img in moves:
        page = pages[p]
        bottom = struct.unpack_from("<h", page["head"], 2)[0] + struct.unpack_from("<h", page["head"], 6)[0]
        if img[1] + ornament_height <= bottom + 10:
            page["images"].append(img)
    return join_pages(pages)

"""Italian versions of the pictures that hold words (buttons, chapter titles).

Nothing of the original art is stored here: every picture is rebuilt from the game's own files at build time.
- Buttons written in GAME.FNT (BICONS1.BMX "Camp until Healed", "Exit", "Stop"): the English text and its shadow are
  painted over with the stone texture of the same column and the Italian is written with the same colours.
- BICONS2.BMX holds the same buttons in the pressed state with other colours: every pixel changed in BICONS1 gets
  the colour that its new BICONS1 colour has in the same BICONS2 image.
- Chapter titles (CHAPTER.BMX images 12-21, blackletter, drawn by CHAPTERn.TTM at a fixed place): capitals and
  quotes are cut from the original titles, the other letters are written with UnifrakturCook (F and Q, missing in
  the originals, with Texturina) in the same style: red outer ring, dark red, black inside, brown shadow at (2, 3).
  The TTM's x is moved so that the new title is centred like the old one. Fonts: tools/fonts (SIL OFL).
"""
import os
import random
import struct
from collections import Counter, defaultdict

import bakimg
import dynlzw

TEXT_BUTTONS = {57: "Riposa e guarisci", 58: "Esci", 59: "Ferma"}  # BICONS1.BMX image -> label
INK, SHADOWS = 0x0A, (0x15, 0x18)

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
LOWER = ("UnifrakturCook-Bold.ttf", 28, None)  # most letters; the size shrinks until the title fits
CAPS = ("Texturina.ttf", 27, b"Black")  # F and Q
TITLES = {  # CHAPTER.BMX image -> title; chapter n is drawn by CHAPTERn.TTM, the epilogue by CHAPTERE.TTM
    12: "“In una notte oscura”", 13: "“L'ombra dei Falchi Notturni”", 14: "“Il cannocchiale e il ragno”",
    15: "“Destinati a morire”", 16: "“Quando i fiumi sanguinano”", 17: "“Tradimento”", 18: "“La lunga cavalcata”",
    19: "“Di terre lontane”", 20: "“Furia del Dio Folle”", 21: "“Epilogo”",
}
TITLE_TTM = {12 + i: "CHAPTER%d.TTM" % (i + 1) for i in range(9)} | {21: "CHAPTERE.TTM"}
MAX_WIDTH = 304  # the widest English title
BASE = 19  # row of the original titles just under the baseline
# original glyphs: title image, first and last column
SPRITES = {"“": (12, 0, 7), "”": (12, 189, 197), "I": (12, 9, 24), "D": (12, 71, 95), "N": (12, 129, 151),
           "T": (18, 8, 31), "L": (18, 56, 71), "E": (21, 8, 26)}
# colours of the original titles (CHAPTER.PAL) with their counts: outer ring, second ring, inside, shadow
RING = [(238, 1838), (156, 1322), (133, 1039), (205, 1021), (130, 971), (219, 584), (163, 558), (216, 413), (211, 332)]
DARK = [(249, 2540), (140, 1281), (16, 475), (252, 464), (253, 382), (251, 224), (254, 209)]
INSIDE = [(249, 9), (16, 1)]
SHADOW = [(44, 2262), (7, 1972), (26, 1357), (58, 1310), (51, 1190), (74, 541), (11, 441), (41, 434), (12, 423), (18, 338)]


# ---- buttons in GAME.FNT

def _layout(font, s):
    """-> set of (x, y) pixels of s written with font at (0, 0), and its width."""
    pts, x = set(), 0
    for ch in s:
        w, rows = font.glyphs[ord(ch)]
        pts |= {(x + gx, gy) for gy in range(font.height) for gx in range(w) if rows[gy] >> gx & 1}
        x += w
    return pts, x


def _text_button(im, font, label):
    ink = {(x, y) for y in range(im.h) for x in range(im.w) if im.get(x, y) == INK}
    top = min(y for x, y in ink) - 1  # glyph row 1 is the top of the capitals
    shade = {(x, y + 1) for x, y in ink if (x, y + 1) not in ink and im.get(x, y + 1) in SHADOWS}
    used = ink | shade
    inner = range(1, im.h - 1)
    for x, y in sorted(used):  # stone texture from the nearest clean pixel of the column
        for d in range(1, im.h):
            src = next((yy for yy in (y - d, y + d) if yy in inner and (x, yy) not in used), None)
            if src is not None:
                im.put(x, y, im.get(x, src))
                break
    pts, width = _layout(font, label)
    left = (im.w - width) // 2
    for x, y in pts:
        if (x, y + 1) not in pts:
            im.put(left + x, top + y + 1, SHADOWS[(x + y) % 2])
    for x, y in pts:
        im.put(left + x, top + y, INK)


def _pressed(orig1, new1, orig2):
    """Applies the changes between orig1 and new1 (BICONS1 images) to orig2 (the BICONS2 image)."""
    remap = defaultdict(Counter)
    for p, q in zip(orig1.pixels, orig2.pixels):
        remap[p][q] += 1
    out = bakimg.Image(orig2.flags, orig2.w, orig2.h, orig2.pixels)
    for i, (p, q) in enumerate(zip(orig1.pixels, new1.pixels)):
        if p != q:
            out.pixels[i] = remap[q].most_common(1)[0][0] if remap[q] else q
    return out


# ---- chapter titles

def _nb4(x, y):
    return (x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)


def _pick(rng, dist):
    return rng.choices([c for c, _ in dist], [n for _, n in dist])[0]


def _font_mask(text, font, size, var):
    """-> pixels of text (y = 0 is the first row under the baseline), from its first column."""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(os.path.join(FONTS, font), size)
    if var:
        f.set_variation_by_name(var)
    left, top, right, bottom = f.getbbox(text, anchor="ls")
    im = Image.new("L", (right - left + 8, bottom - top + 8), 0)
    ImageDraw.Draw(im).text((4 - left, 4 - top), text, font=f, fill=255, anchor="ls")
    return {(x - 4 + left, y - 4 + top) for y in range(im.height) for x in range(im.width) if im.getpixel((x, y)) >= 110}


def _space(font, size):
    from PIL import ImageFont
    return ImageFont.truetype(os.path.join(FONTS, font), size).getlength(" ")


def _solid(pts, rng):
    """Letter pixels -> colours by depth: red outer ring, dark red, black."""
    depth, front, d = {}, [p for p in pts if any(q not in pts for q in _nb4(*p))], 1
    for p in front:
        depth[p] = 1
    while front:
        nxt = []
        for p in front:
            for q in _nb4(*p):
                if q in pts and q not in depth:
                    depth[q] = d + 1
                    nxt.append(q)
        front, d = nxt, d + 1
    return {p: _pick(rng, RING if dd == 1 else DARK if dd == 2 else INSIDE) for p, dd in depth.items()}


def _sprite(titles, pal, ch):
    """Letter pixels (no shadow) of an original glyph: the parts of the components lying mostly in its columns."""
    k, x0, x1 = SPRITES[ch]
    m = titles[k]

    def letter(c):
        return c != 0 and pal[c * 3 + 1] <= 0.42 * pal[c * 3]  # the shadow colours are browns

    pts = {(x, y) for y in range(m.h) for x in range(m.w) if letter(m.get(x, y))}
    keep, seen = set(), set()
    for p in sorted(pts):
        if p in seen:
            continue
        comp, stack = [], [p]
        seen.add(p)
        while stack:
            q = stack.pop()
            comp.append(q)
            for r in _nb4(*q):
                if r in pts and r not in seen:
                    seen.add(r)
                    stack.append(r)
        inside = [q for q in comp if x0 <= q[0] <= x1]
        if len(inside) * 10 >= len(comp) * 3 or ch in "“”":  # the quotes touch their neighbours
            keep |= set(inside)
    return {(x - x0, y - BASE): m.get(x, y) for x, y in keep}


def _runs(text):
    """-> [(kind, text)]: "sprite" for an original glyph, "caps" for F and Q, "font" for the rest."""
    runs = []
    for ch in text:
        kind = "sprite" if ch in SPRITES else "caps" if ch in "FQ" else "font"
        if kind == "font" and runs and runs[-1][0] == "font":
            runs[-1] = ("font", runs[-1][1] + ch)
        else:
            runs.append((kind, ch))
    return runs


def _title(titles, pal, text, size, gap=1):
    """-> {(x, y): colour} of the title, y = 0 under the baseline."""
    rng = random.Random(text)
    letters, solid, x = {}, set(), 0
    for kind, s in _runs(text):
        if kind == "sprite":
            pix = _sprite(titles, pal, s)
        else:
            font, fsize, var = CAPS if kind == "caps" else (LOWER[0], size, LOWER[2])
            core = s.strip(" ")
            x += round(_space(font, fsize) * (len(s) - len(s.lstrip(" "))))
            pix = _solid(_font_mask(core, font, fsize, var), rng) if core else {}
        if pix:
            dx = x - min(px for px, py in pix)
            letters.update({(px + dx, py): c for (px, py), c in pix.items()})
            x = max(px for px, py in pix) + dx + 1 + gap
        if kind == "font" and s.endswith(" "):
            x += round(_space(LOWER[0], size) * (len(s) - len(s.rstrip(" "))))
    solid = set(letters)
    for px, py in solid:
        if (px + 2, py + 3) not in solid:
            letters[(px + 2, py + 3)] = _pick(rng, SHADOW)
    return letters


def _image(letters, height):
    """Letters -> image with the baseline where the original titles have it. The game wants widths that are
    multiples of 8 (all the original titles have one; others hang it): the blank is split on both sides."""
    width = max(x for x, y in letters) - min(x for x, y in letters) + 1
    w = -(-width // 8) * 8
    x0 = min(x for x, y in letters) - (w - width) // 2
    top = min(min(y for x, y in letters) + BASE, 0)
    h = max(height, max(y for x, y in letters) + BASE - top + 1)
    im = bakimg.Image(0x40, w, h, bytes(w * h))
    for (x, y), c in letters.items():
        im.put(x - x0, y + BASE - top, c)
    return im


def _ttm_x(data, image, x):
    """Moves the title drawn by a chapter TTM (DRAW_SPRITE x, y, image, 0 in the TT3 chunk) to column x."""
    for tag, off, size, _ in dynlzw.chunks(data):
        if tag == b"TT3:":
            assert data[off + 8] == 1
            body = bytearray(dynlzw.rle_decompress(data[off + 13:off + 8 + size],
                                                   struct.unpack_from("<I", data, off + 9)[0]))
            i = 0
            while i + 2 <= len(body):
                op = struct.unpack_from("<H", body, i)[0]
                i += 2
                if op & 0xF == 0xF:  # string argument, padded to even length
                    i = body.index(b"\0", i) + 1
                    i += i % 2
                    continue
                args = struct.unpack_from("<%dH" % (op & 0xF), body, i)
                if op == 0xA504 and args[2] == image:
                    struct.pack_into("<H", body, i, x)
                    packed = dynlzw.rle_compress(bytes(body))
                    chunk = b"TT3:" + struct.pack("<IBI", len(packed) + 5, 1, len(body)) + packed
                    return data[:off] + chunk + data[off + 8 + size:]
                i += 2 * (op & 0xF)
    raise ValueError("title %d not drawn by the TTM" % image)


def _chapters(res):
    pal = bakimg.read_pal(res["CHAPTER.PAL"])
    titles = bakimg.read_bmx(res["CHAPTER.BMX"])
    new = [bakimg.Image(im.flags, im.w, im.h, im.pixels) for im in titles]
    out = {}
    for k, text in TITLES.items():
        size = LOWER[1]
        while True:
            im = _image(_title(titles, pal, text, size), titles[k].h)
            if im.w <= MAX_WIDTH:
                break
            size -= 1
        new[k] = im
        out[TITLE_TTM[k]] = _ttm_x(res[TITLE_TTM[k]], k, (320 - im.w) // 2)
    out["CHAPTER.BMX"] = bakimg.write_bmx(new)
    return out


# ---- "Chapter" -> "Capitolo" on CHAPTER.SCX: the C is the dragon, whose tail curls under the p of "apter".
# The h is painted over (keeping the dragon's front leg above it), "a" and "p" stay with the tail, "ter" is painted
# over and "itolo" written in the style of the original letters (green-black, shadow at (2, 2)).

PARCHMENT = (11, 12, 13, 14, 15)
CAP_SHADOW_COLOURS = (44, 58, 26, 45, 85)
CAP_RING = [(72, 30), (79, 26), (1, 23), (65, 16), (29, 15), (39, 13), (116, 13), (32, 10), (60, 9), (54, 8)]
CAP_DARK = [(79, 38), (29, 34), (39, 16), (32, 11), (22, 9), (35, 8), (65, 7), (80, 6), (19, 5), (64, 5)]
CAP_INSIDE = [(29, 10), (39, 8), (79, 6), (86, 4), (35, 3), (80, 3), (19, 2), (47, 2), (20, 2), (32, 2)]
CAP_SHADOW = [(44, 222), (58, 44), (26, 41), (85, 30), (45, 22)]


def _leg(x, y, c):
    """True for the dragon's front leg and its shadow, above and left of the h."""
    bottom = max(70 - (x - 80) // 2, 64 if x <= 90 else 66 if x <= 96 else 67 if x <= 103 else 69 if x <= 108 else 72)
    return (y <= bottom and x <= 121) or (c in CAP_SHADOW_COLOURS and x <= 95 - 2 * (y - 66))


def _paint_over(scr, orig, box, keep, rng):
    x0, y0, x1, y1 = box
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            c = scr[y * 320 + x]
            if c in PARCHMENT or keep(x, y, c):
                continue
            # parchment of the same row further right (the right half of the screen is blank)
            src = next((orig[y * 320 + sx] for sx in (x + 110, x + 60, x + 130)
                        if sx < 300 and orig[y * 320 + sx] in PARCHMENT), None)
            scr[y * 320 + x] = src if src is not None else rng.choice(PARCHMENT[1:4])


def _capitolo(res):
    orig = bakimg.read_scx(res["CHAPTER.SCX"])
    scr = bytearray(orig)
    rng = random.Random("Capitolo")
    _paint_over(scr, orig, (80, 60, 118, 96), _leg, rng)  # the h
    _paint_over(scr, orig, (147, 64, 205, 98), lambda x, y, c: False, rng)  # "ter"
    pts = _font_mask("itolo", LOWER[0], 29, None)
    dx = 149 - min(x for x, y in pts)
    pts = {(x + dx, y + 88) for x, y in pts}  # baseline of "ap"
    for x, y in pts:
        if (x + 2, y + 2) not in pts:
            scr[(y + 2) * 320 + x + 2] = _pick(rng, CAP_SHADOW)
    for x, y in pts:
        if any(q not in pts for q in _nb4(x, y)):
            dist = CAP_RING
        elif all(r in pts for q in _nb4(x, y) for r in _nb4(*q)):
            dist = CAP_INSIDE
        else:
            dist = CAP_DARK
        scr[y * 320 + x] = _pick(rng, dist)
    assert max(x for x, y in pts) + 2 < 198  # chapter VIII's numeral starts at x 198
    return bakimg.write_scx(scr)


# ---- Contents list (INT_MENU.SCX with the epilogue; CONTENTS.SCX and CONT2.SCX, same picture with an other palette,
# without it): line k has its baseline on row 34 + 16 k and starts at x 113. The letters are cut from the English
# list in INT_MENU.SCX; c, m, b, v, the apostrophe, F (the E without its foot) and Q (the O with a tail) are drawn.

LIST_LINE = 16
LIST_BASE = 34
LIST_X = 113
LIST_END = (231, 280, 290, 225, 277, 179, 211, 211, 211, 164)  # last column of each English line
LIST_SRC = {  # letter -> (line, first column, last column) in INT_MENU.SCX
    "I": (0, 113, 123), "n": (0, 124, 129), "t": (0, 132, 135), "o": (0, 137, 141), "a": (0, 148, 154),
    "D": (0, 159, 172), "r": (0, 181, 185), "N": (0, 196, 209), "f": (1, 176, 179), "h": (1, 191, 196),
    "s": (1, 276, 280), "d": (1, 141, 147), "E": (9, 112, 125), "p": (9, 126, 131), "i": (9, 133, 135),
    "l": (9, 136, 138), "g": (9, 146, 150), "u": (9, 152, 158), "e": (9, 159, 164), "T": (6, 112, 124),
    "L": (6, 144, 160), "O": (7, 113, 126),
}
LIST_DRAWN = {  # 0 = baseline row
    "c": (-6, [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."]),
    "m": (-6, ["##.##.##..", ".##..##..#", ".#...#...#", ".#...#...#", ".#...#...#", ".#...#...#", ".#...#...#"]),
    "b": (-8, ["#....", "#....", "#.##.", "##..#", "#...#", "#...#", "#...#", "#...#", ".###."]),
    "v": (-6, ["##...#", ".#...#", ".#...#", ".#...#", ".#..#.", ".#.#..", ".##..."]),
    "'": (-10, ["##", ".#", "#."]),
}
LIST_SPACE = 6
LIST_ADVANCE = {"L": 10}  # the tail of the L runs under the next letter ("Long")


def _dark(pal, c):
    return sum(pal[c * 3:c * 3 + 3]) < 285


def _list_glyphs(scr, pal):
    """-> {letter: {(x, y): colour}}, x from 0, y = 0 on the baseline."""
    glyphs = {}
    for ch, (k, x0, x1) in LIST_SRC.items():
        top = LIST_BASE + LIST_LINE * k - 12
        g = {}
        for y in range(top, top + 16):
            for x in range(x0, x1 + 1):
                c = scr[y * 320 + x]
                if _dark(pal, c) and not (ch == "L" and x >= 155 and y <= top + 12):  # the o of "Long"
                    g[(x - x0, y - top - 12)] = c
        glyphs[ch] = g
    ink = Counter(c for g in glyphs.values() for c in g.values()).most_common(1)[0][0]
    for ch, (top, rows) in LIST_DRAWN.items():
        glyphs[ch] = {(x, top + y): ink for y, row in enumerate(rows) for x, v in enumerate(row) if v == "#"}
    # F = E without the foot right of its stem, Q = O with a tail
    e = glyphs["E"]
    glyphs["F"] = {(x, y): c for (x, y), c in e.items() if not (y >= -1 and x >= 7)}
    q = dict(glyphs["O"])
    for p in ((7, 1), (8, 1), (9, 2), (10, 2), (11, 2), (12, 1)):
        q[p] = ink
    glyphs["Q"] = q
    return glyphs


def _list_line(glyphs, text):
    """-> {(x, y): colour} with x from 0."""
    out, x = {}, 0
    for i, ch in enumerate(text):
        if ch == " ":
            x += LIST_SPACE
            continue
        g = glyphs[ch]
        if i and text[i - 1] != " ":
            x += 1 if text[i - 1].isupper() else 2
        for (gx, gy), c in g.items():
            out[(x + gx, gy)] = c
        x += LIST_ADVANCE.get(ch) or max(gx for gx, gy in g)
    return out


def _erase_list(scr, pal, lines, rng):
    """Paints parchment over the English lines: each ink pixel takes a nearby parchment pixel."""
    ink = set()
    for k in range(lines):
        top = LIST_BASE + LIST_LINE * k - 12
        ink |= {(x, y) for y in range(top, top + 19) for x in range(110, LIST_END[k] + 3)  # + the R tail of "Run"
                if _dark(pal, scr[y * 320 + x])}
    orig = bytes(scr)
    for x, y in ink:
        for r in range(1, 8):
            near = [(a, b) for a in range(x - r, x + r + 1) for b in range(y - r, y + r + 1) if (a, b) not in ink]
            if near:
                a, b = rng.choice(near)
                scr[y * 320 + x] = orig[b * 320 + a]
                break


def _contents(res, old_exit, new_exit):
    """-> INT_MENU.SCX, CONTENTS.SCX, CONT2.SCX with the Italian chapter list and the Esci button."""
    menu = bakimg.read_scx(res["INT_MENU.SCX"])
    menu_pal = bakimg.read_pal(res["INT_MENU.PAL"])
    glyphs = _list_glyphs(menu, menu_pal)
    titles = [TITLES[k].strip("“”") for k in sorted(TITLES)]
    lines = [_list_line(glyphs, t) for t in titles]
    out = {}
    for name, pal_name, count in (("INT_MENU.SCX", "INT_MENU.PAL", 10), ("CONTENTS.SCX", "CONTENTS.PAL", 9),
                                  ("CONT2.SCX", "CONTENTS.PAL", 9)):
        scr = bakimg.read_scx(res[name])
        pal = bakimg.read_pal(res[pal_name])
        # the same picture under another palette: colour of INT_MENU -> colour here
        pairs = Counter((menu[i], scr[i]) for i in range(64000))
        remap = {}
        for (a, b), n in pairs.most_common():
            remap.setdefault(a, b)
        _erase_list(scr, pal, count, random.Random(name))
        for k in range(count):
            for (x, y), c in lines[k].items():
                scr[(LIST_BASE + LIST_LINE * k + y) * 320 + LIST_X + x] = remap[c]
        if count == 9:  # the Exit button is drawn into the picture too
            bx, by = _find(scr, old_exit)
            for y in range(new_exit.h):
                scr[(by + y) * 320 + bx:(by + y) * 320 + bx + new_exit.w] = new_exit.pixels[y * new_exit.w:(y + 1) * new_exit.w]
        out[name] = bakimg.write_scx(scr)
    return out


# ---- Round stone buttons: BICONS1 13 "Exit" (inventory, spells) and 61 "Main" (back to the main view: map,
# puzzles) both become "Esci". The letters are engraved: dark strokes with a light edge under them. The stone under
# the English letters comes from the other button (same stone, other word) or from nearby stone.

ROUND_BUTTONS = (13, 61)
ROUND_DARK = [(20, 34), (35, 28), (18, 8), (30, 5)]
ROUND_LIGHT = [(36, 6), (45, 23)]
ROUND_DRAWN = {  # rows 11..17, the x-height
    "s": [".###", "#...", "#...", ".##.", "...#", "...#", "###."],
    "c": ["..##", ".#..", "#...", "#...", "#...", ".#..", "..##"],
}


def _round_esci(exit_img, main_img):
    letters = {c for c, _ in ROUND_DARK + ROUND_LIGHT}
    w = exit_img.w
    mask = {(x, y) for y in range(9, 19) for x in range(2, 31) if exit_img.get(x, y) in letters}
    out = bakimg.Image(exit_img.flags, w, exit_img.h, exit_img.pixels)
    rng = random.Random("Esci")
    left = set()
    for x, y in mask:
        c = main_img.get(x, y)
        if c in letters:
            left.add((x, y))
        else:
            out.put(x, y, c)
    for x, y in sorted(left):
        near = [(a, b) for a in range(x - 2, x + 3) for b in range(y - 2, y + 3) if (a, b) not in left]
        out.put(x, y, out.get(*rng.choice(near)))
    dark = {c for c, _ in ROUND_DARK}
    glyphs = [{(x - 4, y): 1 for y in range(9, 18) for x in range(4, 13) if exit_img.get(x, y) in dark}]  # E
    for ch in "sc":
        glyphs.append({(x, 11 + y): 1 for y, row in enumerate(ROUND_DRAWN[ch]) for x, v in enumerate(row) if v == "#"})
    glyphs.append({(x - 20, y): 1 for y in range(9, 18) for x in range(20, 23) if exit_img.get(x, y) in dark})  # i
    pts, x = set(), 0
    for g in glyphs:
        pts |= {(x + gx, gy) for gx, gy in g}
        x += max(gx for gx, gy in g) + 3
    x0 = (w - (x - 2)) // 2
    for px, py in pts:
        out.put(x0 + px, py, _pick(rng, ROUND_DARK))
    for px, py in pts:
        if (px, py + 1) not in pts and py > 9:  # no edge under the dot of the i
            out.put(x0 + px, py + 1, _pick(rng, ROUND_LIGHT))
    return out


# ---- Small framed "Exit" buttons (BICONS1 20: puzzles, 60: full map, 66: contents list, also drawn into
# CONTENTS.SCX/CONT2.SCX): the same small blackletter with an other colouring each. E and i are kept, s and c drawn
# (ROUND_DRAWN); every letter pixel gets the colours found above, under and (60) beside the English letters.

SMALL_EXITS = {  # image -> (columns of the E, columns of the i, letter colours, outline also beside the letters)
    20: ((3, 11), (18, 20), {16}, False),
    60: ((5, 13), (19, 21), {211, 77, 30}, True),
    66: ((5, 13), (20, 22), {204}, False),
}


def _small_esci(img, ecols, icols, core, sides):
    """The E stays where it is; x, i, t are painted over; s, c are drawn after the E and the i (all its pixels,
    outline included) is moved after them."""
    w, h = img.w, img.h
    pts = {(x, y) for y in range(2, h - 1) for x in range(2, w - 2) if img.get(x, y) in core}
    dirs = ((0, -1), (0, 1)) + (((-1, 0), (1, 0)) if sides else ())
    style = {d: Counter(img.get(x + d[0], y + d[1]) for x, y in pts if (x + d[0], y + d[1]) not in pts) for d in dirs}
    style[None] = Counter(img.get(x, y) for x, y in pts)
    letters = pts | {(x + dx, y + dy) for x, y in pts for dx, dy in dirs}
    old = {(x, y) for x, y in letters if x > ecols[1] + (1 if sides else 0)}
    out = bakimg.Image(img.flags, w, h, img.pixels)
    rng = random.Random("Esci%d" % img.w)
    for x, y in sorted(old):
        near = [(a, b) for a in range(x - 3, x + 4) for b in range(y - 1, y + 2)
                if (a, b) not in letters and 2 <= a < w - 2 and 1 <= b < h - 1]
        if near:
            out.put(x, y, img.get(*rng.choice(near)))
    top = min(y for x, y in pts if icols[0] <= x <= icols[1] and (x, y + 1) in pts)  # top of the i stem
    x = ecols[1] + 2
    drawn = set()
    for ch in "sc":
        drawn |= {(x + gx, top + gy) for gy, row in enumerate(ROUND_DRAWN[ch]) for gx, v in enumerate(row) if v == "#"}
        x += 6 if sides else 5  # room for the outline beside the letters
    for px, py in drawn:
        for d in dirs:
            q = (px + d[0], py + d[1])
            if q not in drawn and style[d]:
                out.put(*q, _pick(rng, style[d].most_common(2)))
    for q in drawn:
        out.put(*q, _pick(rng, style[None].most_common()))
    dx = x - icols[0]
    for px, py in letters:
        if icols[0] - 1 <= px <= icols[1] + 1 and pts & {(px + a, py + b) for a in (-1, 0, 1) for b in (-1, 0, 1)
                                                         if icols[0] <= px + a <= icols[1]}:
            out.put(px + dx, py, img.get(px, py))
    return out


def _find(scr, img):
    """-> (x, y) of img inside a 320x200 screen."""
    for y in range(200 - img.h + 1):
        for x in range(320 - img.w + 1):
            if all(scr[(y + r) * 320 + x:(y + r) * 320 + x + img.w] == img.pixels[r * img.w:(r + 1) * img.w]
                   for r in range(img.h)):
                return x, y
    return None


# ---- "Options" -> "Opzioni" on OPTIONS1.SCX (dark blue serif on parchment, rows 13..42, x-height rows 20..32).
# The letters are cut from "Options"; the z is drawn (from Book Antiqua 28): # ink, + and . the two blends.

OPT_SRC = {"O": (109, 133), "p": (135, 147), "i": (158, 164), "o": (167, 178), "n": (180, 193)}
OPT_Z = ["  ########### ", "  #..    +##. ", "  #     +##+  ", " .+    .##+   ", "       ###    ", "      ###.    ",
         "     +##.     ", "    .##+      ", "   .###       ", "   ###      +.", "  ###.      # ", " +##+     .+# ",
         ".############ "]
OPT_INK = {"#": 5, "+": 2, ".": 1}  # OPTIONS.PAL
OPT_ROWS = (13, 43)
OPT_X_HEIGHT = 20


def _opzioni(res):
    scr = bakimg.read_scx(res["OPTIONS1.SCX"])
    ink = set(OPT_INK.values())
    glyphs = {}
    for ch, (x0, x1) in OPT_SRC.items():
        glyphs[ch] = {(x - x0, y): scr[y * 320 + x] for y in range(*OPT_ROWS) for x in range(x0, x1 + 1)
                      if scr[y * 320 + x] in ink}
    glyphs["z"] = {(x, OPT_X_HEIGHT + y): OPT_INK[v] for y, row in enumerate(OPT_Z) for x, v in enumerate(row)
                   if v != " "}
    for y in range(*OPT_ROWS):  # parchment from 40 rows lower, where it is blank
        for x in range(100, 215):
            scr[y * 320 + x] = scr[(y + 40) * 320 + x]
    word, x, pts = "Opzioni", 0, {}
    for ch in word:
        g = glyphs[ch]
        for (gx, gy), c in g.items():
            pts[(x + gx, gy)] = c
        x += max(gx for gx, gy in g) + 2
    x0 = (109 + 203) // 2 - (x - 2) // 2  # centred where "Options" was
    for (px, py), c in pts.items():
        scr[py * 320 + x0 + px] = c
    return bakimg.write_scx(scr)


def build(res, font):
    """res: name -> bytes of the original resources; font: bakfont.Font of GAME.FNT with the accents.
    -> {resource name: new bytes}."""
    icons1, icons2 = bakimg.read_bmx(res["BICONS1.BMX"]), bakimg.read_bmx(res["BICONS2.BMX"])
    new1 = [bakimg.Image(im.flags, im.w, im.h, im.pixels) for im in icons1]
    for k, label in TEXT_BUTTONS.items():
        _text_button(new1[k], font, label)
    esci = _round_esci(icons1[ROUND_BUTTONS[0]], icons1[ROUND_BUTTONS[1]])
    for k in ROUND_BUTTONS:
        new1[k] = bakimg.Image(icons1[k].flags, esci.w, esci.h, esci.pixels)
    for k, args in SMALL_EXITS.items():
        new1[k] = _small_esci(icons1[k], *args)
    new2 = [_pressed(a, b, c) if a.pixels != b.pixels else c for a, b, c in zip(icons1, new1, icons2)]
    out = {"BICONS1.BMX": bakimg.write_bmx(new1), "BICONS2.BMX": bakimg.write_bmx(new2)}
    out.update(_chapters(res))
    out["CHAPTER.SCX"] = _capitolo(res)
    out["OPTIONS1.SCX"] = _opzioni(res)
    out.update(_contents(res, icons1[66], new1[66]))
    return out

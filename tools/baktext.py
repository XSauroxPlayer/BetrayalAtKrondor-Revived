"""Text of Betrayal at Krondor: books (*.BOK) and dialogs (*.DDX), to translation files and back.

    python tools/baktext.py check  [--game game/krondor]
    python tools/baktext.py extract [--game game/krondor] --out lang/it        (skeletons, keeps existing translations)
    python tools/baktext.py build  [--game game/krondor] --lang lang/it --out <dir> [--apostrophes]
    python tools/baktext.py apply  --lang lang/it --patch <file>   (merges "# RESOURCE", "@ id", "> text" blocks)

The game reads a loose file next to KRONDOR.EXE before the copy inside KRONDOR.001, so `build` writes only the
translated resources (and the fonts with the accented letters) as loose files.

Translation file (one per resource, UTF-8): lines "@ <id>", "< <English>", "> <translation>". An empty or missing
"> " line keeps the English text. Escapes: \\t tab, \\n new line, \\\\ backslash, {xx} a control byte (hex),
{e1:...}/{e3:...} a control byte before every character, {f3:...}/{f4:...} before every word (dialog styles),
{s1}/{s5} a style record (books: 1 normal, 5 italic). @1..@9 are names filled in by the game, #Name# a speaker.

BOK: uint32 size, uint16 pages, uint32 page offsets (from byte 4); page: 56-byte header (uint16 count of
decorations at 20 and of initials at 22), 8 bytes per decoration/initial, then a stream: 0xf1 + 16 bytes = new
paragraph, 0xf4 + 10 bytes = style, text bytes, 0xf0 = end of page. Text runs on to the following pages by itself.

DDX: uint16 count, count x (uint32 key, uint32 offset), then snippets back to back: uint8, uint16 actor, uint8,
uint8, uint8 options, uint8 actions, uint16 text length (with the closing NUL), options (uint16 state, min, max,
uint32 offset of the next snippet, or 0x80000000 | key of a snippet in any file), actions (10 bytes), text.
"""
import argparse
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bakfont  # noqa: E402
import booklayout  # noqa: E402
import bakres  # noqa: E402
import bakart  # noqa: E402
import bakexe  # noqa: E402
import bakui  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------------------------------------------------------
# text <-> escaped line

PER_CHAR = (0xE1, 0xE3)
PER_WORD = (0xF3, 0xF4)


def encode(t):
    """Game bytes -> one escaped line."""
    out, i = [], 0
    while i < len(t):
        c = t[i]
        if c in PER_CHAR and i + 1 < len(t):
            j, s = i, bytearray()
            while j + 1 < len(t) and t[j] == c and t[j + 1] not in (0xE1, 0xE3, 0xF0, 0xF1, 0xF2, 0xF3, 0xF4):
                s.append(t[j + 1])
                j += 2
            out.append("{%02x:%s}" % (c, escape(bytes(s))))
            i = j
            continue
        if c in PER_WORD:
            # "{f3}word {f3}word" -> "{f3:word word}" when the next words all carry the byte
            j, words = i, []
            while j < len(t) and t[j] == c:
                m = re.match(rb"[^ \t\n\x00\xe1\xe3\xf0-\xf4]+[ ]*", t[j + 1:])
                if not m:
                    break
                words.append(m.group())
                j += 1 + len(m.group())
                if not m.group().endswith(b" "):
                    break  # the next byte touches this word: it starts a new group
            if words:
                s = b"".join(words)
                trail = len(s) - len(s.rstrip(b" "))
                s = s[:len(s) - trail] if trail else s
                out.append("{%02x:%s}" % (c, escape(s)) + " " * trail)
                i = j
                continue
        if c >= 0x80 or c < 0x20 and c not in (9, 10):
            out.append("{%02x}" % c)
        else:
            out.append(escape(bytes([c])))
        i += 1
    return "".join(out)


def escape(b):
    return b.decode("latin-1").replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("{", "\\{")


def decode(s, apostrophes=False):
    """Escaped line -> game bytes. Accented letters become the font slots (or letter + apostrophe)."""
    out, i = bytearray(), 0
    while i < len(s):
        ch = s[i]
        if ch == "\\":
            nxt = s[i + 1]
            out += {"t": b"\t", "n": b"\n", "\\": b"\\", "{": b"{"}[nxt]
            i += 2
        elif ch == "{":
            end = s.index("}", i)
            body = s[i + 1:end]
            if ":" in body:
                code, text = int(body[:2], 16), decode(body[3:], apostrophes)
                if code in PER_CHAR:
                    for b in text:
                        out += bytes([code, b])
                else:
                    for m in re.finditer(rb"[^ ]+|[ ]+", text):
                        if m.group()[0] != 0x20:
                            out.append(code)
                        out += m.group()
            else:
                out.append(int(body, 16))
            i = end + 1
        elif ch in bakfont.ACCENTS:
            out += (bakfont.ACCENTS[ch][1] + "'").encode() if apostrophes else bakfont.ENCODE[ch].encode()
            i += 1
        else:
            b = ch.encode("latin-1")
            if b[0] >= 0x80:
                raise ValueError("character not in the game fonts: %r" % ch)
            out += b
            i += 1
    return bytes(out)


# ---------------------------------------------------------------------------------------------------------------
# books

def book_units(data):
    """Yields (unit id, page, start, end) for each paragraph's text span (after its 0xf1 record)."""
    n = struct.unpack_from("<H", data, 4)[0]
    offs = struct.unpack_from("<%dI" % n, data, 6)
    for p, o in enumerate(offs):
        start = 4 + o
        end = 4 + (offs[p + 1] if p + 1 < n else len(data) - 4)
        nd, ni = struct.unpack_from("<HH", data, start + 20)
        j, para, span = start + 56 + 8 * (nd + ni), 0, None
        while j < end:
            c = data[j]
            if c in (0xF0, 0xF1):
                if span is not None:
                    yield "p%d.%d" % (p, para), p, span, j
                    para += 1
                span = j + 17 if c == 0xF1 else None
                j = j + 17 if c == 0xF1 else j + 1
            elif c == 0xF4:
                j += 11
            else:
                j += 1


def book_text(data, start, end):
    """Paragraph bytes -> escaped line, style records as {s1}/{s5}."""
    out, j = [], start
    while j < end:
        if data[j] == 0xF4:
            rec = data[j + 1:j + 11]
            assert rec[:8] == bytes(8) and rec[9] == 0, rec.hex()
            out.append("{s%d}" % rec[8])
            j += 11
        else:
            k = j
            while k < end and data[k] != 0xF4:
                k += 1
            out.append(encode(data[j:k]))
            j = k
    return "".join(out)


def book_bytes(s, apostrophes=False):
    parts = re.split(r"\{s(\d)\}", s)
    out = bytearray(decode(parts[0], apostrophes))
    for k in range(1, len(parts), 2):
        out += b"\xf4" + bytes(8) + bytes([int(parts[k]), 0]) + decode(parts[k + 1], apostrophes)
    return bytes(out)


def build_book(data, texts):
    """texts: unit id -> new paragraph bytes. Rebuilds pages and their offsets."""
    n = struct.unpack_from("<H", data, 4)[0]
    offs = struct.unpack_from("<%dI" % n, data, 6)
    units = {}
    for uid, p, a, b in book_units(data):
        units.setdefault(p, []).append((uid, a, b))
    pages = []
    for p, o in enumerate(offs):
        start = 4 + o
        end = 4 + (offs[p + 1] if p + 1 < n else len(data) - 4)
        page, pos = bytearray(), start
        for uid, a, b in units.get(p, []):
            page += data[pos:a] + texts.get(uid, data[a:b])
            pos = b
        page += data[pos:end]
        pages.append(bytes(page))
    first = 2 + 4 * n
    assert offs[0] == first, "book with data between the offset table and page 0"
    new_offs, pos = [], first
    for pg in pages:
        new_offs.append(pos)
        pos += len(pg)
    body = struct.pack("<H", n) + struct.pack("<%dI" % n, *new_offs) + b"".join(pages)
    return struct.pack("<I", len(body)) + body


# ---------------------------------------------------------------------------------------------------------------
# dialogs

def dialog_snippets(data):
    n = struct.unpack_from("<H", data, 0)[0]
    pos = 2 + 8 * n
    while pos < len(data):
        no, na, tl = struct.unpack_from("<BBH", data, pos + 5)
        t = pos + 9 + 10 * no + 10 * na
        yield pos, no, t, tl
        pos = t + tl


def build_dialog(data, texts):
    """texts: snippet offset -> new text bytes (without the NUL)."""
    n = struct.unpack_from("<H", data, 0)[0]
    snips = list(dialog_snippets(data))
    remap, parts, pos = {}, [], 2 + 8 * n
    for s, no, t, tl in snips:
        remap[s] = pos
        text = data[t:t + tl]
        if s in texts:
            assert tl and text[-1] == 0
            text = texts[s] + b"\0"
        part = bytearray(data[s:t]) + text
        struct.pack_into("<H", part, 7, len(text))
        parts.append((no, part))
        pos += len(part)
    out = bytearray(struct.pack("<H", n))
    for i in range(n):
        key, off = struct.unpack_from("<II", data, 2 + 8 * i)
        out += struct.pack("<II", key, remap[off])
    for no, part in parts:
        for k in range(no):
            at = 9 + 10 * k + 6
            off = struct.unpack_from("<I", part, at)[0]
            if off and not off & 0x80000000:
                struct.pack_into("<I", part, at, remap[off])
        out += part
    return bytes(out)


# ---------------------------------------------------------------------------------------------------------------
# resources <-> units

def units(name, data):
    """Yields (unit id, escaped English line) for a resource."""
    if name.endswith(".BOK"):
        for uid, p, a, b in book_units(data):
            yield uid, book_text(data, a, b)
    elif name in bakui.RESOURCES:
        for uid, s in bakui.strings(name, data):
            yield uid, encode(s)
    elif name.endswith(".DDX"):
        for s, no, t, tl in dialog_snippets(data):
            if tl > 1:
                assert data[t + tl - 1] == 0
                yield str(s), encode(data[t:t + tl - 1])


def rebuild(name, data, translated, apostrophes=False, widths=None):
    """widths (BOOK.FNT advances) moves the book ornaments and adds pages to fit the new text."""
    if name.endswith(".BOK"):
        book = build_book(data, {u: book_bytes(s, apostrophes) for u, s in translated.items()})
        return booklayout.fit(data, book, widths) if widths else book
    if name in bakui.RESOURCES:
        return bakui.rebuild(name, data, {u: decode(s, apostrophes) for u, s in translated.items()})
    return build_dialog(data, {int(u): decode(s, apostrophes) for u, s in translated.items()})


def text_resources(res):
    return [n for n in res if n.endswith((".BOK", ".DDX")) or n in bakui.RESOURCES]


def read_lang(path):
    """Translation file -> {unit id: (english, translation or None)}."""
    out, uid, en = {}, None, None
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if line.startswith("@ "):
                uid = line[2:]
            elif line.startswith("< "):
                en = line[2:]
            elif line.startswith(">"):
                tr = line[2:] if line.startswith("> ") else ""
                out[uid] = (en, tr or None)
    return out


def write_lang(path, name, items, old):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("# %s\n" % name)
        for uid, en in items:
            tr = old.get(uid, (None, None))[1] or ""
            f.write("\n@ %s\n< %s\n> %s\n" % (uid, en, tr))


def check_markup(en, tr):
    """Problems a translation must not have: lost names or speakers, a changed paragraph style, special voices
    (e1/e3) or control bytes added or dropped. Italics ({f3:...}, {s5}) may move freely."""
    errs = []
    if en.startswith("{s") and en[:4] != tr[:4]:
        errs.append("the paragraph must start with %s" % en[:4])
    if sorted(set(re.findall(r"@\d", en))) != sorted(set(re.findall(r"@\d", tr))):
        errs.append("names %s -> %s" % (re.findall(r"@\d", en), re.findall(r"@\d", tr)))
    if len(re.findall(r"@(?!\d)", en)) != len(re.findall(r"@(?!\d)", tr)):
        errs.append("a bare @ (a name filled in by the game) was added or dropped")
    # a heading (#Speaker# or #Shop name#) stays where it is; shop names may be translated
    if len(re.findall(r"#[^#]*#", en)) != len(re.findall(r"#[^#]*#", tr)) or en.startswith("#") != tr.startswith("#"):
        errs.append("heading %s -> %s" % (re.findall(r"#[^#]*#", en), re.findall(r"#[^#]*#", tr)))
    # {f1} emphasises one word (up to the next space or {f0}): its count follows the words, not the English
    keep = r"\{(?:e1|e3|f2):|\{(?!f1\})[0-9a-f]{2}\}"
    if ("{f1}" in en) != ("{f1}" in tr):
        errs.append("{f1} (emphasis) added or dropped")
    if sorted(re.findall(keep, en)) != sorted(re.findall(keep, tr)):
        errs.append("control codes %s -> %s" % (re.findall(keep, en), re.findall(keep, tr)))
    if en.startswith("\\t") != tr.startswith("\\t"):
        errs.append("leading tab")
    return errs


def apply_patch(lang, patch):
    """Copies the "> " lines of a patch file into the translation files."""
    todo, name, uid = {}, None, None
    with open(patch, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if line.startswith("# "):
                name = line[2:].strip()
            elif line.startswith("@ "):
                uid = line[2:].strip()
            elif line.startswith("> "):
                todo.setdefault(name, {})[uid] = line[2:]
    for name, tr in todo.items():
        path = os.path.join(lang, name + ".txt")
        with open(path, encoding="utf-8") as f:
            lines = f.read().split("\n")
        uid, done = None, set()
        for i, line in enumerate(lines):
            if line.startswith("@ "):
                uid = line[2:]
            elif line.startswith(">") and uid in tr:
                lines[i] = "> " + tr[uid]
                done.add(uid)
        if set(tr) - done:
            sys.exit("%s: unknown ids %s" % (name, sorted(set(tr) - done)))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines))
        print("%s: %d" % (name, len(done)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "extract", "build", "apply", "todo"])
    ap.add_argument("--patch")
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--game", default=os.path.join(ROOT, "game", "krondor"))
    ap.add_argument("--lang", default=os.path.join(ROOT, "lang", "it"))
    ap.add_argument("--out")
    ap.add_argument("--apostrophes", action="store_true", help="a' e' instead of drawn accented letters")
    args = ap.parse_args()
    if args.cmd == "apply":
        apply_patch(args.lang, args.patch)
        return
    if args.cmd == "todo":
        # the untranslated texts of one resource (--patch names it), to write the next patch from
        entries = read_lang(os.path.join(args.lang, args.patch + ".txt"))
        memory = {}
        for fn in os.listdir(args.lang):
            if fn.endswith(".txt"):
                memory.update({en: t for en, t in read_lang(os.path.join(args.lang, fn)).values() if t})
        left = [(u, en) for u, (en, t) in entries.items() if not t and en not in memory]
        for uid, en in left[:args.limit]:
            print("@ %s\n< %s" % (uid, en))
        print("# %d left" % len(left))
        return
    res = bakres.read(os.path.join(args.game, "KRONDOR.001"))

    if args.cmd == "check":
        bad = 0
        for name in text_resources(res):
            us = dict(units(name, res[name]))
            same = rebuild(name, res[name], us) == res[name]
            if not same:
                bad += 1
                print("round trip differs:", name)
        words = sum(len(s.split()) for n in text_resources(res) for _, s in units(n, res[n]))
        print("%d resources, %d differ, %d words" % (len(text_resources(res)), bad, words))
        sys.exit(1 if bad else 0)

    if args.cmd == "extract":
        os.makedirs(args.out, exist_ok=True)
        for name in text_resources(res):
            path = os.path.join(args.out, name + ".txt")
            old = read_lang(path) if os.path.exists(path) else {}
            write_lang(path, name, list(units(name, res[name])), old)
        print(args.out)

    if args.cmd == "build":
        os.makedirs(args.out, exist_ok=True)
        errors = 0
        fonts = {fn: bakfont.Font(res[fn]) for fn in ("BOOK.FNT", "GAME.FNT", "PUZZLE.FNT")}
        if not args.apostrophes:
            for fn, font in fonts.items():
                font.add_accents()
                with open(os.path.join(args.out, fn), "wb") as f:
                    f.write(font.pack())
        with open(os.path.join(args.game, "KRONDOR.EXE"), "rb") as f:
            exe = bakexe.translate(f.read(), lambda s: decode(s, args.apostrophes))
        with open(os.path.join(args.out, "KRONDOR.EXE"), "wb") as f:
            f.write(exe)
        for name, data in bakart.build(res, fonts["GAME.FNT"]).items():
            with open(os.path.join(args.out, name), "wb") as f:
                f.write(data)
        widths = {c: w for c, (w, _) in fonts["BOOK.FNT"].glyphs.items()}
        langs = {name: read_lang(os.path.join(args.lang, name + ".txt")) for name in text_resources(res)
                 if os.path.exists(os.path.join(args.lang, name + ".txt"))}
        # translation memory: an English text translated anywhere is reused where it repeats
        memory = {en: t for entries in langs.values() for en, t in entries.values() if t}
        done = total = 0
        for name, entries in langs.items():
            current = dict(units(name, res[name]))
            tr = {}
            for uid, (en, t) in entries.items():
                total += 1
                t = t or memory.get(en)
                if not t:
                    continue
                done += 1
                if current.get(uid) != en:
                    print("%s @%s: the English text does not match the game" % (name, uid))
                    errors += 1
                    continue
                for e in check_markup(en, t):
                    print("%s @%s: %s" % (name, uid, e))
                    errors += 1
                tr[uid] = t
            # requester buttons do not grow: the label must fit the widget (GAME.FNT)
            for uid, w in bakui.widths(name, res[name]).items():
                if uid in tr and w >= 20:
                    px = sum(fonts["GAME.FNT"].glyphs.get(c, (0,))[0] for c in decode(tr[uid], args.apostrophes))
                    if px > w - 2:
                        print("%s @%s: %r is %d px, the button %d px" % (name, uid, tr[uid], px, w))
                        errors += 1
            if tr:
                with open(os.path.join(args.out, name), "wb") as f:
                    f.write(rebuild(name, res[name], tr, args.apostrophes, widths))
        print("%d of %d texts translated" % (done, total))
        if errors:
            sys.exit("%d errors" % errors)
        print(args.out)


if __name__ == "__main__":
    main()

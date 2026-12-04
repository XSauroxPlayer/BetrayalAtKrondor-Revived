"""Lines per paragraph of the translated books against the original, to spot texts that grow too much.

    python tools/bookfit.py [--built scratch/it_test] [C44.BOK ...]
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bakfont  # noqa: E402
import bakres  # noqa: E402
import booklayout  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", default=os.path.join(ROOT, "game", "krondor"))
    ap.add_argument("--built", default=os.path.join(ROOT, "scratch", "it_test"))
    ap.add_argument("books", nargs="*")
    args = ap.parse_args()
    res = bakres.read(os.path.join(args.game, "KRONDOR.001"))
    font = bakfont.Font(res["BOOK.FNT"])
    font.add_accents()
    widths = {c: w for c, (w, _) in font.glyphs.items()}
    books = args.books or sorted(f for f in os.listdir(args.built) if f.endswith(".BOK"))
    for name in books:
        new = open(os.path.join(args.built, name), "rb").read()
        en, it = booklayout._lines(res[name], widths), booklayout._lines(new, widths)
        a = collections.Counter(k for k, *_ in en)
        b = collections.Counter(k for k, *_ in it)
        pages = (len(booklayout.split_pages(res[name])), len(booklayout.split_pages(new)))
        grown = ["p0.%d %d>%d" % (k, a[k], b[k]) for k in sorted(a) if b[k] > a[k]]
        print("%s pages %d->%d, lines %d->%d %s" % (name, pages[0], pages[1], len(en), len(it), " ".join(grown)))


if __name__ == "__main__":
    main()

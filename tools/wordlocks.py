"""Italian answers for the word lock chests (DIAL_Z17.DDX): builds the letter wheels for each answer.

A lock text is ANSWER, a line '#', the wheels as rows (column n of every row is wheel n), '#', then the riddle.
The source file has one lock per block: '@ id', '= ANSWER', '> riddle' (with \\n for line breaks). The wheels
keep the original number of rows; when the answer is unchanged the original wheels are kept too.

    python tools/wordlocks.py lang/patches/017-serrature.src lang/patches/017-serrature.txt
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import baktext  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DECOYS = "AAEEIIOOLRNSTCDMPGUVBF"


def read_source(path):
    locks, uid = {}, None
    for line in open(path, encoding="utf-8").read().splitlines():
        if line.startswith("@ "):
            uid = line[2:].strip()
            locks[uid] = ["", ""]
        elif line.startswith("= "):
            locks[uid][0] = line[2:].strip()
        elif line.startswith("> "):
            locks[uid][1] = line[2:]
    return locks


def wheels(answer, rows, seed):
    rng = random.Random(seed)
    columns = []
    for ch in answer:
        if ch == " ":
            columns.append([" "] * rows)
            continue
        others = [c for c in dict.fromkeys(rng.sample(DECOYS, len(DECOYS))) if c != ch][:rows - 1]
        col = others[:]
        col.insert(rng.randrange(rows), ch)
        columns.append(col)
    return ["".join(col[r] for col in columns) for r in range(rows)]


def main():
    src, out = sys.argv[1], sys.argv[2]
    english = baktext.read_lang(os.path.join(ROOT, "lang", "it", "DIAL_Z17.DDX.txt"))
    lines = ["# DIAL_Z17.DDX"]
    for uid, (answer, riddle) in read_source(src).items():
        en_answer, en_rows = english[uid][0].split("\\n#\\n")[:2]
        rows = en_rows.split("\\n")
        if answer != en_answer:
            if len(answer) > 10 or not all(c == " " or "A" <= c <= "Z" for c in answer):
                sys.exit("%s: the answer must be at most 10 letters A-Z" % uid)
            rows = wheels(answer, len(rows), uid)
        lines += ["@ " + uid, "> " + "\\n".join([answer, "#"] + rows + ["#", riddle])]
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(out, len(lines) // 2)


if __name__ == "__main__":
    main()

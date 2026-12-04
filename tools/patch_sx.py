"""Patches SX.OVL (the sound driver library of Betrayal at Krondor 1.02).

    python tools/patch_sx.py <SX.OVL in> <SX.OVL out>

ASB: (digital Sound Blaster driver, used with soundDrv = SNDBLAST.DRV) finds the card's IRQ by playing one
DMA byte and waiting for the interrupt with a bare 0x800-iteration loop. On a CPU faster than about a 486/25
(DOSBox cycles above ~25000) the loop ends before the interrupt, detection fails, the game unloads the driver
and the driver's shutdown writes the never-saved vectors (0000:0000) to INT 10h, 0Dh and 74h: the game hangs
on "Loading Betrayal at Krondor...". The patch adds an `in al,dx` to each iteration, so the wait lasts about
0x800 port reads (~1-2 ms on real hardware and in DOSBox) whatever the CPU speed. Same length.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dynlzw  # noqa: E402

ASB_PATCH_AT = 0x164A
ASB_ORIGINAL = bytes.fromhex(
    "b90008"          # mov cx, 0800h
    "2ec606440000"    # mov byte cs:[44h], 0
    "2e803e440000"    # l: cmp byte cs:[44h], 0
    "e1f8"            # loope l
)
ASB_PATCHED = bytes.fromhex(
    "2ea24400"        # mov cs:[44h], al      (al = 0: dsp_write returns the byte it wrote)
    "b90008"          # mov cx, 0800h
    "ec"              # l: in al, dx          (DSP write status port, ~1 us)
    "2e803e440000"    # cmp byte cs:[44h], 0
    "e1f7"            # loope l
    "90"              # nop
)
assert len(ASB_ORIGINAL) == len(ASB_PATCHED)


def patch(data):
    asb = bytearray(dynlzw.read_chunk(data, b"ASB:"))
    current = bytes(asb[ASB_PATCH_AT:ASB_PATCH_AT + len(ASB_ORIGINAL)])
    if current == ASB_PATCHED:
        return data
    if current != ASB_ORIGINAL:
        raise ValueError(f"ASB: unexpected bytes at {ASB_PATCH_AT:#x}: {current.hex()}")
    asb[ASB_PATCH_AT:ASB_PATCH_AT + len(ASB_ORIGINAL)] = ASB_PATCHED
    out = dynlzw.replace_chunk(data, b"ASB:", bytes(asb))
    assert dynlzw.read_chunk(out, b"ASB:") == bytes(asb)
    return out


def main():
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, "rb") as f:
        data = f.read()
    with open(dst, "wb") as f:
        f.write(patch(data))
    print(f"{dst}: ASB: IRQ detection wait patched")


if __name__ == "__main__":
    main()

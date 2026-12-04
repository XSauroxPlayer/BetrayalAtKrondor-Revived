"""Reads and writes the game's resource archive: KRONDOR.001 + its index KRONDOR.RMF.

KRONDOR.RMF: uint32 1, uint16 4, "krondor.001" padded to 13 bytes, uint16 count, then count x (uint32 name hash,
uint32 offset into KRONDOR.001). KRONDOR.001: at each offset a 13-byte NUL-padded name, uint32 size, the data.
"""
import struct


def read(archive_path):
    """Returns the resources as an ordered dict name -> bytes."""
    with open(archive_path, "rb") as f:
        d = f.read()
    res, pos = {}, 0
    while pos < len(d):
        name = d[pos:pos + 13].split(b"\0")[0].decode("ascii")
        size = struct.unpack_from("<I", d, pos + 13)[0]
        res[name] = d[pos + 17:pos + 17 + size]
        pos += 17 + size
    return res


def read_index(rmf_path):
    with open(rmf_path, "rb") as f:
        d = f.read()
    head = d[:6 + 13]
    count = struct.unpack_from("<H", d, 19)[0]
    entries = [struct.unpack_from("<II", d, 21 + 8 * i) for i in range(count)]
    return head, entries, d[21 + 8 * count:]


def write(archive_path, rmf_path, res):
    """Rewrites both files: resources in the same order, index offsets updated (hashes kept)."""
    head, entries, tail = read_index(rmf_path)
    with open(archive_path, "rb") as f:
        old = f.read()
    old_names = {}
    for h, off in entries:
        old_names[old[off:off + 13].split(b"\0")[0].decode("ascii")] = h
    out, offsets = bytearray(), {}
    for name, data in res.items():
        offsets[name] = len(out)
        out += name.encode("ascii").ljust(13, b"\0") + struct.pack("<I", len(data)) + data
    idx = bytearray(head) + struct.pack("<H", len(entries))
    for h, off in entries:
        name = old[off:off + 13].split(b"\0")[0].decode("ascii")
        idx += struct.pack("<II", h, offsets[name])
    with open(archive_path, "wb") as f:
        f.write(out)
    with open(rmf_path, "wb") as f:
        f.write(idx + tail)

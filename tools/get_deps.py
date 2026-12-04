"""Downloads the third-party parts of the game folder into deps/ (once) and checks them.

    python tools/get_deps.py

deps/dosbox-staging-v0.83.1/   DOSBox Staging 0.83.1 for Windows x64 (GPL-2.0-or-later), unpacked
deps/GeneralUser-GS.sf2        GeneralUser GS 2.0.3 by S. Christian Collins (free to use and redistribute)
deps/GeneralUser-GS-LICENSE.txt
deps/innoextract/              innoextract 1.9 (zlib license), to unpack the GOG installer without running it
"""
import hashlib
import os
import shutil
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEPS = os.path.join(ROOT, "deps")
DOSBOX_VERSION = "v0.83.1"
GENERALUSER_COMMIT = "684543d5e5efaef08d02be50dcda8d552478fa60"
FILES = [
    ("dosbox-staging-windows-x64-v0.83.1.zip",
     "https://github.com/dosbox-staging/dosbox-staging/releases/download/v0.83.1/dosbox-staging-windows-x64-v0.83.1.zip",
     "22026101687c74f6d7b5443a114a3236f419d3651b20d09aec973031e8a1aec0"),
    ("GeneralUser-GS.sf2",
     f"https://raw.githubusercontent.com/mrbumpy409/GeneralUser-GS/{GENERALUSER_COMMIT}/GeneralUser-GS.sf2",
     "9575028c7a1f589f5770fccc8cff2734566af40cd26ed836944e9a5152688cfe"),
    ("GeneralUser-GS-LICENSE.txt",
     f"https://raw.githubusercontent.com/mrbumpy409/GeneralUser-GS/{GENERALUSER_COMMIT}/documentation/LICENSE.txt",
     "7b32efefdf95ce38a043799f0659853ddc00fbaa14d8c50f0aca16b9b8b405be"),
    ("innoextract-1.9-windows.zip",
     "https://github.com/dscharrer/innoextract/releases/download/1.9/innoextract-1.9-windows.zip",
     "6989342c9b026a00a72a38f23b62a8e6a22cc5de69805cf47d68ac2fec993065"),
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main():
    os.makedirs(DEPS, exist_ok=True)
    for name, url, digest in FILES:
        path = os.path.join(DEPS, name)
        if not os.path.exists(path) or sha256(path) != digest:
            print(f"downloading {url}")
            req = urllib.request.Request(url, headers={"User-Agent": "krondor-revived-build"})
            with urllib.request.urlopen(req) as r, open(path + ".part", "wb") as f:
                shutil.copyfileobj(r, f)
            os.replace(path + ".part", path)
        if sha256(path) != digest:
            sys.exit(f"{name}: wrong SHA-256, not using it")
    dosbox = os.path.join(DEPS, f"dosbox-staging-{DOSBOX_VERSION}")
    if not os.path.exists(os.path.join(dosbox, "dosbox.exe")):
        with zipfile.ZipFile(os.path.join(DEPS, FILES[0][0])) as z:
            z.extractall(DEPS)
    inno = os.path.join(DEPS, "innoextract")
    if not os.path.exists(os.path.join(inno, "innoextract.exe")):
        with zipfile.ZipFile(os.path.join(DEPS, FILES[3][0])) as z:
            z.extractall(inno)
    print(DEPS)


if __name__ == "__main__":
    main()

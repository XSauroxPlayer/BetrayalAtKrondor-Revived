"""Builds the portable Betrayal at Krondor folder.

    python tools/build.py [--out game] [--installer gog/setup_betrayal_at_krondor_*.exe]

Needs the GOG installer in gog/ (it is unpacked with innoextract, never run). DOSBox Staging, the GeneralUser GS
soundfont and innoextract come from deps/ (tools/get_deps.py downloads them; build.py runs it when needed).

Layout of the result:
    Krondor.exe            launcher (built by build.bat, copied if present)
    krondor.ini            settings read by the launcher
    Manual.pdf             game manual (from the GOG installer)
    README-Revived.txt
    dosbox/                DOSBox Staging, portable (dosbox-staging.conf next to dosbox.exe)
    dosbox/soundfonts/     GeneralUser GS (General MIDI music)
    krondor/               drive C: the installed game, saves in krondor/GAMES
    lang/en, lang/it       game texts per language (original KRONDOR.EXE; Italian KRONDOR.EXE and resources)
    cd/                    drive D: bak.cue + bak.bin (data track) + music/bakNN.ogg (CD audio tracks 2-63)

Nothing is installed and nothing is written outside the output folder.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import get_deps  # noqa: E402
import patch_sx  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRATCH = os.path.join(ROOT, "scratch")
DEPS = get_deps.DEPS
INNOEXTRACT = os.path.join(DEPS, "innoextract", "innoextract.exe")
DOSBOX = os.path.join(DEPS, f"dosbox-staging-{get_deps.DOSBOX_VERSION}")
SOUNDFONT = os.path.join(DEPS, "GeneralUser-GS.sf2")

# Files of the installed game (same bytes in the GOG and in the 1997 free release).
GAME_FILES = [
    "ADL.DRV", "GENMIDI.DRV", "MT32.DRV", "SNDBLAST.DRV", "STD.DRV",
    "FRP.SX", "VMCODE.OVL", "STARTUP.GAM", "KRONDOR.001", "KRONDOR.EXE", "KRONDOR.RMF",
    "INSTALL.EXE", "INSTALL.HLP", "INSTALL.SCR", "INSTALL.TXT",
]

# RESOURCE.CFG as written by INSTALL for a full CD install; Krondor.exe rewrites soundDrv from krondor.ini.
RESOURCE_CFG = (
    " soundDrv  = SNDBLAST.DRV\r\n"
    " mouseDrv = none\r\n"
    " memoryDrv = none\r\n"
    " joyDrv    = none\r\n"
    "\tminEMS = 1024\r\n"
    "\tminCPU = 386\r\n"
    "\tminDOS = 500\r\n"
    "\tsize = 15000\r\n"
    "\tcd=yes\r\n"
    " nonrotatingmap = 1\r\n"
    " \r\n"
)


def extract_installer(installer):
    """Unpacks the GOG installer's app\\ folder into scratch/gog_extract (once)."""
    dest = os.path.join(SCRATCH, "gog_extract")
    app = os.path.join(dest, "app")
    if os.path.exists(os.path.join(app, "KRONDOR.EXE")) and os.path.exists(os.path.join(app, "bak.gog")):
        return app
    if not os.path.exists(INNOEXTRACT):
        sys.exit(f"innoextract not found: {INNOEXTRACT}")
    subprocess.run([INNOEXTRACT, "-s", "-d", dest, "-I", "app", installer], check=True)
    return app


def write_cue(path, tracks):
    lines = ['FILE "bak.bin" BINARY', "  TRACK 01 MODE1/2352", "    INDEX 01 00:00:00"]
    for n, name in tracks:
        lines += [f'FILE "music\\{name}" OGG', f"  TRACK {n:02d} AUDIO", "    INDEX 01 00:00:00"]
    with open(path, "w", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")


def copy_tree(src, dst, skip=()):
    for dirpath, _, files in os.walk(src):
        rel = os.path.relpath(dirpath, src)
        for name in files:
            if name in skip:
                continue
            os.makedirs(os.path.join(dst, rel), exist_ok=True)
            shutil.copy2(os.path.join(dirpath, name), os.path.join(dst, rel, name))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "game"))
    ap.add_argument("--installer", default=None)
    args = ap.parse_args()

    installer = args.installer or next(iter(sorted(glob.glob(os.path.join(ROOT, "gog", "setup_betrayal_at_krondor_*.exe")))), None)
    if not installer:
        sys.exit("GOG installer not found in gog/")
    if not all(os.path.exists(p) for p in (INNOEXTRACT, os.path.join(DOSBOX, "dosbox.exe"), SOUNDFONT)):
        get_deps.main()

    app = extract_installer(installer)
    out = os.path.abspath(args.out)
    game, cd = os.path.join(out, "krondor"), os.path.join(out, "cd")

    # krondor/ (C:). Saves in krondor/GAMES survive a rebuild.
    os.makedirs(os.path.join(game, "GAMES"), exist_ok=True)
    for name in GAME_FILES:
        shutil.copy2(os.path.join(app, name), os.path.join(game, name))
    # the Sound Blaster driver hangs the game on fast CPUs: see tools/patch_sx.py
    with open(os.path.join(app, "SX.OVL"), "rb") as f:
        sx = patch_sx.patch(f.read())
    with open(os.path.join(game, "SX.OVL"), "wb") as f:
        f.write(sx)
    with open(os.path.join(game, "DRIVE.CFG"), "wb") as f:
        f.write(b"C\r\nD\r\n")
    resource = os.path.join(game, "RESOURCE.CFG")
    if not os.path.exists(resource):  # Krondor.exe rewrites it from krondor.ini at every start
        with open(resource, "w", newline="") as f:
            f.write(RESOURCE_CFG)
    cfg = os.path.join(game, "KRONDOR.CFG")
    if not os.path.exists(cfg):  # in-game preferences, kept across rebuilds
        shutil.copy2(os.path.join(app, "__support", "save", "KRONDOR.CFG"), cfg)

    # lang/: the files of each language; Krondor.exe copies the chosen ones into krondor/ (see launcher.c)
    lang = os.path.join(out, "lang")
    shutil.rmtree(lang, ignore_errors=True)
    os.makedirs(os.path.join(lang, "en"))
    shutil.copy2(os.path.join(app, "KRONDOR.EXE"), os.path.join(lang, "en", "KRONDOR.EXE"))
    subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "baktext.py"), "build", "--game", game,
                    "--lang", os.path.join(ROOT, "lang", "it"), "--out", os.path.join(lang, "it")], check=True)

    # cd/ (D:): data track + CD audio.
    os.makedirs(os.path.join(cd, "music"), exist_ok=True)
    shutil.copy2(os.path.join(app, "bak.gog"), os.path.join(cd, "bak.bin"))
    tracks = []
    for path in sorted(glob.glob(os.path.join(app, "music", "bak*.ogg"))):
        name = os.path.basename(path)
        shutil.copy2(path, os.path.join(cd, "music", name))
        tracks.append((int(name[3:5]), name))
    write_cue(os.path.join(cd, "bak.cue"), tracks)

    # dosbox/ (portable: the primary config sits next to dosbox.exe).
    dosbox_out = os.path.join(out, "dosbox")
    copy_tree(DOSBOX, dosbox_out, skip=("dosbox_with_debugger.exe",))
    shutil.copy2(os.path.join(ROOT, "src", "dosbox-staging.conf"), os.path.join(dosbox_out, "dosbox-staging.conf"))
    sf_dir = os.path.join(dosbox_out, "soundfonts")
    os.makedirs(sf_dir, exist_ok=True)
    shutil.copy2(SOUNDFONT, os.path.join(sf_dir, "GeneralUser-GS.sf2"))
    shutil.copy2(os.path.join(DEPS, "GeneralUser-GS-LICENSE.txt"), os.path.join(sf_dir, "GeneralUser-GS-LICENSE.txt"))

    # Top level.
    shutil.copy2(os.path.join(app, "Manual.pdf"), os.path.join(out, "Manual.pdf"))
    ini = os.path.join(out, "krondor.ini")
    if not os.path.exists(ini):
        shutil.copy2(os.path.join(ROOT, "src", "krondor.ini"), ini)
    for src, name in ((os.path.join(ROOT, "docs", "README-Revived.txt"), "README-Revived.txt"),
                      (os.path.join(ROOT, "launcher", "build", "Release", "Krondor.exe"), "Krondor.exe")):
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(out, name))
    print(out)


if __name__ == "__main__":
    main()

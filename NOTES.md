# Betrayal at Krondor: port notes

## Sources (local, not in git)

| Path | What it is |
| --- | --- |
| `Betrayal_at_Krondor\` | Sierra's 1997 free release ("KRONDORZ.EXE" self-extractor), already installed: game v1.02 CD, no CD audio. |
| `krondorz setup.exe` | Sierra 16-bit Windows Pre-Setup stub (1996-11-27, 32592 bytes) from that free release: it only added Win3.1 icons and needs `setup.sol`/`sierra.inf` (absent). Not a game, not needed. |
| `gog\setup_betrayal_at_krondor_2.1.0.19.exe` | GOG installer (Inno Setup 5.5; unpacked with innoextract 1.9, never run). |
| `gog\*.zip` | GOG extras: manuals, reference card, Midkemia map, wallpapers, avatars. |

The game files are byte-identical (MD5) in the free release and in GOG. One game, English only.

## Game files

- `KRONDOR.EXE` (456048 bytes, "Version 1.02 CD", Borland C++ 1991): 16-bit real-mode DOS, needs 1024 KB EMS and a 386.
  It installs its own timer (INT 8, PIT reprogrammed, old vector kept at its CS:14F8) and keyboard (INT 9) handlers.
- `KRONDOR.001` (11.5 MB data), `STARTUP.GAM`, `FRP.SX` (sound effects), `KRONDOR.RMF` (resource map),
  `VMCODE.OVL` (video drivers, "OVL:" container), `SX.OVL` (sound drivers, see below).
- `*.DRV` (about 100 bytes each) are only descriptors: `E9 xx xx` jump, `21 43 65 87` magic, a type byte, a name
  ("dude" for music drivers), the card name, `98 BA DC FE`, version and ports. The code comes from `SX.OVL`.
- `RESOURCE.CFG` (text): `soundDrv` = `SNDBLAST.DRV` (Sound Blaster: digitized effects and voices + FM music),
  `GENMIDI.DRV`, `MT32.DRV`, `ADL.DRV` or `STD.DRV`; one driver for effects and music. `cd=yes`, `nonrotatingmap`,
  optional `TEMPDRIVE`. `INSTALL.EXE` (Dynamix Install/Setup 3.646) only rewrites this file; it does not patch drivers.
- `DRIVE.CFG`: hard disk letter, CR LF, CD letter (`C\r\nD\r\n`).
- `KRONDOR.CFG` (5 bytes) = the in-game Preferences: step size (0-2), turn size (0-2), detail (0-3), text speed (0-2)
  and a flag byte for the five boxes Sound, Music, Combat Music, CD Music, Introduction. GOG default
  `02 01 03 00 1F` matches the Preferences screen: large steps, medium turns, maximum detail, text "wait", all boxes
  on. Bit 0x10 is CD Music (verified: cleared = silence when only CD audio is enabled); the other bits are not mapped.
- Saves: `GAMES\`; scratch state: `TEMP.GAM`.

## GOG CD image

`bak.inst` is a cue sheet: track 1 = `bak.gog` (MODE1/2352 raw, 93.6 MB), tracks 2-63 = `music\bakNN.ogg`. To read
the data track as an ISO keep bytes 16..2063 of each 2352-byte sector. It holds the game files, `KRONDOR.NHB` (the
exe), `INTRVIEW\INTRVIEW.AVI` (Feist interview, Video for Windows), `HINTS\` (Win3.1 Multimedia Viewer hint book),
`WINVIDEO\` and `ZZZ.PAD` filler. Our `cd\bak.cue` points at `bak.bin` (= `bak.gog`) and the OGG files, which
DOSBox Staging plays directly. The CD tracks do not loop (original behaviour).

GOG runs the game in DOSBox 0.74 with `MT32.DRV`, `cycles=max`, sb16 220/7/1/5, mpu401 intelligent.

## SX.OVL and the Sound Blaster freeze

`SX.OVL` is a Dynamix chunk container: `SSM:` (bit 31 of the size = container) holding `GMD:` (General MIDI),
`SBP:`, `M32:`, `NLD:`, `ADL:` (AdLib/OPL music), `PRO:`, `PS1:`, `STD:`, `ASB:` (digital Sound Blaster,
"audblast"), `ADS:`, `APA:`, `001:`, `003:`, `004:`. Data chunk = method byte (2 = LZW) + uint32 unpacked size +
stream. LZW: LSB-first codes, 9 to 12 bits, 256 = clear (skips to the end of the current group of 8 codes), table
starts at 257, a new entry for every code after the first one, the width grows when the table reaches 2^width.
`tools/dynlzw.py` decodes and encodes it; re-encoding every chunk of the original file gives the same bytes.

Symptom: with `soundDrv = SNDBLAST.DRV` the game stops at "Loading Betrayal at Krondor... please wait" (CPU idle) when
DOSBox runs faster than about 20000-25000 cycles (works at 12000 and 20000, hangs at 30000 and max), in DOSBox
Staging 0.83.1 and in GOG's DOSBox 0.74 alike. Forum advice was `cycles=12000`.

Found by reading the emulated RAM of the frozen DOSBox process (the log prints the host address of guest memory):
INT 10h, 0Dh and 74h were 0000:0000 and RAM did not change. The `ASB:` driver sat in a freed memory block; its
shutdown routine (dispatch entry 2, offset 09F8h) restores INT 10h/0Dh/74h from CS:9A/92/96, which its install
(1435h) had never filled. Its init (entry 0, 13E6h) calls the detection at 14CCh: DSP reset (14EBh), E0h test,
version (E1h), then IRQ detection at 15E3h: it hooks IRQ 2, 3, 5 and 7, programs DMA channel 1 for one byte, sends
time constant 64h and command 14h (8-bit single-cycle DMA, 1 byte, about 156 us), then waits for the interrupt:

```
164A: B9 00 08            mov cx, 0800h
164D: 2E C6 06 44 00 00   mov byte cs:[44h], 0
1653: 2E 80 3E 44 00 00   cmp byte cs:[44h], 0      ; set by the IRQ handler
1659: E1 F8               loope 1653h
```

2048 bare iterations last less than 156 us on a CPU faster than a mid-range 486: no IRQ found, init fails, the game
unloads the driver, calls its shutdown, and the zeroed INT 10h hangs it.

Fix (`tools/patch_sx.py`, same length, applied to the decompressed `ASB:` and recompressed):

```
164A: 2E A2 44 00         mov cs:[44h], al          ; al = 0: the DSP write routine at 0C43h returns the byte it sent
164E: B9 00 08            mov cx, 0800h
1651: EC                  in al, dx                 ; DSP write status port, about 1 us on ISA and in DOSBox
1652: 2E 80 3E 44 00 00   cmp byte cs:[44h], 0
1658: E1 F7               loope 1651h
165A: 90                  nop
```

The other waits in the detection already read a port each time. Verified: the game loads and plays with
`SNDBLAST.DRV` at `cycles=max`; listening test from the release folder (2026-12-04): CD music in the
intro and chapter book, digitized effects for steps, clicks and menus in the 3D world, all clean.

## The port

- DOSBox Staging 0.83.1 x64, portable: `dosbox-staging.conf` next to `dosbox.exe` makes it keep everything in its
  folder (verified: nothing in `%LOCALAPPDATA%\DOSBox`; it creates empty `mt32-roms`, `soundcanvas-roms`, `shaders`,
  `webserver` folders and `shell_history.txt` there). Without that file, even `dosbox.exe --version` creates
  `%LOCALAPPDATA%\DOSBox\dosbox-staging.conf`.
- `dosbox.exe` is a console program: the launcher starts it with `CREATE_NO_WINDOW`; with `--log` it gives it NUL as
  stdin and the log file as stdout/stderr (without a valid stdin Staging wrote nothing).
- Base settings (`src\dosbox-staging.conf`): svga_s3, 16 MB, EMS/XMS/UMB, `cpu_cycles = max`, sb16 220/7/1/5,
  mpu401 intelligent, FluidSynth with GeneralUser GS, `mouse_capture = seamless` (the Windows pointer is the game's
  pointer: clicks land where you click), `capture_dir = ..\screenshots`. Autoexec mounts `..\krondor` as C: and
  `..\cd\bak.cue` as D:.
- Launcher settings layer (`dosbox\krondor-run.conf`, rewritten at every start): fullscreen, shader (`sharp` =
  `interpolation/sharp` with `image_adjustments = off`, else Staging applies a CRT colour profile; `crt` =
  `crt-auto`), aspect, cycles, mididevice, soundfont volume, oplmode, keyboard layout. Staging's own
  `keyboard_layout = auto` failed here ("No default code page"), so the launcher maps the Windows input language.
- With the default `sharp`, 4:3, full screen: the picture fills the monitor height (DOSBox's own screenshot is
  1600x1200 on a 1600-high desktop).

## Italian translation

- The game opens a loose file in its folder before looking inside `KRONDOR.001` (verified for BOK, DDX, FNT, DAT), so
  the translation ships as files: `lang\it\` in the game folder holds the rebuilt resources, the fonts with the
  accented letters and a translated `KRONDOR.EXE`; `lang\en\` the original `KRONDOR.EXE`. The launcher removes the
  files of the other languages from `krondor\` and copies the chosen ones in (`[game] language`).
- Fonts: only ASCII exists; à è é ì ò ù È are drawn into unused slots `{ } | [ ] \ ^` of BOOK, GAME and PUZZLE.FNT
  (`bakfont.py`). Texts are encoded with those slots.
- Books (`*.BOK`): paragraphs with style codes; `booklayout.py` reproduces the game's word wrap and page fill and moves
  ornaments or adds pages when the Italian is longer. Dialogs (`DIAL_Z*.DDX`): snippets with @-names, `#Speaker#`
  headings and e1/e3/f0-f3 voice codes that must survive (`baktext.py check_markup`).
- Interface resources (`bakui.py`, all round trips byte-identical):
  `REQ_*.DAT` requesters (30-byte header, widget count at 0x1c, 33-byte widgets with label offsets at +21/+23, then
  the string area with its size); `LBL_*.DAT` (10-byte labels); `KEYWORD.DAT` (file offsets); `MNAMES.DAT`,
  `SPELLS.DAT` (22-byte spells), `SPELLDOC.DAT` (32-bit offsets); `FMAP_TWN.DAT` (x, y, length, name);
  `OBJINFO.DAT` (138 x 80-byte items, name field 30 bytes) and `INVSPELL.DAT` (24-byte name fields). Requester buttons
  do not grow: the build checks each label against the widget width with GAME.FNT.
- `KRONDOR.EXE` (`bakexe.py`): DGROUP starts at file offset 180688; overlay code pushes string offsets as
  `push imm16` or `mov ..., imm16`, one reference per string. Italian that fits replaces the English in place; six
  longer strings (Affondo, Fendente, In uso, Velocità:, mancato, Elfo) go into the bytes of the second cheat-menu
  banner pair, whose references now point at the first pair, and their operands are repointed. Conditions and skill
  names sit in fixed records in far data. Money: `%ld sovereign%c` gets 's' or 0 from code at 0x354AF; it now gets
  'e' or 'a' (sovrane/sovrana). Royals get an "s" appended when more than one; the Italian appends nothing ("reali").
- Pictures (`tools\bakimg.py` formats, `tools\bakart.py` drawing, run by `baktext.py build`):
  - BMX: u16 0x1066, u16 kind 0, u16 count, u16 packed size, u32 unpacked size, per image u16 size, flags, w, h,
    then u8 method 2 (LZW), u32 size and the block. Flag 0x80 = RLE, and every RLE image ends with a 0 control
    byte: the game stops there (without it: black screen). Flag 0x20 = stored column by column. SCX: b6 27 02,
    u32 size, LZW, 320x200. PAL: "VGA:" chunk, 6-bit RGB.
  - LZW: the game's files send a clear code once the table is full (4096) and pad the group of 8 codes after it
    with stale codes; `dynlzw.lzw_compress` does the same (265 of 325 BMX/SCX re-encode byte-identical). An
    encoder that never clears gives a black screen.
  - Text buttons in BICONS1 (Camp until Healed, Exit, Stop) use GAME.FNT; BICONS2 is the pressed state, same
    pixels in other colours, so the changes are copied with a colour remap.
  - Chapter titles (CHAPTER.BMX 12..21, drawn by CHAPTERn.TTM/CHAPTERE.TTM with DRAW_SPRITE at TT3 body offset 56,
    whose x is re-centred): capitals and quotes cut from the English titles, lowercase from UnifrakturCook Bold,
    F and Q from Texturina (both SIL OFL, `tools\fonts\`), coloured like the originals (red ring, dark red, black,
    brown shadow at (2,3)). "Chapter" on CHAPTER.SCX: the dragon is the C; h and "ter" painted over, "itolo"
    written. Contents list (INT_MENU.SCX, CONTENTS/CONT2.SCX under CONTENTS.PAL): letters cut from the English
    list, c m b v F Q ' drawn. Round Exit (13) and Main (61, back to the main view) become Esci; the small framed
    Exits (20 puzzle, 60 full map, 66 contents, also baked into CONTENTS.SCX at 18,168) too. OPTIONS1.SCX
    "Options" -> "Opzioni" (z drawn from Book Antiqua, stored as a pattern). OPTIONS0.SCX keeps the English
    title and copyright line.
- Not translated: the manual and the copyright line of the main menu.

## Testing notes

- `tools/run_test.ps1` sends keys with scan codes (SDL ignores keys without them); a foreground change needs a
  preceding Alt tap. Arrow keys need the extended flag: use `NumPad8` etc. in the game.
- Audio checks: Ctrl+F6 records `screenshots\audioNNNN.wav`; with `mididevice=none;sbtype=none;oplmode=none` only CD
  audio is left. Results: CD music bit on = music, off = silence; `GENMIDI.DRV` + FluidSynth = music.
- Main menu buttons (client coordinates of a 1422x1066 window): Start New Game (705, 416), Preferences (705, 587).

## Open points

- `ADS:`/`APA:` (Disney Sound Source, Pro Audio) are not offered; not needed in DOSBox.
- The Feist interview AVI and the Win3.1 hint book on the CD image are not playable here (Windows 3.1 extras).

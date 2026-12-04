# Betrayal at Krondor Revived

*[Leggi in italiano](README.it.md)*

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/xsauroxplayer)

![Chapter one, full screen with sharp scaling](docs/screenshot.png)

**Betrayal at Krondor** (Dynamix, 1993), CD version 1.02 with the CD soundtrack, ready to play on Windows 10 and 11.
It is a 16-bit DOS game: it runs in a bundled, portable DOSBox Staging, set up for it and started by a small launcher.
A patch to the game's sound driver library fixes the freeze that the Sound Blaster driver causes on any fast CPU.
It also brings a complete **Italian translation**: books, dialogs, interface, item, spell and monster names.

The story of the game was retold by Raymond E. Feist in the novel
[*Krondor: The Betrayal*](https://en.wikipedia.org/wiki/Krondor:_the_Betrayal) (1998). It has no Italian edition; Italian readers can start
the Riftwar saga with [*Il signore della magia*](https://www.libraccio.it/ebook/9788834745069/1.html) (Fanucci).

## Play

1. Download `BetrayalAtKrondor-Revived.zip` from the [Releases](../../releases) page and unzip it.
2. Run `Betrayal at Krondor\Krondor.exe`.

You don't need to install anything, mount an image or have the CD. The game runs in full screen at the size of your
monitor, with its original 4:3 shape and sharp pixels. Nothing is written outside the game folder and nothing goes to
the registry. Saves go to `krondor\GAMES\`. `Manual.pdf` is the game manual.

Keys: Alt+Enter switches between window and full screen, Ctrl+F5 saves a screenshot in `screenshots\`, Ctrl+F9
quits at once. The mouse works like the Windows pointer; in a window, Ctrl+F10 locks it inside the game.

## What it fixes

- **The Sound Blaster freeze.** With `SNDBLAST.DRV` the game hangs at "Loading Betrayal at Krondor... please wait" on
  any CPU faster than a mid-range 486 (DOSBox above about 25000 cycles), in DOSBox Staging and in GOG's DOSBox alike.
  The digital driver in `SX.OVL` finds the card's IRQ by playing one DMA byte and waiting for the interrupt with a
  bare 2048-iteration loop; on a fast CPU the loop ends first, the driver is unloaded and its shutdown writes
  never-saved vectors (0000:0000) into INT 10h, 0Dh and 74h. The patched loop reads a port each time, so it waits
  1-2 ms whatever the CPU speed. That is why players used to choose MIDI or slow DOSBox down: now the game runs
  at full speed with digitized effects and voices.
- **Running from a folder.** DOSBox Staging is portable (its `dosbox-staging.conf` sits next to `dosbox.exe`), the
  CD is mounted from its image with the soundtrack as OGG tracks, and the launcher starts DOSBox without a console.
- **Display.** Full screen at the monitor's resolution, 4:3, sharp scaling (or a CRT shader).
- **Italian translation.** All 6184 texts of the books and dialogs, the menus and labels, the item, spell and
  monster names and the strings inside `KRONDOR.EXE`, with the accented letters drawn into the game's fonts. The
  game reads loose resource files before its archive, so the translation is a set of files; the launcher copies
  the chosen language into the game folder at every start. The words drawn in pictures are redone in the original
  style: chapter screens and titles, the contents list, the Options title and the Exit and Main buttons. Only
  `Manual.pdf` and the copyright line stay in English.
- **Sound and keyboard setup.** The launcher writes the game's sound driver and DOSBox's settings from one ini file,
  and picks the DOS keyboard layout from the Windows one.

## Settings

`krondor.ini`, next to `Krondor.exe`:

| Section | Key | Values (default first) | Effect |
| --- | --- | --- | --- |
| `[display]` | `fullscreen` | `on`, `off` | full screen or a window |
| `[display]` | `shader` | `sharp`, `crt`, `smooth`, any DOSBox Staging shader | scaling: crisp pixels, CRT monitor emulation, bilinear |
| `[display]` | `aspect` | `on`, `off` | 4:3 like the original monitors, or square pixels |
| `[sound]` | `card` | `sb`, `gm`, `mt32`, `adlib`, `speaker` | Sound Blaster (digitized effects, FM music), General MIDI through the GeneralUser GS soundfont, Roland MT-32 (ROMs in `dosbox\mt32-roms`, not included), AdLib, PC speaker |
| `[sound]` | `midi_volume` | `100` | soundfont volume in percent |
| `[game]` | `cycles` | `max`, a number | emulated CPU speed |
| `[game]` | `language` | `auto`, `en`, `it` | language of the texts: `auto` = Italian when Windows is in Italian, else English |
| `[game]` | `keyboard_layout` | `auto`, a DOS code (`us`, `uk`, `it`, `gr`, `fr`, `sp`...) | DOS keyboard layout |

The CD soundtrack is a game preference (Preferences > CD Music, on by default). Its tracks do not loop; with it off
the card's music plays, and loops.

`Krondor.exe [--log <file>] [DOSBox options...]`: `--log` saves DOSBox's log, other arguments go to DOSBox
(for example `--set fullscreen=off`).

## Building

Needs Python 3 with Pillow (`pip install pillow`), 7-Zip, Visual Studio 2022 with C++ and the GOG installer `setup_betrayal_at_krondor_*.exe` in `gog\`
(it is unpacked with innoextract, never run). The game is not in this repository.

```
powershell -ExecutionPolicy Bypass -File tools/make_dist.ps1 [-Installer path\to\setup_betrayal_at_krondor_2.1.0.19.exe]
```

It runs `tools\get_deps.py` (downloads DOSBox Staging 0.83.1, GeneralUser GS 2.0.3 and innoextract 1.9 into
`deps\`, checked by SHA-256), `tools\build.py` (the game folder: game files, patched `SX.OVL`, CD image and
soundtrack, DOSBox, soundfont, manual, settings, the Italian texts built from `lang\it\`) and `build.bat` (the launcher), then writes
`dist\Betrayal at Krondor\` and `dist\BetrayalAtKrondor-Revived.zip`.

| Path | Contents |
| --- | --- |
| `launcher\` | `Krondor.exe` (C): settings from `krondor.ini`, then DOSBox |
| `src\` | `dosbox-staging.conf` (base DOSBox settings), `krondor.ini` (default settings) |
| `tools\` | `build.py`, `make_dist.ps1`, `get_deps.py`, `patch_sx.py` (the driver fix), `dynlzw.py` (Dynamix chunk and LZW codec), `run_test.ps1` (automated test runs); translation: `bakres.py` (resource archive), `baktext.py` (extract, apply, build), `bakui.py` (interface resources), `bakexe.py` (`KRONDOR.EXE` strings), `bakfont.py` (accented letters), `bakimg.py` and `bakart.py` (pictures with words; free blackletter fonts in `tools\fonts\`, SIL Open Font License), `booklayout.py` and `bookfit.py` (book pages), `wordlocks.py` (word locks) |
| `lang\` | `it\` (the Italian texts, one file per game resource), `patches\` (translation batches), `GLOSSARIO.md` (terms) |
| `NOTES.md` | how the game, its files and the fix work |

## Testing

`tools\run_test.ps1` starts the game in a window, sends keys and clicks at given seconds, takes screenshots, closes it
and prints DOSBox's log:

```
powershell -File tools/run_test.ps1 -Seconds 30 -Shots "12 25" -Actions "10:key Escape;20:click 705 587"
```

`-Set "setting=value;..."` passes DOSBox settings, `-Direct` starts `dosbox.exe` without the launcher. Keys and clicks
use the real keyboard and mouse.

## License

The code in this repository is under the [MIT License](LICENSE). Betrayal at Krondor and its data belong to their
rights holders. DOSBox Staging (GPL-2.0-or-later), GeneralUser GS and innoextract keep their own licenses.

## Support

This project is free. If it is useful to you, you can [buy me a coffee on Ko-fi](https://ko-fi.com/xsauroxplayer).

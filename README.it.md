# Betrayal at Krondor Revived

*[Read in English](README.md)*

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/xsauroxplayer)

![Capitolo uno, a schermo intero con scalatura nitida](docs/screenshot.png)

**Betrayal at Krondor** (Dynamix, 1993), versione CD 1.02 con la colonna sonora del CD, pronto da giocare su Windows 10
e 11. È un gioco DOS a 16 bit: gira in un DOSBox Staging portatile incluso, configurato per lui e avviato da un piccolo
launcher. Una patch alla libreria dei driver audio del gioco corregge il blocco che il driver Sound Blaster provoca su
qualunque CPU veloce. In più c'è la **traduzione italiana** completa: libri, dialoghi, interfaccia, nomi di oggetti,
incantesimi e mostri.

La storia del gioco è stata raccontata da Raymond E. Feist nel romanzo
[*Krondor: The Betrayal*](https://en.wikipedia.org/wiki/Krondor:_the_Betrayal) (1998), mai uscito in italiano. Per leggere in italiano la saga
di Midkemia si può partire da [*Il signore della magia*](https://www.libraccio.it/ebook/9788834745069/1.html) (Fanucci).

## Giocare

1. Scarica `BetrayalAtKrondor-Revived.zip` dalla pagina [Releases](../../releases) ed estrailo.
2. Avvia `Betrayal at Krondor\Krondor.exe`.

Non serve installare nulla, montare immagini o avere il CD. Il gioco va a schermo intero alla grandezza del monitor,
con le proporzioni 4:3 originali e i pixel nitidi. Non scrive nulla fuori dalla cartella del gioco e nulla nel
registro. I salvataggi vanno in `krondor\GAMES\`. `Manual.pdf` è il manuale del gioco (in inglese).

Tasti: Alt+Invio passa da finestra a schermo intero, Ctrl+F5 salva uno screenshot in `screenshots\`, Ctrl+F9 esce
subito. Il mouse funziona come il puntatore di Windows; in finestra, Ctrl+F10 lo blocca nel gioco.

## Cosa corregge

- **Il blocco con la Sound Blaster.** Con `SNDBLAST.DRV` il gioco si ferma su "Loading Betrayal at Krondor... please
  wait" con qualunque CPU più veloce di un 486 medio (DOSBox sopra circa 25000 cicli), sia in DOSBox Staging sia nel
  DOSBox di GOG. Il driver digitale in `SX.OVL` cerca l'IRQ della scheda facendo suonare un byte via DMA e aspettando
  l'interrupt con un ciclo vuoto di 2048 giri; su una CPU veloce il ciclo finisce prima, il driver viene scaricato e
  la sua chiusura scrive vettori mai salvati (0000:0000) in INT 10h, 0Dh e 74h. Il ciclo corretto legge una porta a
  ogni giro, quindi aspetta 1-2 ms qualunque sia la velocità della CPU. Per questo i giocatori sceglievano il MIDI
  o rallentavano DOSBox: ora il gioco va a piena velocità con effetti e voci digitalizzati.
- **Avvio da una cartella.** DOSBox Staging è portatile (il suo `dosbox-staging.conf` sta accanto a `dosbox.exe`), il
  CD è montato dalla sua immagine con la colonna sonora in tracce OGG e il launcher avvia DOSBox senza console.
- **Schermo.** Schermo intero alla risoluzione del monitor, 4:3, scalatura nitida (oppure uno shader CRT).
- **Traduzione italiana.** Tutti i 6184 testi dei libri e dei dialoghi, i menu e le etichette, i nomi di oggetti,
  incantesimi e mostri e le scritte dentro `KRONDOR.EXE`, con le lettere accentate disegnate nei font del gioco.
  Il gioco legge i file di risorse sciolti prima del suo archivio, quindi la traduzione è un insieme di file: il
  launcher copia la lingua scelta nella cartella del gioco a ogni avvio. Anche le scritte disegnate nelle immagini
  sono rifatte nello stile originale: schermate e titoli dei capitoli, l'indice, il titolo delle Opzioni e i pulsanti
  Exit e Main. Restano in inglese solo `Manual.pdf` e la riga del copyright.
- **Audio e tastiera.** Il launcher scrive il driver audio del gioco e le impostazioni di DOSBox da un solo file ini,
  e sceglie il layout di tastiera DOS da quello di Windows.

## Impostazioni

`krondor.ini`, accanto a `Krondor.exe`:

| Sezione | Chiave | Valori (predefinito per primo) | Effetto |
| --- | --- | --- | --- |
| `[display]` | `fullscreen` | `on`, `off` | schermo intero o finestra |
| `[display]` | `shader` | `sharp`, `crt`, `smooth`, uno shader di DOSBox Staging | scalatura: pixel nitidi, emulazione monitor CRT, bilineare |
| `[display]` | `aspect` | `on`, `off` | 4:3 come i monitor originali, oppure pixel quadrati |
| `[sound]` | `card` | `sb`, `gm`, `mt32`, `adlib`, `speaker` | Sound Blaster (effetti digitalizzati, musica FM), General MIDI con il soundfont GeneralUser GS, Roland MT-32 (ROM in `dosbox\mt32-roms`, non incluse), AdLib, PC speaker |
| `[sound]` | `midi_volume` | `100` | volume del soundfont in percentuale |
| `[game]` | `cycles` | `max`, un numero | velocità della CPU emulata |
| `[game]` | `language` | `auto`, `en`, `it` | lingua dei testi: `auto` = italiano se Windows è in italiano, altrimenti inglese |
| `[game]` | `keyboard_layout` | `auto`, un codice DOS (`us`, `uk`, `it`, `gr`, `fr`, `sp`...) | layout della tastiera DOS |

La colonna sonora del CD è un'opzione del gioco (Preferences > CD Music, attiva di default). I suoi brani non si
ripetono; se la togli suona la musica della scheda, che si ripete.

`Krondor.exe [--log <file>] [opzioni di DOSBox...]`: `--log` salva il log di DOSBox, gli altri argomenti vanno a
DOSBox (per esempio `--set fullscreen=off`).

## Compilare

Servono Python 3 con Pillow (`pip install pillow`), 7-Zip, Visual Studio 2022 con C++ e l'installatore GOG `setup_betrayal_at_krondor_*.exe` in `gog\`
(viene spacchettato con innoextract, mai eseguito). Il gioco non è in questo repository.

```
powershell -ExecutionPolicy Bypass -File tools/make_dist.ps1 [-Installer percorso\setup_betrayal_at_krondor_2.1.0.19.exe]
```

Esegue `tools\get_deps.py` (scarica DOSBox Staging 0.83.1, GeneralUser GS 2.0.3 e innoextract 1.9 in `deps\`,
verificati con SHA-256), `tools\build.py` (la cartella del gioco: file di gioco, `SX.OVL` corretto, immagine del CD e
colonna sonora, DOSBox, soundfont, manuale, impostazioni, i testi italiani costruiti da `lang\it\`) e `build.bat` (il launcher), poi scrive
`dist\Betrayal at Krondor\` e `dist\BetrayalAtKrondor-Revived.zip`.

| Percorso | Contenuto |
| --- | --- |
| `launcher\` | `Krondor.exe` (C): impostazioni da `krondor.ini`, poi DOSBox |
| `src\` | `dosbox-staging.conf` (impostazioni base di DOSBox), `krondor.ini` (impostazioni predefinite) |
| `tools\` | `build.py`, `make_dist.ps1`, `get_deps.py`, `patch_sx.py` (la correzione del driver), `dynlzw.py` (chunk Dynamix e codec LZW), `run_test.ps1` (prove automatiche); traduzione: `bakres.py` (archivio delle risorse), `baktext.py` (estrazione, applicazione, build), `bakui.py` (risorse dell'interfaccia), `bakexe.py` (scritte di `KRONDOR.EXE`), `bakfont.py` (lettere accentate), `bakimg.py` e `bakart.py` (immagini con scritte; font gotici liberi in `tools\fonts\`, SIL Open Font License), `booklayout.py` e `bookfit.py` (pagine dei libri), `wordlocks.py` (serrature a parole) |
| `lang\` | `it\` (i testi italiani, un file per risorsa del gioco), `patches\` (blocchi di traduzione), `GLOSSARIO.md` (termini) |
| `NOTES.md` | come funzionano il gioco, i suoi file e la correzione |

## Prove

`tools\run_test.ps1` avvia il gioco in finestra, invia tasti e clic ai secondi indicati, fa screenshot, lo chiude e
stampa il log di DOSBox:

```
powershell -File tools/run_test.ps1 -Seconds 30 -Shots "12 25" -Actions "10:key Escape;20:click 705 587"
```

`-Set "impostazione=valore;..."` passa impostazioni a DOSBox, `-Direct` avvia `dosbox.exe` senza launcher. Tasti e
clic usano la tastiera e il mouse veri.

## Licenza

Il codice di questo repository è sotto [licenza MIT](LICENSE). Betrayal at Krondor e i suoi dati appartengono ai
rispettivi titolari dei diritti. DOSBox Staging (GPL-2.0-or-later), GeneralUser GS e innoextract hanno le loro licenze.

## Supporto

Questo progetto è gratuito. Se ti è utile, puoi [offrirmi un caffè su Ko-fi](https://ko-fi.com/xsauroxplayer).

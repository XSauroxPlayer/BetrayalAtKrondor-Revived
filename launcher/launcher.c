/* Krondor.exe: starts Betrayal at Krondor in the bundled DOSBox Staging with the settings of krondor.ini.

   Krondor.exe [--log <file>] [--set <setting=value>...] [other DOSBox options...]

   Before each start it writes:
     krondor\RESOURCE.CFG     soundDrv for [sound] card
     krondor\<texts>          the files of lang\<[game] language> (see set_language)
     dosbox\krondor-run.conf  display, speed, sound and keyboard settings, loaded after dosbox-staging.conf
   then runs dosbox\dosbox.exe (a console program) without a console window. Nothing is written outside the
   game folder and nothing goes to the registry: DOSBox Staging runs portable because dosbox-staging.conf sits
   next to dosbox.exe. --log saves DOSBox's log; other arguments are passed to DOSBox. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <stdio.h>
#include <string.h>

static char g_dir[MAX_PATH], g_ini[MAX_PATH];

static void ini_get(const char *section, const char *key, const char *def, char *out, DWORD size)
{
    GetPrivateProfileStringA(section, key, def, out, size, g_ini);
    char *c = strchr(out, ';');            /* allow "value ; comment" */
    if (c) *c = 0;
    for (size_t n = strlen(out); n && (out[n - 1] == ' ' || out[n - 1] == '\t'); n--) out[n - 1] = 0;
    char *s = out;
    while (*s == ' ' || *s == '\t') s++;
    memmove(out, s, strlen(s) + 1);
    CharLowerA(out);
}

static BOOL is_on(const char *v) { return !strcmp(v, "on") || !strcmp(v, "1") || !strcmp(v, "yes") || !strcmp(v, "true"); }

static void fail(const char *fmt, const char *arg)
{
    char msg[512];
    _snprintf(msg, sizeof msg, fmt, arg);
    MessageBoxA(NULL, msg, "Betrayal at Krondor", MB_ICONERROR);
    ExitProcess(1);
}

/* DOS keyboard layout code for the Windows input language (DOSBox Staging's own detection fails on some
   systems and falls back to US). */
static const char *keyboard_layout(void)
{
    static const struct { WORD lang; const char *code; } map[] = {
        { LANG_ITALIAN, "it" }, { LANG_GERMAN, "gr" }, { LANG_FRENCH, "fr" }, { LANG_SPANISH, "sp" },
        { LANG_PORTUGUESE, "po" }, { LANG_DUTCH, "nl" }, { LANG_SWEDISH, "sv" }, { LANG_DANISH, "dk" },
        { LANG_NORWEGIAN, "no" }, { LANG_FINNISH, "su" }, { LANG_POLISH, "pl" }, { LANG_CZECH, "cz" },
        { LANG_HUNGARIAN, "hu" }, { LANG_RUSSIAN, "ru" }, { LANG_GREEK, "gk" }, { LANG_TURKISH, "tr" },
    };
    LANGID id = LOWORD((ULONG_PTR)GetKeyboardLayout(0));
    if (PRIMARYLANGID(id) == LANG_ENGLISH)
        return SUBLANGID(id) == SUBLANG_ENGLISH_UK ? "uk" : "us";
    if (id == MAKELANGID(LANG_FRENCH, SUBLANG_FRENCH_CANADIAN)) return "cf";
    if (id == MAKELANGID(LANG_PORTUGUESE, SUBLANG_PORTUGUESE_BRAZILIAN)) return "br";
    for (size_t i = 0; i < sizeof map / sizeof *map; i++)
        if (PRIMARYLANGID(id) == map[i].lang) return map[i].code;
    return "us";
}

static void write_file(const char *name, const void *data, DWORD size)
{
    char path[MAX_PATH];
    wsprintfA(path, "%s\\%s", g_dir, name);
    HANDLE f = CreateFileA(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    DWORD done;
    if (f == INVALID_HANDLE_VALUE || !WriteFile(f, data, size, &done, NULL) || done != size)
        fail("Cannot write %s", path);
    CloseHandle(f);
}

/* Game language: lang\<code>\ holds the files of one language (lang\en\ the original KRONDOR.EXE, lang\it\ the
   translated KRONDOR.EXE plus loose resources the game reads before KRONDOR.001). The files of the other languages
   are removed from krondor\, then the chosen ones are copied in. No lang\ folder: nothing to do. */
static void set_language(const char *code)
{
    char pattern[MAX_PATH], dir[MAX_PATH], path[MAX_PATH], other[MAX_PATH];
    WIN32_FIND_DATAA d, f;
    wsprintfA(dir, "%s\\lang\\%s", g_dir, code);
    wsprintfA(pattern, "%s\\lang\\*", g_dir);
    HANDLE h = FindFirstFileA(pattern, &d);
    if (h == INVALID_HANDLE_VALUE) return;
    if (GetFileAttributesA(dir) == INVALID_FILE_ATTRIBUTES)
        fail("krondor.ini: no texts for [game] language = %s", code);
    do {
        if (!(d.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || d.cFileName[0] == '.' || !lstrcmpiA(d.cFileName, code))
            continue;
        wsprintfA(pattern, "%s\\lang\\%s\\*", g_dir, d.cFileName);
        HANDLE g = FindFirstFileA(pattern, &f);
        if (g == INVALID_HANDLE_VALUE) continue;
        do {
            if (f.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
            wsprintfA(other, "%s\\%s", dir, f.cFileName);
            wsprintfA(path, "%s\\krondor\\%s", g_dir, f.cFileName);
            if (GetFileAttributesA(other) == INVALID_FILE_ATTRIBUTES) DeleteFileA(path);
        } while (FindNextFileA(g, &f));
        FindClose(g);
    } while (FindNextFileA(h, &d));
    FindClose(h);

    wsprintfA(pattern, "%s\\*", dir);
    h = FindFirstFileA(pattern, &f);
    if (h == INVALID_HANDLE_VALUE) return;
    do {
        if (f.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        wsprintfA(other, "%s\\%s", dir, f.cFileName);
        wsprintfA(path, "%s\\krondor\\%s", g_dir, f.cFileName);
        if (!CopyFileA(other, path, FALSE)) fail("Cannot write %s", path);
    } while (FindNextFileA(h, &f));
    FindClose(h);
}

/* RESOURCE.CFG as INSTALL writes it for a full CD install, with the chosen driver. */
static void write_resource_cfg(const char *drv)
{
    char text[512];
    int n = wsprintfA(text,
        " soundDrv  = %s\r\n mouseDrv = none\r\n memoryDrv = none\r\n joyDrv    = none\r\n"
        "\tminEMS = 1024\r\n\tminCPU = 386\r\n\tminDOS = 500\r\n\tsize = 15000\r\n\tcd=yes\r\n"
        " nonrotatingmap = 1\r\n \r\n", drv);
    write_file("krondor\\RESOURCE.CFG", text, n);
}

int WINAPI WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    (void)inst; (void)prev; (void)cmd; (void)show;
    GetModuleFileNameA(NULL, g_dir, MAX_PATH);
    *strrchr(g_dir, '\\') = 0;
    wsprintfA(g_ini, "%s\\krondor.ini", g_dir);

    char card[32], full[16], shader[32], aspect[16], cycles[32], layout[16], volume[16], language[16];
    ini_get("sound", "card", "sb", card, sizeof card);
    ini_get("sound", "midi_volume", "100", volume, sizeof volume);
    ini_get("display", "fullscreen", "on", full, sizeof full);
    ini_get("display", "shader", "sharp", shader, sizeof shader);
    ini_get("display", "aspect", "on", aspect, sizeof aspect);
    ini_get("game", "cycles", "max", cycles, sizeof cycles);
    ini_get("game", "keyboard_layout", "auto", layout, sizeof layout);
    ini_get("game", "language", "auto", language, sizeof language);

    if (!strcmp(language, "auto"))
        strcpy(language, PRIMARYLANGID(GetUserDefaultUILanguage()) == LANG_ITALIAN ? "it" : "en");
    set_language(language);

    /* card -> game driver and DOSBox MIDI / OPL setup */
    const char *drv = "SNDBLAST.DRV", *midi = "none", *opl = "auto";
    if (!strcmp(card, "gm")) { drv = "GENMIDI.DRV"; midi = "fluidsynth"; }
    else if (!strcmp(card, "mt32")) { drv = "MT32.DRV"; midi = "mt32"; }
    else if (!strcmp(card, "adlib")) { drv = "ADL.DRV"; opl = "opl2"; }
    else if (!strcmp(card, "speaker")) drv = "STD.DRV";
    else if (strcmp(card, "sb")) fail("krondor.ini: unknown [sound] card = %s (sb, gm, mt32, adlib, speaker)", card);
    write_resource_cfg(drv);

    /* shader: sharp (crisp pixels), crt (CRT monitor emulation), smooth (bilinear) or any DOSBox shader name */
    const char *glshader = shader, *adjust = "off";
    if (!strcmp(shader, "crt")) { glshader = "crt-auto"; adjust = "on"; }
    else if (!strcmp(shader, "smooth")) glshader = "interpolation/bilinear";

    char conf[2048];
    int n = wsprintfA(conf,
        "# Written by Krondor.exe from krondor.ini at every start: edit krondor.ini instead.\r\n"
        "[sdl]\r\nfullscreen = %s\r\n"
        "[render]\r\nshader = %s\r\nimage_adjustments = %s\r\naspect = %s\r\n"
        "[cpu]\r\ncpu_cycles = %s\r\ncpu_cycles_protected = %s\r\n"
        "[midi]\r\nmididevice = %s\r\n"
        "[fluidsynth]\r\nsoundfont_volume = %s\r\n"
        "[sblaster]\r\noplmode = %s\r\n"
        "[dos]\r\nkeyboard_layout = %s\r\n",
        is_on(full) ? "on" : "off", glshader, adjust, is_on(aspect) ? "on" : "off", cycles, cycles, midi,
        volume, opl, strcmp(layout, "auto") ? layout : keyboard_layout());
    write_file("dosbox\\krondor-run.conf", conf, n);

    /* our own options, the rest goes to DOSBox */
    int argc;
    LPWSTR *argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    char log[MAX_PATH] = "";
    static char line[8192];
    int len = wsprintfA(line, "\"%s\\dosbox\\dosbox.exe\" --conf krondor-run.conf", g_dir);
    for (int i = 1; argv && i < argc; i++) {
        char a[1024];
        WideCharToMultiByte(CP_ACP, 0, argv[i], -1, a, sizeof a, NULL, NULL);
        if (!strcmp(a, "--log") && i + 1 < argc) {
            WideCharToMultiByte(CP_ACP, 0, argv[++i], -1, log, sizeof log, NULL, NULL);
            continue;
        }
        if (len + (int)strlen(a) + 4 < (int)sizeof line) len += wsprintfA(line + len, " \"%s\"", a);
    }

    char dosbox_dir[MAX_PATH];
    wsprintfA(dosbox_dir, "%s\\dosbox", g_dir);
    STARTUPINFOA si = { sizeof si };
    SECURITY_ATTRIBUTES sa = { sizeof sa, NULL, TRUE };
    HANDLE logf = INVALID_HANDLE_VALUE;
    if (*log) {
        logf = CreateFileA(log, GENERIC_WRITE, FILE_SHARE_READ, &sa, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
        if (logf != INVALID_HANDLE_VALUE) {
            si.dwFlags = STARTF_USESTDHANDLES;
            si.hStdInput = CreateFileA("NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, &sa, OPEN_EXISTING, 0, NULL);
            si.hStdOutput = si.hStdError = logf;
        }
    }
    PROCESS_INFORMATION pi;
    if (!CreateProcessA(NULL, line, NULL, NULL, logf != INVALID_HANDLE_VALUE, CREATE_NO_WINDOW, NULL, dosbox_dir,
                        &si, &pi))
        fail("Cannot start %s\\dosbox.exe", dosbox_dir);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    if (logf != INVALID_HANDLE_VALUE) CloseHandle(logf);
    return 0;
}

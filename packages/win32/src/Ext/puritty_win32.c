/* puritty's window on Windows (docs/windows.md WS3, WS4, V52): the C that
 * only C can do, the twin of packages/x11's. Geng sends a frame's display
 * list, and packages/text executes it (V52), drawing through the calls
 * this file gives it, into a target in memory:
 *
 *   - the target is a 32-bit bitmap the size of the screen's cells, one
 *     word a pixel, 0x00RRGGBB, which is what a top-down DIB of BI_RGB
 *     holds; the rows a frame touched are invalidated, and the window's
 *     WM_PAINT copies the bitmap to the window with SetDIBitsToDevice and
 *     fills the margins past it;
 *   - a fill sets pixels; a scroll moves rows within the bitmap;
 *   - a glyph is kept here, a byte of coverage a pixel, and drawn over the
 *     bitmap in its color with the arithmetic XRender's software
 *     renderer (pixman) uses for OVER through an A8 mask, so that a frame's
 *     pixels are X11's; a color glyph is kept as premultiplied ARGB and
 *     drawn OVER likewise;
 *   - a face is found among Windows' fonts by its family, from the names
 *     the registry gives the installed fonts, or among the font files of
 *     the directories `PURITTY_FONT_DIRS` names (the pixel gate's); a
 *     fallback face from a list of families tried in order
 *     (`PURITTY_FALLBACK`, else Windows' own, WS3).
 *
 * The frame is drawn on the program's thread, where FreeType and HarfBuzz
 * run (one thread, as HarfBuzz is built), under a lock the window's
 * WM_PAINT takes too; the window has a thread of its own (WS4, WS15),
 * which makes it and runs its message loop, turns messages into the event
 * records packages/x11 makes (its comment says what each is), and queues
 * them under a lock, sending a post (geng_post, D897) when the queue was
 * empty, which wakes Geng's loop for `puritty_win32_events`. The window
 * thread holds no Geng value.
 *
 * Events (WS12 steps 4 and 5): the size in cells (2), the focus (3), a
 * request to close (4), keys (1, WS5), the pointer (9, WS7), the IME (5 to
 * 8, WS6), the clipboard lost (10), a paste's text come (11, WS8), an image paste's bytes (14, docs/sftp.md FT13), and a drag from another program over the window, gone, and dropped (15, 16, 17, FT22), each record as packages/x11's comment says, read so that Windows'
 * keys and pointer reach Geng as Linux's do:
 *
 *   - a key's code is X's keycode for the same key, from its scan code
 *     (win32_keycodes.h, generated from Ghostty's table), so that the
 *     application reads it through `Vt.KeyTables.evdevKey`; its keysym is
 *     X's (a table for the keys that make no text, the code point's for
 *     those that do); its modifiers are the state before the key, as X's
 *     event carries them, with AltGr neither Ctrl nor Alt, as X's
 *     ISO_Level3_Shift is neither; its text, for a key that has a table
 *     keysym, is the text xkbcommon gives that keysym, and otherwise the
 *     key's own character at its level (Shift, Caps Lock, AltGr) when Ctrl
 *     or Alt is held, else what WM_CHAR made of it, so that a dead key
 *     composes as Windows composes it; its unshifted code point is the key
 *     with no modifier; Shift and Caps Lock are consumed when they change
 *     its text, the keypad's Shift and Num Lock always, as XKB's key types
 *     say. A key the IME takes (VK_PROCESSKEY) is the IME's, and is not
 *     recorded; nor is a release whose press was not. Alt+F4 and Alt+Space
 *     are Windows' (close, the window's menu); every other Alt key is the
 *     program's, and never opens the menu bar;
 *   - the pointer's buttons are X's, the window capturing the pointer while
 *     one is held, so that a drag past the edge goes on; a wheel step is
 *     120 of its delta, a touchpad's smaller deltas summed; a motion is
 *     recorded only while a button is held, unless `puritty_win32_motion`
 *     asks for all of it, and a run of them not yet taken is its last;
 *   - the IME is IMM32's (V56): the window draws the preedit itself, so the
 *     IME's own composition window is not shown, and each composition
 *     string replaces the whole preedit; a commit is its result string; the
 *     end of a composition is its done. The spot places the IME's windows
 *     at the cursor's cell.
 *
 * PURITTY_DPI sets the resolution outright, else the system's; PURITTY_STATS
 * prints counts when the program ends; PURITTY_SHOT=FILE writes the window
 * then, as `puritty_win32_shot` does; PURITTY_LINGER=MS keeps the window on
 * the screen that long after, for a picture of it. */
#define WIN32_LEAN_AND_MEAN
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <imm.h>
#include <windowsx.h>
#include <wincred.h>
#include <shellapi.h>
#include <mmsystem.h>

#include <ft2build.h>
#include FT_FREETYPE_H
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

_Noreturn void geng_crash(const char *message);

/* An allocation that cannot fail quietly: running out of memory is a crash
 * that says so, as puritty-x11's and puritty-text's are, where a NULL went on
 * to be written through (a security review's P12). */
static void *must(void *p) {
    if (p == NULL) geng_crash("puritty-win32: out of memory");
    return p;
}

#include <string.h>

#include "geng.h"
#include "../../../../assets/sounds/puritty_sounds.h"
#include "puritty_text.h"
#include "puritty_png.h"
#include "win32_keycodes.h"

static char *copy(const char *s) {
    size_t n = strlen(s) + 1;
    char *d = malloc(n);
    if (d) memcpy(d, s, n);
    return d;
}

static int same(const char *a, const char *b) { return _stricmp(a, b) == 0; }

/* UTF-8 to UTF-16 and back, malloc'd. */
static wchar_t *wide(const char *s) {
    int n = MultiByteToWideChar(CP_UTF8, 0, s, -1, NULL, 0);
    wchar_t *w = must(malloc((size_t) (n > 0 ? n : 1) * sizeof *w));
    if (n <= 0 || !MultiByteToWideChar(CP_UTF8, 0, s, -1, w, n)) w[0] = 0;
    return w;
}

static char *narrow(const wchar_t *w) {
    int n = WideCharToMultiByte(CP_UTF8, 0, w, -1, NULL, 0, NULL, NULL);
    char *s = must(malloc((size_t) (n > 0 ? n : 1)));
    if (n <= 0 || !WideCharToMultiByte(CP_UTF8, 0, w, -1, s, n, NULL, NULL)) s[0] = 0;
    return s;
}

/* FONTS
 *
 * Every face of a font file is an entry: each face of a collection, and
 * each named instance of a variable font (its index the instance above
 * bit 16, as FreeType and fontconfig number them). FreeType opens a file
 * by a path in the ANSI code page, so a path that is not ASCII is given as
 * its short form. */

typedef struct {
    char *file, *family, *style;
    int index, color, mono;
    /* the face's code points as sorted ranges, lo and hi, both included,
     * read from its charmap the first time it is asked (W2); `known` 0
     * until then */
    uint32_t *ranges;
    int nranges, known;
} Entry;

static Entry *entries;
static int nentries, centries;
static char **scanned;
static int nscanned;
static FT_Library ftlib;

static char *openable(const char *path) {
    int ascii = 1;
    for (const char *p = path; *p; p++)
        if ((unsigned char) *p >= 0x80) ascii = 0;
    if (ascii) return copy(path);
    wchar_t *w = wide(path), small[MAX_PATH];
    DWORD n = GetShortPathNameW(w, small, MAX_PATH);
    free(w);
    return n > 0 && n < MAX_PATH ? narrow(small) : copy(path);
}

static void add_entry(const char *file, int index, FT_Face f) {
    if (nentries == centries) {
        centries = centries ? centries * 2 : 256;
        entries = realloc(entries, (size_t) centries * sizeof *entries);
    }
    entries[nentries++] = (Entry) {.file = copy(file),
                                   .family = copy(f->family_name ? f->family_name : ""),
                                   .style = copy(f->style_name ? f->style_name : ""),
                                   .index = index,
                                   .color = FT_HAS_COLOR(f) ? 1 : 0,
                                   .mono = FT_IS_FIXED_WIDTH(f) ? 1 : 0};
}

static void scan_file(const char *path) {
    for (int i = 0; i < nscanned; i++)
        if (same(scanned[i], path)) return;
    scanned = realloc(scanned, (size_t) (nscanned + 1) * sizeof *scanned);
    scanned[nscanned++] = copy(path);
    char *file = openable(path);
    FT_Face f;
    if (FT_New_Face(ftlib, file, -1, &f) != 0) {
        free(file);
        return;
    }
    long faces = f->num_faces;
    FT_Done_Face(f);
    for (long i = 0; i < faces && i < 64; i++) {
        if (FT_New_Face(ftlib, file, i, &f) != 0) continue;
        add_entry(file, (int) i, f);
        long instances = f->style_flags >> 16;
        FT_Done_Face(f);
        for (long k = 1; k <= instances && k < 64; k++) {
            if (FT_New_Face(ftlib, file, (k << 16) | i, &f) != 0) continue;
            add_entry(file, (int) ((k << 16) | i), f);
            FT_Done_Face(f);
        }
    }
    free(file);
}

static int font_file_name(const char *name) {
    size_t n = strlen(name);
    if (n < 5) return 0;
    const char *e = name + n - 4;
    return same(e, ".ttf") || same(e, ".otf") || same(e, ".ttc") || same(e, ".otc");
}

/* The fonts the registry names, HKLM's and the user's: a name as Windows
 * shows it ("Fira Code Bold (TrueType)", "Cambria & Cambria Math
 * (TrueType)") and its file, which is in the Windows font directory when
 * it is not a whole path. */
typedef struct {
    char *name, *path;
} Named;

static Named *named;
static int nnamed;
static int dirs_mode, registry_read;

static void read_registry(HKEY root) {
    HKEY key;
    if (RegOpenKeyExW(root, L"SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Fonts", 0, KEY_READ, &key) != ERROR_SUCCESS) return;
    wchar_t windir[MAX_PATH];
    UINT wl = GetWindowsDirectoryW(windir, MAX_PATH);
    if (wl == 0 || wl >= MAX_PATH) wcscpy(windir, L"C:\\Windows");
    for (DWORD i = 0;; i++) {
        wchar_t name[512], data[MAX_PATH];
        DWORD nn = 512, dn = sizeof data, type;
        LONG r = RegEnumValueW(key, i, name, &nn, NULL, &type, (BYTE *) data, &dn);
        if (r == ERROR_NO_MORE_ITEMS) break;
        if (r != ERROR_SUCCESS || type != REG_SZ) continue;
        /* ended where the value ends: REG_SZ need not hold its NUL, and the
         * buffer holds the last value's tail (the code review's W13) */
        DWORD wn = dn / sizeof(wchar_t);
        data[wn < MAX_PATH ? wn : MAX_PATH - 1] = 0;
        wchar_t full[MAX_PATH * 2];
        if (wcschr(data, L'\\')) _snwprintf(full, MAX_PATH * 2, L"%ls", data);
        else _snwprintf(full, MAX_PATH * 2, L"%ls\\Fonts\\%ls", windir, data);
        full[MAX_PATH * 2 - 1] = 0;
        wchar_t *paren = wcsstr(name, L" (");
        if (paren) *paren = 0;
        named = realloc(named, (size_t) (nnamed + 1) * sizeof *named);
        named[nnamed++] = (Named) {narrow(name), narrow(full)};
    }
    RegCloseKey(key);
}

/* Each file whose registry name has a part that begins with `family`,
 * scanned; the families they hold are then entries. */
static void scan_family(const char *family) {
    if (dirs_mode) return;
    if (!registry_read) {
        registry_read = 1;
        read_registry(HKEY_LOCAL_MACHINE);
        read_registry(HKEY_CURRENT_USER);
    }
    size_t n = strlen(family);
    for (int i = 0; i < nnamed; i++) {
        const char *part = named[i].name;
        while (part) {
            /* "" is every font (`scan_everything`): after an empty prefix
             * the name's first character is no separator */
            if (n == 0 || (_strnicmp(part, family, n) == 0 && (part[n] == 0 || part[n] == ' ' || part[n] == '&'))) {
                scan_file(named[i].path);
                break;
            }
            part = strstr(part, " & ");
            if (part) part += 3;
        }
    }
}

static void scan_everything(void) {
    static int done;
    if (done || dirs_mode) return;
    done = 1;
    scan_family("");
}

/* The directories PURITTY_FONT_DIRS names, separated by `;`: every font
 * file in each, and no other font. */
static void scan_dirs(const char *dirs) {
    char *all = copy(dirs);
    for (char *d = strtok(all, ";"); d; d = strtok(NULL, ";")) {
        char pattern[MAX_PATH * 2];
        snprintf(pattern, sizeof pattern, "%s\\*", d);
        wchar_t *wp = wide(pattern);
        WIN32_FIND_DATAW fd;
        HANDLE h = FindFirstFileW(wp, &fd);
        free(wp);
        if (h == INVALID_HANDLE_VALUE) continue;
        char **files = NULL;
        int n = 0;
        do {
            char *name = narrow(fd.cFileName);
            if (font_file_name(name)) {
                char path[MAX_PATH * 2];
                snprintf(path, sizeof path, "%s\\%s", d, name);
                files = realloc(files, (size_t) (n + 1) * sizeof *files);
                files[n++] = copy(path);
            }
            free(name);
        } while (FindNextFileW(h, &fd));
        FindClose(h);
        /* in name order, so that which face comes first does not depend on
         * the directory's */
        for (int i = 1; i < n; i++)
            for (int j = i; j > 0 && strcmp(files[j - 1], files[j]) > 0; j--) {
                char *t = files[j];
                files[j] = files[j - 1];
                files[j - 1] = t;
            }
        for (int i = 0; i < n; i++) {
            scan_file(files[i]);
            free(files[i]);
        }
        free(files);
    }
    free(all);
}

/* What a style name says: bold 1, italic 2; -1 for a weight that is
 * neither regular nor bold (Light, Medium, SemiBold, ...). */
static int style_of(const char *style) {
    int s = 0, other = 0;
    char word[64];
    const char *p = style;
    while (*p) {
        while (*p == ' ') p++;
        int k = 0;
        while (*p && *p != ' ' && k < 63) word[k++] = *p++;
        word[k] = 0;
        if (!k) break;
        if (same(word, "Bold")) s |= 1;
        else if (same(word, "Italic") || same(word, "Oblique")) s |= 2;
        else if (!same(word, "Regular") && !same(word, "Book") && !same(word, "Normal") && !same(word, "Roman")) other = 1;
    }
    return other ? -1 : s;
}

/* The entry of `family` whose style is `variant` (bold 1, italic 2), a
 * face before a named instance of it; -1 when there is none. */
static int exact_face(const char *family, int variant, int *any) {
    for (int pass = 0; pass < 2; pass++)
        for (int i = 0; i < nentries; i++) {
            if (!same(entries[i].family, family)) continue;
            if ((entries[i].index >> 16 != 0) != pass) continue;
            if (*any < 0) *any = i;
            if (style_of(entries[i].style) == variant) return i;
        }
    return -1;
}

/* The entry of `family` in a variant, else the closest, as fontconfig
 * gives it: a bold italic the family lacks is its bold, and an italic its
 * regular, whose glyphs the renderer then slants (C§9 rule 6); -1 when
 * the family has no entry. */
static int closest_face(const char *family, int variant) {
    int any = -1, e = exact_face(family, variant, &any);
    if (e < 0 && (variant & 2)) e = exact_face(family, variant & 1, &any);
    if (e < 0 && variant) e = exact_face(family, 0, &any);
    return e >= 0 ? e : any;
}

/* The files are found by the registry's names for them, which a localized
 * Windows writes in its language ("맑은 고딕", "ＭＳ ゴシック") where FreeType's
 * family is English: a family none of them names is looked for in every
 * file, scanned once (about 230 ms, WS32), before it is given up (the code
 * review's W6). Before, "Malgun Gothic" was not found on a Korean Windows
 * until a fallback's full scan, and a line mixed it with Gulim. */
static int find_face(const char *family, int variant) {
    scan_family(family);
    int e = closest_face(family, variant);
    if (e < 0) {
        scan_everything();
        e = closest_face(family, variant);
    }
    return e;
}

/* Windows' own monospace fonts, in the order they stand in for a font
 * Windows does not have or FreeType cannot read: one table for the
 * renderer (pt_font_file, pt_fallback_family) and the settings window
 * (font_used), which were three lists and could disagree (W18). */
static const char *const stand_ins[] = {"Cascadia Mono", "Consolas", "Courier New"};
#define NSTAND_INS ((int) (sizeof stand_ins / sizeof *stand_ins))

char *pt_font_file(const char *font, int variant, int *index) {
    int e = find_face(font, variant & 3);
    /* fontconfig gives the closest font to one it does not have; Windows'
     * own monospace fonts stand in for it */
    for (int k = 0; e < 0 && !dirs_mode && k < NSTAND_INS; k++) e = find_face(stand_ins[k], variant & 3);
    if (e < 0) return NULL;
    *index = entries[e].index;
    return copy(entries[e].file);
}

/* The families a fallback face is looked for in, in order: `tag:Family`
 * is tried first, and only, when the language is `tag`. Windows' own,
 * where nothing else names them (WS3). */
static const char *const windows_fallback =
    "Cascadia Mono;Consolas;"
    "ja:Yu Gothic;ja:MS Gothic;ko:Malgun Gothic;zh-cn:Microsoft YaHei;zh-tw:Microsoft JhengHei;zh-hk:Microsoft JhengHei;"
    "Segoe UI Symbol;Malgun Gothic;Yu Gothic;Microsoft YaHei;Microsoft JhengHei;Leelawadee UI;Nirmala UI;"
    "Segoe UI Emoji;Segoe UI;Segoe UI Historic;Ebrima;Gadugi;Javanese Text;Myanmar Text;Mongolian Baiti;Sylfaen;"
    "MS Gothic;SimSun-ExtB;Segoe UI Emoji";

static char *fallback_list;

static int ignorable(uint32_t cp) {
    return cp == 0x200D || cp == 0x200C || (cp >= 0xFE00 && cp <= 0xFE0F) || (cp >= 0xE0100 && cp <= 0xE01EF);
}

static int hangul(uint32_t cp) {
    return (cp >= 0x1100 && cp <= 0x11FF) || (cp >= 0x3130 && cp <= 0x318F) || (cp >= 0xA960 && cp <= 0xA97F) ||
           (cp >= 0xAC00 && cp <= 0xD7FF);
}

/* An entry's code points, read once from its face's charmap (the one
 * FT_Get_Char_Index reads): a face opened once, not at every question,
 * so a code point no face has costs a search of each, not a file opened
 * for each of the hundreds a Windows has (W2). A face that cannot be
 * opened covers nothing. */
static void entry_coverage(Entry *E) {
    E->known = 1;
    FT_Face f;
    if (FT_New_Face(ftlib, E->file, E->index, &f) != 0) return;
    int cap = 0;
    FT_UInt g;
    for (FT_ULong cp = FT_Get_First_Char(f, &g); g != 0; cp = FT_Get_Next_Char(f, cp, &g)) {
        if (cp > 0x10FFFF) break;
        if (E->nranges > 0 && E->ranges[2 * E->nranges - 1] + 1 == (uint32_t) cp) {
            E->ranges[2 * E->nranges - 1] = (uint32_t) cp;
            continue;
        }
        if (E->nranges == cap) {
            cap = cap ? cap * 2 : 64;
            uint32_t *r = realloc(E->ranges, (size_t) cap * 2 * sizeof *r);
            if (!r) break;
            E->ranges = r;
        }
        E->ranges[2 * E->nranges] = E->ranges[2 * E->nranges + 1] = (uint32_t) cp;
        E->nranges++;
    }
    FT_Done_Face(f);
}

static int entry_has(const Entry *E, uint32_t cp) {
    int lo = 0, hi = E->nranges - 1;
    while (lo <= hi) {
        int mid = lo + (hi - lo) / 2;
        if (cp < E->ranges[2 * mid]) hi = mid - 1;
        else if (cp > E->ranges[2 * mid + 1]) lo = mid + 1;
        else return 1;
    }
    return 0;
}

/* Whether an entry's face has every code point of the cluster. */
static int entry_covers(int e, const uint32_t *cps, int n) {
    if (!entries[e].known) entry_coverage(&entries[e]);
    for (int i = 0; i < n; i++)
        if (!ignorable(cps[i]) && !entry_has(&entries[e], cps[i])) return 0;
    return 1;
}

static int try_family(const char *family, const uint32_t *cps, int n, int color) {
    int e = find_face(family, 0);
    if (e < 0 || entries[e].color != color) return -1;
    return entry_covers(e, cps, n) ? e : -1;
}

char *pt_fallback_file(const uint32_t *cps, int n, int color, const char *lang, int *index) {
    /* Hangul is asked for in Korean, as fontconfig's coverage of a
     * language chooses a Korean face for it */
    const char *want = lang;
    for (int i = 0; i < n && !want; i++)
        if (hangul(cps[i])) want = "ko";
    int found = -1;
    for (int pass = 0; pass < 2 && found < 0; pass++) {
        char *list = copy(fallback_list);
        for (char *item = strtok(list, ";"); item && found < 0; item = strtok(NULL, ";")) {
            char *colon = strchr(item, ':');
            if (pass == 0) {
                if (!colon || !want) continue;
                *colon = 0;
                if (!same(item, want)) continue;
                found = try_family(colon + 1, cps, n, color);
            } else if (!colon)
                found = try_family(item, cps, n, color);
        }
        free(list);
    }
    if (found < 0) {
        scan_everything();
        for (int e = 0; e < nentries && found < 0; e++)
            if (entries[e].color == color && (entries[e].index >> 16) == 0 && entry_covers(e, cps, n)) found = e;
    }
    if (found < 0) return NULL;
    *index = entries[found].index;
    return copy(entries[found].file);
}

static int font_order(const void *a, const void *b) {
    const char *x = *(char *const *) a, *y = *(char *const *) b;
    for (; *x && *y; x++, y++) {
        int cx = (*x >= 'A' && *x <= 'Z') ? *x + 32 : *x, cy = (*y >= 'A' && *y <= 'Z') ? *y + 32 : *y;
        if (cx != cy) return cx - cy;
    }
    return (unsigned char) *x - (unsigned char) *y;
}

/* Families as the window's answer: sorted, a line each, then freed. */
static geng_bytes *family_lines(char **names, int n) {
    qsort(names, (size_t) n, sizeof *names, font_order);
    size_t len = 0;
    for (int i = 0; i < n; i++) len += strlen(names[i]) + 1;
    geng_bytes *b = geng_alloc_atomic(sizeof *b + len, GENG_HEADER_BYTES(sizeof *b + len));
    b->length = (int32_t) len;
    b->pad = 0;
    b->data = (uint8_t *) (b + 1);
    b->buffer = NULL;
    b->block = NULL;
    size_t at = 0;
    for (int i = 0; i < n; i++) {
        size_t m = strlen(names[i]);
        memcpy(b->data + at, names[i], m);
        b->data[at + m] = '\n';
        at += m + 1;
        free(names[i]);
    }
    free(names);
    return b;
}

/* The families of the monospace fonts Windows has, for the settings
 * window (docs/settings.md ST8): every face read (or PURITTY_FONT_DIRS's),
 * those FreeType says are fixed-width and are not color, each once. */
geng_cancel puritty_win32_fonts(geng_wait *wait) {
    scan_everything();
    char **names = NULL;
    int n = 0;
    for (int i = 0; i < nentries; i++) {
        if (!entries[i].mono || entries[i].color || !entries[i].family[0]) continue;
        int seen = 0;
        for (int k = 0; k < n && !seen; k++) seen = same(names[k], entries[i].family);
        if (seen) continue;
        names = realloc(names, (size_t) (n + 1) * sizeof *names);
        names[n++] = copy(entries[i].family);
    }
    geng_succeed(wait, geng_slot_P(family_lines(names, n)));
    return (geng_cancel) {0};
}

/* The family put for a font FreeType cannot read: the stand-ins' first,
 * which pt_font_file takes the others after, as font_used says. */
const char *pt_fallback_family(void) {
    return stand_ins[0];
}

/* The family the terminal shows for a font's name, for the settings window
 * (docs/settings.md ST35): its own when Windows has it and FreeType reads
 * it, else the stand-in pt_font_file takes, else none. */
static char *string_of(void *bytes);
geng_cancel puritty_win32_font_used(void *name_bytes, geng_wait *wait) {
    char *name = string_of(name_bytes);
    char **lines = malloc(sizeof *lines);
    lines[0] = NULL;
    for (int k = -1; k < NSTAND_INS && lines[0] == NULL; k++) {
        if (k >= 0 && dirs_mode) break;
        int f = find_face(k < 0 ? name : stand_ins[k], 0);
        if (f >= 0 && pt_readable(entries[f].file, entries[f].index)) lines[0] = copy(entries[f].family);
    }
    if (lines[0] == NULL) lines[0] = copy("");
    free(name);
    geng_succeed(wait, geng_slot_P(family_lines(lines, 1)));
    return (geng_cancel) {0};
}

/* THE TARGET */

static CRITICAL_SECTION paint;
/* the copies to the window and their time, for PURITTY_STATS */
static long paints;
static long long paint_ticks;
/* the draws' time inside this call and between calls (the program's own
 * work: reading, the core, the frame's list), for PURITTY_STATS */
static long draws;
static long long draw_in_ticks, draw_gap_ticks, draw_wait_ticks, draw_last;
static uint32_t *pixels;
static int pw, ph;
static uint32_t margin_rgb;

void pt_target(int c, int r) {
    EnterCriticalSection(&paint);
    free(pixels);
    pw = c * pt_cw;
    ph = r * pt_ch;
    pixels = must(calloc((size_t) pw * (size_t) (ph > 0 ? ph : 1), sizeof *pixels));
    LeaveCriticalSection(&paint);
}

void pt_fill(uint32_t rgb, int x, int y, int w, int h) {
    int x0 = x < 0 ? 0 : x, y0 = y < 0 ? 0 : y, x1 = x + w > pw ? pw : x + w, y1 = y + h > ph ? ph : y + h;
    rgb &= 0xFFFFFF;
    for (int j = y0; j < y1; j++) {
        uint32_t *row = pixels + (size_t) j * pw;
        for (int i = x0; i < x1; i++) row[i] = rgb;
    }
}

void pt_fill_rects(uint32_t rgb, const PtRect *rects, int n) {
    for (int i = 0; i < n; i++) pt_fill(rgb, rects[i].x, rects[i].y, rects[i].w, rects[i].h);
}

void pt_scroll(int top, int bottom, int k) {
    int dst = top * pt_ch, src = (top + k) * pt_ch, h = (bottom - top + 1) * pt_ch;
    if (src < 0) {
        h += src;
        dst -= src;
        src = 0;
    }
    if (src + h > ph) h = ph - src;
    if (dst + h > ph) h = ph - dst;
    if (h <= 0 || dst < 0) return;
    memmove(pixels + (size_t) dst * pw, pixels + (size_t) src * pw, (size_t) h * pw * sizeof *pixels);
}

/* pixman's multiplication of two 8-bit values as fractions of 255. */
static inline uint32_t mul8(uint32_t a, uint32_t b) {
    uint32_t t = a * b + 0x80;
    return ((t >> 8) + t) >> 8;
}

static inline uint32_t add8(uint32_t a, uint32_t b) { return a + b > 255 ? 255 : a + b; }

/* The glyphs kept, by id, in a table of open addressing. */
typedef struct {
    uint32_t id;
    int used, width, height, stride, left, top;
    uint8_t *data;
} Kept;

static Kept *kept;
static size_t nkept, ckept;

static size_t slot_of(uint32_t id) { return (size_t) ((id * 2654435761u) & (uint32_t) (ckept - 1)); }

void pt_glyph_add(uint32_t id, const PtGlyph *g) {
    if ((nkept + 1) * 2 > ckept) {
        size_t old = ckept;
        Kept *was = kept;
        ckept = ckept ? ckept * 2 : 4096;
        kept = must(calloc(ckept, sizeof *kept));
        for (size_t i = 0; i < old; i++)
            if (was[i].used) {
                size_t s = slot_of(was[i].id);
                while (kept[s].used) s = (s + 1) & (ckept - 1);
                kept[s] = was[i];
            }
        free(was);
    }
    size_t s = slot_of(id);
    while (kept[s].used && kept[s].id != id) s = (s + 1) & (ckept - 1);
    if (kept[s].used) free(kept[s].data);
    else nkept++;
    size_t size = (size_t) g->stride * (size_t) g->height;
    uint8_t *data = must(malloc(size ? size : 1));
    if (size) memcpy(data, g->data, size);
    kept[s] = (Kept) {id, 1, g->width, g->height, g->stride, g->left, g->top, data};
}

void pt_glyphs_reset(void) {
    for (size_t i = 0; i < ckept; i++)
        if (kept[i].used) free(kept[i].data);
    if (kept) memset(kept, 0, ckept * sizeof *kept);
    nkept = 0;
}

static const Kept *find_kept(uint32_t id) {
    if (!ckept) return NULL;
    size_t s = slot_of(id);
    while (kept[s].used) {
        if (kept[s].id == id) return &kept[s];
        s = (s + 1) & (ckept - 1);
    }
    return NULL;
}

/* OVER through the glyph's coverage: each channel s·m + d·(1 - m), as
 * pixman composites a solid source through an A8 mask. */
void pt_glyphs_draw(const PtPlaced *placed, int n, const PtRect *clips) {
    for (int k = 0; k < n; k++) {
        const PtPlaced *P = &placed[k];
        const Kept *g = find_kept(P->id);
        if (!g) continue;
        int cx0 = 0, cy0 = 0, cx1 = pw, cy1 = ph;
        if (P->clip >= 0) {
            const PtRect *c = &clips[P->clip];
            if (c->x > cx0) cx0 = c->x;
            if (c->y > cy0) cy0 = c->y;
            if (c->x + c->w < cx1) cx1 = c->x + c->w;
            if (c->y + c->h < cy1) cy1 = c->y + c->h;
        }
        int gx = P->x + g->left, gy = P->y - g->top;
        uint32_t sr = (P->fg >> 16) & 0xff, sg = (P->fg >> 8) & 0xff, sb = P->fg & 0xff;
        for (int j = 0; j < g->height; j++) {
            int y = gy + j;
            if (y < cy0 || y >= cy1) continue;
            const uint8_t *m = g->data + (size_t) j * g->stride;
            uint32_t *row = pixels + (size_t) y * pw;
            for (int i = 0; i < g->width; i++) {
                int x = gx + i;
                uint32_t a = m[i];
                if (a == 0 || x < cx0 || x >= cx1) continue;
                uint32_t d = row[x], na = 255 - a;
                uint32_t r = add8(mul8(sr, a), mul8((d >> 16) & 0xff, na));
                uint32_t gg = add8(mul8(sg, a), mul8((d >> 8) & 0xff, na));
                uint32_t b = add8(mul8(sb, a), mul8(d & 0xff, na));
                row[x] = r << 16 | gg << 8 | b;
            }
        }
    }
}

typedef struct {
    int w, h;
    uint32_t px[];
} Picture;

void *pt_picture_add(const uint32_t *argb, int w, int h) {
    Picture *p = malloc(sizeof *p + (size_t) w * (size_t) h * sizeof(uint32_t));
    if (!p) return NULL;
    p->w = w;
    p->h = h;
    memcpy(p->px, argb, (size_t) w * (size_t) h * sizeof(uint32_t));
    return p;
}

/* OVER of premultiplied ARGB: s + d·(1 - sA). */
void pt_picture_draw(void *picture, int x, int y, int w, int h) {
    Picture *p = picture;
    if (!p) return;
    if (w > p->w) w = p->w;
    if (h > p->h) h = p->h;
    for (int j = 0; j < h; j++) {
        int yy = y + j;
        if (yy < 0 || yy >= ph) continue;
        uint32_t *row = pixels + (size_t) yy * pw;
        for (int i = 0; i < w; i++) {
            int xx = x + i;
            if (xx < 0 || xx >= pw) continue;
            uint32_t s = p->px[j * p->w + i], sa = s >> 24;
            if (sa == 0 && (s & 0xFFFFFF) == 0) continue;
            uint32_t d = row[xx], na = 255 - sa;
            uint32_t r = add8((s >> 16) & 0xff, mul8((d >> 16) & 0xff, na));
            uint32_t g = add8((s >> 8) & 0xff, mul8((d >> 8) & 0xff, na));
            uint32_t b = add8(s & 0xff, mul8(d & 0xff, na));
            row[xx] = r << 16 | g << 8 | b;
        }
    }
}

void pt_picture_free(void *picture) { free(picture); }

/* Part of a picture, each target pixel taking its nearest source pixel,
 * clipped to the cells it covers and to the target (docs/images.md IM2). */
void pt_picture_draw_part(void *picture, int sx, int sy, int sw, int sh, int dx, int dy, int dw, int dh, int cx, int cy, int cw,
                          int ch) {
    Picture *p = picture;
    if (!p || sw <= 0 || sh <= 0 || dw <= 0 || dh <= 0) return;
    int x0 = dx > cx ? dx : cx, y0 = dy > cy ? dy : cy;
    int x1 = dx + dw < cx + cw ? dx + dw : cx + cw, y1 = dy + dh < cy + ch ? dy + dh : cy + ch;
    if (x0 < 0) x0 = 0;
    if (y0 < 0) y0 = 0;
    if (x1 > pw) x1 = pw;
    if (y1 > ph) y1 = ph;
    for (int yy = y0; yy < y1; yy++) {
        int v = sy + (int) ((long long) (yy - dy) * sh / dh);
        if (v < 0 || v >= p->h) continue;
        uint32_t *row = pixels + (size_t) yy * pw;
        for (int xx = x0; xx < x1; xx++) {
            int u = sx + (int) ((long long) (xx - dx) * sw / dw);
            if (u < 0 || u >= p->w) continue;
            uint32_t s = p->px[(size_t) v * p->w + u], sa = s >> 24;
            if (sa == 0 && (s & 0xFFFFFF) == 0) continue;
            uint32_t d = row[xx], na = 255 - sa;
            uint32_t r = add8((s >> 16) & 0xff, mul8((d >> 16) & 0xff, na));
            uint32_t g = add8((s >> 8) & 0xff, mul8((d >> 8) & 0xff, na));
            uint32_t b = add8(s & 0xff, mul8(d & 0xff, na));
            row[xx] = r << 16 | g << 8 | b;
        }
    }
}

/* THE WINDOW THREAD (WS4) */

typedef struct holder {
    geng_wait *pending;
} holder;

#define HOLDER_HEADER (GENG_HEADER_WORDS(holder) | GENG_HEADER_POINTER(holder, pending))

static CRITICAL_SECTION queue_lock;
/* The records since Geng last took them, filled by the window thread while
 * Geng's loop may be busy (a long draw, a message box, a clipboard read):
 * it grows rather than drop one, since a dropped Resized, key release or
 * close left Geng and the window disagreeing (the code review's W8, as X20
 * on X11). Only memory running out drops a record. */
static uint8_t *evbuf;
static size_t evcap;
static int evlen;
static geng_post *post;
static holder *held;
static HWND win;
/* how the window opens, maximized or not (window-state.md WP8) */
static volatile int start_maximized;
static HANDLE made;
static wchar_t *title0;
static void show_title(void), show_elevated(void);
/* The window's property holding the title it opened with, an atom
 * (puritty_win32_raise, W10). */
#define OPENED_AS L"puritty.openedAs"
static int open_cols, open_rows;
/* The resolution the font is drawn at, and its size in points: the
 * monitor's the window is on, changed by WM_DPICHANGED (docs/windows.md
 * WS30), and the size the program last asked for. Under the paint lock.
 * PURITTY_DPI fixes the resolution, for the gates. */
static int dpi_now, points_now, dpi_forced;
/* The cell as the window thread sizes by it, under the queue's lock. */
static int cell_w, cell_h;
/* The gaps between the cells and the window's edges (docs/renderer.md
 * R20, R21): left and right `padx`, above and below `pady`, asked in
 * points and kept in pixels at the window's resolution, beside cell_w
 * under queue_lock. What is past the last whole cell is shared between
 * the two sides, so the cells' (0, 0) is the client area's (ox, oy); the
 * pointer is reported from there, with the client area's size less the
 * two gaps. */
static int padx_pt, pady_pt, padx, pady, ox, oy;
static int pad_px(int points, int dpi) {
    return points <= 0 ? 0 : (points * dpi + 36) / 72;
}
static int win_cols, win_rows, win_w, win_h, focused = -1;
/* The cells' corner for the client area's size, under queue_lock;
 * answers whether it moved. */
static int place_cells(void) {
    int x = padx, y = pady;
    if (cell_w > 0 && cell_h > 0) {
        int c = (win_w - 2 * padx) / cell_w, r = (win_h - 2 * pady) / cell_h;
        if (c < 1) c = 1;
        if (r < 1) r = 1;
        int sx = win_w - 2 * padx - c * cell_w, sy = win_h - 2 * pady - r * cell_h;
        if (sx > 0) x += sx / 2;
        if (sy > 0) y += sy / 2;
    }
    int moved = x != ox || y != oy;
    ox = x;
    oy = y;
    return moved;
}
/* Where the queue's last record begins when it is a motion, else -1; under
 * the queue's lock. */
static int last_motion = -1;
/* Set by the program's thread: every motion or only a held button's, and
 * the arrow or the I-beam. */
static volatile LONG all_motion, pointer_arrow;
/* Whether the clipboard is the window's, by its last copy. */
static volatile LONG clip_owned;

#define WM_APP_SPOT (WM_APP + 1)
#define WM_APP_POINTER (WM_APP + 2)
#define WM_APP_MENU (WM_APP + 3)
#define WM_APP_SYSMENU (WM_APP + 4)

/* THE MENUS (docs/settings.md ST9, ST26): Windows' own. The program's
 * thread hands the items over, a line each ("-" a separator), and the
 * window's thread, which owns the window, shows them; the item chosen
 * comes back as an event (12: which menu, 0 the pop-up and 1 the system
 * menu, and the item). */
static CRITICAL_SECTION menu_lock;
static wchar_t *menu_items, *system_items;
static int system_count;
#define SYSTEM_FIRST 0x1000


/* A record queued, and the post sent when the queue was empty, which wakes
 * Geng's loop. A motion takes the place of one of its kind at the queue's
 * end: a pointer's motion, or a drag's (W8: each OLE DragOver was queued). */
static void record_as(const uint8_t *r, int n, int motion) {
    EnterCriticalSection(&queue_lock);
    int was = evlen;
    if (motion && last_motion >= 0 && last_motion + n == evlen && evbuf[last_motion] == r[0]) {
        memcpy(evbuf + last_motion, r, (size_t) n);
    } else {
        if ((size_t) evlen + (size_t) n > evcap && evlen < INT_MAX / 2) {
            size_t cap = evcap ? evcap : 65536;
            while (cap < (size_t) evlen + (size_t) n) cap *= 2;
            uint8_t *grown = realloc(evbuf, cap);
            if (grown) {
                evbuf = grown;
                evcap = cap;
            }
        }
        if ((size_t) evlen + (size_t) n <= evcap) {
            memcpy(evbuf + evlen, r, (size_t) n);
            last_motion = motion ? evlen : -1;
            evlen += n;
        }
    }
    LeaveCriticalSection(&queue_lock);
    if (was == 0) geng_post_send(post, malloc(1));
}

static void record(const uint8_t *r, int n) { record_as(r, n, 0); }

static void chosen(int which, int index) {
    uint8_t r[4] = {12, (uint8_t) which, (uint8_t) (index >> 8), (uint8_t) index};
    record(r, 4);
}

/* A menu of the items, a line each, "-" a separator, its commands from
 * `first` in steps of `step`. */
static void fill_menu(HMENU m, const wchar_t *items, UINT first, UINT step) {
    UINT id = first;
    for (const wchar_t *p = items; p && *p;) {
        const wchar_t *end = wcschr(p, L'\n');
        size_t n = end ? (size_t) (end - p) : wcslen(p);
        wchar_t *item = malloc((n + 1) * sizeof *item);
        memcpy(item, p, n * sizeof *item);
        item[n] = 0;
        if (wcscmp(item, L"-") == 0) AppendMenuW(m, MF_SEPARATOR, 0, NULL);
        else AppendMenuW(m, MF_STRING, id, item);
        id += step;
        free(item);
        p = end ? end + 1 : p + n;
    }
}

/* KEYS (WS5) */

#define DOWN(ks, vk) (((ks)[vk] & 0x80) != 0)

/* Whether the keyboard layout has AltGr: a character it types with Ctrl
 * and Alt. Asked again when the layout changes. */
static int has_altgr(void) {
    static HKL known;
    static int answer;
    HKL k = GetKeyboardLayout(0);
    if (k != known) {
        known = k;
        answer = 0;
        for (WCHAR c = 0x21; c < 0x250 && !answer; c++) {
            SHORT s = VkKeyScanExW(c, k);
            if (s != -1 && ((s >> 8) & 6) == 6) answer = 1;
        }
    }
    return answer;
}

/* Whether the left Ctrl down is the one Windows sends with AltGr (the
 * right Alt, on a layout that has it), which is no key of the user's. */
static int fake_ctrl;

/* AltGr held: the right Alt, on a layout that has AltGr. */
static int altgr_in(const BYTE *ks) { return DOWN(ks, VK_RMENU) && has_altgr(); }

/* The modifiers as Ghostty's bits (packages/x11's comment). AltGr is
 * neither Ctrl nor Alt, and the left Ctrl sent with it is not Ctrl. */
static int mods_of(const BYTE *ks) {
    int altgr = altgr_in(ks), m = 0;
    if (DOWN(ks, VK_LSHIFT) || DOWN(ks, VK_RSHIFT)) m |= 1;
    if ((DOWN(ks, VK_LCONTROL) && !fake_ctrl) || DOWN(ks, VK_RCONTROL)) m |= 2;
    if (DOWN(ks, VK_LMENU) || (DOWN(ks, VK_RMENU) && !altgr)) m |= 4;
    if (DOWN(ks, VK_LWIN) || DOWN(ks, VK_RWIN)) m |= 8;
    if (ks[VK_CAPITAL] & 1) m |= 16;
    if (ks[VK_NUMLOCK] & 1) m |= 32;
    if ((m & 1) && DOWN(ks, VK_RSHIFT)) m |= 64;
    if ((m & 2) && DOWN(ks, VK_RCONTROL)) m |= 128;
    if ((m & 4) && DOWN(ks, VK_RMENU) && !altgr) m |= 256;
    if ((m & 8) && DOWN(ks, VK_RWIN)) m |= 512;
    return m;
}

static int mods_now(void) {
    BYTE ks[256];
    GetKeyboardState(ks);
    return mods_of(ks);
}

/* X's keysym for a key that makes no text of its own, or that X names by
 * its function (Return, Tab, the keypad); 0 for a key whose keysym is its
 * character. `ext` is Windows' extended bit, which tells the keypad's
 * keys from the ones between: the keypad's are KP_ keysyms. */
static uint32_t table_sym(UINT vk, int ext, int shift) {
    if (vk >= VK_F1 && vk <= VK_F24) return 0xFFBE + (vk - VK_F1);
    if (vk >= VK_NUMPAD0 && vk <= VK_NUMPAD9) return 0xFFB0 + (vk - VK_NUMPAD0);
    switch (vk) {
    case VK_BACK: return 0xFF08;
    case VK_TAB: return shift ? 0xFE20 : 0xFF09; /* ISO_Left_Tab */
    case VK_CLEAR: return ext ? 0xFF0B : 0xFF9D; /* KP_Begin */
    case VK_RETURN: return ext ? 0xFF8D : 0xFF0D; /* KP_Enter */
    case VK_PAUSE: return 0xFF13;
    case VK_CANCEL: return 0xFF6B; /* Break */
    case VK_CAPITAL: return 0xFFE5;
    case VK_ESCAPE: return 0xFF1B;
    case VK_PRIOR: return ext ? 0xFF55 : 0xFF9A;
    case VK_NEXT: return ext ? 0xFF56 : 0xFF9B;
    case VK_END: return ext ? 0xFF57 : 0xFF9C;
    case VK_HOME: return ext ? 0xFF50 : 0xFF95;
    case VK_LEFT: return ext ? 0xFF51 : 0xFF96;
    case VK_UP: return ext ? 0xFF52 : 0xFF97;
    case VK_RIGHT: return ext ? 0xFF53 : 0xFF98;
    case VK_DOWN: return ext ? 0xFF54 : 0xFF99;
    case VK_SNAPSHOT: return 0xFF61;
    case VK_INSERT: return ext ? 0xFF63 : 0xFF9E;
    case VK_DELETE: return ext ? 0xFFFF : 0xFF9F;
    case VK_LWIN: return 0xFFEB;
    case VK_RWIN: return 0xFFEC;
    case VK_APPS: return 0xFF67;
    case VK_MULTIPLY: return 0xFFAA;
    case VK_ADD: return 0xFFAB;
    case VK_SEPARATOR: return 0xFFAC;
    case VK_SUBTRACT: return 0xFFAD;
    case VK_DECIMAL: return 0xFFAE;
    case VK_DIVIDE: return 0xFFAF;
    case VK_NUMLOCK: return 0xFF7F;
    case VK_SCROLL: return 0xFF14;
    case VK_LSHIFT: return 0xFFE1;
    case VK_RSHIFT: return 0xFFE2;
    case VK_LCONTROL: return 0xFFE3;
    case VK_RCONTROL: return 0xFFE4;
    case VK_LMENU: return 0xFFE9;
    case VK_RMENU: return has_altgr() ? 0xFE03 : 0xFFEA; /* ISO_Level3_Shift */
    case VK_HANGUL: return 0xFF31;
    case VK_HANJA: return 0xFF34;
    default: return 0;
    }
}

/* The keypad's keys whose keysym Num Lock chooses. */
static int numpad(UINT vk, int ext) {
    if ((vk >= VK_NUMPAD0 && vk <= VK_NUMPAD9) || vk == VK_DECIMAL) return 1;
    if (ext) return 0;
    switch (vk) {
    case VK_CLEAR: case VK_PRIOR: case VK_NEXT: case VK_END: case VK_HOME:
    case VK_LEFT: case VK_UP: case VK_RIGHT: case VK_DOWN: case VK_INSERT: case VK_DELETE: return 1;
    default: return 0;
    }
}

/* The code point xkbcommon gives a keysym (xkb_keysym_to_utf32), for the
 * keysyms the table gives: the few function keysyms that have one, and
 * the keypad's characters. */
static uint32_t sym_text(uint32_t sym) {
    if (sym == 0xFF80) return ' ';
    if ((sym >= 0xFF08 && sym <= 0xFF0B) || (sym >= 0xFFAA && sym <= 0xFFB9) || sym == 0xFF0D || sym == 0xFF1B ||
        sym == 0xFFFF || sym == 0xFF89 || sym == 0xFF8D || sym == 0xFFBD)
        return sym & 0x7F;
    return 0;
}

/* X's keysym for a character: Latin-1's own, a dead key's dead_ keysym,
 * and Unicode's above 0x1000000. */
static uint32_t char_sym(uint32_t cp, int dead) {
    if (dead) {
        switch (cp) {
        case '`': return 0xFE50;
        case 0xB4: case '\'': return 0xFE51;
        case '^': return 0xFE52;
        case '~': return 0xFE53;
        case 0xAF: return 0xFE54;
        case 0x2D8: return 0xFE55;
        case 0x2D9: return 0xFE56;
        case 0xA8: case '"': return 0xFE57;
        case 0x2DA: return 0xFE58;
        case 0x2DD: return 0xFE59;
        case 0x2C7: return 0xFE5A;
        case 0xB8: return 0xFE5B;
        default: return 0;
        }
    }
    if (cp == 0) return 0;
    if ((cp >= 0x20 && cp < 0x7F) || (cp >= 0xA0 && cp <= 0xFF)) return cp;
    return 0x1000000 | cp;
}

/* The first code point of UTF-16. */
static uint32_t first_cp(const WCHAR *w, int n) {
    if (n <= 0) return 0;
    if (n > 1 && w[0] >= 0xD800 && w[0] < 0xDC00 && w[1] >= 0xDC00 && w[1] < 0xE000)
        return 0x10000 + (((uint32_t) w[0] - 0xD800) << 10) + ((uint32_t) w[1] - 0xDC00);
    return w[0];
}

/* UTF-16 to UTF-8 into `out` of `cap` bytes, whole code points only. */
static int utf8_of(const WCHAR *w, int n, char *out, int cap) {
    int k = 0;
    for (int i = 0; i < n;) {
        uint32_t c = w[i];
        int units = 1;
        if (c >= 0xD800 && c < 0xDC00 && i + 1 < n && w[i + 1] >= 0xDC00 && w[i + 1] < 0xE000) {
            c = 0x10000 + ((c - 0xD800) << 10) + ((uint32_t) w[i + 1] - 0xDC00);
            units = 2;
        }
        char b[4];
        int m = c < 0x80 ? (b[0] = (char) c, 1)
              : c < 0x800 ? (b[0] = (char) (0xC0 | c >> 6), b[1] = (char) (0x80 | (c & 0x3F)), 2)
              : c < 0x10000 ? (b[0] = (char) (0xE0 | c >> 12), b[1] = (char) (0x80 | ((c >> 6) & 0x3F)), b[2] = (char) (0x80 | (c & 0x3F)), 3)
              : (b[0] = (char) (0xF0 | c >> 18), b[1] = (char) (0x80 | ((c >> 12) & 0x3F)), b[2] = (char) (0x80 | ((c >> 6) & 0x3F)),
                 b[3] = (char) (0x80 | (c & 0x3F)), 4);
        if (k + m > cap) break;
        memcpy(out + k, b, (size_t) m);
        k += m;
        i += units;
    }
    return k;
}

/* What the key makes in the keyboard state `ks`, without changing the
 * layout's state (flag 4: a dead key waiting stays waiting); negative for
 * a dead key, its character in `out`. */
static int key_chars(UINT vk, UINT scan, const BYTE *ks, WCHAR *out, int cap) {
    return ToUnicodeEx(vk, scan, ks, out, cap, 4, GetKeyboardLayout(0));
}

static void without_ctrl_alt(BYTE *ks) {
    ks[VK_CONTROL] = ks[VK_LCONTROL] = ks[VK_RCONTROL] = 0;
    ks[VK_MENU] = ks[VK_LMENU] = ks[VK_RMENU] = 0;
}

/* Keys whose press was recorded, by virtual key (the side's), so that a
 * release is recorded only after its press; forgotten with the focus. */
static uint8_t keys_held[32];
/* The dead key last pressed and its keysym and unshifted code point, for
 * its release, while the layout still holds it. */
static UINT dead_own;
static uint32_t dead_sym, dead_unshifted;
/* A high surrogate typed alone (VK_PACKET), waiting for its low half. */
static WCHAR packet_high;

static void key_record(int action, int code, int mods, int consumed, uint32_t unshifted, uint32_t sym, const char *text, int n) {
    if (n > 63) n = 63;
    uint8_t rec[16 + 63] = {1, (uint8_t) action, (uint8_t) code, (uint8_t) (mods >> 8), (uint8_t) mods,
                            (uint8_t) (consumed >> 8), (uint8_t) consumed,
                            (uint8_t) (unshifted >> 24), (uint8_t) (unshifted >> 16), (uint8_t) (unshifted >> 8), (uint8_t) unshifted,
                            (uint8_t) (sym >> 24), (uint8_t) (sym >> 16), (uint8_t) (sym >> 8), (uint8_t) sym, (uint8_t) n};
    memcpy(rec + 16, text, (size_t) n);
    record(rec, 16 + n);
}

/* A UTF-16 unit typed as itself, no key: its text alone, a high
 * surrogate kept for its low half. */
static void char_typed(WCHAR unit) {
    WCHAR w[2] = {unit, 0};
    int n = 1;
    if (w[0] >= 0xD800 && w[0] < 0xDC00) {
        packet_high = w[0];
        return;
    }
    if (w[0] >= 0xDC00 && w[0] < 0xE000) {
        if (!packet_high) return;
        w[1] = w[0];
        w[0] = packet_high;
        n = 2;
    }
    packet_high = 0;
    char text[8];
    int k = utf8_of(w, n, text, sizeof text);
    key_record(1, 0, mods_now(), 0, 0, char_sym(first_cp(w, n), 0), text, k);
}

/* A character typed as itself (SendInput's KEYEVENTF_UNICODE, the emoji
 * panel): no key, its text alone. */
static void packet_key(MSG *msg) {
    TranslateMessage(msg);
    MSG c;
    while (PeekMessageW(&c, msg->hwnd, WM_CHAR, WM_CHAR, PM_REMOVE)) char_typed((WCHAR) c.wParam);
}

/* A key message, taken from the loop before it is dispatched; answers 1
 * when it is handled here, 0 when Windows is to have it. */
static int key_message(MSG *msg) {
    UINT vk = (UINT) msg->wParam;
    int press = msg->message == WM_KEYDOWN || msg->message == WM_SYSKEYDOWN;
    if (vk == VK_PROCESSKEY) {
        TranslateMessage(msg);
        return 1;
    }
    if (vk == VK_PACKET) {
        if (press) packet_key(msg);
        return 1;
    }
    BYTE ks[256];
    GetKeyboardState(ks);
    if (press && (vk == VK_F4 || vk == VK_SPACE) && DOWN(ks, VK_MENU) && !DOWN(ks, VK_CONTROL)) return 0;
    UINT scan = (UINT) (msg->lParam >> 16) & 0xFF;
    int ext = (int) (msg->lParam >> 24) & 1, repeat = (int) (msg->lParam >> 30) & 1;
    if (scan == 0) {
        UINT s = MapVirtualKeyW(vk, MAPVK_VK_TO_VSC_EX);
        scan = s & 0xFF;
        ext = (s >> 8) == 0xE0;
    }
    /* the side's key */
    UINT own = vk;
    if (vk == VK_SHIFT) own = MapVirtualKeyW(scan, MAPVK_VSC_TO_VK_EX) == VK_RSHIFT ? VK_RSHIFT : VK_LSHIFT;
    else if (vk == VK_CONTROL) own = ext ? VK_RCONTROL : VK_LCONTROL;
    else if (vk == VK_MENU) own = ext ? VK_RMENU : VK_LMENU;
    /* the left Ctrl Windows sends before AltGr's right Alt, at its time */
    if (own == VK_LCONTROL && press && has_altgr()) {
        MSG next;
        if (PeekMessageW(&next, msg->hwnd, WM_KEYDOWN, WM_SYSKEYUP, PM_NOREMOVE) && next.wParam == VK_MENU &&
            ((next.lParam >> 24) & 1) && next.time == msg->time) {
            fake_ctrl = 1;
            return 1;
        }
    }
    if (own == VK_LCONTROL && press && !repeat) fake_ctrl = 0;
    int bit = 1 << (own & 7), held = keys_held[own >> 3] & bit;
    if (!press && !held) return 1;
    if (press) keys_held[own >> 3] |= (uint8_t) bit;
    else keys_held[own >> 3] &= (uint8_t) ~bit;
    int code = win32_xkeycode[(scan & 0xFF) + (ext ? 256 : 0)];
    WCHAR made[16], deadchar = 0;
    int nmade = 0, deadmade = 0;
    if (press) {
        /* what Windows makes of it, as its WM_CHAR (a dead key's waiting
         * character, or the character it composed) */
        TranslateMessage(msg);
        MSG c;
        for (int pass = 0; pass < 2; pass++) {
            UINT lo = pass ? WM_SYSCHAR : WM_CHAR, hi = pass ? WM_SYSDEADCHAR : WM_DEADCHAR;
            while (PeekMessageW(&c, msg->hwnd, lo, hi, PM_REMOVE)) {
                if (c.message == WM_DEADCHAR || c.message == WM_SYSDEADCHAR) deadmade = 1, deadchar = (WCHAR) c.wParam;
                else if (nmade < 16) made[nmade++] = (WCHAR) c.wParam;
            }
        }
    }
    /* the state before the key, as X's event carries it */
    BYTE before[256];
    memcpy(before, ks, sizeof before);
    before[own] = (uint8_t) ((before[own] & 1) | (press && !repeat ? 0 : 0x80));
    if (press && !repeat && (own == VK_CAPITAL || own == VK_NUMLOCK)) before[own] ^= 1;
    before[VK_SHIFT] = (before[VK_LSHIFT] | before[VK_RSHIFT]) & 0x80;
    before[VK_CONTROL] = (before[VK_LCONTROL] | before[VK_RCONTROL]) & 0x80;
    before[VK_MENU] = (before[VK_LMENU] | before[VK_RMENU]) & 0x80;
    int mods = mods_of(before), shift = mods & 1;
    uint32_t sym = table_sym(own, ext, shift), unshifted = 0;
    int consumed = 0, n = 0;
    char text[64];
    if (deadmade || (!press && own == dead_own)) {
        /* a dead key: the layout holds it now, and would combine it with
         * itself if asked what the key makes; X's dead_ keysym, no text */
        if (deadmade) {
            dead_own = own;
            dead_sym = char_sym(deadchar, 1);
            dead_unshifted = MapVirtualKeyExW(vk, MAPVK_VK_TO_CHAR, GetKeyboardLayout(0)) & 0xFFFF;
        } else {
            dead_own = 0;
        }
        sym = dead_sym;
        unshifted = dead_unshifted;
        consumed = 1;
    } else if (sym) {
        uint32_t t = sym_text(sym);
        if (press && t) {
            WCHAR w = (WCHAR) t;
            n = utf8_of(&w, 1, text, sizeof text);
        }
        if (numpad(own, ext)) consumed = 1 | 32;
        else unshifted = sym_text(table_sym(own, ext, 0));
        if (own == VK_TAB) consumed = 1;
    } else {
        /* the key's character at its level: Shift, Caps Lock and AltGr,
         * and never Ctrl or Alt, which X's keysym does not see */
        BYTE level[256], none[256];
        memcpy(level, ks, sizeof level);
        if (!altgr_in(ks)) without_ctrl_alt(level);
        WCHAR lv[8], un[8], other[8];
        int r = key_chars(vk, scan, level, lv, 8);
        if (r == 0 && altgr_in(ks)) {
            without_ctrl_alt(level);
            r = key_chars(vk, scan, level, lv, 8);
        }
        int dead = r < 0, nlv = r < 0 ? 1 : r;
        sym = char_sym(first_cp(lv, nlv), dead);
        memset(none, 0, sizeof none);
        int ru = key_chars(vk, scan, none, un, 8);
        unshifted = ru != 0 ? first_cp(un, ru < 0 ? 1 : ru) : 0;
        /* Shift and Caps Lock consumed when they change the key's text */
        none[VK_SHIFT] = none[VK_LSHIFT] = 0x80;
        int rs = key_chars(vk, scan, none, other, 8);
        if (rs != ru || (rs > 0 && memcmp(other, un, (size_t) rs * sizeof *un) != 0)) consumed |= 1;
        none[VK_SHIFT] = none[VK_LSHIFT] = 0;
        none[VK_CAPITAL] = 1;
        int rc = key_chars(vk, scan, none, other, 8);
        if (rc != ru || (rc > 0 && memcmp(other, un, (size_t) rc * sizeof *un) != 0)) consumed |= 16;
        if (press) {
            if ((mods & 6) && !altgr_in(ks)) n = dead ? 0 : utf8_of(lv, nlv, text, sizeof text);
            else if (nmade) n = utf8_of(made, nmade, text, sizeof text);
            else if (!deadmade && !dead) n = utf8_of(lv, nlv, text, sizeof text);
        }
    }
    if (own == VK_RMENU && !press) fake_ctrl = 0;
    key_record(press ? (repeat ? 2 : 1) : 0, code, mods, consumed, unshifted, sym, text, n);
    return 1;
}

/* THE POINTER (WS7) */

/* Ghostty's numbers of the buttons held, a bit each. */
static int buttons_held;
/* whether Windows was asked to tell when the pointer leaves */
static int leave_asked;
static int wheel_v, wheel_h, last_x = INT32_MIN, last_y = INT32_MIN;

static void pointer_record(int action, int button, int x, int y) {
    int mods = mods_now();
    EnterCriticalSection(&queue_lock);
    int w = win_w, h = win_h, cw = cell_w, ch = cell_h, px = padx, py = pady, x0 = ox, y0 = oy;
    LeaveCriticalSection(&queue_lock);
    last_x = x;
    last_y = y;
    /* from the cells' corner, in the cells' area (R20) */
    x -= x0;
    y -= y0;
    w = w - 2 * px > 0 ? w - 2 * px : 0;
    h = h - 2 * py > 0 ? h - 2 * py : 0;
    uint8_t r[17] = {9, (uint8_t) action, (uint8_t) button, (uint8_t) (mods >> 8), (uint8_t) mods,
                     (uint8_t) ((uint16_t) x >> 8), (uint8_t) x, (uint8_t) ((uint16_t) y >> 8), (uint8_t) y,
                     (uint8_t) (w >> 8), (uint8_t) w, (uint8_t) (h >> 8), (uint8_t) h,
                     (uint8_t) (cw >> 8), (uint8_t) cw, (uint8_t) (ch >> 8), (uint8_t) ch};
    record_as(r, sizeof r, action == 2);
}

static void button(HWND h, int press, int b, LPARAM lp) {
    if (press) {
        if (!buttons_held) SetCapture(h);
        buttons_held |= 1 << b;
    } else {
        buttons_held &= ~(1 << b);
        if (!buttons_held && GetCapture() == h) ReleaseCapture();
    }
    pointer_record(press ? 0 : 1, b, GET_X_LPARAM(lp), GET_Y_LPARAM(lp));
}

/* The wheel's steps, 120 of delta each; a turn the other way forgets what
 * was summed. Up and left are X's buttons 4 and 6. */
static void wheel(HWND h, int *sum, int delta, int up, int down, LPARAM lp) {
    POINT p = {GET_X_LPARAM(lp), GET_Y_LPARAM(lp)};
    ScreenToClient(h, &p);
    if ((*sum > 0 && delta < 0) || (*sum < 0 && delta > 0)) *sum = 0;
    *sum += delta;
    for (; *sum >= WHEEL_DELTA; *sum -= WHEEL_DELTA) pointer_record(0, up, p.x, p.y);
    for (; *sum <= -WHEEL_DELTA; *sum += WHEEL_DELTA) pointer_record(0, down, p.x, p.y);
}

/* pointer_arrow is the shape asked for: 0 the I-beam, 1 the arrow, 2 a
 * width resized, 3 a height, 4 both down and right, 5 down and left, 6 a
 * move, 7 a hand (Window.Pointer). */
static void set_pointer_shape(void) {
    static const LPCWSTR shapes[] = {(LPCWSTR) IDC_IBEAM, (LPCWSTR) IDC_ARROW, (LPCWSTR) IDC_SIZEWE, (LPCWSTR) IDC_SIZENS,
                                     (LPCWSTR) IDC_SIZENWSE, (LPCWSTR) IDC_SIZENESW, (LPCWSTR) IDC_SIZEALL,
                                     (LPCWSTR) IDC_HAND};
    LONG k = pointer_arrow;
    SetCursor(LoadCursorW(NULL, shapes[k >= 0 && k <= 7 ? k : 0]));
}

/* THE IME (WS6) */

/* The preedit's length in code points, as last recorded, which the next
 * replaces; whether a composition is under way; and the spot, in cells. */
static int preedit_cps, composing, spot_x, spot_y;

/* What IMM32 calls an attribute, as XIM's feedback: the clause being
 * converted reversed, the rest underlined. */
static uint8_t feedback_of(BYTE attr) { return attr == ATTR_TARGET_CONVERTED || attr == ATTR_TARGET_NOTCONVERTED ? 1 : 2; }

static WCHAR *comp_string(HIMC c, DWORD which, int *units) {
    LONG bytes = ImmGetCompositionStringW(c, which, NULL, 0);
    if (bytes < 0) bytes = 0;
    WCHAR *w = must(malloc((size_t) bytes + sizeof(WCHAR)));
    if (bytes) bytes = ImmGetCompositionStringW(c, which, w, (DWORD) bytes);
    if (bytes < 0) bytes = 0;
    *units = (int) (bytes / (LONG) sizeof(WCHAR));
    return w;
}

static void record_preedit(const WCHAR *w, int units, const BYTE *attrs, int nattrs, int cursor) {
    static uint8_t rec[9 + 4000 + 2 + 1000];
    int cps = 0, caret = 0, nf = 0;
    uint8_t fb[1000];
    for (int i = 0; i < units; i++) {
        if (w[i] >= 0xDC00 && w[i] < 0xE000 && i > 0 && w[i - 1] >= 0xD800 && w[i - 1] < 0xDC00) continue;
        if (i < cursor) caret++;
        if (nf < 1000) fb[nf++] = feedback_of(i < nattrs ? attrs[i] : ATTR_INPUT);
        cps++;
    }
    int n = utf8_of(w, units, (char *) rec + 9, 4000);
    rec[0] = 6;
    rec[1] = (uint8_t) (caret >> 8);
    rec[2] = (uint8_t) caret;
    rec[3] = 0;
    rec[4] = 0;
    rec[5] = (uint8_t) (preedit_cps >> 8);
    rec[6] = (uint8_t) preedit_cps;
    rec[7] = (uint8_t) (n >> 8);
    rec[8] = (uint8_t) n;
    rec[9 + n] = (uint8_t) (nf >> 8);
    rec[10 + n] = (uint8_t) nf;
    memcpy(rec + 11 + n, fb, (size_t) nf);
    record(rec, 11 + n + nf);
    preedit_cps = cps;
}

static void ime_composition(HWND h, LPARAM lp) {
    HIMC c = ImmGetContext(h);
    if (!c) return;
    composing = 1;
    if (lp & GCS_RESULTSTR) {
        int units;
        WCHAR *w = comp_string(c, GCS_RESULTSTR, &units);
        static uint8_t rec[3 + 4000];
        int n = utf8_of(w, units, (char *) rec + 3, 4000);
        rec[0] = 5;
        rec[1] = (uint8_t) (n >> 8);
        rec[2] = (uint8_t) n;
        if (n) record(rec, 3 + n);
        free(w);
    }
    if (lp & GCS_COMPSTR) {
        int units;
        WCHAR *w = comp_string(c, GCS_COMPSTR, &units);
        BYTE attrs[1000];
        LONG na = ImmGetCompositionStringW(c, GCS_COMPATTR, attrs, sizeof attrs);
        LONG cursor = ImmGetCompositionStringW(c, GCS_CURSORPOS, NULL, 0);
        record_preedit(w, units, attrs, na > 0 ? (int) na : 0, cursor >= 0 ? (int) cursor : units);
        free(w);
    } else if (preedit_cps > 0) {
        /* a commit that leaves nothing composing, or a composition given up */
        record_preedit(L"", 0, NULL, 0, 0);
    }
    ImmReleaseContext(h, c);
}

static void ime_done(void) {
    if (preedit_cps > 0) record_preedit(L"", 0, NULL, 0, 0);
    if (composing) {
        uint8_t r[1] = {7};
        record(r, 1);
    }
    composing = 0;
}

/* The IME's windows at the spot's cell: its composition window there (never
 * shown, as puritty draws the preedit, but the IME reads it), and the
 * candidates beside the cell, not over it. */
static void place_ime(HWND h) {
    HIMC c = ImmGetContext(h);
    if (!c) return;
    EnterCriticalSection(&queue_lock);
    int cw = cell_w, ch = cell_h, x0 = ox, y0 = oy;
    LeaveCriticalSection(&queue_lock);
    int x = x0 + spot_x * cw, y = y0 + spot_y * ch;
    COMPOSITIONFORM cf = {CFS_POINT, {x, y}, {0, 0, 0, 0}};
    ImmSetCompositionWindow(c, &cf);
    CANDIDATEFORM cand = {0, CFS_EXCLUDE, {x, y}, {x, y, x + cw, y + ch}};
    ImmSetCandidateWindow(c, &cand);
    ImmReleaseContext(h, c);
}

/* The cells that fit the window reported as its size when they are not
 * what was reported last, or always with `again`; and answered. One rule
 * for the size's state: win_w, win_h, win_cols and win_rows are read and
 * written only under queue_lock, on either thread (the code review's W7:
 * refit, on Geng's, wrote them outside it, and wrote back a size a
 * WM_SIZE had just replaced). queue_lock is taken after paint where both
 * are, never before. */
static void report_cells(int again, int *cols, int *rows) {
    EnterCriticalSection(&queue_lock);
    if (again) win_cols = -1;
    int cw = cell_w, ch = cell_h;
    if (cw > 0 && ch > 0) {
        int c = (win_w - 2 * padx) / cw, r = (win_h - 2 * pady) / ch;
        if (c < 1) c = 1;
        if (r < 1) r = 1;
        if (c > 65535) c = 65535;
        if (r > 65535) r = 65535;
        if (c != win_cols || r != win_rows) {
            win_cols = c;
            win_rows = r;
            uint8_t rec[5] = {2, (uint8_t) (c >> 8), (uint8_t) c, (uint8_t) (r >> 8), (uint8_t) r};
            record(rec, 5);
        }
    }
    if (cols) *cols = win_cols;
    if (rows) *rows = win_rows;
    LeaveCriticalSection(&queue_lock);
}

/* The window's client area now `w` by `h` (WM_SIZE, or rescale's), and
 * its cells reported. */
static void size_in(int w, int h, int again, int *cols, int *rows) {
    EnterCriticalSection(&queue_lock);
    win_w = w;
    win_h = h;
    /* the cells moved within the window: drawn again where they now are */
    int moved = place_cells();
    LeaveCriticalSection(&queue_lock);
    if (moved && win) InvalidateRect(win, NULL, FALSE);
    report_cells(again, cols, rows);
}

static void focus_in(int in) {
    /* keys held while the focus left are released elsewhere */
    if (!in) memset(keys_held, 0, sizeof keys_held);
    if (in == focused) return;
    focused = in;
    uint8_t rec[2] = {3, (uint8_t) in};
    record(rec, 2);
}

static void paint_window(HWND h) {
    PAINTSTRUCT ps;
    HDC dc = BeginPaint(h, &ps);
    RECT client;
    GetClientRect(h, &client);
    EnterCriticalSection(&queue_lock);
    int gx = ox, gy = oy;
    LeaveCriticalSection(&queue_lock);
    EnterCriticalSection(&paint);
    if (pixels && pw > 0 && ph > 0) {
        BITMAPINFO bi;
        memset(&bi, 0, sizeof bi);
        bi.bmiHeader.biSize = sizeof bi.bmiHeader;
        bi.bmiHeader.biWidth = pw;
        bi.bmiHeader.biHeight = -ph; /* top-down */
        bi.bmiHeader.biPlanes = 1;
        bi.bmiHeader.biBitCount = 32;
        bi.bmiHeader.biCompression = BI_RGB;
        LARGE_INTEGER t0, t1;
        QueryPerformanceCounter(&t0);
        SetDIBitsToDevice(dc, gx, gy, (DWORD) pw, (DWORD) ph, 0, 0, 0, (UINT) ph, pixels, &bi, DIB_RGB_COLORS);
        QueryPerformanceCounter(&t1);
        paints++;
        paint_ticks += t1.QuadPart - t0.QuadPart;
    }
    uint32_t m = margin_rgb;
    int w = pw, hh = ph;
    LeaveCriticalSection(&paint);
    HBRUSH b = CreateSolidBrush(RGB((m >> 16) & 0xff, (m >> 8) & 0xff, m & 0xff));
    /* the gaps on every side, and what is past the last cells */
    RECT top = {0, 0, client.right, gy}, left = {0, 0, gx, client.bottom};
    RECT right = {gx + w, 0, client.right, client.bottom}, below = {0, gy + hh, client.right, client.bottom};
    if (top.top < top.bottom) FillRect(dc, &top, b);
    if (left.left < left.right) FillRect(dc, &left, b);
    if (right.left < right.right) FillRect(dc, &right, b);
    if (below.top < below.bottom) FillRect(dc, &below, b);
    DeleteObject(b);
    EndPaint(h, &ps);
}

/* On the window's thread: the font drawn at `dpi`, and the window put at
 * (`x`, `y`) holding the cells it held, so that the program keeps its
 * size; a maximized window takes `whole` (the new monitor's) and the
 * cells that fit it. The program is told the size even when it is the
 * same, and draws every cell again at the new cell (Main's `relayout`).
 * Nothing changes while PURITTY_DPI fixes the resolution. */
static void rescale(int dpi, int x, int y, const RECT *whole) {
    if (dpi_forced || dpi <= 0) return;
    EnterCriticalSection(&paint);
    int changed = dpi != dpi_now && pt_zoom(points_now, dpi);
    if (changed) dpi_now = dpi;
    LeaveCriticalSection(&paint);
    if (!changed) return;
    EnterCriticalSection(&queue_lock);
    int cols = win_cols > 0 ? win_cols : open_cols, rows = win_rows > 0 ? win_rows : open_rows;
    cell_w = pt_cw;
    cell_h = pt_ch;
    padx = pad_px(padx_pt, dpi);
    pady = pad_px(pady_pt, dpi);
    int gx = padx, gy = pady;
    place_cells();
    LeaveCriticalSection(&queue_lock);
    /* the program told the new cell before the size (`Rescaled`): the
     * settings window lays its text out by it. Before SetWindowPos, which
     * sends WM_SIZE at once: after it, a maximized window's Resized at the
     * new cell went first (the code review's W15) */
    uint8_t rec[5] = {13, (uint8_t) (pt_cw >> 8), (uint8_t) pt_cw, (uint8_t) (pt_ch >> 8), (uint8_t) pt_ch};
    record(rec, 5);
    if (whole) {
        SetWindowPos(win, NULL, whole->left, whole->top, whole->right - whole->left, whole->bottom - whole->top,
                     SWP_NOZORDER | SWP_NOACTIVATE);
    } else {
        RECT r = {0, 0, cols * pt_cw + 2 * gx, rows * pt_ch + 2 * gy};
        DWORD style = (DWORD) GetWindowLongPtrW(win, GWL_STYLE), ex = (DWORD) GetWindowLongPtrW(win, GWL_EXSTYLE);
        AdjustWindowRectExForDpi(&r, style, FALSE, ex, (UINT) dpi);
        SetWindowPos(win, NULL, x, y, r.right - r.left, r.bottom - r.top, SWP_NOZORDER | SWP_NOACTIVATE);
    }
    RECT cr;
    GetClientRect(win, &cr);
    EnterCriticalSection(&paint);
    int now_cols, now_rows;
    size_in(cr.right - cr.left, cr.bottom - cr.top, 1, &now_cols, &now_rows);
    pt_resize(now_cols, now_rows);
    LeaveCriticalSection(&paint);
    InvalidateRect(win, NULL, FALSE);
}

static void identify_window(HWND h, int on);

static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    switch (m) {
    case WM_PAINT:
        paint_window(h);
        return 0;
    case WM_ERASEBKGND:
        return 1;
    case WM_SIZE:
        /* minimized, the client area is 0x0: not a size for the terminal,
         * which would keep one cell of its screen (docs/windows.md WS31) */
        if (wp == SIZE_MINIMIZED) return 0;
        size_in(LOWORD(lp), HIWORD(lp), 0, NULL, NULL);
        return 0;
    case WM_DPICHANGED: {
        /* moved to a monitor of another scale, or the scale changed: the
         * suggested rectangle's corner, Windows' choice of where the
         * window now is, and the size of the same cells at the new
         * resolution (docs/windows.md WS30) */
        RECT *to = (RECT *) lp;
        rescale((int) LOWORD(wp), to->left, to->top, IsZoomed(h) ? to : NULL);
        return 0;
    }
    case WM_SETFOCUS:
        focus_in(1);
        return 0;
    case WM_KILLFOCUS:
        focus_in(0);
        return 0;
    case WM_SETCURSOR:
        if (LOWORD(lp) == HTCLIENT) {
            set_pointer_shape();
            return TRUE;
        }
        break;
    case WM_APP_POINTER: {
        POINT p;
        RECT r;
        GetCursorPos(&p);
        GetClientRect(h, &r);
        if (WindowFromPoint(p) == h && ScreenToClient(h, &p) && PtInRect(&r, p)) set_pointer_shape();
        return 0;
    }
    case WM_LBUTTONDOWN: case WM_LBUTTONUP:
        button(h, m == WM_LBUTTONDOWN, 1, lp);
        return 0;
    case WM_MBUTTONDOWN: case WM_MBUTTONUP:
        button(h, m == WM_MBUTTONDOWN, 3, lp);
        return 0;
    case WM_RBUTTONDOWN: case WM_RBUTTONUP:
        button(h, m == WM_RBUTTONDOWN, 2, lp);
        return 0;
    case WM_XBUTTONDOWN: case WM_XBUTTONUP:
        button(h, m == WM_XBUTTONDOWN, GET_XBUTTON_WPARAM(wp) == XBUTTON1 ? 8 : 9, lp);
        return TRUE;
    case WM_CAPTURECHANGED:
        /* another window took the pointer with buttons down (a menu, a
         * switcher, a prompt): their releases go to it, so each is told
         * here, where the pointer was last, as X's grab would have
         * delivered it (W3) */
        if ((HWND) lp != h) {
            for (int b = 1; b < 16 && buttons_held; b++)
                if (buttons_held & (1 << b)) {
                    buttons_held &= ~(1 << b);
                    if (last_x != INT32_MIN) pointer_record(1, b, last_x, last_y);
                }
            buttons_held = 0;
        }
        return 0;
    case WM_MOUSEMOVE: {
        int x = GET_X_LPARAM(lp), y = GET_Y_LPARAM(lp);
        int any = (wp & (MK_LBUTTON | MK_MBUTTON | MK_RBUTTON | MK_XBUTTON1 | MK_XBUTTON2)) != 0;
        /* WM_MOUSELEAVE comes once for each time it is asked for */
        if (!leave_asked) {
            TRACKMOUSEEVENT t = {sizeof t, TME_LEAVE, h, 0};
            leave_asked = TrackMouseEvent(&t) != 0;
        }
        /* Windows sends a motion where there was none (a window shown
         * under the pointer, a button pressed) */
        if ((any || all_motion) && (x != last_x || y != last_y)) pointer_record(2, 0, x, y);
        return 0;
    }
    case WM_MOUSELEAVE: {
        /* the pointer gone from the window, for what is drawn under it
         * (docs/claude-code.md CL14); back at the same place it is a
         * motion again */
        leave_asked = 0;
        if (!buttons_held) last_x = last_y = INT32_MIN;
        uint8_t r[1] = {18};
        record(r, 1);
        return 0;
    }
    case WM_MOUSEWHEEL:
        wheel(h, &wheel_v, GET_WHEEL_DELTA_WPARAM(wp), 4, 5, lp);
        return 0;
    case WM_MOUSEHWHEEL:
        wheel(h, &wheel_h, GET_WHEEL_DELTA_WPARAM(wp), 7, 6, lp);
        return 0;
    case WM_IME_SETCONTEXT:
        /* puritty draws the preedit; the IME's candidates are its own */
        lp &= ~(LPARAM) ISC_SHOWUICOMPOSITIONWINDOW;
        break;
    case WM_IME_STARTCOMPOSITION:
        place_ime(h);
        composing = 1;
        return 0;
    case WM_IME_COMPOSITION:
        ime_composition(h, lp);
        return 0;
    case WM_IME_ENDCOMPOSITION:
        ime_done();
        return 0;
    case WM_IME_CHAR:
        return 0;
    case WM_CHAR:
        /* a character posted to the window on its own (a text expander,
         * an on-screen keyboard, a tool that types by WM_CHAR), not one
         * of a key's, which key_message takes from the queue: typed as a
         * VK_PACKET's is; before, it went to DefWindowProc and was lost
         * (the code review's W14) */
        char_typed((WCHAR) wp);
        return 0;
    case WM_UNICHAR:
        /* yes, this window takes WM_UNICHAR; a code point, as UTF-16 */
        if (wp == UNICODE_NOCHAR) return TRUE;
        if (wp >= 0x10000 && wp <= 0x10FFFF) {
            char_typed((WCHAR) (0xD800 + ((wp - 0x10000) >> 10)));
            char_typed((WCHAR) (0xDC00 + ((wp - 0x10000) & 0x3FF)));
        } else if (wp < 0xD800 || (wp >= 0xE000 && wp < 0x10000)) {
            char_typed((WCHAR) wp);
        }
        return 0;
    case WM_CLIPBOARDUPDATE:
        /* another program's clipboard now */
        if (clip_owned && GetClipboardOwner() != h) {
            InterlockedExchange(&clip_owned, 0);
            uint8_t rec[2] = {10, 1};
            record(rec, 2);
        }
        return 0;
    case WM_APP_SPOT:
        spot_x = (int) wp;
        spot_y = (int) lp;
        place_ime(h);
        return 0;
    case WM_APP_MENU: {
        /* the pop-up at the pointer, modal on this thread, which owns the
         * window; its item an event, or nothing when it was let go */
        EnterCriticalSection(&menu_lock);
        HMENU menu = CreatePopupMenu();
        fill_menu(menu, menu_items, 1, 1);
        LeaveCriticalSection(&menu_lock);
        /* at the pointer, as Windows' own context menus open: the
         * numbers Geng was given are from the cells' corner, not the
         * window's (R20), so they put it up and left of it (W4) */
        POINT at;
        if (!GetCursorPos(&at)) {
            at.x = (LONG) (short) LOWORD(lp);
            at.y = (LONG) (short) HIWORD(lp);
            ClientToScreen(h, &at);
        }
        SetForegroundWindow(h);
        UINT cmd = (UINT) TrackPopupMenu(menu, TPM_RETURNCMD | TPM_RIGHTBUTTON, at.x, at.y, 0, h, NULL);
        PostMessageW(h, WM_NULL, 0, 0);
        DestroyMenu(menu);
        if (cmd > 0) chosen(0, (int) cmd - 1);
        return 0;
    }
    case WM_APP_SYSMENU: {
        /* the system menu given back as Windows has it, and the items
         * after a separator; their commands in steps of 16, whose low
         * bits Windows keeps for itself */
        GetSystemMenu(h, TRUE);
        HMENU menu = GetSystemMenu(h, FALSE);
        EnterCriticalSection(&menu_lock);
        if (system_items && *system_items) {
            AppendMenuW(menu, MF_SEPARATOR, 0, NULL);
            fill_menu(menu, system_items, SYSTEM_FIRST, 16);
        }
        LeaveCriticalSection(&menu_lock);
        return 0;
    }
    case WM_SYSCOMMAND: {
        UINT id = (UINT) (wp & 0xFFF0);
        EnterCriticalSection(&menu_lock);
        int count = system_count;
        LeaveCriticalSection(&menu_lock);
        if (id >= SYSTEM_FIRST && id < SYSTEM_FIRST + 16 * (UINT) count) {
            chosen(1, (int) ((id - SYSTEM_FIRST) / 16));
            return 0;
        }
        break;
    }
    case WM_CLOSE: {
        uint8_t rec[1] = {4};
        record(rec, 1);
        return 0;
    }
    case WM_DESTROY: {
        ATOM a = (ATOM) (ULONG_PTR) RemovePropW(h, OPENED_AS);
        if (a) GlobalDeleteAtom(a);
        identify_window(h, 0);
        PostQuitMessage(0);
        return 0;
    }
    }
    return DefWindowProcW(h, m, wp, lp);
}

/* DROPS (docs/sftp.md FT21, FT22)
 *
 * OLE's drag and drop: the window registers an IDropTarget on its own
 * thread, which OleInitialize readies, and Windows calls it there. A drag
 * that holds files on disk (CF_HDROP, as Explorer and a browser's
 * downloads give) is taken as a copy; one that holds only virtual files
 * (FileGroupDescriptorW, a file inside a zip, an Outlook attachment; FT21)
 * is taken too, so that its drop can say it gave no file to send; any
 * other is refused. Each DragOver is recorded (15) as X11's position, the
 * pointer's screen position made the window's; DragLeave is 16. A drop
 * reads CF_HDROP's paths, UTF-16 made UTF-8, a line each ended CRLF, into
 * the drop's buffer under queue_lock (the program's thread takes it with
 * `puritty_win32_dropped`), and records 17 with 0: the whole list, or
 * nothing for virtual files alone. DragOver answers at once, as OLE
 * wants: what the drop will do is decided by the program later. */

#define COBJMACROS
#include <ole2.h>
#include <dwmapi.h>

static uint8_t *dbuf;
static size_t dlen;

static const IID dt_IID_IUnknown = {0x00000000, 0x0000, 0x0000, {0xc0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46}};
static const IID dt_IID_IDropTarget = {0x00000122, 0x0000, 0x0000, {0xc0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46}};

typedef struct {
    IDropTarget target;
    LONG refs;
    int files; /* 1 files on disk, 2 virtual files only, 0 neither */
} DropTarget;

static int drag_holds(IDataObject *d) {
    if (!d) return 0;
    FORMATETC f = {CF_HDROP, NULL, DVASPECT_CONTENT, -1, TYMED_HGLOBAL};
    if (IDataObject_QueryGetData(d, &f) == S_OK) return 1;
    FORMATETC v = {(CLIPFORMAT) RegisterClipboardFormatW(L"FileGroupDescriptorW"), NULL, DVASPECT_CONTENT, -1, TYMED_HGLOBAL};
    return IDataObject_QueryGetData(d, &v) == S_OK ? 2 : 0;
}

static DWORD drag_effect(DropTarget *t, DWORD allowed) {
    return t->files && (allowed & DROPEFFECT_COPY) ? DROPEFFECT_COPY : DROPEFFECT_NONE;
}

static void drag_record(POINTL pt) {
    POINT p = {pt.x, pt.y};
    ScreenToClient(win, &p);
    EnterCriticalSection(&queue_lock);
    int w = win_w, h = win_h, cw = cell_w, ch = cell_h, px = padx, py = pady, x0 = ox, y0 = oy;
    LeaveCriticalSection(&queue_lock);
    int x = p.x - x0, y = p.y - y0;
    w = w - 2 * px > 0 ? w - 2 * px : 0;
    h = h - 2 * py > 0 ? h - 2 * py : 0;
    uint8_t r[13] = {15, (uint8_t) ((uint16_t) x >> 8), (uint8_t) x, (uint8_t) ((uint16_t) y >> 8), (uint8_t) y,
                     (uint8_t) (w >> 8), (uint8_t) w, (uint8_t) (h >> 8), (uint8_t) h,
                     (uint8_t) (cw >> 8), (uint8_t) cw, (uint8_t) (ch >> 8), (uint8_t) ch};
    /* merged with a drag's motion before it, as a pointer's are (W8) */
    record_as(r, sizeof r, 1);
}

static HRESULT STDMETHODCALLTYPE dt_query(IDropTarget *t, REFIID riid, void **out) {
    if (IsEqualIID(riid, &dt_IID_IUnknown) || IsEqualIID(riid, &dt_IID_IDropTarget)) {
        *out = t;
        IDropTarget_AddRef(t);
        return S_OK;
    }
    *out = NULL;
    return E_NOINTERFACE;
}

/* the target is this file's for the window's life, never freed */
static ULONG STDMETHODCALLTYPE dt_addref(IDropTarget *t) { return (ULONG) InterlockedIncrement(&((DropTarget *) t)->refs); }
static ULONG STDMETHODCALLTYPE dt_release(IDropTarget *t) { return (ULONG) InterlockedDecrement(&((DropTarget *) t)->refs); }

static HRESULT STDMETHODCALLTYPE dt_enter(IDropTarget *t, IDataObject *d, DWORD keys, POINTL pt, DWORD *effect) {
    (void) keys;
    DropTarget *dt = (DropTarget *) t;
    dt->files = drag_holds(d);
    *effect = drag_effect(dt, *effect);
    if (dt->files) drag_record(pt);
    return S_OK;
}

static HRESULT STDMETHODCALLTYPE dt_over(IDropTarget *t, DWORD keys, POINTL pt, DWORD *effect) {
    (void) keys;
    DropTarget *dt = (DropTarget *) t;
    *effect = drag_effect(dt, *effect);
    if (dt->files) drag_record(pt);
    return S_OK;
}

static HRESULT STDMETHODCALLTYPE dt_leave(IDropTarget *t) {
    if (((DropTarget *) t)->files) {
        uint8_t r[1] = {16};
        record(r, 1);
    }
    return S_OK;
}

static HRESULT STDMETHODCALLTYPE dt_drop(IDropTarget *t, IDataObject *d, DWORD keys, POINTL pt, DWORD *effect) {
    (void) keys;
    (void) pt;
    DropTarget *dt = (DropTarget *) t;
    *effect = drag_effect(dt, *effect);
    if (!dt->files) return S_OK;
    uint8_t *list = NULL;
    size_t n = 0, cap = 0;
    FORMATETC f = {CF_HDROP, NULL, DVASPECT_CONTENT, -1, TYMED_HGLOBAL};
    STGMEDIUM m;
    if (dt->files == 1 && SUCCEEDED(IDataObject_GetData(d, &f, &m))) {
        HDROP h = (HDROP) GlobalLock(m.hGlobal);
        UINT count = h ? DragQueryFileW(h, 0xFFFFFFFF, NULL, 0) : 0;
        for (UINT i = 0; i < count; i++) {
            UINT units = DragQueryFileW(h, i, NULL, 0);
            WCHAR *w = malloc(((size_t) units + 1) * sizeof(WCHAR));
            if (!w || !DragQueryFileW(h, i, w, units + 1)) {
                free(w);
                continue;
            }
            int bytes = WideCharToMultiByte(CP_UTF8, 0, w, (int) units, NULL, 0, NULL, NULL);
            if (bytes > 0) {
                if (n + (size_t) bytes + 2 > cap) {
                    cap = (n + (size_t) bytes + 2) * 2;
                    list = must(realloc(list, cap));
                }
                WideCharToMultiByte(CP_UTF8, 0, w, (int) units, (char *) list + n, bytes, NULL, NULL);
                n += (size_t) bytes;
                list[n++] = '\r';
                list[n++] = '\n';
            }
            free(w);
        }
        if (h) GlobalUnlock(m.hGlobal);
        ReleaseStgMedium(&m);
    }
    EnterCriticalSection(&queue_lock);
    free(dbuf);
    dbuf = list;
    dlen = n;
    LeaveCriticalSection(&queue_lock);
    uint8_t r[2] = {17, 0};
    record(r, 2);
    return S_OK;
}

static IDropTargetVtbl drop_vtbl = {dt_query, dt_addref, dt_release, dt_enter, dt_over, dt_leave, dt_drop};
static DropTarget drop_target = {{&drop_vtbl}, 1, 0};

/* The drop's list since it was last taken, UTF-8 paths a line each. */
geng_cancel puritty_win32_dropped(geng_wait *wait) {
    EnterCriticalSection(&queue_lock);
    size_t n = dlen;
    geng_bytes *b = geng_alloc_atomic(sizeof *b + n, GENG_HEADER_BYTES(sizeof *b + n));
    b->length = (int64_t) n;
    b->pad = 0;
    b->data = (uint8_t *) (b + 1);
    b->buffer = NULL;
    b->block = NULL;
    if (n) memcpy(b->data, dbuf, n);
    free(dbuf);
    dbuf = NULL;
    dlen = 0;
    LeaveCriticalSection(&queue_lock);
    geng_succeed(wait, geng_slot_P(b));
    return (geng_cancel) {0};
}

/* What the window was started as (docs/windows.md WS43): the exe's icon it
 * shows, by its resource, and its name to the taskbar; no id for puritty
 * itself, which Windows names by its exe's path. */
static int identity_icon = 1;
static wchar_t *identity_id, *identity_name, *identity_args;
static void identify_window(HWND h, int on);

static void *window_thread(void *arg) {
    (void) arg;
    WNDCLASSEXW wc;
    memset(&wc, 0, sizeof wc);
    wc.cbSize = sizeof wc;
    wc.lpfnWndProc = proc;
    wc.hInstance = GetModuleHandleW(NULL);
    wc.lpszClassName = L"puritty";
    wc.hCursor = LoadCursorW(NULL, (LPCWSTR) IDC_IBEAM);
    /* the exe's icon (app/icon), each size taken from the .ico's own
     * picture of it: the large for Alt+Tab, the small for the title bar and
     * the taskbar; Windows' own where the exe has none */
    wc.hIcon = (HICON) LoadImageW(wc.hInstance, MAKEINTRESOURCEW(identity_icon), IMAGE_ICON, GetSystemMetrics(SM_CXICON),
                                  GetSystemMetrics(SM_CYICON), LR_DEFAULTCOLOR);
    wc.hIconSm = (HICON) LoadImageW(wc.hInstance, MAKEINTRESOURCEW(identity_icon), IMAGE_ICON, GetSystemMetrics(SM_CXSMICON),
                                    GetSystemMetrics(SM_CYSMICON), LR_DEFAULTCOLOR);
    if (!wc.hIcon) wc.hIcon = LoadIconW(NULL, (LPCWSTR) IDI_APPLICATION);
    RegisterClassExW(&wc);
    DWORD style = WS_OVERLAPPEDWINDOW, ex = 0;
    RECT r = {0, 0, open_cols * cell_w + 2 * padx, open_rows * cell_h + 2 * pady};
    AdjustWindowRectExForDpi(&r, style, FALSE, ex, (UINT) dpi_now);
    win = CreateWindowExW(ex, L"puritty", title0 ? title0 : L"puritty", style, CW_USEDEFAULT, CW_USEDEFAULT, r.right - r.left,
                          r.bottom - r.top, NULL, NULL, wc.hInstance, NULL);
    /* the title it opened with, as a property a program in it cannot
     * change as it can the title (W10) */
    if (win) SetPropW(win, OPENED_AS, (HANDLE) (ULONG_PTR) GlobalAddAtomW(title0 ? title0 : L"puritty"));
    if (win) identify_window(win, 1);
    if (win) {
        show_title();
        show_elevated();
    }
    /* Windows put it on a monitor, the one it was started from: drawn at
     * that monitor's resolution before it is seen, and before the program
     * is answered the cell */
    if (win) {
        RECT at;
        GetWindowRect(win, &at);
        rescale((int) GetDpiForWindow(win), at.left, at.top, 0);
    }
    SetEvent(made);
    if (!win) {
        geng_post_done(post);
        return NULL;
    }
    ShowWindow(win, start_maximized ? SW_SHOWMAXIMIZED : SW_SHOWNORMAL);
    AddClipboardFormatListener(win);
    /* drops from other programs (FT22), called on this thread */
    int ole = SUCCEEDED(OleInitialize(NULL));
    if (ole) RegisterDragDrop(win, &drop_target.target);
    /* keys go through IMM32's input context, which every window has */
    HIMC c = ImmGetContext(win);
    if (c) {
        ImmReleaseContext(win, c);
        uint8_t rec[1] = {8};
        record(rec, 1);
    }
    MSG msg;
    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        if (msg.hwnd == win &&
            (msg.message == WM_KEYDOWN || msg.message == WM_KEYUP || msg.message == WM_SYSKEYDOWN || msg.message == WM_SYSKEYUP) &&
            key_message(&msg))
            continue;
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    if (ole) {
        RevokeDragDrop(win);
        OleUninitialize();
    }
    geng_post_done(post);
    return NULL;
}

/* On the program's thread, for each post the window thread sent. */
static void ready(void *env, void *message) {
    free(message);
    holder *h = env;
    geng_wait *w = h->pending;
    if (w == NULL) return;
    EnterCriticalSection(&queue_lock);
    int n = evlen;
    LeaveCriticalSection(&queue_lock);
    if (n == 0) return;
    h->pending = NULL;
    geng_succeed(w, geng_slot_I4(1));
}

/* THE ROWS */

static char *string_of(void *bytes) {
    geng_bytes *b = bytes;
    char *s = must(malloc((size_t) b->length + 1));
    memcpy(s, b->data, (size_t) b->length);
    s[b->length] = 0;
    return s;
}

static int write_shot(const char *path);

static void at_exit(void) {
    if (getenv("PURITTY_STATS")) {
        pt_stats("win32");
        /* the copies to the window, WM_PAINT's (docs/windows.md WS26) */
        LARGE_INTEGER f;
        QueryPerformanceFrequency(&f);
        fprintf(stderr, "win32: paints %ld, copy %.2f ms, window %dx%d\n", paints, paint_ticks * 1000.0 / (double) f.QuadPart, pw, ph);
        fprintf(stderr, "win32: draws %ld, in the call %.2f ms (waiting for the paint lock %.2f ms), between calls %.2f ms\n", draws,
                draw_in_ticks * 1000.0 / (double) f.QuadPart, draw_wait_ticks * 1000.0 / (double) f.QuadPart, draw_gap_ticks * 1000.0 / (double) f.QuadPart);
    }
    const char *path = getenv("PURITTY_SHOT");
    if (path && pixels) write_shot(path);
    /* the window kept on the screen a while, its thread still painting,
     * so that a program that draws and ends can be seen and photographed */
    const char *linger = getenv("PURITTY_LINGER");
    if (linger && atoi(linger) > 0 && win) {
        InvalidateRect(win, NULL, FALSE);
        Sleep((DWORD) atoi(linger));
    }
}

/* Opens the window: `c` by `r` cells of the font `font` at `points`,
 * fallback asked in `lang` (V25), the glyphs begun again past `cap` bytes
 * (V37). Answers the cell as `width * 65536 + height`, or -1 no font, -2
 * no window. */
geng_cancel puritty_win32_open(int32_t c, int32_t r, int32_t points, void *font_bytes, void *lang_bytes, int32_t cap,
                               void *title_bytes, int32_t padding_x, int32_t padding_y, geng_wait *wait) {
    padx_pt = padding_x;
    pady_pt = padding_y;
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    InitializeCriticalSection(&paint);
    InitializeCriticalSection(&queue_lock);
    InitializeCriticalSection(&menu_lock);
    const char *forced = getenv("PURITTY_DPI");
    dpi_forced = forced && atoi(forced) > 0;
    int dpi = dpi_forced ? atoi(forced) : (int) GetDpiForSystem();
    pt_verbose = getenv("PURITTY_STATS") != NULL;
    if (pt_verbose) fprintf(stderr, "dpi %d\n", dpi);
    FT_Init_FreeType(&ftlib);
    const char *dirs = getenv("PURITTY_FONT_DIRS");
    if (dirs && *dirs) {
        dirs_mode = 1;
        scan_dirs(dirs);
    }
    const char *list = getenv("PURITTY_FALLBACK");
    fallback_list = copy(list && *list ? list : windows_fallback);
    char *font = string_of(font_bytes), *lang = string_of(lang_bytes);
    int opened = pt_open(font, lang, points, dpi, cap);
    free(font);
    free(lang);
    if (opened != 0) {
        geng_succeed(wait, geng_slot_I4(-1));
        return (geng_cancel) {0};
    }
    cell_w = pt_cw;
    cell_h = pt_ch;
    open_cols = c;
    open_rows = r;
    dpi_now = dpi;
    points_now = points;
    padx = ox = pad_px(padx_pt, dpi);
    pady = oy = pad_px(pady_pt, dpi);
    char *title = string_of(title_bytes);
    title0 = wide(title);
    free(title);
    pt_resize(c, r);
    margin_rgb = pt_default_bg();
    atexit(at_exit);
    /* old, so that the static and the post's environment never see it
     * move; the post keeps it alive, and the image's statics are roots */
    held = geng_alloc_old(sizeof *held, HOLDER_HEADER);
    held->pending = NULL;
    post = geng_post_open(ready, free, held);
    made = CreateEventW(NULL, TRUE, FALSE, NULL);
    if (post == NULL || geng_thread_start(window_thread, NULL) != 0) {
        geng_succeed(wait, geng_slot_I4(-2));
        return (geng_cancel) {0};
    }
    WaitForSingleObject(made, INFINITE);
    geng_succeed(wait, geng_slot_I4(win ? pt_cw * 65536 + pt_ch : -2));
    return (geng_cancel) {0};
}

/* Executes one frame's display list, and invalidates the rows it drew and,
 * when the default background changed, the margins. */
geng_cancel puritty_win32_draw(void *list, geng_wait *wait) {
    geng_bytes *b = list;
    PtFrame frame;
    LARGE_INTEGER t0, t1, t2;
    QueryPerformanceCounter(&t0);
    if (draw_last) draw_gap_ticks += t0.QuadPart - draw_last;
    EnterCriticalSection(&paint);
    QueryPerformanceCounter(&t1);
    draw_wait_ticks += t1.QuadPart - t0.QuadPart;
    pt_frame(b->data, (size_t) b->length, &frame);
    uint32_t bg = pt_default_bg();
    int margins = frame.sized || bg != margin_rgb;
    margin_rgb = bg;
    LeaveCriticalSection(&paint);
    if (margins) InvalidateRect(win, NULL, FALSE);
    else if (frame.last >= frame.first) {
        EnterCriticalSection(&queue_lock);
        int gx = ox, gy = oy;
        LeaveCriticalSection(&queue_lock);
        RECT rows = {gx, gy + frame.first * pt_ch, gx + pt_cols * pt_cw, gy + (frame.last + 1) * pt_ch};
        InvalidateRect(win, &rows, FALSE);
    }
    int inklen;
    const uint8_t *ink = pt_ink(&inklen);
    geng_bytes *a = geng_alloc_atomic(sizeof *a + (size_t) inklen + 1, GENG_HEADER_BYTES(sizeof *a + (size_t) inklen + 1));
    a->length = inklen + 1;
    a->pad = 0;
    a->data = (uint8_t *) (a + 1);
    a->buffer = NULL;
    a->block = NULL;
    a->data[0] = IsWindow(win) ? 0 : 1;
    if (inklen) memcpy(a->data + 1, ink, (size_t) inklen);
    QueryPerformanceCounter(&t2);
    draws++;
    draw_in_ticks += t2.QuadPart - t0.QuadPart;
    draw_last = t2.QuadPart;
    geng_succeed(wait, geng_slot_P(a));
    return (geng_cancel) {0};
}

/* The window as a PPM: its client area, the bitmap and the margins past
 * it in the default background, as WM_PAINT shows them. Answers 0, or -1. */
static int write_shot(const char *path) {
    RECT client = {0, 0, 0, 0};
    if (win) GetClientRect(win, &client);
    /* the cells where paint_window puts them, at (ox, oy), the rest
     * the margin's color, as the window shows them */
    EnterCriticalSection(&queue_lock);
    int gx = ox, gy = oy;
    LeaveCriticalSection(&queue_lock);
    EnterCriticalSection(&paint);
    int w = client.right > 0 ? client.right : pw, h = client.bottom > 0 ? client.bottom : ph;
    FILE *o = fopen(path, "wb");
    if (!o) {
        LeaveCriticalSection(&paint);
        return -1;
    }
    fprintf(o, "P6\n%d %d\n255\n", w, h);
    uint8_t *line = malloc((size_t) w * 3);
    for (int y = 0; y < h; y++) {
        for (int x = 0; x < w; x++) {
            int cx = x - gx, cy = y - gy;
            uint32_t p = cx >= 0 && cy >= 0 && cx < pw && cy < ph ? pixels[(size_t) cy * pw + cx] : margin_rgb;
            line[x * 3] = (uint8_t) (p >> 16);
            line[x * 3 + 1] = (uint8_t) (p >> 8);
            line[x * 3 + 2] = (uint8_t) p;
        }
        fwrite(line, 1, (size_t) w * 3, o);
    }
    free(line);
    LeaveCriticalSection(&paint);
    fclose(o);
    return 0;
}

/* Maximized (docs/window-state.md WP8): `want` -1 asks, 0 or 1 sets;
 * before the window is open, how it will be shown. Answers the state, 1
 * for maximized. ShowWindowAsync, since the window's thread owns it. */
geng_cancel puritty_win32_maximized(int32_t want, geng_wait *wait) {
    int now;
    if (win == NULL) {
        if (want >= 0) start_maximized = want;
        now = start_maximized;
    } else if (want >= 0) {
        ShowWindowAsync(win, want ? SW_MAXIMIZE : SW_RESTORE);
        now = want;
    } else {
        now = IsZoomed(win) ? 1 : 0;
    }
    geng_succeed(wait, geng_slot_I4(now));
    return (geng_cancel) {0};
}

/* A sound's WAV file at a volume below 100 (SN12): a copy whose samples
 * are scaled by the percent squared, so that 50 sounds about half as loud,
 * made again when the volume changes. PlaySound reads the memory while it
 * plays, so a copy is rewritten only after PlaySound(NULL) has stopped
 * whatever plays. NULL when there is no memory for it. */
static unsigned char *quiet_wav[PURITTY_SOUND_COUNT];
static int quiet_volume[PURITTY_SOUND_COUNT];

static const unsigned char *wav_at(int id, int volume) {
    const unsigned char *w = puritty_sounds[id].wav;
    size_t size = puritty_sounds[id].size;
    if (volume >= 100) return w;
    if (quiet_wav[id] != NULL && quiet_volume[id] == volume) return quiet_wav[id];
    if (quiet_wav[id] == NULL) {
        quiet_wav[id] = malloc(size);
        if (quiet_wav[id] == NULL) return NULL;
    } else {
        PlaySoundA(NULL, NULL, 0);
    }
    unsigned char *q = quiet_wav[id];
    memcpy(q, w, size);
    quiet_volume[id] = volume;
    const int32_t gain = volume * volume; /* of 10000 */
    size_t at = 12;
    while (at + 8 <= size) {
        size_t chunk = (size_t) w[at + 4] | (size_t) w[at + 5] << 8 | (size_t) w[at + 6] << 16 | (size_t) w[at + 7] << 24;
        if (memcmp(w + at, "data", 4) == 0) {
            size_t length = chunk <= size - at - 8 ? chunk : size - at - 8;
            unsigned char *d = q + at + 8;
            for (size_t i = 0; i + 1 < length; i += 2) {
                int16_t v = (int16_t) (d[i] | d[i + 1] << 8);
                int16_t s = (int16_t) ((int32_t) v * gain / 10000);
                d[i] = (unsigned char) (s & 0xFF);
                d[i + 1] = (unsigned char) ((s >> 8) & 0xFF);
            }
            break;
        }
        at += 8 + chunk + (chunk & 1);
    }
    return q;
}

/* A sound (docs/sounds.md SN6): -1 Windows' own bell (`MessageBeep`,
 * `system`), else one of puritty's WAV files, played from memory without
 * waiting, at a volume from 0 to 100 (SN12; Windows' own bell takes only
 * 0, which rings nothing). PlaySound plays one sound at a time: a key's
 * replaces what plays; a bell asked for while a sound plays is dropped
 * (SND_NOSTOP), since bells come in floods. At volume 0 nothing plays,
 * and the answer is 1, the silence asked for. */
geng_cancel puritty_win32_sound(int32_t id, int32_t volume, geng_wait *wait) {
    int taken = 0;
    if (volume <= 0) {
        taken = 1;
    } else if (id < 0) {
        taken = MessageBeep(MB_OK) != 0;
    } else if (id < PURITTY_SOUND_COUNT) {
        DWORD flags = SND_MEMORY | SND_ASYNC | SND_NODEFAULT | (id >= PURITTY_SOUND_FIRST_BELL ? SND_NOSTOP : 0);
        const unsigned char *wav = wav_at(id, volume > 100 ? 100 : volume);
        taken = wav != NULL && PlaySoundA((LPCSTR) wav, NULL, flags) != 0;
    }
    geng_succeed(wait, geng_slot_I4(taken));
    return (geng_cancel) {0};
}

geng_cancel puritty_win32_shot(void *path_bytes, geng_wait *wait) {
    char *path = string_of(path_bytes);
    int r = write_shot(path);
    free(path);
    geng_succeed(wait, geng_slot_I4(r));
    return (geng_cancel) {0};
}

static geng_task *stop(void *env) {
    holder *h = env;
    h->pending = NULL;
    return NULL;
}

/* Answers 1 once records are there, or -1 once the window is gone. */
geng_cancel puritty_win32_events(geng_wait *wait) {
    EnterCriticalSection(&queue_lock);
    int n = evlen;
    LeaveCriticalSection(&queue_lock);
    if (n > 0 || !IsWindow(win)) {
        geng_succeed(wait, geng_slot_I4(n > 0 ? 1 : -1));
        return (geng_cancel) {0};
    }
    held->pending = wait;
    geng_write_barrier(held, &held->pending, wait);
    return (geng_cancel) {stop, held};
}

geng_cancel puritty_win32_take(geng_wait *wait) {
    EnterCriticalSection(&queue_lock);
    int n = evlen;
    geng_bytes *b = geng_alloc_atomic(sizeof *b + (size_t) n, GENG_HEADER_BYTES(sizeof *b + (size_t) n));
    b->length = n;
    b->pad = 0;
    b->data = (uint8_t *) (b + 1);
    b->buffer = NULL;
    b->block = NULL;
    if (n) memcpy(b->data, evbuf, (size_t) n);
    evlen = 0;
    last_motion = -1;
    LeaveCriticalSection(&queue_lock);
    geng_succeed(wait, geng_slot_P(b));
    return (geng_cancel) {0};
}

/* The window fitted to a new cell: the cells that now fit it reported as a
 * new size. */
static void refit(void) {
    /* under paint, as rescale's is: pt_resize fills the bitmap the window
     * thread may be replacing (W7); the size the window has kept, not read
     * and written back */
    EnterCriticalSection(&paint);
    EnterCriticalSection(&queue_lock);
    cell_w = pt_cw;
    cell_h = pt_ch;
    place_cells();
    LeaveCriticalSection(&queue_lock);
    int cols, rows;
    report_cells(1, &cols, &rows);
    pt_resize(cols, rows);
    LeaveCriticalSection(&paint);
    InvalidateRect(win, NULL, FALSE);
}

/* The window sized to hold cols by rows cells (docs/settings-gui.md SG11):
 * the frame Windows draws around them added for the window's style and
 * resolution, where it is; a maximized window is left as it is. WM_SIZE
 * then reports the new size, as a resize by the user does. */
geng_cancel puritty_win32_resize(int32_t cols, int32_t rows, geng_wait *wait) {
    if (win && !IsZoomed(win)) {
        EnterCriticalSection(&queue_lock);
        int gx = padx, gy = pady;
        LeaveCriticalSection(&queue_lock);
        RECT r = {0, 0, cols * cell_w + 2 * gx, rows * cell_h + 2 * gy};
        DWORD style = (DWORD) GetWindowLongPtrW(win, GWL_STYLE), ex = (DWORD) GetWindowLongPtrW(win, GWL_EXSTYLE);
        EnterCriticalSection(&paint);
        UINT dpi = (UINT) dpi_now;
        LeaveCriticalSection(&paint);
        AdjustWindowRectExForDpi(&r, style, FALSE, ex, dpi);
        SetWindowPos(win, NULL, 0, 0, r.right - r.left, r.bottom - r.top, SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE);
    }
    geng_succeed(wait, geng_slot_I4(0));
    return (geng_cancel) {0};
}

/* The gaps around the cells set again, in points (R20, R21): the window
 * kept at its size in pixels, so the cells that now fit it are reported
 * as a new size, and the whole window drawn again at the new corner. */
geng_cancel puritty_win32_padding(int32_t points_x, int32_t points_y, geng_wait *wait) {
    EnterCriticalSection(&paint);
    int dpi = dpi_now;
    LeaveCriticalSection(&paint);
    EnterCriticalSection(&queue_lock);
    padx_pt = points_x;
    pady_pt = points_y;
    int px = pad_px(points_x, dpi), py = pad_px(points_y, dpi), changed = px != padx || py != pady;
    padx = px;
    pady = py;
    LeaveCriticalSection(&queue_lock);
    if (changed && win) refit();
    geng_succeed(wait, geng_slot_I4(0));
    return (geng_cancel) {0};
}

geng_cancel puritty_win32_zoom(int32_t points, geng_wait *wait) {
    EnterCriticalSection(&paint);
    int changed = pt_zoom(points, dpi_now);
    if (changed) points_now = points;
    LeaveCriticalSection(&paint);
    if (changed) refit();
    geng_succeed(wait, geng_slot_I4(pt_cw * 65536 + pt_ch));
    return (geng_cancel) {0};
}

/* Another font, fallback language, size or glyph cache (docs/settings.md
 * ST4): answers the new cell, or -1 with the font kept when there is no
 * such font. */
geng_cancel puritty_win32_setfont(int32_t points, void *font_bytes, void *lang_bytes, int32_t cap, geng_wait *wait) {
    char *font = string_of(font_bytes), *lang = string_of(lang_bytes);
    EnterCriticalSection(&paint);
    int done = pt_refont(font, lang, points, dpi_now, cap);
    if (done == 0) points_now = points < 4 ? 4 : points > 200 ? 200 : points;
    LeaveCriticalSection(&paint);
    free(font);
    free(lang);
    if (done == 0) refit();
    geng_succeed(wait, geng_slot_I4(done == 0 ? pt_cw * 65536 + pt_ch : -1));
    return (geng_cancel) {0};
}

typedef struct {
    ATOM want;
    HWND found;
} Opened;

static BOOL CALLBACK opened_as(HWND h, LPARAM lp) {
    Opened *o = (Opened *) lp;
    wchar_t cls[16];
    if (GetClassNameW(h, cls, 16) && wcscmp(cls, L"puritty") == 0 && (ATOM) (ULONG_PTR) GetPropW(h, OPENED_AS) == o->want) {
        o->found = h;
        return FALSE;
    }
    return TRUE;
}

/* RAISING ANOTHER WINDOW (docs/settings.md ST8): puritty's window opened
 * titled `name`, restored if it is minimized and brought to the
 * foreground, which Windows allows a process the foreground one started.
 * Answers 1 when one was found. By the title it opened with, not the one
 * it has: a terminal's title is the program's to set, and one set to the
 * settings window's was raised in its place, so that the settings window
 * could not be opened (the code review's W10). */
geng_cancel puritty_win32_raise(void *name_bytes, geng_wait *wait) {
    char *name = string_of(name_bytes);
    wchar_t *w = wide(name);
    free(name);
    Opened o = {GlobalFindAtomW(w), NULL};
    if (o.want) EnumWindows(opened_as, (LPARAM) &o);
    HWND h = o.found;
    free(w);
    if (h != NULL) {
        if (IsIconic(h)) ShowWindow(h, SW_RESTORE);
        SetForegroundWindow(h);
    }
    geng_succeed(wait, geng_slot_I4(h != NULL));
    return (geng_cancel) {0};
}

/* RUN AS ADMINISTRATOR (docs/windows.md WS47): what goes before the title,
 * a line, and after it a line for each prefix the console may have put
 * there itself, taken off a title first; the title without it, and the title bar's color, 0x00RRGGBB, or -1 for
 * Windows' own. Written on the program's thread; read on the window's only
 * while `open` waits for it. */
static wchar_t *elevated_prefix, *title_now;
static int32_t elevated_rgb = -1;

static int elevated(void) {
    static int known = -1;
    if (known < 0) {
        HANDLE token;
        TOKEN_ELEVATION e = {0};
        DWORD n;
        known = 0;
        if (OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &token)) {
            known = GetTokenInformation(token, TokenElevation, &e, sizeof e, &n) && e.TokenIsElevated;
            CloseHandle(token);
        }
    }
    return known;
}

static void show_title(void) {
    const wchar_t *t = title_now ? title_now : title0 ? title0 : L"puritty";
    if (elevated_prefix == NULL) {
        SetWindowTextW(win, t);
        return;
    }
    size_t own = wcscspn(elevated_prefix, L"\n");
    for (const wchar_t *p = elevated_prefix + own; *p;) {
        size_t n = wcscspn(++p, L"\n");
        if (n && wcsncmp(t, p, n) == 0) {
            t += n;
            break;
        }
        p += n;
    }
    wchar_t *w = must(malloc((own + wcslen(t) + 1) * sizeof *w));
    memcpy(w, elevated_prefix, own * sizeof *w);
    wcscpy(w + own, t);
    SetWindowTextW(win, w);
    free(w);
}

/* Windows 11's attributes, by number since an older SDK has no names for
 * them; Windows 10 refuses them, and shows the title's prefix alone. The
 * title's text is black or white, whichever has the higher contrast. */
static void show_elevated(void) {
    enum { BORDER = 34, CAPTION = 35, TEXT = 36 };
    COLORREF bar = 0xFFFFFFFF, text = 0xFFFFFFFF; /* DWMWA_COLOR_DEFAULT */
    if (elevated_rgb >= 0) {
        int r = elevated_rgb >> 16 & 255, g = elevated_rgb >> 8 & 255, b = elevated_rgb & 255;
        bar = RGB(r, g, b);
        /* relative luminance, with 2 for sRGB's exponent: 0.18 is where
         * black and white contrast alike */
        text = 2126 * r * r + 7152 * g * g + 722 * b * b > 1800 * 255 * 255 ? RGB(0, 0, 0) : RGB(255, 255, 255);
    }
    DwmSetWindowAttribute(win, BORDER, &bar, sizeof bar);
    DwmSetWindowAttribute(win, CAPTION, &bar, sizeof bar);
    DwmSetWindowAttribute(win, TEXT, &text, sizeof text);
}

/* The mark an elevated program's window carries, `rgb` -1 for none; the
 * prefix's lines as elevated_prefix has them. */
geng_cancel puritty_win32_elevated(int32_t rgb, void *prefix, geng_wait *wait) {
    if (elevated()) {
        free(elevated_prefix);
        elevated_prefix = NULL;
        if (rgb >= 0) {
            char *p = string_of(prefix);
            elevated_prefix = wide(p);
            free(p);
        }
        elevated_rgb = rgb;
        if (win) {
            show_title();
            show_elevated();
        }
    }
    geng_succeed(wait, geng_slot_I4(0));
    return (geng_cancel) {0};
}

geng_cancel puritty_win32_title(void *text, geng_wait *wait) {
    char *t = string_of(text);
    free(title_now);
    title_now = wide(t);
    free(t);
    show_title();
    geng_succeed(wait, geng_slot_I4(0));
    return (geng_cancel) {0};
}

/* The pointer over the window, a shape of set_pointer_shape's; the
 * window's thread sets it at once when the pointer is over the window. */
geng_cancel puritty_win32_pointer(int32_t arrow, geng_wait *wait) {
    if (arrow != pointer_arrow) {
        InterlockedExchange(&pointer_arrow, arrow);
        if (win) PostMessageW(win, WM_APP_POINTER, 0, 0);
    }
    geng_succeed(wait, geng_slot_I4(0));
    return (geng_cancel) {0};
}

geng_cancel puritty_win32_motion(int32_t all, geng_wait *wait) {
    InterlockedExchange(&all_motion, all != 0);
    geng_succeed(wait, geng_slot_I4(0));
    return (geng_cancel) {0};
}

/* Where the IME's windows belong (WS6): a cell, sent to the window's
 * thread, which owns the input context, when it moves. */
geng_cancel puritty_win32_spot(int32_t x, int32_t y, geng_wait *wait) {
    static int32_t sx = -1, sy = -1;
    if (win && (x != sx || y != sy)) {
        sx = x;
        sy = y;
        PostMessageW(win, WM_APP_SPOT, (WPARAM) x, (LPARAM) y);
    }
    geng_succeed(wait, geng_slot_I4(0));
    return (geng_cancel) {0};
}

/* THE SELECTIONS (WS8, V53)
 *
 * The clipboard is Windows': a copy owns it with the text as UTF-16, its
 * lines ended CRLF as Windows' programs end them, and a paste reads it,
 * CRLF made LF as Linux's text is. PRIMARY is puritty's own (V53): a
 * selection made is kept here, and a paste of PRIMARY answers it; no other
 * program takes it, so it is never lost. A paste is answered at once, but
 * as X11's is: a `Pasted` record (11), and `puritty_win32_pasted` takes the
 * text, so the application does not know which. Losing the clipboard to
 * another program is record 10, as X11's SelectionClear. */

static char *primary;
static size_t primary_len;
static uint8_t *pbuf;
static size_t plen;

static int open_clipboard(void) {
    for (int i = 0; i < 20; i++) {
        if (OpenClipboard(win)) return 1;
        Sleep(5);
    }
    return 0;
}

/* The clipboard owned with this text: 0, or 1 when another program held
 * it open for 100 ms, 2 when memory ran out or the text is past what
 * Windows' conversions take; before, nothing said either, and a failed
 * allocation was written through (the code review's W11). */
static int own_clipboard(const uint8_t *text, size_t n) {
    /* LF as CRLF, then UTF-16; its length an int for the conversion */
    if (n > (size_t) (INT_MAX - 1) / 2) return 2;
    char *crlf = malloc(n * 2 + 1);
    if (!crlf) return 2;
    size_t k = 0;
    for (size_t i = 0; i < n; i++) {
        if (text[i] == '\n' && (i == 0 || text[i - 1] != '\r')) crlf[k++] = '\r';
        crlf[k++] = (char) text[i];
    }
    crlf[k] = 0;
    int units = MultiByteToWideChar(CP_UTF8, 0, crlf, (int) k + 1, NULL, 0);
    HGLOBAL g = GlobalAlloc(GMEM_MOVEABLE, (size_t) (units > 0 ? units : 1) * sizeof(WCHAR));
    if (g) {
        WCHAR *w = GlobalLock(g);
        if (!w) {
            GlobalFree(g);
            g = NULL;
        } else {
            if (units <= 0 || !MultiByteToWideChar(CP_UTF8, 0, crlf, (int) k + 1, w, units)) w[0] = 0;
            GlobalUnlock(g);
        }
    }
    free(crlf);
    if (!g) return 2;
    if (!open_clipboard()) {
        GlobalFree(g);
        return 1;
    }
    InterlockedExchange(&clip_owned, 1);
    EmptyClipboard();
    int failed = 0;
    if (!SetClipboardData(CF_UNICODETEXT, g)) {
        GlobalFree(g);
        failed = 2;
    }
    CloseClipboard();
    return failed;
}

/* The clipboard's text as UTF-8, CRLF made LF, into the paste's buffer. */
static void read_clipboard(void) {
    plen = 0;
    if (!IsClipboardFormatAvailable(CF_UNICODETEXT) || !open_clipboard()) return;
    HANDLE h = GetClipboardData(CF_UNICODETEXT);
    const WCHAR *w = h ? GlobalLock(h) : NULL;
    if (w) {
        size_t units = GlobalSize(h) / sizeof(WCHAR), n = 0;
        while (n < units && w[n]) n++;
        /* past an int of UTF-16 (4 GB) the conversion cannot take it: an
         * empty paste, as is one that memory cannot hold (W11) */
        int bytes = n && n <= (size_t) INT_MAX ? WideCharToMultiByte(CP_UTF8, 0, w, (int) n, NULL, 0, NULL, NULL) : 0;
        free(pbuf);
        pbuf = malloc((size_t) (bytes > 0 ? bytes : 0) + 1);
        if (!pbuf) bytes = 0;
        if (bytes > 0) WideCharToMultiByte(CP_UTF8, 0, w, (int) n, (char *) pbuf, bytes, NULL, NULL);
        for (int i = 0; i < bytes; i++)
            if (!(pbuf[i] == '\r' && i + 1 < bytes && pbuf[i + 1] == '\n')) pbuf[plen++] = pbuf[i];
        GlobalUnlock(h);
    }
    CloseClipboard();
}

/* The window owns PRIMARY (0) or the clipboard (1) with this text. */
geng_cancel puritty_win32_select(int32_t which, void *text, geng_wait *wait) {
    geng_bytes *t = text;
    int said = 0;
    if (which == 0) {
        free(primary);
        primary = malloc((size_t) t->length + 1);
        if (primary) {
            memcpy(primary, t->data, (size_t) t->length);
            primary_len = (size_t) t->length;
        } else {
            primary_len = 0;
            said = 2;
        }
    } else if (which == 1 && win) {
        said = own_clipboard(t->data, (size_t) t->length);
    }
    /* 0, or why not (own_clipboard's) */
    geng_succeed(wait, geng_slot_I4(said));
    return (geng_cancel) {0};
}

/* A paste of PRIMARY (0) or the clipboard (1): its text is read now, and
 * a `Pasted` record says it is there. Always 1: none is ever under way. */
geng_cancel puritty_win32_paste(int32_t which, geng_wait *wait) {
    if (which == 0) {
        free(pbuf);
        pbuf = malloc(primary_len + 1);
        if (pbuf && primary_len) memcpy(pbuf, primary, primary_len);
        plen = pbuf ? primary_len : 0;
    } else {
        read_clipboard();
    }
    uint8_t r[2] = {11, 0};
    record(r, 2);
    geng_succeed(wait, geng_slot_I4(1));
    return (geng_cancel) {0};
}

/* The paste's text since it was last taken, UTF-8. */
geng_cancel puritty_win32_pasted(geng_wait *wait) {
    geng_bytes *b = geng_alloc_atomic(sizeof *b + plen, GENG_HEADER_BYTES(sizeof *b + plen));
    b->length = (int64_t) plen;
    b->pad = 0;
    b->data = (uint8_t *) (b + 1);
    b->buffer = NULL;
    b->block = NULL;
    if (plen) memcpy(b->data, pbuf, plen);
    plen = 0;
    geng_succeed(wait, geng_slot_P(b));
    return (geng_cancel) {0};
}

/* DRIVES */

/* The type of the drive a path begins with, as GetDriveTypeW gives it
 * (2 removable, 3 fixed, 4 a network drive, 5 optical, 6 a RAM disk; 0
 * and 1 none), or -1 for a path that does not begin with a drive letter
 * and a separator. Only the letter's root is asked, so nothing of the
 * path is opened (code review VI11). */
geng_cancel puritty_win32_drive_type(void *path_bytes, geng_wait *wait) {
    char *path = string_of(path_bytes);
    int32_t t = -1;
    if (((path[0] >= 'A' && path[0] <= 'Z') || (path[0] >= 'a' && path[0] <= 'z')) && path[1] == ':' &&
        (path[2] == '\\' || path[2] == '/')) {
        wchar_t root[4] = {(wchar_t) path[0], L':', L'\\', 0};
        t = (int32_t) GetDriveTypeW(root);
    }
    free(path);
    geng_succeed(wait, geng_slot_I4(t));
    return (geng_cancel) {0};
}

/* THE LOCALE */

/* The user's first language as Windows names it (`ko`, `en-US`,
 * `zh-Hant-TW`), UTF-8 (WS21): the head of the language list Settings
 * keeps (Time & language, Language & region), which packaged programs
 * follow; else the regional format's; empty when Windows gives neither. */
geng_cancel puritty_win32_language(geng_wait *wait) {
    wchar_t list[1024], name[LOCALE_NAME_MAX_LENGTH];
    DWORD size = sizeof list - sizeof *list;
    const wchar_t *first = NULL;
    if (RegGetValueW(HKEY_CURRENT_USER, L"Control Panel\\International\\User Profile", L"Languages",
                     RRF_RT_REG_MULTI_SZ, NULL, list, &size) == ERROR_SUCCESS && list[0]) {
        list[sizeof list / sizeof *list - 1] = 0;
        first = list;
    } else if (GetUserDefaultLocaleName(name, LOCALE_NAME_MAX_LENGTH) > 0)
        first = name;
    char utf8[4 * LOCALE_NAME_MAX_LENGTH];
    int n = 0;
    if (first) {
        n = WideCharToMultiByte(CP_UTF8, 0, first, -1, utf8, (int) sizeof utf8, NULL, NULL);
        n = n > 0 ? n - 1 : 0;
    }
    geng_bytes *b = geng_alloc_atomic(sizeof *b + (size_t) n, GENG_HEADER_BYTES(sizeof *b + (size_t) n));
    b->length = n;
    b->pad = 0;
    b->data = (uint8_t *) (b + 1);
    b->buffer = NULL;
    b->block = NULL;
    if (n) memcpy(b->data, utf8, (size_t) n);
    geng_succeed(wait, geng_slot_P(b));
    return (geng_cancel) {0};
}

/* MENUS: the items handed over as UTF-8 lines and shown by the window's
 * thread (docs/settings.md ST26). */
static wchar_t *menu_text(void *items_bytes, int *count) {
    char *items = string_of(items_bytes);
    wchar_t *w = wide(items);
    free(items);
    int n = 1;
    for (wchar_t *p = w; *p; p++)
        if (*p == L'\n') n++;
    *count = *w ? n : 0;
    return w;
}

geng_cancel puritty_win32_menu(void *items_bytes, int32_t x, int32_t y, geng_wait *wait) {
    int count;
    wchar_t *w = menu_text(items_bytes, &count);
    EnterCriticalSection(&menu_lock);
    free(menu_items);
    menu_items = w;
    LeaveCriticalSection(&menu_lock);
    PostMessageW(win, WM_APP_MENU, 0, MAKELPARAM((WORD) (short) x, (WORD) (short) y));
    geng_succeed(wait, geng_slot_I4(1));
    return (geng_cancel) {0};
}

geng_cancel puritty_win32_system_menu(void *items_bytes, geng_wait *wait) {
    int count;
    wchar_t *w = menu_text(items_bytes, &count);
    EnterCriticalSection(&menu_lock);
    free(system_items);
    system_items = w;
    system_count = count;
    LeaveCriticalSection(&menu_lock);
    PostMessageW(win, WM_APP_SYSMENU, 0, 0);
    geng_succeed(wait, geng_slot_I4(0));
    return (geng_cancel) {0};
}


/* A WARNING ONLY THE PLATFORM DRAWS (puritty docs/ssh-client.md SC28) */

/* Windows' own message box over the window, so that nothing a server
 * prints can pass for it: Yes, No and Cancel, Cancel the default. Answers
 * 1 for Yes, 2 for No, 3 for Cancel or the box closed. It is modal, and
 * waits on this thread for the answer. */
geng_cancel puritty_win32_warning(void *title_bytes, void *text_bytes, geng_wait *wait) {
    char *title = string_of(title_bytes);
    char *text = string_of(text_bytes);
    wchar_t *wtitle = wide(title);
    wchar_t *wtext = wide(text);
    free(title);
    free(text);
    int got = MessageBoxW(win, wtext, wtitle, MB_YESNOCANCEL | MB_ICONWARNING | MB_DEFBUTTON3 | MB_SETFOREGROUND);
    free(wtitle);
    free(wtext);
    geng_succeed(wait, geng_slot_I4(got == IDYES ? 1 : got == IDNO ? 2 : 3));
    return (geng_cancel) {0};
}

/* THE TASKBAR'S JUMP LIST (puritty docs/settings-gui.md SG19) */

#define COBJMACROS
#include <objbase.h>
#include <shobjidl.h>
#include <propsys.h>

/* The interfaces' and classes' ids, written here as Windows' SDK has them,
 * so that no import library need carry them */
static const GUID jl_CLSID_DestinationList = {0x77f10cf0, 0x3db5, 0x4966, {0xb5, 0x20, 0xb7, 0xc5, 0x4f, 0xd3, 0x5e, 0xd6}};
static const GUID jl_IID_ICustomDestinationList = {0x6332debf, 0x87b5, 0x4670, {0x90, 0xc0, 0x5e, 0x57, 0xb4, 0x08, 0xa4, 0x9e}};
static const GUID jl_CLSID_EnumerableObjectCollection = {0x2d3468c1, 0x36a7, 0x43b6, {0xac, 0x24, 0xd3, 0xf0, 0x2f, 0xd9, 0x60, 0x7a}};
static const GUID jl_IID_IObjectCollection = {0x5632b1a4, 0xe38a, 0x400a, {0x92, 0x8a, 0xd4, 0xcd, 0x63, 0x23, 0x02, 0x95}};
static const GUID jl_IID_IObjectArray = {0x92ca9dcd, 0x5622, 0x4bba, {0xa8, 0x05, 0x5e, 0x9f, 0x54, 0x1b, 0xd8, 0xc9}};
static const GUID jl_CLSID_ShellLink = {0x00021401, 0x0000, 0x0000, {0xc0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46}};
static const GUID jl_IID_IShellLinkW = {0x000214f9, 0x0000, 0x0000, {0xc0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46}};
static const GUID jl_IID_IPropertyStore = {0x886d8eeb, 0x8cf2, 0x4446, {0x8d, 0x02, 0xcd, 0xba, 0x1d, 0xbd, 0xcf, 0x99}};
/* PKEY_Title: the name the jump list shows for a link */
static const PROPERTYKEY jl_title = {{0xf29f85e0, 0x4ff9, 0x1068, {0xab, 0x91, 0x08, 0x00, 0x2b, 0x27, 0xb3, 0xd9}}, 2};

/* THE WINDOW'S NAME TO THE TASKBAR (docs/windows.md WS43) */

/* System.AppUserModel's: what a button pinned from the window starts, its
 * icon and its name, and the id that groups windows and shortcuts */
#define AUM {0x9f4c2855, 0x9f79, 0x4b39, {0xa8, 0xd0, 0xe1, 0xd4, 0x2d, 0xe1, 0xd5, 0xf3}}
static const PROPERTYKEY aum_command = {AUM, 2}, aum_icon = {AUM, 3}, aum_name = {AUM, 4}, aum_id = {AUM, 5};

/* The window's properties set, or taken away before it goes, as Windows
 * asks; nothing for a window with no id of its own. */
static void identify_window(HWND h, int on) {
    IPropertyStore *store = NULL;
    if (!identity_id || FAILED(SHGetPropertyStoreForWindow(h, &jl_IID_IPropertyStore, (void **) &store))) return;
    wchar_t exe[MAX_PATH], command[MAX_PATH + 64], icon[MAX_PATH + 16];
    GetModuleFileNameW(NULL, exe, MAX_PATH);
    _snwprintf(command, MAX_PATH + 63, L"\"%ls\" %ls", exe, identity_args);
    command[MAX_PATH + 63] = 0;
    /* a negative number is a resource's own, not its place */
    _snwprintf(icon, MAX_PATH + 15, L"%ls,-%d", exe, identity_icon);
    icon[MAX_PATH + 15] = 0;
    const PROPERTYKEY *keys[] = {&aum_command, &aum_icon, &aum_name, &aum_id};
    wchar_t *values[] = {command, icon, identity_name, identity_id};
    for (int i = 0; i < 4; i++) {
        PROPVARIANT v;
        memset(&v, 0, sizeof v);
        if (on) {
            v.vt = VT_LPWSTR;
            v.pwszVal = values[i];
        }
        IPropertyStore_SetValue(store, keys[i], &v);
    }
    IPropertyStore_Commit(store);
    IPropertyStore_Release(store);
}

/* Before the window opens: its icon's resource, and UTF-8 lines, its id,
 * name and arguments. */
geng_cancel puritty_win32_identify(int32_t icon, void *lines, geng_wait *wait) {
    int count;
    wchar_t *w = menu_text(lines, &count);
    wchar_t *name = wcschr(w, L'\n');
    wchar_t *args = name ? wcschr(name + 1, L'\n') : NULL;
    if (args && !win) {
        *name++ = 0;
        *args++ = 0;
        identity_icon = icon;
        identity_id = w; /* kept for the program's life */
        identity_name = name;
        identity_args = args;
        SetCurrentProcessExplicitAppUserModelID(w);
    } else free(w);
    geng_succeed(wait, geng_slot_I4(0));
    return (geng_cancel) {0};
}

/* Whether the user took a link with these arguments off the list, which
 * Windows will not have put back (AppendCategory refuses the whole
 * category) */
static int jl_removed(IObjectArray *removed, const wchar_t *args) {
    UINT n = 0;
    if (!removed || FAILED(IObjectArray_GetCount(removed, &n))) return 0;
    for (UINT i = 0; i < n; i++) {
        IShellLinkW *link = NULL;
        if (FAILED(IObjectArray_GetAt(removed, i, &jl_IID_IShellLinkW, (void **) &link))) continue;
        wchar_t had[1024];
        int same = SUCCEEDED(IShellLinkW_GetArguments(link, had, 1024)) && wcscmp(had, args) == 0;
        IShellLinkW_Release(link);
        if (same) return 1;
    }
    return 0;
}

/* The jump list made anew: a category of these links, each puritty itself
 * with its arguments. The bytes are UTF-8 lines: the category's name, then
 * a link a line, its title, a tab, its command line. The answer is 0, or
 * the HRESULT of the step that failed (E_ACCESSDENIED, 0x80070005, when
 * Windows is set not to show recently opened items). */
geng_cancel puritty_win32_jump_list(void *items_bytes, geng_wait *wait) {
    int count;
    wchar_t *w = menu_text(items_bytes, &count);
    HRESULT init = CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    ICustomDestinationList *list = NULL;
    IObjectCollection *links = NULL;
    IObjectArray *removed = NULL, *array = NULL;
    UINT slots = 0;
    wchar_t exe[MAX_PATH];
    GetModuleFileNameW(NULL, exe, MAX_PATH);
    HRESULT hr = CoCreateInstance(&jl_CLSID_DestinationList, NULL, CLSCTX_INPROC_SERVER, &jl_IID_ICustomDestinationList, (void **) &list);
    /* the list of the button this window is under (WS43) */
    if (SUCCEEDED(hr) && identity_id) hr = ICustomDestinationList_SetAppID(list, identity_id);
    if (SUCCEEDED(hr)) hr = ICustomDestinationList_BeginList(list, &slots, &jl_IID_IObjectArray, (void **) &removed);
    if (SUCCEEDED(hr)) hr = CoCreateInstance(&jl_CLSID_EnumerableObjectCollection, NULL, CLSCTX_INPROC_SERVER, &jl_IID_IObjectCollection, (void **) &links);
    wchar_t *category = w;
    wchar_t *line = wcschr(w, L'\n');
    if (line) *line++ = 0;
    int added = 0;
    while (SUCCEEDED(hr) && line && *line) {
        wchar_t *next = wcschr(line, L'\n');
        if (next) *next++ = 0;
        wchar_t *args = wcschr(line, L'\t');
        if (args) {
            *args++ = 0;
            IShellLinkW *link = NULL;
            if (!jl_removed(removed, args) && SUCCEEDED(CoCreateInstance(&jl_CLSID_ShellLink, NULL, CLSCTX_INPROC_SERVER, &jl_IID_IShellLinkW, (void **) &link))) {
                IShellLinkW_SetPath(link, exe);
                IShellLinkW_SetArguments(link, args);
                /* a connection each: the exe's ssh icon, its second */
                IShellLinkW_SetIconLocation(link, exe, 1);
                IShellLinkW_SetDescription(link, line);
                IPropertyStore *store = NULL;
                if (SUCCEEDED(IShellLinkW_QueryInterface(link, &jl_IID_IPropertyStore, (void **) &store))) {
                    PROPVARIANT title;
                    memset(&title, 0, sizeof title);
                    title.vt = VT_LPWSTR;
                    title.pwszVal = line;
                    IPropertyStore_SetValue(store, &jl_title, &title);
                    IPropertyStore_Commit(store);
                    IPropertyStore_Release(store);
                }
                if (SUCCEEDED(IObjectCollection_AddObject(links, (IUnknown *) link))) added++;
                IShellLinkW_Release(link);
            }
        }
        line = next;
    }
    if (SUCCEEDED(hr) && added > 0) {
        hr = IObjectCollection_QueryInterface(links, &jl_IID_IObjectArray, (void **) &array);
        if (SUCCEEDED(hr)) hr = ICustomDestinationList_AppendCategory(list, category, array);
    }
    if (SUCCEEDED(hr)) hr = ICustomDestinationList_CommitList(list);
    else if (list) ICustomDestinationList_AbortList(list);
    if (array) IObjectArray_Release(array);
    if (links) IObjectCollection_Release(links);
    if (removed) IObjectArray_Release(removed);
    if (list) ICustomDestinationList_Release(list);
    if (SUCCEEDED(init)) CoUninitialize();
    free(w);
    geng_succeed(wait, geng_slot_I4(SUCCEEDED(hr) ? 0 : (int32_t) hr));
    return (geng_cancel) {0};
}

/* PAGEANT'S PIPE (puritty docs/ssh-client.md SC19) */

#define SECURITY_WIN32
#include <dpapi.h>
#include <security.h>

/* What Pageant's pipe is named from (PuTTY's agent_named_pipe_name and
 * capi_obfuscate_string): the user's name, the principal's before its @ or
 * else the logon name; then 0 and "Pageant" with its NUL, padded with
 * zeros to CryptProtectMemory's block and protected by it across processes,
 * whose SHA-256 the Geng side takes. The answer is the name's length as a
 * byte, the name, then the protected bytes. */
geng_cancel puritty_win32_pageantParts(geng_wait *wait) {
    char user[512];
    ULONG n = sizeof user;
    int got = GetUserNameExA(NameUserPrincipal, user, &n);
    if (got) {
        char *at = strchr(user, '@');
        if (at) *at = 0;
    } else {
        DWORD m = sizeof user;
        got = GetUserNameA(user, &m);
    }
    if (!got) user[0] = 0;
    size_t ulen = strlen(user);
    if (ulen > 255) ulen = 255;
    unsigned char data[CRYPTPROTECTMEMORY_BLOCK_SIZE];
    memset(data, 0, sizeof data);
    memcpy(data, "Pageant", 8);
    CryptProtectMemory(data, sizeof data, CRYPTPROTECTMEMORY_CROSS_PROCESS);
    size_t total = 1 + ulen + sizeof data;
    geng_bytes *b = geng_alloc_atomic(sizeof *b + total, GENG_HEADER_BYTES(sizeof *b + total));
    b->length = (int32_t) total;
    b->pad = 0;
    b->data = (uint8_t *) (b + 1);
    b->buffer = NULL;
    b->block = NULL;
    b->data[0] = (uint8_t) ulen;
    memcpy(b->data + 1, user, ulen);
    memcpy(b->data + 1 + ulen, data, sizeof data);
    geng_succeed(wait, geng_slot_P(b));
    return (geng_cancel) {0};
}

/* PUTTY'S SAVED SESSIONS
 *
 * Each session under HKCU\Software\SimonTatham\PuTTY\Sessions as text
 * (docs/settings-gui.md SG21): a `[name]` line, then a `Key=Value` line a
 * value, UTF-8. The key's name is PuTTY's %-escape of the session's name
 * in the machine's ANSI code page (windows/utils/escape_registry_key.c),
 * so it is unescaped and read in that code page here; a string value is read as
 * UTF-16, a DWORD as PuTTY's int. A line end or control character in a
 * name or value becomes a space, so the text stays one line a value.
 * Nothing when PuTTY has saved no session. */

typedef struct { char *s; size_t n, cap; } Text;

static void text_put(Text *t, const char *s, size_t n) {
    if (t->n + n + 1 > t->cap) {
        t->cap = (t->n + n + 1) * 2;
        t->s = realloc(t->s, t->cap);
    }
    memcpy(t->s + t->n, s, n);
    t->n += n;
}

static void text_line_part(Text *t, const char *s) {
    for (; *s; s++) {
        char c = (unsigned char) *s < 0x20 ? ' ' : *s;
        text_put(t, &c, 1);
    }
}

/* A text as the answer's bytes, and let go. */
static geng_cancel text_answer(Text *t, geng_wait *wait) {
    int n = (int) t->n;
    geng_bytes *b = geng_alloc_atomic(sizeof *b + (size_t) n, GENG_HEADER_BYTES(sizeof *b + (size_t) n));
    b->length = n;
    b->pad = 0;
    b->data = (uint8_t *) (b + 1);
    b->buffer = NULL;
    b->block = NULL;
    if (n) memcpy(b->data, t->s, (size_t) n);
    free(t->s);
    geng_succeed(wait, geng_slot_P(b));
    return (geng_cancel) {0};
}

static int hex_value(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
}

/* The machine's ANSI code page, as PuTTY's process has it. Not CP_ACP:
 * Geng's manifest makes this process's UTF-8 (activeCodePage), so a
 * name PuTTY wrote in CP949 or 1252 would not decode. The registry's
 * value is the machine's, and says 65001 where Windows' "Use Unicode
 * UTF-8" option is on; else the system locale's. */
static UINT machine_code_page(void) {
    wchar_t acp[16];
    DWORD size = sizeof acp;
    if (RegGetValueW(HKEY_LOCAL_MACHINE, L"SYSTEM\\CurrentControlSet\\Control\\Nls\\CodePage", L"ACP",
                     RRF_RT_REG_SZ, NULL, acp, &size) == ERROR_SUCCESS) {
        UINT n = (UINT) wcstoul(acp, NULL, 10);
        if (n) return n;
    }
    UINT locale = 0;
    if (GetLocaleInfoEx(LOCALE_NAME_SYSTEM_DEFAULT, LOCALE_IDEFAULTANSICODEPAGE | LOCALE_RETURN_NUMBER,
                        (LPWSTR) &locale, sizeof locale / sizeof(wchar_t)) && locale)
        return locale;
    return CP_ACP;
}

static char *putty_session_name(const wchar_t *key) {
    size_t n = wcslen(key);
    char *bytes = must(malloc(n + 1));
    size_t k = 0;
    for (size_t i = 0; i < n; i++) {
        if (key[i] == L'%' && i + 2 < n && key[i + 1] < 0x80 && key[i + 2] < 0x80
            && hex_value((char) key[i + 1]) >= 0 && hex_value((char) key[i + 2]) >= 0) {
            bytes[k++] = (char) (hex_value((char) key[i + 1]) * 16 + hex_value((char) key[i + 2]));
            i += 2;
        } else
            bytes[k++] = (char) key[i];
    }
    bytes[k] = 0;
    UINT page = machine_code_page();
    int w = MultiByteToWideChar(page, 0, bytes, -1, NULL, 0);
    wchar_t *wide = malloc(sizeof *wide * (size_t) (w > 0 ? w : 1));
    if (w <= 0 || !MultiByteToWideChar(page, 0, bytes, -1, wide, w)) wide[0] = 0;
    free(bytes);
    char *utf8 = narrow(wide);
    free(wide);
    return utf8;
}

geng_cancel puritty_win32_puttySessions(geng_wait *wait) {
    Text t = {0};
    HKEY sessions;
    if (RegOpenKeyExW(HKEY_CURRENT_USER, L"Software\\SimonTatham\\PuTTY\\Sessions", 0, KEY_READ, &sessions) == ERROR_SUCCESS) {
        for (DWORD i = 0;; i++) {
            wchar_t name[512];
            DWORD nn = 512;
            LONG r = RegEnumKeyExW(sessions, i, name, &nn, NULL, NULL, NULL, NULL);
            if (r == ERROR_NO_MORE_ITEMS) break;
            if (r != ERROR_SUCCESS) continue;
            HKEY session;
            if (RegOpenKeyExW(sessions, name, 0, KEY_READ, &session) != ERROR_SUCCESS) continue;
            char *shown = putty_session_name(name);
            text_put(&t, "[", 1);
            text_line_part(&t, shown);
            text_put(&t, "]\n", 2);
            free(shown);
            for (DWORD j = 0;; j++) {
                wchar_t value[256];
                DWORD vn = 256, type, size = 0;
                LONG q = RegEnumValueW(session, j, value, &vn, NULL, &type, NULL, &size);
                if (q == ERROR_NO_MORE_ITEMS) break;
                if (q != ERROR_SUCCESS && q != ERROR_MORE_DATA) continue;
                BYTE *data = malloc(size + sizeof(wchar_t));
                DWORD got = size;
                vn = 256;
                if (RegEnumValueW(session, j, value, &vn, NULL, &type, data, &got) != ERROR_SUCCESS) {
                    free(data);
                    continue;
                }
                char *key = narrow(value);
                if (type == REG_SZ || type == REG_EXPAND_SZ) {
                    ((wchar_t *) data)[got / sizeof(wchar_t)] = 0;
                    char *v = narrow((wchar_t *) data);
                    text_line_part(&t, key);
                    text_put(&t, "=", 1);
                    text_line_part(&t, v);
                    text_put(&t, "\n", 1);
                    free(v);
                } else if (type == REG_DWORD && got == sizeof(DWORD)) {
                    char v[16];
                    snprintf(v, sizeof v, "%d", (int) *(DWORD *) data);
                    text_line_part(&t, key);
                    text_put(&t, "=", 1);
                    text_line_part(&t, v);
                    text_put(&t, "\n", 1);
                }
                free(key);
                free(data);
            }
            RegCloseKey(session);
        }
        RegCloseKey(sessions);
    }
    return text_answer(&t, wait);
}

/* THE SHELLS (docs/windows.md WS46) */

/* A shell's line: its name, then the words of its command. */
static void shell_line(Text *t, const char *name, const wchar_t *program, const char *arg, const wchar_t *value) {
    text_line_part(t, name);
    text_put(t, "\t", 1);
    char *p = narrow(program);
    text_line_part(t, p);
    free(p);
    if (arg) {
        char *v = narrow(value);
        text_put(t, "\t", 1);
        text_line_part(t, arg);
        text_put(t, "\t", 1);
        text_line_part(t, v);
        free(v);
    }
    text_put(t, "\n", 1);
}

/* Whether a file is in a folder an environment variable names. By its
 * attributes, which an app from the Store has and opening it has not. */
static int file_under(const wchar_t *variable, const wchar_t *rest) {
    wchar_t path[MAX_PATH * 2];
    DWORD n = GetEnvironmentVariableW(variable, path, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return 0;
    wcsncpy(path + n, rest, MAX_PATH * 2 - n - 1);
    path[MAX_PATH * 2 - 1] = 0;
    DWORD a = GetFileAttributesW(path);
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

geng_cancel puritty_win32_shells(geng_wait *wait) {
    Text t = {0};
    if (file_under(L"ProgramFiles", L"\\PowerShell\\7\\pwsh.exe") || file_under(L"LOCALAPPDATA", L"\\Microsoft\\WindowsApps\\pwsh.exe"))
        shell_line(&t, "PowerShell 7", L"pwsh.exe", NULL, NULL);
    if (file_under(L"SystemRoot", L"\\System32\\WindowsPowerShell\\v1.0\\powershell.exe"))
        shell_line(&t, "Windows PowerShell", L"powershell.exe", NULL, NULL);
    if (file_under(L"SystemRoot", L"\\System32\\cmd.exe")) shell_line(&t, "Command Prompt", L"cmd.exe", NULL, NULL);
    HKEY lxss;
    if (RegOpenKeyExW(HKEY_CURRENT_USER, L"Software\\Microsoft\\Windows\\CurrentVersion\\Lxss", 0, KEY_READ, &lxss) == ERROR_SUCCESS) {
        for (DWORD i = 0;; i++) {
            wchar_t id[128], name[256];
            DWORD n = 128, size = sizeof name, state = 0, ss = sizeof state;
            LONG r = RegEnumKeyExW(lxss, i, id, &n, NULL, NULL, NULL, NULL);
            if (r == ERROR_NO_MORE_ITEMS) break;
            if (r != ERROR_SUCCESS) continue;
            if (RegGetValueW(lxss, id, L"DistributionName", RRF_RT_REG_SZ, NULL, name, &size) != ERROR_SUCCESS) continue;
            /* 1 is installed: others are being installed or removed */
            if (RegGetValueW(lxss, id, L"State", RRF_RT_REG_DWORD, NULL, &state, &ss) == ERROR_SUCCESS && state != 1) continue;
            /* Docker's own, which have no shell for a user */
            if (wcsncmp(name, L"docker-desktop", 14) == 0) continue;
            char *distribution = narrow(name);
            char label[1200];
            snprintf(label, sizeof label, "%s (WSL)", distribution);
            free(distribution);
            shell_line(&t, label, L"wsl.exe", "-d", name);
        }
        RegCloseKey(lxss);
    }
    /* Git for Windows says where it is, for every user or for this one */
    HKEY roots[] = {HKEY_LOCAL_MACHINE, HKEY_CURRENT_USER};
    for (int i = 0; i < 2; i++) {
        wchar_t bash[MAX_PATH * 2];
        DWORD size = MAX_PATH * sizeof(wchar_t);
        if (RegGetValueW(roots[i], L"SOFTWARE\\GitForWindows", L"InstallPath", RRF_RT_REG_SZ, NULL, bash, &size) != ERROR_SUCCESS) continue;
        wcscat(bash, L"\\bin\\bash.exe");
        if (GetFileAttributesW(bash) == INVALID_FILE_ATTRIBUTES) continue;
        text_put(&t, "Git Bash\t", 9);
        char *b = narrow(bash);
        text_line_part(&t, b);
        free(b);
        text_put(&t, "\t-i\t-l\n", 7);
        break;
    }
    return text_answer(&t, wait);
}

/* SAVED PASSWORDS
 *
 * Windows' Credential Manager (docs/saved-secrets.md PW7, PW8): a generic
 * credential by its target, kept on this machine
 * (CRED_PERSIST_LOCAL_MACHINE), its secret the bytes given, a user name
 * beside it. Measured on beelink1 (PW3): a secret of up to 2560 bytes, and
 * no call works from an ssh logon (ERROR_NO_SUCH_LOGON_SESSION). */

static geng_bytes *bytes_from(const void *data, size_t n) {
    geng_bytes *b = geng_alloc_atomic(sizeof *b + n, GENG_HEADER_BYTES(sizeof *b + n));
    b->length = (int32_t) n;
    b->pad = 0;
    b->data = (uint8_t *) (b + 1);
    b->buffer = NULL;
    b->block = NULL;
    if (n) memcpy(b->data, data, n);
    return b;
}

/* The secret: 1 and its bytes when there is one, 0 and the error's code
 * (as text) when there is none or it cannot be read. */
geng_cancel puritty_win32_credRead(void *target_bytes, geng_wait *wait) {
    char *target = string_of(target_bytes);
    wchar_t *wtarget = wide(target);
    free(target);
    PCREDENTIALW cred = NULL;
    geng_bytes *b;
    if (CredReadW(wtarget, CRED_TYPE_GENERIC, 0, &cred)) {
        size_t n = cred->CredentialBlobSize;
        uint8_t *out = malloc(n + 1);
        if (out) {
            out[0] = 1;
            if (n) memcpy(out + 1, cred->CredentialBlob, n);
            b = bytes_from(out, n + 1);
            SecureZeroMemory(out, n + 1);
            free(out);
        } else {
            char why[] = {0, '8'};  /* ERROR_NOT_ENOUGH_MEMORY */
            b = bytes_from(why, sizeof why);
        }
        /* Windows' copy wiped too before it is freed (W16) */
        if (n) SecureZeroMemory(cred->CredentialBlob, n);
        CredFree(cred);
    } else {
        char why[16];
        int k = snprintf(why + 1, sizeof why - 1, "%lu", (unsigned long) GetLastError());
        why[0] = 0;
        b = bytes_from(why, (size_t) k + 1);
    }
    free(wtarget);
    geng_succeed(wait, geng_slot_P(b));
    return (geng_cancel) {0};
}

/* The secret written: empty when it was, else the error's code as text. */
geng_cancel puritty_win32_credWrite(void *target_bytes, void *user_bytes, void *secret_bytes, geng_wait *wait) {
    char *target = string_of(target_bytes), *user = string_of(user_bytes);
    wchar_t *wtarget = wide(target), *wuser = wide(user);
    free(target);
    free(user);
    geng_bytes *secret = secret_bytes;
    CREDENTIALW cred;
    memset(&cred, 0, sizeof cred);
    cred.Type = CRED_TYPE_GENERIC;
    cred.TargetName = wtarget;
    cred.UserName = wuser;
    cred.Persist = CRED_PERSIST_LOCAL_MACHINE;
    cred.CredentialBlobSize = (DWORD) secret->length;
    cred.CredentialBlob = secret->data;
    geng_bytes *b;
    if (CredWriteW(&cred, 0)) {
        b = bytes_from("", 0);
    } else {
        char why[16];
        int k = snprintf(why, sizeof why, "%lu", (unsigned long) GetLastError());
        b = bytes_from(why, (size_t) k);
    }
    free(wtarget);
    free(wuser);
    geng_succeed(wait, geng_slot_P(b));
    return (geng_cancel) {0};
}

/* The secret removed: 1 when it was, 0 when there was none or it could
 * not be. */
geng_cancel puritty_win32_credDelete(void *target_bytes, geng_wait *wait) {
    char *target = string_of(target_bytes);
    wchar_t *wtarget = wide(target);
    free(target);
    int ok = CredDeleteW(wtarget, CRED_TYPE_GENERIC, 0) ? 1 : 0;
    free(wtarget);
    geng_succeed(wait, geng_slot_I4(ok));
    return (geng_cancel) {0};
}

/* ATTENTION (puritty docs/claude-code.md CL7): the taskbar button
 * flashes until the window comes to the front (FLASHW_TIMERNOFG), or
 * stops. */
geng_cancel puritty_win32_attention(int32_t on, geng_wait *wait) {
    FLASHWINFO f;
    memset(&f, 0, sizeof f);
    f.cbSize = sizeof f;
    f.hwnd = win;
    f.dwFlags = on ? (FLASHW_TRAY | FLASHW_TIMERNOFG) : FLASHW_STOP;
    f.uCount = 0;
    f.dwTimeout = 0;
    FlashWindowEx(&f);
    geng_succeed(wait, geng_slot_I4(0));
    return (geng_cancel) {0};
}

/* DESKTOP NOTIFICATIONS (puritty docs/claude-code.md CL8)
 *
 * A notification a program asked for (OSC 9, 777, 99), shown as the
 * shell's balloon from an icon of puritty's in the notification area,
 * which Windows 10 and 11 show as a toast: the icon added with the first,
 * changed for each next, and taken away when puritty ends. */

static int notify_icon;

static void notify_icon_gone(void) {
    if (notify_icon) {
        NOTIFYICONDATAW n;
        memset(&n, 0, sizeof n);
        n.cbSize = sizeof n;
        n.hWnd = win;
        n.uID = 1;
        Shell_NotifyIconW(NIM_DELETE, &n);
        notify_icon = 0;
    }
}

geng_cancel puritty_win32_notify(void *title_bytes, void *body_bytes, geng_wait *wait) {
    char *title = string_of(title_bytes), *body = string_of(body_bytes);
    wchar_t *wt = wide(title), *wb = wide(body);
    free(title);
    free(body);
    NOTIFYICONDATAW n;
    memset(&n, 0, sizeof n);
    n.cbSize = sizeof n;
    n.hWnd = win;
    n.uID = 1;
    n.uFlags = NIF_ICON | NIF_TIP | NIF_INFO;
    n.hIcon = (HICON) GetClassLongPtrW(win, GCLP_HICONSM);
    if (!n.hIcon) n.hIcon = LoadIconW(NULL, (LPCWSTR) IDI_APPLICATION);
    wcsncpy(n.szTip, L"puritty", sizeof n.szTip / sizeof *n.szTip - 1);
    wcsncpy(n.szInfoTitle, wt, sizeof n.szInfoTitle / sizeof *n.szInfoTitle - 1);
    wcsncpy(n.szInfo, wb[0] ? wb : L" ", sizeof n.szInfo / sizeof *n.szInfo - 1);
    n.dwInfoFlags = NIIF_INFO | NIIF_RESPECT_QUIET_TIME;
    BOOL shown = notify_icon && Shell_NotifyIconW(NIM_MODIFY, &n);
    /* the icon added, or added again: when Explorer restarts the icon goes
     * with it and NIM_MODIFY fails from then on, which stopped every
     * notification for the rest of the process (the code review's W9) */
    if (!shown) {
        shown = Shell_NotifyIconW(NIM_ADD, &n);
        if (shown) {
            static int removed_at_exit;
            notify_icon = 1;
            if (!removed_at_exit) atexit(notify_icon_gone);
            removed_at_exit = 1;
        }
    }
    free(wt);
    free(wb);
    geng_succeed(wait, geng_slot_I4(shown ? 1 : 0));
    return (geng_cancel) {0};
}

/* A LINK OPENED (puritty docs/claude-code.md CL9): the shell's "open" of a
 * URI the app has already found safe to open; 1 when the shell took it
 * (ShellExecuteW answers more than 32). */
geng_cancel puritty_win32_openLink(void *uri_bytes, geng_wait *wait) {
    char *uri = string_of(uri_bytes);
    wchar_t *w = wide(uri);
    free(uri);
    HINSTANCE r = ShellExecuteW(NULL, L"open", w, NULL, NULL, SW_SHOWNORMAL);
    free(w);
    geng_succeed(wait, geng_slot_I4((INT_PTR) r > 32 ? 1 : 0));
    return (geng_cancel) {0};
}

/* AN IMAGE PASTE (puritty docs/sftp.md FT13)
 *
 * A paste of the clipboard asks for its text when it has any, as before,
 * and otherwise for its image as PNG, into the paste's buffer, told by
 * record 14 as a paste's text is by 11. Windows' Snipping Tool puts a PNG on the
 * clipboard (its registered "PNG" format), which is taken as it is; the
 * Print Screen keys leave only a bitmap (CF_DIB, CF_DIBV5 and CF_BITMAP,
 * measured in FT11), which the Windows Imaging Component encodes, while
 * the clipboard is open, since the bitmap is the clipboard's. No image is
 * an empty last record. */

#include <wincodec.h>

static const GUID im_CLSID_WICImagingFactory = {0xcacaf262, 0x9370, 0x4615, {0xa1, 0x3b, 0x9f, 0x55, 0x39, 0xda, 0x4c, 0x0a}};
static const GUID im_IID_IWICImagingFactory = {0xec5ec8a9, 0xc395, 0x4314, {0x9c, 0x77, 0x54, 0xd7, 0xa9, 0x35, 0xff, 0x70}};
static const GUID im_ContainerFormatPng = {0x1b7cfaf4, 0x713f, 0x473c, {0xbb, 0xcd, 0x61, 0x37, 0x42, 0x5f, 0xae, 0xaf}};

static void take_bytes(const void *d, size_t n) {
    free(pbuf);
    pbuf = malloc(n ? n : 1);
    if (pbuf && n) memcpy(pbuf, d, n);
    plen = pbuf ? n : 0;
}

/* The bitmap encoded as PNG into the paste's buffer; nothing on a failure. */
static void encode_png(HBITMAP bitmap) {
    IWICImagingFactory *factory = NULL;
    IWICBitmap *source = NULL;
    IWICBitmapEncoder *encoder = NULL;
    IWICBitmapFrameEncode *frame = NULL;
    IPropertyBag2 *options = NULL;
    IStream *stream = NULL;
    HRESULT hr = CoCreateInstance(&im_CLSID_WICImagingFactory, NULL, CLSCTX_INPROC_SERVER, &im_IID_IWICImagingFactory, (void **) &factory);
    if (SUCCEEDED(hr)) hr = IWICImagingFactory_CreateBitmapFromHBITMAP(factory, bitmap, NULL, WICBitmapIgnoreAlpha, &source);
    if (SUCCEEDED(hr)) hr = CreateStreamOnHGlobal(NULL, TRUE, &stream);
    if (SUCCEEDED(hr)) hr = IWICImagingFactory_CreateEncoder(factory, &im_ContainerFormatPng, NULL, &encoder);
    if (SUCCEEDED(hr)) hr = IWICBitmapEncoder_Initialize(encoder, stream, WICBitmapEncoderNoCache);
    if (SUCCEEDED(hr)) hr = IWICBitmapEncoder_CreateNewFrame(encoder, &frame, &options);
    if (SUCCEEDED(hr)) hr = IWICBitmapFrameEncode_Initialize(frame, options);
    if (SUCCEEDED(hr)) hr = IWICBitmapFrameEncode_WriteSource(frame, (IWICBitmapSource *) source, NULL);
    if (SUCCEEDED(hr)) hr = IWICBitmapFrameEncode_Commit(frame);
    if (SUCCEEDED(hr)) hr = IWICBitmapEncoder_Commit(encoder);
    HGLOBAL g = NULL;
    STATSTG stat;
    if (SUCCEEDED(hr)) hr = IStream_Stat(stream, &stat, STATFLAG_NONAME);
    if (SUCCEEDED(hr)) hr = GetHGlobalFromStream(stream, &g);
    if (SUCCEEDED(hr) && g) {
        void *d = GlobalLock(g);
        if (d) take_bytes(d, (size_t) stat.cbSize.QuadPart);
        GlobalUnlock(g);
    }
    if (options) IPropertyBag2_Release(options);
    if (frame) IWICBitmapFrameEncode_Release(frame);
    if (encoder) IWICBitmapEncoder_Release(encoder);
    if (stream) IStream_Release(stream);
    if (source) IWICBitmap_Release(source);
    if (factory) IWICImagingFactory_Release(factory);
}

static void read_clipboard_image(void) {
    plen = 0;
    static UINT png;
    if (!png) png = RegisterClipboardFormatW(L"PNG");
    int has_png = png && IsClipboardFormatAvailable(png);
    if (!has_png && !IsClipboardFormatAvailable(CF_BITMAP)) return;
    if (!open_clipboard()) return;
    if (has_png) {
        HANDLE h = GetClipboardData(png);
        const void *d = h ? GlobalLock(h) : NULL;
        if (d) take_bytes(d, png_length(d, GlobalSize(h)));
        if (d) GlobalUnlock(h);
    } else {
        /* paired, as the jump list's is (W12) */
        HRESULT init = CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
        HBITMAP b = GetClipboardData(CF_BITMAP);
        if (b) encode_png(b);
        if (SUCCEEDED(init)) CoUninitialize();
    }
    CloseClipboard();
}

/* A paste of the clipboard that may be a picture: its text when it holds
 * any (record 11), else its picture (record 14), else nothing (an empty
 * record 11). Read now; always 1, none is ever under way. */
geng_cancel puritty_win32_pasteOrImage(geng_wait *wait) {
    uint8_t r[2] = {11, 0};
    if (IsClipboardFormatAvailable(CF_UNICODETEXT)) {
        read_clipboard();
    } else {
        read_clipboard_image();
        if (plen) r[0] = 14;
    }
    record(r, 2);
    geng_succeed(wait, geng_slot_I4(1));
    return (geng_cancel) {0};
}

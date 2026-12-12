# Drawing with the GPU: what it would take (survey, 2026-12-05)

Gilbert, 2026-12-01: after the time zones and SFTP, GPU drawing, starting
with a survey. The roadmap promises "GPU drawing for local use, with OpenGL
ES; the X11 renderer stays for remote X11 and machines with no GPU", and
`geng-plan.md`'s phase 5 says the same: EGL and GLES 3, the same display
list, partial redraw, chosen at run time, its failure visible and never
fatal. On Windows, WS26 measured a 4K screen and answered "no GPU renderer"
(2026-11-10).

This survey measures what drawing costs now, what a GLES 3 renderer would
cost in its place, and what building one takes. It found a defect on the
way that has nothing to do with the GPU (GP4).

**Where it was measured.** gmktec7: Linux Mint 22.3, Cinnamon on Xorg,
an AMD Radeon 780M (radeonsi, Mesa 25.2.8), two 3840×2160 screens at
192 dpi. nene has a GPU too, but this account has no seat there and is not
in the `render` group, so EGL there gets llvmpipe only. puritty was the
build in gmktec7's `~/puritty-test` of 2026-12-05 01:28, in one window of
224×58 cells (3808×2146 pixels, DejaVu Sans Mono), the most one 4K screen
holds at that size. The programs are in `probes/gpu/`. The monitors were
off (DPMS) throughout, so vsync's pacing was not measured, only what each
frame costs.

## GP1 · What GPU drawing would replace

The drawing is already split at the right place. `packages/text`
(`puritty_text.c`) decodes a frame's display list, chooses faces, shapes
with HarfBuzz, rasterizes with FreeType and measures ink, for both
platforms. It draws through eleven calls that a platform gives it
(`include/puritty_text.h`): `pt_fill`, `pt_fill_rects`, `pt_glyph_add`,
`pt_glyphs_reset`, `pt_glyphs_draw`, `pt_picture_add`, `pt_picture_draw`,
`pt_picture_draw_part`, `pt_picture_free`, `pt_target` and `pt_scroll`.
X11 gives them as about 150 lines of XRender (`puritty_x11.c` 379–525),
Windows as GDI into a bitmap.

A GPU renderer is a third implementation of those eleven calls, plus the
three places in `puritty_x11.c` that copy the retained pixmap to the
window (a frame in `puritty_x11_draw`, an expose, a full redraw) and the
screenshot, which reads the window back. The display list, `Vt.View`, the text package and all of the
Geng code stay as they are.

The target stays retained: everything is drawn into a texture the size of
the cells, as the pixmap is now, and only the rows a frame touched change.
That sidesteps the partial-redraw problem synthesis §6.3 plans around
(a swap chain's back buffer holding a frame from two swaps ago): the window
is redrawn from the texture, which always holds the whole screen.

**The X server already draws with the GPU here.** gmktec7's Xorg runs
amdgpu with glamor ("glamor X acceleration enabled on AMD Radeon 780M",
`/var/log/Xorg.0.log`), so the XRender requests puritty sends are executed
on the GPU by the X server. Xwayland uses glamor too. What a client-side
renderer removes on Linux is the X protocol and the server's work per
request, not CPU pixel drawing.

## GP2 · What drawing costs today, at 4K

`probes/gpu/run.sh` runs a workload in one puritty window on gmktec7's
display, with `X11_STATS` (the renderer's own times), Xorg's CPU from
`/proc`, and the GPU's busy share sampled from sysfs every 100 ms.
`blastx N PACE` writes N whole screens of colored text, one every PACE ms
so that each is drawn; with `DENSE` each cell is an upper half block in
true colors of its own, as timg's or chafa's pictures are.

**Per frame drawn**, as the difference between a short and a long run
(so start-up drops out):

| workload | puritty CPU | its renderer (wall) | of it, shaping | Xorg CPU |
|---|---|---|---|---|
| text, a color per row (`blastx` 60 vs 300 screens) | 5.4 ms | 1.37 ms | 0.43 ms | 1.44 ms |
| a color per cell (`DENSE blastx` 30 vs 150) | 10.7 ms | 13.6 ms | 0 | 17.8 ms |

The renderer's time can exceed puritty's CPU because it is wall time: when
the X server falls behind, the flush waits.

- **Ordinary text:** drawing is about 2.8 ms of a frame's 6.8 ms of CPU
  across both processes. The other 4 ms are puritty's terminal (the parser,
  the screen, `Vt.View`), which no renderer changes.
- **A color per cell** is where XRender is the limit. Each stretch of one
  color is a request, so a screen of 13,000 cells in different colors is
  some 26,000 fills, and the X server spends 18 ms on them. 150 screens
  written 20 ms apart took 6.9 s: about **22 screens a second** at 4K.
  Where text is drawn as pictures (timg, chafa, a ratatui demo, btop's
  graphs), a 4K window cannot keep 60 frames a second today.

**The throughput inputs** (`perf.py`'s, `cat` in the window):

| input | time | frames | shape / raster / draw (ms) | Xorg CPU |
|---|---|---|---|---|
| gitlog, 25.8 MB | 0.50 s | 35 | 3 / 10 / 21 | 0.06 s |
| vte-scrolling, 8 MB | 0.92 s | 61 | 0.3 / 0.05 / 0.9 | 0.05 s |
| vte-dense_cells, 11.2 MB | 0.31 s | 19 | 2 / 0.4 / 185 | 0.30 s |
| vte-unicode, 8 MB, default 8 MB glyph cache | **107 s** | 1958 | 3757 / 95,057 / 103,144 | 35 s |
| vte-unicode, 128 MB cache | 1.37 s | 44 | 90 / 941 / 1210 | 0.67 s |

None but vte-unicode is bound by drawing: puritty reads on while a frame
is slow, so a long output is drawn in a few dozen frames. vte-unicode's
107 s is GP4. vte-dense_cells's frames cost about 10 ms each in the
renderer and 16 ms in Xorg, the per-cell-color case again.

## GP3 · What a GLES 3 renderer would cost

`probes/gpu/glprobe.c` draws the same 224×58 screen the way the GPU
terminals do (synthesis §6.3): an atlas of glyphs in one texture, a cell as
one 16-byte instance (position, atlas slot, foreground, background), one
instanced draw a frame into a retained texture, and with `window` that
texture copied whole to an X window's back buffer and swapped
(`EGL_EXT_platform_xcb`). GPU time is from `GL_EXT_disjoint_timer_query`,
and CPU time is the calls before `glFinish`. It does not shape, place
glyphs of any width or draw pictures. The CPU work it skips is what
`packages/text` does already, which stays the same.

Per frame, 600 frames off screen, 300 in a window:

| frame | off screen: CPU / GPU | in a window: CPU / GPU / Xorg |
|---|---|---|
| every cell changed | 0.04 / 0.46 ms | 0.20 / 0.97 / 0.17 ms |
| one row changed | 0.002 / 0.02 ms | 0.15 / 0.51 / 0.17 ms |
| a scroll by a row (a copy between two textures, one row drawn) | 0.002 / 0.27 ms | 0.13 / 0.35 / 0.13 ms |

- **A full 4K frame costs about 1 ms of GPU and 0.2 ms of CPU**, where
  XRender costs 1.4 ms in puritty and 1.4 to 18 ms in Xorg. Colors cost
  nothing: an instance carries its own, so the per-cell case is the same
  0.5 ms.
- **Showing a frame is most of the GPU's time in a window:** copying the
  whole texture to the window, about 0.5 ms at 4K. Copying only the rows
  that changed, with `EGL_EXT_buffer_age` (which gmktec7's EGL has), would
  bring a one-row frame near its 0.02 ms.
- **Start-up: 30 to 60 ms** to initialize EGL and make a context (radeonsi
  loads its compiler). That is added to a window's opening unless the
  context is made while the first frames are drawn another way.
- **No GPU: llvmpipe (software GL, what an ETX VM has) takes 8.1 ms of
  CPU and 16 ms of wall time** for the full frame off screen, worse than
  XRender. A GL renderer must never be chosen on llvmpipe, as synthesis
  §6.4 says.

## GP4 · Found: the glyph cache falls off a cliff at high DPI

At 192 dpi the default 8 MB glyph cache (V37, `glyph_cache_mb`) made
vte-unicode take **107 s instead of 1.4 s**. The input needs 45,707 glyphs,
43.7 MB of them at that size. Past the cap, V37 forgets every glyph at
once, so the next frames upload again every glyph they show and soon pass
the cap again: 596 resets, 5.3 million uploads, and 95 s of FreeType
rasterizing. With a 128 MB cap there were no resets, and 1024 MB was no
faster. Two runs at the default took 107 and 108 s.

A glyph's bytes grow as the square of the DPI, so a cap in bytes holds a
quarter as many glyphs at 192 dpi as at 96. Reaching the cliff takes
thousands of distinct glyphs in a few screens: mixed scripts or large CJK
text at high DPI. Ordinary text is far from it. WS26 measured
vte-unicode on Windows at 144 dpi without stats from the cache, so whether
its 7.3 s in the renderer were partly this is not known.

This is not the GPU's: a GPU atlas needs a bound too, and with the same
reset it would fall off the same cliff. synthesis §6.3 already says to
evict in pages, never all at once. The fix belongs in `packages/text`,
for X11, Windows and a GPU renderer alike.

## GP5 · What it would take

**The renderer** (C, in `packages/x11`). An estimate, not measured: about
1,000 lines, against XRender's 150, because GL has to do what the X
server does for XRender:

1. Loading: `libEGL.so.1` and `libGLESv2.so.2` opened with `dlopen`, not
   linked. The RHEL 8 build runs "on any later x86-64 Linux", including
   machines with no GL at all, and must keep doing so. About 40 GL
   functions are looked up.
2. A context on the window (`EGL_EXT_platform_xcb`, GLES 3.0), the target
   texture, and the eleven `pt_` calls as a list of commands executed in
   order once a frame: fills and glyphs as instanced quads, clips as
   scissors or a rectangle per instance, pictures as RGBA textures (color
   glyphs, and images scaled with clipping as `pt_picture_draw_part` asks).
3. The atlas: glyphs of any size packed into pages, kept by the same id
   `pt_glyph_add` gives them, and bounded however GP4 is decided.
4. `pt_scroll`: GLES cannot copy a texture onto itself where the two
   overlap, so the target is two textures and a scroll copies one into the
   other (GP3's scroll, 0.27 ms).
5. Showing: changed rows copied to the back buffer and swapped, with
   buffer age; an expose answered from the target; the window's margins;
   the screenshot (`X11_SHOT`, `PURITTY_SHOT`), which reads the window
   with GetImage and may need `glReadPixels` instead; a lost context (a GPU reset, a driver update) answered by
   going back to XRender, said once in the diagnostic log.
6. Choosing: the eleven calls go through a table so that both renderers
   are in one build. XRender whenever `DISPLAY` names another host, the
   server has no DRI3, EGL is missing or fails, or the renderer is
   llvmpipe or softpipe (synthesis §6.4).

**In Geng:** a setting, `[window] renderer`, in `Config.geng`, the schema,
the settings window and `docs/user/settings.md`. `Window.draw` and the
display list do not change.

**Gates.** The pixel gate runs on Xvfb, where the X server draws with
pixman on the CPU. The GL renderer can run there too, off screen on
llvmpipe, and its pictures can be held to the same files if its shader
blends as pixman does: integer coverage, and pixman's rounding of
`src×a + dst×(255−a)` over 255, not a float `mix`. Whether glamor already
differs from pixman on Gilbert's own screen was not measured. The view
gate is unchanged. The cases the gate holds need nothing new: wide
glyphs, ligatures that overhang, color glyphs, images, the cursor and
selection.

**Windows and Wayland.** Windows would need a renderer of its own
(Direct3D 11, synthesis's plan), as GL on Windows is fragile (synthesis
§10.3). WS26 measured its frame at 3.7 ms of drawing and 4.4 ms of copying the
bitmap to a 4K window. That is a larger share of the frame than on Linux,
but it was under budget. A native Wayland window (also on the roadmap)
has no XRender at all: it either copies a CPU bitmap as Windows does, or
uses EGL, which this renderer would give it nearly for free
(`EGL_PLATFORM_WAYLAND_KHR` in place of xcb).

## GP6 · Questions for Gilbert, with leanings

1. **Build the GPU renderer now?** What it buys at 4K on gmktec7 is about
   2 ms of CPU a frame for text (from 6.8 ms across puritty and Xorg to
   about 4.6 at best, since the terminal and the shaping stay) and 22 to
   60 screens a second where every cell has its own colors. No throughput
   input gets faster. *Leaning:* yes, but second.
   The per-cell case is real (timg, chafa, btop and ratatui are what
   people run), it is the base for the Wayland window, and it makes smooth
   scrolling cheap (feature-plan's "better with the GPU renderer").
2. **GP4 first?** *Leaning:* yes, before the renderer, since both
   renderers need it. Evict the glyphs not drawn for longest, in pages, in
   place of the reset. The setting stays in megabytes. Hold it with a
   vte-unicode run at 192 dpi in the perf gate.
3. **The default.** *Leaning:* `renderer = "x11"` until it has been in
   daily use on gmktec7, then `"auto"` (the GPU when GP5's rules allow it),
   with `"x11"` always there.
4. **Start-up.** 30 to 60 ms for EGL. *Leaning:* open the window with
   XRender and switch to the GPU once the context is made, if the switch
   turns out simple; otherwise accept it and measure what Gilbert notices.
5. **Pictures exactly as XRender draws them, or within a tolerance?**
   *Leaning:* exactly, with pixman's integer blend in the shader, so that
   the pixel gate stays one set of files and a difference is always a
   defect.
6. **Windows:** no change to WS26 (no Direct3D renderer now). *Leaning:*
   revisit after the Linux one, measured again at 4K on beelink1 with a
   color-per-cell input, which WS26 did not run.

## GP7 · The steps, in order

1. GP4: the glyph cache evicts in place of resetting, in `packages/text`,
   with a vte-unicode case at 192 dpi in the perf gate.
2. The eleven calls through a table in `packages/x11`, XRender the only
   entry: no change to any gate.
3. The GL renderer off screen: the eleven calls on EGL surfaceless, held
   by the pixel gate on llvmpipe to XRender's files.
4. On the window: showing with buffer age, expose, resize, screenshot,
   context loss, the choosing rules and the setting. Measured on gmktec7
   with `probes/gpu/run.sh` against GP2's table.
5. Daily use on gmktec7, then `"auto"`; then the Wayland window on it.

## GP8 · GP4 fixed: the bound doubles while what it let go comes back (2026-12-05)

Gilbert, 2026-12-05: "Fix the glyph cache bug." GP6's leaning (evict the
glyphs not drawn for longest) did not survive measuring, and the fix is
another one.

**What was measured.** `harness/pixels/core-pixels`, built with a trace
of every glyph drawn, fed vte-unicode at 224×58 cells and 192 dpi on
Xvfb, a frame every 64 KB: 123 frames, 61 resets, and 840,793 glyphs
made for 849,366 drawn. The trace has 45,594 distinct glyphs (43.2 MB,
948 bytes each), and **one frame alone draws 6.7 MB of distinct glyphs**
(the median, 7.06 at most). The 8 MB bound holds barely one screen.
Replaying the trace under other policies, counting the glyphs made:

| bound | reset (V37) | evict the oldest (LRU) | double when glyphs come back |
|---|---:|---:|---:|
| 8 MB | 838,583 | 837,976 | 76,307 (grows to 64 MB) |
| 16 MB | 546,756 | 305,426 | |
| 32 MB | 391,686 | 298,176 | |
| 64 MB | 45,594 | 45,594 | |

Evicting the oldest is no better than the reset when the screens show
more than the bound holds: what it lets go is what the next frames ask
for. Only room for the whole set helps. The same trace with the doubling
decided by how often resets come (within 4, 8 or 16 frames) made 555,000,
403,000 and 126,000 glyphs. Decided by a half of what came back, 114,000;
by a quarter or an eighth, 76,307.

A reader's text is near the edge too. `probes/fonts/gen.py`'s `cjk.txt`
(6,000 ideographs and kana), 3,000 lines a screen at a time: 6,086 glyphs
in 2.07 MB at 96 dpi, **6.57 MB at 192**, against V37's 8 MB, chosen as
"four times a CJK reader's vocabulary" at 96 dpi. At 192 dpi it is 1.2
times one, and bold forms or a second script pass it.

**The rule.** `packages/text` keeps a second bit for each glyph and
form: kept once since the font was set. When the bytes kept pass the
bound at a frame's start, and a quarter of the glyphs kept since the
bound was last passed had been kept before, the bound is doubled and
nothing is forgotten. Otherwise the glyphs are begun again, as V37 says.
The bound starts at `glyph_cache_mb` and doubles up to 16 times it, at
most 1024 MB: 128 MB by default. A zoom or another font starts the
count of what came back afresh, as the glyphs come back at another
size; the bound stays where it grew. A program that writes ever new
glyphs never grows it, and one built to grow it costs the X server 128
MB at most, where V37 had 8 MB. `X11_STATS` says `grown N to M MB`.

**What it gives:**

| run | before | after |
|---|---|---|
| vte-unicode, core-pixels, 192 dpi | 7.85 s, 840,793 made, 61 resets | 1.98 s, 76,400 made, 2 resets, grown 3 to 64 MB |
| vte-unicode, core-pixels, 96 dpi | (not run) | 1.09 s, 72,970 made, 1 reset, grown 1 to 16 MB |
| vte-unicode in puritty, gmktec7 at 4K | 107 s | **1.47 s**, 2 resets, grown 3 to 64 MB |
| gitlog in puritty, gmktec7 at 4K | 0.50 s | 0.50 s, not grown |

The 96 dpi run grew too, so the 8 MB bound was already short for
vte-unicode at ordinary sizes. WS26's 7.3 s in the renderer at 144 dpi
on Windows was likely the same cliff. Not measured: puritty on beelink1
again.

**How it is held.** `packages/text/tests/cases.sh`: with a bound of 20
glyphs, 100 glyphs drawn 10 a frame five times round must be made fewer
than 250 times (190; the reset made 500), with a bound of 2 the bound
must stop at 32, and glyphs never drawn twice must leave it at 20. With
the doubling turned off, the first two fail. The perf gate does not
draw, so GP6's "in the perf gate" is not where it is held. The case
file's X14 case expected the platform asked twice; since the security
review's P3 asks about a code point no font has once more, it is three,
and the case now counts only the second cluster's question.

## GP9 · Deferred: off the roadmap for now (2026-12-12)

Gilbert, 2026-12-12: "puritty is really fast, so I'm not sure the GPU is a
win"; he is thinking of removing the GPU renderer from the roadmap, or at
least delaying it. It is delayed: GP6's question 1 is answered "not now",
and questions 3 to 6 wait with it. GP7's steps are not started.

What GP2 and GP3 measured agrees. The renderer would save about 2 of
6.8 ms of CPU a frame at 4K, and make no input that reads bytes faster;
only screens where every cell has its own colors (22 a second at 4K with
XRender) would gain much. GP4's cliff, the part that hurt, was the glyph
cache and is fixed with no GPU (GP8). It comes back if a measurement
shows a need: a per-cell-color program Gilbert uses being slow, smooth
scrolling, or the Wayland window wanting it.

The site's roadmap no longer lists it under "Next".

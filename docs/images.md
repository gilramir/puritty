# Inline images: the survey

*Begun 2026-11-17.* puritty is to show images sent by all three
protocols, Sixel, Kitty graphics and iTerm2's inline images
(`feature-plan.md` §5, Gilbert 2026-11-06). This document settles the
questions §5 left for a survey, from the sources, before any code. Each
finding cites where it was read. Numbers marked *estimate* are not
measured yet.

## IM1 · What tmux does with images

Read in every tmux release from 2.7 to 3.8 and in master (`c05e710546f8`,
2026-11-12).

- **A control client gets every image's bytes, raw.** The pane's bytes go
  to each control client *before* tmux parses them:
  `window_pane_read_callback` calls `control_write_output`, then
  `input_parse_pane` (3.8 `window.c:1654-1656`, master `:1720-1722`; in
  2.7 to 3.1 the same through `notify_input`). `%output` escapes bytes
  below 0x20 and `\` and changes nothing else. So a Sixel DCS, a Kitty APC
  and an iTerm2 OSC 1337 reach puritty's `-CC` client byte for byte,
  whatever tmux was built with and whatever `allow-passthrough` says.
  **Under `tmux -CC` puritty can show all three protocols itself**, each
  pane's core decoding its own `%output`, with nothing from tmux.
- **What is lost.** A control client is never redrawn
  (`server_client_check_redraw` returns for `CLIENT_CONTROL`, 3.4
  `server-client.c:2570`), and no command fetches a pane's images
  (`capture-pane`, `refresh-client`: no image anywhere in 3.4, 3.8 or
  master). An image drawn before puritty attached, or before a pane was
  captured again (TM15's recapture after `%pause`, TM93's reconnect), is
  gone; the text around it comes back. That is tmux's limit; puritty shows
  what it saw.
- **tmux answers the probes itself, at compile time.** DA1 gives
  attribute 4 (Sixel) only from 3.4 built with `--enable-sixel` (3.4
  `input.c:1449-1453`); XTSMGRAPHICS is answered from 3.4 (1024
  registers); Kitty's `a=q` probe gets no answer in 3.3 to 3.8 and
  tmux's own `OK` in master (`image-kitty.c:1281`). The outer terminal's
  abilities change none of these. So a program in a pane decides by
  tmux's build, not by puritty: under a Sixel tmux it sends Sixel (which
  puritty then shows from `%output`); under a plain one it sends none
  unless told to.
- **tmux's grid and puritty's can part.** A tmux built without Sixel
  ignores the DCS and leaves the cursor; puritty's core, drawing the
  image, moves it below. Text after the image then lands on different
  rows in puritty and in tmux, until the next recapture. To be measured
  (IM8 step 2) before deciding whether puritty should follow tmux's
  cursor there.
- **A Kitty image sets the pane's title in 3.3 to 3.8.** `input_exit_apc`
  takes any APC as a title when `allow-set-title` is on (3.8
  `input.c:2794`), so `ESC _ G…` makes the pane's title `G…`, which
  reaches puritty's pane borders through `pane-border-format`. master
  gives `G` APCs to the Kitty parser instead. puritty can't tell such a
  title from one a program chose, so it shows what tmux says; the user
  guide says why.
- **Plain tmux (not `-CC`)** is the outer-terminal case: tmux 3.4+ built
  with Sixel redraws stored Sixel images to a terminal that says it has
  Sixel (`tty_draw_images`), master also Kitty; older tmux passes images
  only through `allow-passthrough`. puritty's part is to answer DA1 and
  the Kitty probe truthfully.

Corrects TM5.9 (it held this as inferred, and for 3.4 to 3.8 only).

## IM2 · Where images go in puritty's drawing

From the renderer's code (`docs/renderer.md`).

- **The core hands the renderer a display list** (`Vt.View.frame`,
  records 0x01 to 0x09: scroll, styles, runs of cells, highlights, the
  interface boxes) and keeps a shadow with a hash a row to send only what
  changed. Both platforms execute it in `packages/text`
  (`puritty_text.c`, `pt_frame`) through a small platform interface.
- **An image primitive exists already:** `pt_picture_add`/`draw`/`free`,
  premultiplied ARGB uploaded once and composited many times, used for
  color emoji. On X11 it is an ARGB32 pixmap and a RENDER Composite; on
  Windows a C blend into the frame's bitmap. It needs a source offset
  (it draws from 0,0 today) to draw part of an image in a cell range.
- **Proposed hook.** The core keeps images (id, size, RGBA) and placements
  (image, anchor row and column, source rectangle, cells covered, layer);
  View emits two new records: an image's definition, once a window, and a
  placement for each changed run of cells it covers; the shadow marks
  covered cells so that a redrawn cell redraws its slice. `pt_frame` stops
  at a record it does not know (`:1517`), so an old executor fails
  closed. Images are composited between the cells' backgrounds and their
  glyphs (Kitty's layers choose before or after).
- **Cost on X11** *(estimate)*: an image is sent once, `w × h × 4` bytes
  (640 × 480: 1.2 MB), then about 28 bytes a redraw; a scroll is the
  pixmap's CopyArea, which moves images free. For comparison (measured,
  `phase2-window.md` §5): 10 to 14 KB a frame for htop, 35 KB to open the
  window. ETX itself is unmeasured (RE7); IM8 measures there.
- **Risks found:** `pt_picture_add` sends one `xcb_put_image`, which over
  the server's request size (16 MB with BIG-REQUESTS; unknown on ETX)
  breaks the connection: big images go in bands. A shared X server (ETX)
  holds every window's images: they need a cap and eviction, with View
  told to send again. On Windows each redraw over an image is a CPU blend.

## IM3 · A bug found on the way: the core's cell size after a zoom

The core answers `CSI 14 t` and `CSI 16 t` from the cell size it was given
when the window opened (`Vt.Term` `cellWidth`, `cellHeight`, set once at
`Main.geng:1171`). The two zoom keys (`Main.geng:4133`, `:4425`) and the
settings window's font and size (`:2863`, `:2877`) get the new cell size
from the window and drop it, and the core has no setter. After a zoom a
program asking the cell size is told the old one, and an image sized by
it comes out the wrong size. To fix first (IM8 step 0): a
`Vt.withCellSize`, applied to every tab's terminal.

**Fixed (2026-11-17).** `Vt.withCellSize`, and `Main.cellSized` gives the
window's new cell to the terminal and every tab's at the four places; a
tab made later copies it (`freshTerm`). Measured in the app under Xvfb,
a program asking `CSI 16 t`, then Ctrl+=, then asking again: 0.1.0
answers `6;17;9t` both times; now `6;17;9t`, then `6;19;10t`. A vt unit
test (103). tmux panes' terminals still have no cell size (0, which the
reports take as unknown): the image layer gives them one (IM8 step 1).

## IM4 · Decoders

- **Sixel** is text (a palette and six-pixel columns): decoded in Geng, in
  the core, bounded before it allocates.
- **PNG, JPEG, GIF** (iTerm2), **PNG and zlib** (Kitty) need decoders in C.
  No decoder is called anywhere in puritty today; libpng and zlib are in
  the binary only for FreeType's color emoji.
- **wuffs, bundled** (Apache-2.0, one generated C file): PNG, JPEG, GIF
  with every frame, and zlib, which Kitty's compressed data needs raw.
  Its bounds and overflow safety are proven by its compiler; it allocates
  nothing itself. It is what Ghostty uses (pinned in Ghostty's
  `pkg/wuffs`), so the oracle and puritty would decode with the same code.
  Bundled statically, as HarfBuzz and FreeType are for RHEL8 (RE4).
- Not chosen: **stb_image** (public domain; its author says it is not for
  untrusted input, and a long list of fuzz-found overflows since 2021;
  no raw inflate), and **the system libraries** (libpng, libjpeg-turbo,
  giflib, zlib: four dependencies pinned old on RHEL8, each with its own
  CVE history, and giflib leaves animation to the caller).

**Changed, 2026-11-17 (Gilbert): PNG and zlib in Geng, in the core.**
The core must know an image's size and whether it is valid when the
command arrives: to place it, move the cursor, count it against the limit,
and answer as Ghostty does ("OK" or "EINVAL: invalid data", KG5); `o=z`
needs the inflated length too. The core (`vt/`) is pure Geng, run on node
as well as natively, so a C decoder cannot sit in it. So inflate (RFC 1950
and 1951) and PNG (its filters, colour types, palette, Adam7) are written
in Geng in the core, where no buffer can be overrun, which matters for
data a remote program sends. Its speed is to be measured on real images;
wuffs stays the fast path to add in the renderer if that is too slow.
JPEG and GIF (iTerm2's) are decided when iTerm2's step comes (done:
in Geng as well, `images-iterm.md` IT4). The oracle
gets a PNG decoder from its host (`GHOSTTY_SYS_OPT_DECODE_PNG`, wuffs,
which Ghostty bundles), so both sides accept PNG.

## IM5 · Safety and limits

- **Transmission.** Kitty can ask the terminal to read a file, a
  temporary file or shared memory by name. A remote program must never
  make puritty read local files: **direct transmission only** (the data in
  the escape sequence), as libghostty-vt's default and tmux master take
  it. A local shell could be allowed temporary files later, with Ghostty's
  checks (a real path under the temp directory, `tty-graphics-protocol`
  in its name); not in the first version.
  *Changed 2026-11-18* (Gilbert, for Claude Code's mods): files and
  temporary files are read for a local program, with Kitty's and
  Ghostty's checks, behind `[images] read_files`, off by default
  (`images-kitty.md` KG9; Dnene64). puritty's own ssh sessions and tmux's
  control-mode panes still take direct transmission only. What this rule
  no longer holds: a program reached by `ssh` in a local tab, which
  puritty cannot tell from a local one, can have a local file read and
  drawn (never sent back), as in Kitty and Ghostty, but only once the
  user turns the setting on, so the default keeps this rule. Shared
  memory stays refused.
  *Changed 2026-12-17* (Dnene168, for PixelGUI): shared memory too, behind
  `[images] read_shared_memory`, a setting of its own, off by default,
  for a local program only, as files are (`images-kitty.md` KG10).
- **Size.** Each side at most 10000 pixels and each image's RGBA at most
  a cap, both checked before allocating (Ghostty: 10000 px, 400 MB; WezTerm:
  100 MB). The Sixel decoder stops at the same bound.
- **Memory.** All images together under a limit, a setting (Ghostty 320
  MB in its app, 10 MB as a library; WezTerm 320 MiB). Over it, evict as
  Ghostty does: images no longer placed before placed ones, oldest first.
  The default is for Gilbert to choose (IM9); on ETX's shared server it
  is also the X server's memory.

## IM6 · Telling programs

Claimed only when that protocol works, each by its own question:
Sixel by DA1 attribute 4 and XTSMGRAPHICS (`CSI ? 1;1 S` colors,
`CSI ? 2;1 S` geometry); Kitty by answering `a=q` with `OK`; iTerm2 has
no probe (programs check `TERM_PROGRAM` or just send). chafa, timg and
yazi pick a protocol from these answers. Under `-CC` tmux answers for the
pane (IM1), so these are puritty's answers to programs outside tmux.

## IM7 · The oracle

- **Kitty: Ghostty is an oracle.** Its Kitty graphics live in the
  terminal library (about 14,600 lines: parse, storage, placements,
  deletion, Unicode placeholders), compiled into libghostty-vt as the
  oracle builds it (`build_options.zig:165`), with a C API to read images
  and placements back (`include/ghostty/vt/kitty_graphics.h`). The
  library's defaults: direct transmission only, 10 MB, and no PNG
  decoder unless the host installs one (`GHOSTTY_SYS_OPT_DECODE_PNG`).
  `ghostty-dump` can dump images and placements and install a wuffs PNG
  decoder, and the replay corpus and differential fuzzer then hold the
  core's Kitty to Ghostty's.
- **Sixel and iTerm2: no oracle.** Ghostty ignores a Sixel DCS
  (`dcs.zig:37`) and drops OSC 1337 `File` (`iterm2.zig:169-193`).
  WezTerm has both (its own Sixel parser, MIT; the `image` crate for
  iTerm2), but no library to drive. These get puritty's own tests:
  replay cases with the expected placements and decoded pixels, and
  pixel tests of the drawn frame (`corpus/pixels`).
- **Placements against the text.** Ghostty ties a placement to a tracked
  pin, so it moves with its row on scroll and reflow, and each screen
  (primary, alternate) has its own store. WezTerm instead gives each
  covered cell its slice of the image, so slices scroll and reflow as
  text and a rewrap can scatter them. puritty's plan (IM2) is Ghostty's.

## IM8 · Order of work

0. **The cell size after a zoom** (IM3), with a test. Small; a real bug
   today.
1. **The image layer**: images and placements in the core (scroll, clear,
   alternate screen, reflow), View's two records, `pt_picture` with a
   source offset and bands, the memory cap and eviction; shown by a test
   pattern before any protocol. Replay and pixel tests.
2. **Sixel**: the decoder in Geng; DA1 4 and XTSMGRAPHICS. Then under
   `tmux -CC`, the cursor question of IM1 measured on a Sixel and a plain
   tmux.
3. **iTerm2**: wuffs bundled (Linux, RHEL8 container, Windows), PNG, JPEG
   and GIF's first frame; the notices gate's entry for wuffs.
4. **Kitty graphics**: direct transmission, placements by id, deletion,
   z layers, compressed data; the oracle's dump of images and placements;
   then Unicode placeholders; animation last.
5. **ETX**: bytes per image measured on RHEL8 (RE7's harness).

Test programs: chafa 1.18 (all three protocols) is in nixpkgs; img2sixel
(libsixel) and timg too. They join the devbox when step 2 starts.

## IM9 · Decided (Gilbert, 2026-11-17)

- **Kitty first**, after the image layer: it has the oracle (IM7) and the
  most modern programs; then Sixel, then iTerm2's. IM8's steps 2 to 4
  are taken in that order: Kitty (with wuffs, which its PNG and zlib
  need), Sixel, iTerm2.
- **The memory limit's default is 320 MB** for all images together, as
  Ghostty's app and WezTerm have it; a setting on the Advanced page.
- **Direct transmission only** for now, a local shell too: no temporary
  files or shared memory (IM5).

## IM11 · How a placement keeps to its text: the design

A placement must move with its rows: on scroll, into the scrollback and
back on screen, through a scroll region's moves (IL, DL, DECSTBM), and on a
resize's reflow; and go when its rows are erased or leave the scrollback.
Two ways, read in the core (2026-11-17):

- **(a) A mark in the row.** Each row's meta slot (`Vt.Cell`: extent bits
  0–15, wrapped 16, prompt 17–18) has room above bit 19 on the screen, so
  a row could carry an anchor id the way it carries OSC 133's prompt mark,
  and every operation that moves rows would move it for free, as
  Ghostty's tracked pins do. But a row leaving the screen is packed into
  a page whose row header is 16 bits (`Vt.Pages`: extent 0–9, prompt
  10–11, unstyled 14, wrapped 15; 12–13 unused), so the anchor would need
  the page format to grow, and every reader of it (unpack, recut, dump,
  reflow) to carry it.
- **(b) Absolute rows.** The core numbers rows absolutely already
  (`Vt.rowsPushed`, `Point`), which selection and search use: a row keeps
  its number while the screen scrolls and while it sits in the scrollback.
  Placements in a table keyed by absolute row need nothing from the pages.
  What (a) gets free, (b) does by hand: a scroll inside a region (IL, DL,
  SU and SD under DECSTBM, DECSLRM's columns) moves or drops the placements
  in it; an erase (ED, EL over the anchor, DECSTBM's region cleared) drops
  them; a reflow maps each anchor through the reflow's row map, as it
  must for the cursor; a row dropped off the scrollback's end drops them.

**Chosen: (b).** It leaves the page format and the scrollback's code as
they are, and each by-hand case is one place in the core (the scroll and
erase primitives, the reflow's map), each with a replay case. Placements
are per screen (primary and alternate each their own, as Ghostty's), and
the images they show are shared by both and by every placement, counted
for the memory limit once. If (b)'s cases prove many, (a) stays open: the
page header's bits 12–13 could flag rows with anchors and a side table
keyed by page carry them.

## IM12 · Checkpoint A: Kitty's images and placements in the core (2026-11-17)

`Vt.Kitty` (the protocol, `images-kitty.md`), the `images` field of
`Vt.Term` (one field, as `osc52`: each screen's store, the APC being read
and the limit), the parser's APC state (`psApc`, `apcString`: slices of
each read as OSC 52's, at most 65 MiB, ESC or ST ends it, CAN, SUB or a C1
abort it), and the hooks: ED 2 and 22 take the placements on the screen
and the images left unshown, ED 3 those in the scrollback, the alternate
screen's switch swaps the stores (clearing the alternate's with its
text), RIS empties them. Placements are anchored to absolute rows (IM11).

**Held to the oracle.** `harness/oracle/gdump.c` gives Ghostty the core's
cell size (10 by 20, by a resize to the same size, which Ghostty needs to
know it; no existing case changed) and prints the placements as
`Vt.Kitty.dumpLines` does. Fifteen replay cases (`corpus/replay/kitty-*`):
transmit and place, a=T sized by cells and by pixels with offsets, the
cursor after (C=0 and C=1, a wrap at the last column, a scroll into the
scrollback), the error replies and quiet, chunks, each delete (a, i, I,
p, q, x, y, z, r, R, n, N, c), ED 2 and 3, the alternate screen, image
numbers, the parser's corners (a key's value skipped, underscores and
`+`, a trailing comma, an overlong value, a sign, an unknown action or
compression, a non-`G` APC, bad base64), and a=q. All agree with Ghostty
on the first run. The differential fuzzer's dictionary has Kitty commands.

**Not yet**, each a known difference from the oracle: relative
placements (`P`: answered "parent image not found"), animation (`a=f`,
`a`, `c`: ignored), `o=z` (answered "decompression failed" until wuffs),
the moves a scroll region and the alternate screen's scroll make (IM8
step C), base64 with whitespace (the core's decoder is strict). The
executors' records (IM2) are written but nothing sends them yet
(checkpoint B).

## IM13 · Checkpoint B: images drawn (2026-11-17)

**The records** (`puritty_text.c`, read by both platforms): 0x0A defines
an image (id, width, height, 3 or 4 bytes a pixel, the pixels as they
came; premultiplied there into ARGB and kept as a picture by id), 0x0B
frees one, 0x0C places one in 30 bytes (the image; the cells covered, the
first's row signed, since a placement may start above the screen; the
source rectangle; the offset in the first cell; the size drawn; under or
over the text). Placements are drawn after the runs' backgrounds and
before their glyphs (z below 0) or after them, clipped to their cells.
`pt_picture_draw_part` draws part of a picture scaled: on X11 a RENDER
transform with the bilinear filter and the composite's rectangle as the
clip, on Windows the nearest pixel in the C blend. X11 uploads a picture
in bands within the server's longest request (IM2's risk).

**View** (`Vt.View.frameOn`) keeps in the shadow the placements it drew
and the images the window holds by generation. Each frame the cells of
placements that came, went or moved are forgotten before the diff, and a
placement any of whose cells the frame drew is drawn again with all of
its cells (up to three passes, as one drawn whole may make another's
cells drawn), since a picture is composited over its cells and cells
left as they were would take a translucent one twice. Images are defined
the first time a drawn placement shows them at their generation, and
freed once the core no longer has them. The view scrolled back shows the
placements in it (`Kitty.shownPlacements back`).

**Measured.** Five pixel cases (`corpus/pixels/cases/image-kitty-*`): an
image between text, scaled to cells, cropped, offset in its cell; a
translucent one over text with a cell under it changed a frame later; one
deleted; one scrolled half off. The gate draws each in its frames and at
once and holds the two equal, which the first build failed (the
executor's record size was 34, View's 30: the text after a placement was
lost) and the second passes. In the app under Xvfb a 32-pixel gradient
placed scaled to 6 by 3 cells and at its own size shows as it should.
The app's limit is 320 MB (`Vt.withImageLimit`, IM9).

**Not yet:** tmux `-CC` panes (each pane's terminal keeps its images, but
the canvas puritty draws panes on does not carry them), the Windows
executor's drawing seen (it compiles; the pixel gate's pins are Linux's),
and a frame's cost measured with an image (ETX, IM8 step 5).

## IM14 · Checkpoint C: what scrolls and resizes do to placements (2026-11-17)

Read in libghostty-vt (`scrollMarginsBegin`, `clipTop`, `clipBottom`,
`index`, `scrollUp`, `scrollDown`), then held to it by eight replay cases
written first (`kitty-region-*`, `kitty-alt-scroll`, `kitty-resize-rows`).

- **A scroll within margins** (IND at the bottom margin, SU, SD, RI at the
  top margin; never IL or DL): a placement wholly inside the region (rows,
  and columns between DECSLRM's margins) moves with it, clipped at a
  margin, a scaled one losing that share of its source and a row, one at
  its own size a cell's height of pixels a row, and gone when nothing is
  left; any other on the screen keeps its screen row, which on the main
  screen with the region at the top means anchoring it again, since the
  rows that leave go to the scrollback; one in the scrollback is not
  touched. `Vt.Placed` (below `Vt.Scroll`, which calls it) plans this in
  screen rows before the scroll and applies it after (`scrollPlan`,
  `scrollApply`). The full screen's scroll on the main screen needs
  nothing: absolute rows (IM11) carry the placements into the scrollback.
- **The alternate screen's full scroll** (it keeps no scrollback): each
  placement goes up with its row, and one whose row leaves stays on the top
  row at the first column, as Ghostty's pins do (`altScrolled`).
- **A resize that changes the rows only** agrees already.
- **A resize that rewraps lines did not** (`kitty-resize-reflow`, with
  its divergence): Ghostty's pins reflow with their rows and by rules of
  their own; the core kept absolute rows. Done in IM25, and the
  divergence gone.

The 24 Kitty replay cases agree with Ghostty but that one.

## IM15 · PNG and zlib in the core (2026-11-17)

As IM4 was changed to: `Vt.Inflate` (RFC 1950 and 1951, after zlib's
`puff.c`: canonical codes decoded a bit at a time, stored, fixed and
dynamic blocks, the zlib header and Adler-32 checked, the output held to a
limit) and `Vt.Png` (the signature, the chunks with the critical ones'
CRCs, IHDR's legal depths and colour types, PLTE, tRNS, the IDATs joined,
the five filters, every colour type and depth to 8-bit RGBA, Adam7). A
width or height past 10,000 is "dimensions too large" from the header, as
Ghostty answers a valid one (a corrupt one so large it would call "invalid
data"). `Vt.Kitty.loaded` inflates `o=z` ("EINVAL: decompression failed")
then decodes `f=100` ("EINVAL: invalid data"), the size then the PNG's,
as libghostty-vt does.

**The oracle** decodes with the wuffs Ghostty vendors, given to it through
`GHOSTTY_SYS_OPT_DECODE_PNG` in `harness/oracle/gdump.c`, called as
Ghostty's app calls it (`pkg/wuffs/src/png.zig`), so both sides take PNG.
Both dumps now give each image's format and an Adler-32 of its pixels.

**Held to it.** `kitty-png-types`: 22 PNGs, grey at 1, 2, 4, 8 and 16 bits,
RGB and RGBA at 8 and 16, grey with alpha at 8 and 16, a palette at 1, 2, 4
and 8 bits with tRNS, colour keys for grey and RGB, all five filters, Adam7
at three sizes, three IDATs and an ancillary chunk, 1 by 1: every pixel's
checksum equal to wuffs'. `kitty-png-errors`: a bad CRC, a truncated file,
a bad Adler-32, an unknown critical chunk, a bad signature, no data,
`s`/`v` overridden by the PNG's. `kitty-zlib`: RGB and RGBA inflated, a bad
checksum, a truncated stream, a compressed PNG, a chunked compressed load.
All agree with Ghostty on the first run.

**Measured** (`harness/dump/core-dump`, the whole run, three times each):
an 800 by 600 RGBA photo-like PNG (531 KB) loads in 0.05 s at 27 MB at
most; 1920 by 1080 (2.3 MB) in 0.19 s at 79 MB; the same bytes as an APC
not Kitty's take 0.00 s. Enough to show an image; slow for flicking through
previews (yazi). The memory is the output builders' (a `Builder UInt8`
element costs more than a byte): the first thing to look at if it matters,
before wuffs in the renderer (IM4).

## IM16 · Off for 0.1.1 (2026-11-17)

*Gilbert, 2026-11-17:* 0.1.1 is released for its fixes with images off,
since they are not ready (tmux panes, reflow, real programs untried).
libghostty-vt's own switch is used: an image limit of 0 turns the
protocol off, every command ignored and none answered, a query too
(`Vt.Kitty.apcDispatch`), so a program asking finds no support and sends
none. `Main.imageLimit` is 0 for the release. **To turn images back on**
after it: `imageLimit = 320000000` in `app/src/Main.geng` (IM9). A vt
test holds the switch (104); in the app under Xvfb the script that drew
two placements draws none and is answered nothing.

**Back on (2026-11-17)**, 0.1.1 published: `imageLimit` is 320 MB again.

## IM17 · Real programs: chafa and timg (2026-11-17)

chafa 1.18.2 and timg 1.6.3 (both in the devbox now, from the nixpkgs
commit the X libraries come from), run in puritty under Xvfb on a
200 by 120 test picture:

- **Told to use Kitty's protocol** (`chafa -f kitty`, `timg -pk`), each
  draws the picture in puritty as it should. chafa sends exactly what the
  core does: `a=T,f=32,s=270,v=160,c=27,r=8,m=1,q=2` with no payload, then
  `m=1` chunks of base64 RGBA, then an empty `m=0`; no id, so no reply.
- **Left to choose, neither picks it**; each draws with text symbols
  (chafa) or half blocks (timg). Neither asks the terminal about Kitty's
  protocol: chafa knows terminals by their environment (`TERM=xterm-kitty`,
  `KITTY_PID`, `TERM_PROGRAM=ghostty`, …; `chafa/chafa-term-db.c`) and its
  probe asks DA1 only, for Sixel; timg matches the name XTVERSION answers
  (kitty, ghostty, WezTerm, foot, …; `src/term-query.cc`) and says it
  sends no Kitty query on purpose, as the query confuses some terminals,
  then asks DA1 for Sixel. puritty is in neither list.

**What it means.** For a terminal neither knows, what both find by
themselves is Sixel, through DA1's attribute 4. So Sixel (IM8, after
Kitty) is what makes images appear unasked in these two, and comes next
after tmux's panes. Until then a user tells them (`chafa -f kitty`, or
`format kitty` in chafa's config; `timg -pk`), which the guide (IM10)
will say. Asking chafa and timg to know puritty by name is a later
question, Gilbert's, once puritty's XTVERSION name is settled for good.

## IM18 · Images in tmux `-CC` panes: the design (2026-11-17)

Under `tmux -CC` each pane is a `Vt.Term` of its own, fed its `%output`,
so a pane's images are already kept (IM1), on its own rows. The window
draws one terminal, the canvas, which `Vt.composeStyled` makes of the
panes' cells (`TmuxMode.paint`). What is needed:

1. **The panes' terminals sized.** They are made with no cell size (so
   no placement covers a cell) and libghostty-vt's 10 MB: `TmuxMode` is
   given the window's cell size and the image limit, and makes and
   resizes its panes with them, as the window's own terminal has them.
2. **The canvas carries the panes' placements.** `composeStyled` takes
   each place's pane's placements in view (`Kitty.shownPlacements`, the
   pane's own scrolled-back rows for copy mode), moves them by the
   place's row and column, and keeps them, with their images, beside the
   canvas's own, each clipped to its pane's rectangle.
3. **View keys images by where they come from.** Two panes may both
   have an image 1; the executor's table is the window's. So View gives
   each image it sends an id of its own (a counter in the shadow), by a
   key of the pane, the image and its generation, frees one when no
   placement shows its key, and a placement's record names that id.
4. **A placement's record carries a clip** besides the cells it starts
   at: a pane cuts an image at its edges without moving it. The record
   grows by the clip's x, y, columns and rows.

Not in this step: an image of a tiled pane lies under a floating pane
over it only as far as the floating pane's cells are drawn after it;
placements a floating pane covers are left out where they meet it.
Images drawn before attach are gone (IM1), as is a pane's after a
recapture.

**Built (2026-11-17).** `TmuxMode.setCell` (the window's cell and the
image limit, given by `Main` where it makes a tmux state and after a
zoom) and `celled`, which gives them to every pane's terminal as `paint`
begins; `Vt.composeStyled` carries each place's placements onto the
canvas (`images.composed`), cut to the pane and to the canvas, dropping
those a later pane meets; `Vt.withoutComposed` clears them as `paint`
composes again. View sends each image under an id of its own by key, and
a placement's record (38 bytes now) carries its clip.

**Seen** (`bench/tmux/compare/scenes_images.py`, puritty under real tmux
3.8 `-CC`): `chafa -f kitty` run in the right pane of a split draws its
picture in that pane, the text above and below it where they belong; a
Kitty image 70 columns wide in a 50-column pane is cut at the pane's
edge and nothing reaches the other pane. An app test on each tmux (402)
holds a pane's image on the canvas, its size and its clip. Both scenes
show IM1's two findings live: tmux 3.8 takes the APC as the pane's title
(the status line shows `Gm=0`, or the command's text), and an image run
before puritty attached is not there (the first try ran chafa in the
setup).

**The cursor, measured** (`image-cursor-drift`, real 3.8): after
`chafa -f kitty --size 30x6 …; echo below`, tmux's pane has `below` on
its row 3 and the prompt on 4, as if no image were there; puritty's has
them under the image's six rows, where the program meant them. A switch
to another window and back changes nothing in puritty, which keeps each
pane's terminal; the two would show only where puritty draws a pane
again from tmux's capture (after `%pause`, TM15, and at attach), when
tmux's text would land under the image. Left as it is: what puritty
shows is the program's intent, and following tmux's cursor would draw
text over the image. Gone with tmux master's Kitty parsing (IM1).

## IM19 · Sixel (2026-11-17)

Built as `docs/images-sixel.md` says (SX1 the references, SX2 the
choices, SX3 what was measured): `Vt.Sixel` decodes in Geng to RGBA, and
the image goes into the Kitty store as an implicit image with a
placement under the text, so scrolling, erasing, the alternate screen,
the limit (0 turns Sixel off too) and the panes of `tmux -CC` take it as
they take Kitty's. DA1 now says `4`, and chafa and timg choose Sixel in
puritty with no flag (IM17 needed `-f kitty`). Sixel is the embedder's
(`sixel` in `Vt.Embedder`, on in the app and its tmux panes), off in
the oracle's terminal, so the differential fuzzer and the replay corpus
see the core ignore a Sixel DCS as Ghostty does.

## IM20 · iTerm2's images (2026-11-17)

Built as `docs/images-iterm.md` says (IT1 the protocol, IT2 the choices,
IT3 what was measured): `OSC 1337 File` and the multipart form, read as
long strings; PNG and uncompressed TIFF decoded in Geng (`Vt.Tiff` new);
sizes in cells drawn by the placement, other sizes resampled in the
core; kept in the Kitty store as Sixel's are. With Sixel, it is the
embedder's (`extraImages`, renamed from `sixel`). JPEG and GIF were left
(done in `images-iterm.md` IT4):
the guide's promise of "all three" holds for what chafa and timg send,
not yet for `imgcat` of a photo.

## IM21 · The terminal's size in pixels (2026-11-17)

Every pty puritty started, and every ssh `pty-req` and `window-change`,
said the terminal was 0 by 0 pixels: a program that sizes its images by
`TIOCGWINSZ` alone could not. chafa and timg ask `CSI 16 t` as well, so
they drew right (SX3), but timg takes the pty's pixels when they are set.

Now the size goes with its pixels, the cells times the cell size, at
most 65,535 each: at the start of a local program and of each new tab,
at each resize, at a reconnect, and in ssh's `pty-req` (the cell when the
window opened) and `window-change` (sent as the session starts, SC26).
For a local program this needed `Os.Process` to carry pixels (geng-lang
`m3-os.md` OS38, Dnene61); on Windows a pseudo console has none, so only
ssh sessions get them there. A zoom that keeps the columns and rows does
not send the new pixels: the resize is sent when the cells change.

**Measured:** puritty under the gate's font, a local `python3` reading
`TIOCGWINSZ`: 24 80 720 408, the 9 by 17 cell. The ssh package's
`session-pty-pixels` and `session-resize-pixels` against OpenSSH's sshd:
the remote pty says 800 by 480, then 960 by 640 after a resize (68 of 68
cases pass).

## IM22 · Images in tmux `-CC` panes, measured (2026-11-17)

`bench/tmux/show.py --scenario images`: puritty attached to tmux 3.8 with
`-CC`, a 64 by 32 PNG (red left, green right) shown in a pane by chafa
1.18.2 and timg 1.6.3, each left to choose and told each protocol; each
program's output kept by `pipe-pane` to say what it sent.

- **What they choose.** Left to choose, both send Sixel in the pane (tmux
  answers their queries, puritty does not). Told Kitty, chafa sends plain
  Kitty and timg wraps it in tmux's passthrough (`ESC P tmux;` with each
  ESC inside doubled). Every one drew.
- **Passthrough needs nothing.** The doubled ESC ends the envelope's DCS,
  as a terminal's parser ends any string at ESC, and the sequence after it
  is read as it would be bare; the envelope's last `ESC \` is a stray ST.
  A Kitty image wrapped by hand drew the same, whatever tmux's
  `allow-passthrough` says, since a control client gets the pane's bytes
  before tmux reads them.
- **Detach and attach: the images are gone.** tmux sends a new client the
  panes' text, never their output again, so only images drawn after the
  attach are there. The guide says so.
- **`clear` in a pane is `CSI H CSI J CSI 3J`** (tmux-256color's), ED 0
  from the top left, not ED 2: Ghostty's rule takes no Kitty placement
  for it, so every image stayed under the new prompt. tmux's own rule
  (3.8's `image_check_line` and `image_check_area`) frees an image when
  any cell it covers is written or erased, a line inserted or deleted
  through it, and all of them on RI, a scroll down or a clear. For Sixel
  and iTerm2's images IM23 answers it; Kitty's in a `-CC` pane are
  `review.md` RV3.
- **iTerm2's image alone in a pane** drew in the 20 by 5 cells chafa asked
  for. chafa sized its TIFF by tmux's cell (16 by 32 pixels: 320 by 160),
  which puritty scales into the cells.

## IM23 · Text over an image drawn into the cells (2026-11-17)

A Sixel or iTerm2 image is drawn into the cells, as xterm and Windows
Terminal have it: a cell written or erased loses the image's pixels in
it. Windows Terminal erases them on a write (`TextBuffer::Replace`), on
ECH, EL, ED and DECERA (`ImageSlice::EraseCells`), and moves them with
the cells on ICH, DCH, IL, DL and scrolls (`CopyCells`, `CopyBlock`).
puritty, since IM19, kept them whole under the text, so a `clear` left
them on the screen (IM22).

**What it does now.** `Vt.Kitty.overwritten` takes a rectangle of the
screen's cells, and every image marked `textErases` (Sixel's and
iTerm2's; never Kitty's, which keep Ghostty's rule) under it records the
cells as a hole, in its placement's cells from the top left. Called by
the two fast print paths and `printPoint` (the cells just written), by
`eraseSpan` (EL, ECH, and the cursor's row of ED), by ED 0 and 1 for the
other rows, by ICH and DCH (the row from the cursor to the right margin)
and IL and DL (from the cursor's row to the bottom margin, between the
margins), and by DECALN. ICH, DCH, IL and DL take the cells they move
where Windows Terminal moves the pixels with them: a difference left. An
image whose every row is erased, or with more than 1024 holes, is gone.

The holes stay with the image; it is masked where its pixels leave the
core (`imageByKey`), each cell's pixels found as its placement draws it,
at its own size or scaled to its cells, with alpha 0. The image's key
carries a count of its erasures, so the window receives the new picture
once a frame while text changes it.

**Cost.** The call sites test `Array.isEmpty` of the placements before
calling, so a screen with none pays a few loads a run of text: 0.0% to
0.7% more instructions on twelve of the thirteen throughput inputs at
first, 1.4% on vte-unicode. Four of its first shapes made the terminal
copy, which IM24 found and changed; its numbers there are the whole
day's.

**Checked.** Nine tests in `vt/tests/src/Sixel.geng` (a write, a
character at a time making one hole, EL and ECH past the row's text, ED
0 from the top left taking the image, ED 1, rows lost one at a time,
ICH, DCH, IL and DL, text beside the image, a Kitty image left whole),
the pixel case `image-sixel-erase` (XY over two cells, EL across the
second row), and IM22's scenario, where `clear` now leaves no Sixel
image behind. `image-sixel-basic` was pinned again: its `cd`, written on
the image's last row of cells, now clears the one row of the image's
pixels under those two cells.

*Changed 2026-11-22* (the code review's VI5): an opaque Sixel or iTerm2
image drawn over the cells takes them from an image drawn into them
before, as text does, so the frames of an animation do not pile up under
each other in the store and the window's list. One with transparent pixels
leaves the one under it, which shows through. A vt test: five opaque
frames at the same cells leave one image, five transparent ones five.

## IM24 · Scrolling 3.6 times slower since IM14, and what fixed it (2026-11-17)

`harness/perf.py` had not been run since 11-14, and on 11-17 every
throughput input was over its record: vte-scrolling at 2,611 M
instructions against 1,417 M, the region inputs at 2.3 times theirs, and
in cycles scrolling took 3.6 times as long. The 11-14 core (`839d92f`),
built with today's compiler, gave the record's counts exactly, so the
cause was puritty's. Building each core commit since: 2bc73b0 (IM12, the
Kitty store) 1,035.8 M on top_region, as recorded; e30e689 (IM14,
placements moving with scroll regions) 2,351.9 M.

**What it was.** `perf record` on e30e689's build: 62% of instructions in
`memmove` and 18% in the collector's `minor_scan`, where 2bc73b0's had
none. geng-lang's `GENG_INPLACE_REPORT` (`m4-investigate.md`) gave 398
updates in place before and 66 after. IM14 planned the placements' move
from the terminal before the scroll (`imagesPlan`) and handed the same
terminal to `feedRegion`, `regionDown` and `scrollUpRegion`; a function's
parameter is its own only when every caller hands it over unshared, so
those took the terminal shared for every caller, and every scroll copied
the screen's cells, images or none. The same rule found four more today,
each a result not shown fresh, which spreads to every caller:

| where | what made it copy | now |
|---|---|---|
| `Scroll.lineFeed`, `reverseIndex`, `Dispatch` SU and SD (IM14) | the plan read the terminal before the scroll took it | numbers read before (`pushedRows`, the margins), and the placements moved after, from the scrolled terminal (`imagesMoved`, `Placed.scrollMoved`, which plans from the store and the margins and updates the terminal it read) |
| `Dispatch.xtsmgraphics` (IM19) | a local `answer` closing over the terminal | the text worked out, then one `reply` |
| `Kitty.overwritten` (IM23) | the fold's step closing over the store, and the terminal returned beside what was read of it | a top-level step (`holedIf`), and one update of the terminal |
| `Print.printPoint` (IM23) | the test after it, inside the recursion `printPoint`, `edgeWide` | the test in its callers, `printGraphic` and `printDecoded` |
| `Parse`'s two print paths (IM23) | the cursor read after the update it was passed beside | read into a `let` before |

With those, the report has 434 updates in place, and `memmove` is gone
from the profile. `feedRegion`, given a second caller for the images'
path, was no longer inlined into `lineFeed`, which cost the region inputs
9%; `feedImaged` has its own copy of it (`feedRegionImaged`).

**Where it stands**, against 2bc73b0's build (`--against`, instructions
and cycles):

| input | instructions | cycles |
|---|---|---|
| cup | +1.6% | +0.4% |
| gitlog | +2.2% | −0.6% |
| ls | +3.6% | +3.7% |
| vte-cursor_motion | +1.6% | +0.8% |
| vte-dense_cells | +0.7% | 0.0% |
| vte-light_cells | +6.4% | +1.5% |
| vte-scrolling | +2.3% | −0.2% |
| the four region inputs | +5.2% | +2.8% to +3.5% |
| vte-scrolling_fullscreen | +4.7% | +1.7% |
| vte-unicode | −0.1% | +1.7% |

The same rule caught `core-bench` itself when IT4 gave it an `images`
mode: the terminal chosen as `(if images then f else identity) <| Vt.new
…` passed through a function value, which is never shown fresh, and the
counts went back to 2,681 M; `withImages`, a plain function, put them
back to the table's.

So the gate still fails at its 1%, by what all of today's image work adds
to a screen with no image (IM12 to IM23): the parser's Sixel and iTerm2
states, the tests for placements, the larger store. The record is not
moved: what is left is to be found as this was, one decision at a time,
or the record moved with the reason written here. Until then `perf.py`
says so.

## IM25 · Placements through a resize that rewraps lines (2026-11-17)

IM14 left one difference from Ghostty: a resize that changes the width
reflows the main screen's lines, and Ghostty's placements, pinned to cells,
move with them, where the core kept each placement's absolute row and
column. An image drawn in the cells (Sixel's, iTerm2's) is a placement too,
so after a narrower or wider window it was off its text.

**Ghostty's rule** (`PageList.reflowRow`): a tracked pin, which a
placement's anchor is, moves with the cell it is on; one in the blanks past
a row's last text first has its column held to `new width - 1 - the column
the row begins writing at`, and the row is walked as far as it, the blanks
advancing without being written. The cursor is not such a pin: its blanks
are kept as cells. The test of it: a cursor after `0123456789abcdef` at 10
columns, through 6 and then 20, ends at column 16; a placement there at
column 11 (`0123456789` and `abcdef`'s row begins at column 4 of a 6
column row, so the pin is held to column 1, offset 11). The core's saved
cursor already had that rule (`Vt.Resize.joinLines`), Ghostty's saved
cursor being such a pin.

**How the core does it**, around the resize in `Vt.resize` rather than in
`Vt.Resize`'s reflow, which carries two points through sixteen places and
the scrollback's pages through their own recut:

- `pinsBefore`, for a change of width on the main screen with autowrap on
  and placements present: the rows from a few hundred above the highest
  placement to the screen's end (`rowsBetween`), each row's line by the
  wrap flags, and for each placement its line's distance in lines from the
  cursor's and its offset in its line, the blanks rule applied at the new
  width. Numbers alone, so that the resize takes the term unshared (IM24).
- `pinsAfter`, on the resized term: the rows read again from the cursor's
  line up, each line found that many lines above the cursor's, and the
  offset walked through its new rows (a wrapped row gives its width, less
  a spacer head it ends with). Read and updated in one function.

Lines keep their count through a reflow, which is why a line counted from
the cursor's is found again. A placement whose line has left the scrollback
or the rows read keeps its anchor.

**Checked**: `kitty-resize-reflow` now gives Ghostty's dump, its
divergence and `ghostty.txt` removed; two new cases agree with Ghostty:
`kitty-reflow-on-text` (placements on cells of a 26-character line through
8, 13 and 30 columns) and `kitty-reflow-scrollback` (a placement that the
narrowing pushes into the scrollback, then a widening). The replay binary
(`harness/dump/core-dump`) had not been built again since the morning, so
the replay runs of IM22 to IT4 tested the morning's core; built again, all
353 cases passed but this one, which then passed as above. The diff
fuzzer's (`harness/fuzz/vt-diff`) was older still, built at 06:22, so the
day's fuzz runs before this one tested the core from before IM19; built
again, 8 minutes, 142 inputs, 0 findings. The resize inputs of
`perf.py` are within their record.

**Not done** (then): the alternate screen shown during the resize; done
in IM27.

## IM26 · No image on the screen, no cost (2026-11-17)

Gilbert, 2026-11-17: slower with an image on the screen is understood, but
with none it is to be as fast as before images. After IM24 the throughput
inputs were still 0 to 6.4% over the build before images (2bc73b0) in
instructions.

**What it was**, found by taking the image code out of a copy one piece
at a time and counting (`perf stat -e instructions:u`, `setarch -R`):

- All of it was IM23's test in Parse's two fast paths for text
  (`printAscii`, `printUnicode`), and the extra test in `lineFeed` that
  IM14 added. The tests in `printGraphic`, in the erases and elsewhere cost
  nothing measurable.
- Not the work of the test, nor the copies IM24 removed: testing a Bool of
  the term in its place cost the same, and so did a branch to the image
  code that never ran. `ground` runs once a run of text, so anything at all
  it does more costs a few instructions a run, 3% of `vte-light_cells`,
  whose runs are short; and a call out of the fast path with the term,
  even one never taken, made `vte-scrolling_top_region` cost more again.

**What does it now**: the tests the hot loops already make.

- `plain`, which `ground` tests before it takes a run of text, now also
  says there are no placements (`Vt.Cursor.withPlain`). With an image on
  the screen, text goes a character at a time, by `printGraphic`, which
  tells the images of each cell it writes (IM23). The fast paths are as
  they were before images, with no image code in them.
- `scroll`, which `lineFeed` tests at the region's bottom, is no longer
  `scrollRegion` while there are placements (`withScroll`): a region's
  line feed with an image takes the other way, which moves the placements
  (`feedImaged`); without one, `lineFeed`'s three branches are as before.
- Both are found again where placements come and go: `Kitty.withStore`,
  which every placement added goes through, and the screens' swap; and
  once a read where `plain` is off (`Parse.feed`), for the last image gone
  by a scroll, a clip or an erase.

**Measured**, instructions in millions, the build before images, the
build before this change, and now:

| input | before images | before this | now |
|---|---|---|---|
| vte-light_cells | 261.4 | 278.1 | 261.4 |
| vte-scrolling_top_region | 1,035.8 | 1,089.2 | 1,035.8 |
| vte-scrolling | 1,417.7 | 1,449.9 | 1,418.0 |
| ls | 1,390.1 | 1,440.2 | 1,390.3 |
| vte-scrolling_fullscreen | 345.6 | 362.0 | 345.6 |
| cup | 1,645.1 | 1,671.9 | 1,645.7 |

The cost moved to text written while an image is on the screen, a
character at a time, which is what was asked.

## IM27 · Slower only for a picture text can erase, on the screen; and the alternate screen's resize (2026-11-17)

IM26 made any placement turn off the fast ways: text a character at a
time, a region's line feed by `feedImaged`. Gilbert, 2026-11-17: narrow it.

**What changed.** `Placed.onScreen` says whether a placement covers a row
at or below the screen's top: any, or one of an image drawn into the cells
(Sixel's, iTerm2's), which text erases (IM23).

- `plain` (`Cursor.withPlain`) asks the narrow question: a Kitty picture,
  which text never erases, or one in the scrollback, which text never
  reaches, leaves text its fast way.
- `withScroll` asks the wide one: a region's fast line feed is not taken
  while any picture is on the screen, since the region's scroll moves it
  (IM14); one in the scrollback leaves it.
- Both are found again once a read while there are placements
  (`Parse.feed`), for a picture scrolled off the screen.

`onScreen` is a loop with the store as an argument: its first form, an
`Array.any` with a closure over the store, made `withScroll`'s result not
fresh, and every update of the term copied (311 M instructions on
`vte-light_cells` against 261 M), as in IM24.

**Measured** (instructions in millions, `core-bench FILE images`, 200,000
lines of 62 characters, no clear), the commit before and now:

| text after | before | now |
|---|---|---|
| no picture | 605 | 605 |
| a Kitty picture, scrolled away | 7,268 | 606 |
| a Sixel picture, scrolled away | 11,586 | 662 |
| a Kitty picture kept by a scroll region | 7,853 | 1,208 |
| a Sixel picture kept by a scroll region | 12,169 | 12,172 |

So a Kitty picture, and any picture once scrolled away, costs text
nothing; a Kitty picture beside a region costs the region's line feeds
twice (`feedImaged`'s plan, 3,000 instructions a line). A Sixel or iTerm2
picture on the screen still makes text some 20 times slower: a character
at a time through `printGraphic`, each telling the images of its cell. That
is left (IM28, tried and not done): a second copy of the ground loop for that case,
taking runs with a hole each, would bring it near the fast way, with the
loop without images untouched.

**The alternate screen** (IM25's "not done"): `Vt.resize` now carries the
main screen's placements while the alternate screen is shown: its rows
read from the main screen (`mainRows`, a reader of a given screen's ring),
its cursor from `hidden`, its store from the `other` slot, and the moved
placements written back there. `kitty-reflow-alt-screen` (a placement on
the main screen's text, the alternate shown, 6 and then 20 columns, back)
agrees with Ghostty: column 12, its `c`. The diff fuzzer found the same at
5 rows putting the placement at column 4: the narrowing pushes the line
into the main screen's scrollback, and the readers took the scrollback's
size from `scrollbackRows`, which is 0 while the alternate screen is
shown; they take `Scroll.historyBound`, the main screen's, now, and
`kitty-reflow-alt-scrollback` keeps the case.

## IM28 · Runs of text beside a Sixel or iTerm2 picture: tried, not done (2026-11-18)

IM27 left text some 20 times slower while a picture text erases is on the
screen. Tried: a flag `textPlain` (`plain` without the picture test), and
for that case the run written at once and the picture's cells lost for the
run together (`Kitty.overwritten` over the run's span), not a character at
a time.

**What it gave**: a Sixel picture kept by a scroll region, 200,000 lines
of text, 12,172 M instructions to about 1,260 M, near the Kitty picture's
1,208 M.

**What it cost text without pictures** (instructions in millions, the
throughput inputs, against f20d778), through every shape tried:

| shape | light_cells | scrolling_top_region | scrolling | cup |
|---|---|---|---|---|
| f20d778 | 261.4 | 1,035.7 | 1,418.0 | 1,645.7 |
| a copy of `printAscii` in `ground`'s group | 295.5 | 1,113.1 | 1,498.0 | 1,717.7 |
| an empty wrapper, in the group, around the old branch | 286.1 | 1,041.1 | 1,423.3 | 1,669.9 |
| the hole first, then `printAscii` called a second time | 296.7 | 1,198.4 | 1,580.6 | 1,816.3 |
| the hole first, through `printAscii`'s one call | 301.5 | 1,025.1 | 1,409.9 | 1,644.5 |
| outside the group, with its own copies of `asciiRow` and `writeAscii` (the best) | 261.6 | 1,059.7 | 1,442.0 | 1,657.7 |
| the same, routed by `resume` to `groundMargined` | 261.7 | 1,051.7 | 1,434.0 | 1,677.7 |

The new code never runs on these inputs. The cost is clang's: each member
the group gains, and each hot function that gains a caller (`asciiRow`,
`writeAscii`, `printAscii`), changes how it compiles the loop's step
function. Taken apart, the best shape's hole alone costs nothing
(1,030.4, 1,412.6, 1,641.7), and its write alone all of it: a second
writer of runs is what the loop pays for.

**Decided** (Gilbert, 2026-11-18): not done. Text with no picture on the
screen, which is the measurement that matters, stays at the speed it had
before images; a Sixel or iTerm2 picture on the screen keeps text slow
until it scrolls away, as IM27 left it.

## IM29 · Real programs, in tmux and on Windows (2026-11-18)

Before 0.2.0 (`releasing.md` RL11): pictures from real programs, in a
shell, in plain tmux and under `tmux -CC`, on Linux and on Windows.

**How.** `bench/images/programs.py` runs puritty on Xvfb in each mode and
types into it (tmux's `send-keys`, or xdotool in a shell): gnuplot 6.0.5
(`sixelgd`, `kittycairo`), chafa 1.18 and timg 1.6 left to choose and told
each protocol, and yazi 26.9's preview, moved from one picture to the
next. With tmux the pane is split beside a picture, narrowed and zoomed;
in every mode the window is made small and large again, and `clear` run.
Each frame (PURITTY_SHOT) is counted for the test pictures' red, green or
blue, which no text has. `bench/images/windows.py` does the same on
Windows: `puritty.exe` on beelink1 connects with its built-in ssh client
to a tmux on nene, plain and `-CC`, and nene types into that tmux.

**Measured**: Linux 48 checks, Windows 15, all pass, with what tmux does
held as tmux's (below). puritty ran through every step, in every mode.

| | shell | plain tmux 3.8 | `tmux -CC` |
|---|---|---|---|
| gnuplot Sixel, chafa, timg, a JPEG | drawn | drawn | drawn |
| gnuplot Kitty, chafa Kitty and iTerm2 | drawn | dropped by tmux | drawn |
| the pane split beside a picture | | gone: tmux frees a resized pane's images (3.8 `screen.c:381`) | still drawn |
| the window made small and large | drawn | | drawn |
| yazi's preview, moved on | drawn | drawn (Sixel) | none (finding 2) |
| Windows, built-in ssh client | | as Linux | as Linux |

**The padding on Windows** (R20) shows in the frames: the text, the
pictures and tmux's status line sit 13 pixels in, 8 points at 120 dpi.
Windows' PURITTY_SHOT wrote the cells from the frame's top left, where
WM_PAINT puts them at (pad, pad), so it showed no padding; `write_shot`
now places them as the window does.

**Findings, for Gilbert** (1 and 2 since done, IM32 and IM33):

1. **Under `-CC`, pictures come out too large** for the cells tmux keeps
   for them. A control client never gives tmux a size in pixels, so tmux
   keeps its default cell, 16 by 32, and answers programs with it
   (`CSI 14t`, the pane's `TIOCGWINSZ`). chafa's 20 by 6 cells became
   320 by 192 pixels, which puritty drew pixel for pixel in its 9 by 17
   cells: 61,350 pixels against 17,340 in a shell, 1.8 times wider and
   taller. tmux moves its cursor by its own cells, so the text after a
   picture lands on its lower part, which IM23 then erases: gnuplot's
   plots with `scroll` came out cut and in strips. tmux says the cell it
   assumes (`#{window_cell_width}`, `#{window_cell_height}`, 3.8
   `format.c:3158`); a pane's core could take a picture's pixels in
   those cells and draw it scaled into its own, as plain tmux does for
   Sixel (`sixel_scale`). That keeps puritty's rows and tmux's together.
2. **Under `-CC`, questions in tmux's passthrough get no answer.** yazi
   asks the terminal through `ESC P tmux;` (its version, Kitty's probe,
   Sixel); in plain tmux they reach puritty, which answers ("puritty
   0.1.1", Kitty and Sixel: yazi chooses Sixel), but a `-CC` pane's
   terminal answers nothing (`TmuxMode`: "tmux answered their programs
   already"), and passthrough is the one case tmux does not. yazi then
   finds no graphics and shows no preview, and is slow to start and to
   quit, waiting out its questions. puritty could answer only what came
   inside the envelope, sending it into the pane (`send-keys -H`).
3. **RV3 with real programs**: under `-CC`, gnuplot's and chafa's Kitty
   pictures stayed after `clear` and piled up over what followed.
   Decided and done in IM30.

**tmux's own, held as such**: plain tmux 3.8 drops a Kitty or iTerm2
picture not wrapped for passthrough, frees a pane's pictures when the
pane is resized, and scales a Sixel picture from the window's pixel size
to the client's; a session made detached keeps 16 by 32 until a client
resizes it, so the harness's plain-tmux pictures are smaller than a
shell's (11,799 pixels against 41,131).

**The website's shot.** `programs.py --showcase` draws gnuplot's plots at
144 dpi in Fira Code and Ghostty's colors: in a shell, by Kitty's
protocol and by Sixel, and in two `-CC` panes (which finding 1 spoils
for now). gnuplot's `scroll` puts each plot under its command, where its
default, `anchor`, sends `CSI H` first and draws at the top left.
`docs/images/gnuplot.png` is the shell's, by Kitty's protocol, for the
home page with 0.2.0; the Sixel one shows the edge of its background,
Sixel's 256 colors not quite Ghostty's.

## IM30 · In tmux's panes, `clear` takes Kitty's pictures (2026-11-18)

*Gilbert, 2026-11-18*, on `review.md` RV3 after IM29: "Clear should
remove them. I think that's the more logical approach."

**What it does.** A pane's terminal under `-CC` draws Kitty's pictures
into its cells, as every terminal draws Sixel's and iTerm2's (IM23): a
cell written or erased loses the picture there, ICH, DCH, IL and DL move
or take it, and tmux's `clear` (ED 0 from the top left) takes it whole.
An embedder setting, `kittyErases` (`Vt.withKittyErases`), marks each
Kitty image loaded as `textErases`; `TmuxMode.celledFrom` turns it on for
every pane. puritty's own window and the oracle's terminal keep Ghostty's
rule, where a Kitty picture stays under text and only ED 2 or a deletion
takes it, so the replay corpus is unchanged.

**Why the cells' way and not tmux's.** tmux (master, which has Kitty's
pictures) frees a whole picture when any cell of it is written; the
panes already treat Sixel's and iTerm2's pictures by the cell, so a
pane's three kinds now behave alike, and `clear`, which is what was
asked, takes each of them whole either way.

**The cost**: a pane's Kitty picture on the screen sends text a
character at a time, as a Sixel picture does (IM27, IM28), in that pane
only.

**Checked**: two vt tests (text over a pane's Kitty picture takes those
cells; ED 0 from the top left takes it), 163 in all; and
`bench/images/programs.py --mode cc`, whose `clear` after gnuplot's and
chafa's Kitty pictures is now held to leave none. chafa's goes; when
gnuplot's picture was drawn twice (IM31) the second stays, and the check
fails on it, as it should until IM31 is found.

## IM31 · Under `-CC`, gnuplot's Kitty picture sometimes drawn twice (2026-11-18, found and fixed)

Found by IM29's runs: in a `-CC` pane, `gnuplot` with `kittycairo` drew
its plot twice in one run of three (84,160 green pixels against 41,554),
the second copy below the prompt; after `clear` the second stays, moved
down with the scrolled rows. It was so before IM30.

**What it is not.** gnuplot sends one picture (`pipe-pane` of its
output: `CSI 0 J`, `CSI H`, one `a=T` APC, `CSI 0 J`), and `cat` of
those bytes into the same pane never doubled; a shell never doubled; with
the diagnostic log on it did not happen in the runs made. So it hangs on
timing, and on gnuplot's own writes (several, a tty's) rather than the
bytes. That it moves with scrolled rows suggests the window's copy of
scrolled pixels (`renderer.md`) carrying a picture's pixels where the
canvas no longer has one.

**Found.** With IM32's cell, chafa's picture in a `-CC` pane, then
`seq 1 12`, left a second picture every time; frames read 30 ms apart
showed it in the first frame after the scroll, seven rows below where the
picture had been, the scroll's own seven rows. The core held one
placement where it should be (a vt probe: row 16, then row 9). It was
the window: View finds a scroll by the rows' text (`searchK`) and moves
the band with one `CopyArea`, which carries whatever pixels are in it,
pictures too; it then draws again the cells of the placements that came,
went or moved. The rows under a Sixel picture are blank, and blank rows
match blank rows at any shift, so the band found may move the rows the
picture was on where its placement did not go: its pixels landed on rows
nothing drew again. Text drawn there later painted its own cells only,
which is why the copy looked holed.

**Fixed** (`View`): after a band's copy, the cells where it put each
placement drawn the frame before (`shiftedUp`, the band's `k` rows up)
are forgotten as well, so they are drawn again, and a placement there is
drawn over them. Measured: the picture scrolled 12 lines and then away
gives 18,054, 16,830, 0 red pixels (it was 18,054, 30,600, 15,147);
gnuplot's Kitty plot five times, one picture each time, and `clear` takes
it. It was the window's, so the window's own terminal could meet it too,
in any program that leaves blank rows under a picture and scrolls.

## IM32 · Under `-CC`, pictures in tmux's cell, drawn in puritty's (2026-11-18)

Gilbert, on IM29's first finding: agreed. A control client gives tmux no
size in pixels, so tmux takes its default cell, 16 by 32, for every window
a control client alone shows, and tells the panes' programs that
(`CSI 14t`, `TIOCGWINSZ`); they size their pictures by it, and tmux's rows
hold them by it.

**What it does.** `TmuxMode` reads the cell tmux takes, with each pane's
state (`#{window_cell_width}`, `#{window_cell_height}`, tmux 3.3 on; empty
before, and the window's own cell kept), and gives each pane's terminal
that cell (`celled`), so a picture covers the rows tmux gives it. The
canvas takes the window's cell, and `Vt.composeStyled` scales each pane's
placement's drawn size and offsets from the pane's cell to the canvas's
(`paneImages`): X11's renderer draws a picture at that size and cuts it to
its cells, so unscaled it would be cut.

**Measured** (`bench/images/programs.py`, the scroll probe): chafa's 20 by
6 cells in a `-CC` pane, 18,054 red pixels, where a shell gives 17,340 and
it was 61,350; gnuplot's plots and timg's no larger than their cells.

## IM33 · Under `-CC`, what a program asks past tmux is answered (2026-11-18)

Gilbert, on IM29's second finding: "#2 sounds right, we should do it; but
do a search to see if there are other programs besides yazi that do
this". Read in their sources: **yazi**, **snacks.nvim** (folke's Neovim
collection: everything it writes inside tmux, its `CSI > q` among it,
unless tmux's `extended-keys` is on) and **ratatui-image** (the picture
library of Rust's terminal programs: its whole probe, Kitty's `a=q`, the
Sixel probe, the cell size) wrap their questions in tmux's passthrough.
kitty's `icat` skips its probe inside tmux; timg and chafa ask bare, which
tmux answers; neovim wraps only its cursor color; image.nvim asks tmux's
commands and the pty.

**What it does.** A control client gets a pane's bytes before tmux reads
them; tmux answers a bare question itself, and sends what is inside an
envelope to no terminal of a control client's. So `TmuxMode` cuts each
`%output` with `Tmux.Passthrough.split` into the parts outside an envelope
and the sequences inside one (ESCs single again; an envelope cut by the
reads carried in a `Scan` per pane): outside, fed as before, the replies
dropped; inside, fed to the pane's terminal taken out of the panes and set
back (`feedAnswering`), what it answers sent into the pane (`send-keys
-H`). The panes' terminals now say what the window's says (`setEmbedder`:
puritty's name and version, DA1 with Sixel, the colors), with IM30's
Kitty pictures in the cells.

**Measured**: yazi in a `-CC` pane now finds Sixel and shows its previews
(it found none, and was slow to start and to quit, waiting out its
questions); `programs.py`, 52 checks in the three modes, all pass. tmux
suite: the envelope read whole, cut at every byte, a DCS not tmux's left
outside (129).

## IM34 · snacks.nvim and ratatui-image: Kitty's pictures are placeholders (2026-11-18)

Gilbert: "let's do more testing of our image support with snacks.vim and
ratatui-image". `bench/images/apps.py` runs each in a shell, plain tmux
and tmux `-CC`, as `programs.py` runs its programs, counting the test
picture's blue: snacks.nvim (882c996) in neovim 0.12.5 with a picture
file open, and ratatui-image's demo (5d350c6), whose five panels show one
picture fixed, sliced, fitted, cropped and scaled.

**Both draw Kitty's pictures with Unicode placeholders**, which puritty
does not have. The picture is sent as a virtual placement (`U=1`), and the
cells it covers are written as U+10EEEE, its row and column in combining
marks and its id in the foreground color; the terminal draws the picture
in those cells. puritty shows the characters, a box each, where the
picture belongs:
- ratatui-image's Kitty is placeholders only (`src/protocol/kitty.rs`),
  and Kitty is the first it takes when the terminal answers Kitty's `a=q`,
  as puritty does, before Sixel; it leaves Kitty out only for WezTerm and
  Konsole, by their variables, as getting placeholders wrong. So **every
  ratatui-image program shows boxes in puritty**, where without Kitty's
  answer it would use Sixel.
- snacks.nvim takes only the terminals it knows by XTVERSION's name:
  kitty and Ghostty with placeholders, WezTerm with direct placements
  (`lua/snacks/image/terminal.lua`). puritty is not on the list, so it
  says "terminal does not support the kitty graphics protocol" and shows
  none, unless told (`SNACKS_GHOSTTY=1`: boxes; `SNACKS_WEZTERM=1`: the
  picture).

**What works**, 26 checks, all pass: snacks.nvim told it is in WezTerm
shows the picture in the three modes (36701 blue pixels in a shell, 33044
in tmux) and it goes when neovim quits; the demo with Sixel or iTerm2
forced (`bench/images/ratatui-demo.patch`: `DEMO_PROTOCOL`, and
`DEMO_IMAGE` for the picture) shows it in all five panels in the three
modes, and every picture goes when it quits. Both ask through tmux's
passthrough, which IM33 answers: under `-CC` the demo finds Kitty and
the cell (16×32, tmux's, IM32) as in plain tmux.

**Under `-CC` a picture at its own size is smaller.** The demo's fixed and
cropped panels draw the picture at its pixels: in tmux's 16×32 cell it
covers 16 columns where plain tmux's 9×17 gives 28 (66159 blue pixels
against 106620). This is IM32 as decided: the program is told tmux's cell,
and a control client has no way to tell tmux its own.

**Decision left to Gilbert: Kitty's Unicode placeholders.** Until puritty
has them, its answer to Kitty's question costs ratatui-image's programs
their pictures. Two ways: implement them (a virtual placement kept by
id; a cell whose character is U+10EEEE drawn as the part of that picture
its marks and color name), as kitty and Ghostty have; or, for 0.2.0, stop
answering Kitty's `a=q`, which turns ratatui-image to Sixel but changes
what the other programs choose too, not yet measured. Decided: implemented
(IM35).

## IM35 · Kitty's Unicode placeholders (2026-11-18)

Gilbert, on IM34's decision: "yes, let's implement it". Ported from
Ghostty, the core's oracle, which has them: `graphics_unicode.zig`
(`IncompletePlacement`, `renderPlacement`, the diacritics),
`graphics_storage.zig`'s `placeholderTarget`, `render.zig`'s
`PlaceholderDecoder` and its runs.

**How it works.** A virtual placement (`a=p` or `a=T` with `U=1`) was
already kept and never drawn. It is drawn where cells hold U+10EEEE: each
cell names its image in its foreground color (a palette index's number,
or an RGB color's 24 bits; a third mark gives the high byte), its
placement in its underline color (0 for any), and the row and column of
the placement's grid it shows in its first two marks, from Kitty's table
of 297 combining marks. A cell that leaves out its row or column continues
the run to its left. `Vt.Placeholder` reads the cells, cuts each row's
into runs, and fits a run's piece as Ghostty's `renderPlacement` does: the
whole image fitted into the placement's grid (`c`, `r`, or the image's
own size in cells) keeping its aspect ratio and centred, the run's cells
showing their columns of one of its rows. `Vt.Kitty.placeholderShown`
finds the virtual placement a run shows (with a placement id, that one;
without, the image's, one given an id before the terminal's own, then
the lowest id) and makes the run a `Shown`, under the text, one row tall,
as Ghostty draws them (z -1). `Vt.placeholderPlacements` reads the view's
rows, the scrollback's when scrolled back, and View draws them with the
placements and the -CC canvas composes them with its panes'. The cell
itself is drawn blank, as Ghostty's shaper draws it.

**What it costs without them.** The rows are read only when the shown
screen has a virtual placement, which is all placeholder cells can show:
a terminal with none pays one look at its placements a frame, and View one
comparison a cell drawn.

**Because the picture is text**, what moves or takes the text moves or
takes the picture: scrolling, the scrollback, `clear`, a line erased or
overwritten, tmux's panes. None of it needs code of its own. (Under `-CC`
a reattach rebuilds the panes from tmux's capture, and the image the
cells name was sent before it: as for any picture, IM18, it is gone.)

**Measured.** Eleven tests in the core (174): Ghostty's three
`renderPlacement` cases, their numbers kept (the dog of 500 by 306 in
grids of 4×2, 2×2 with a run wider than the grid, and 1×1); a cell's
reading; runs continued, ended by a gap, another image or a column that
does not follow; the high byte; a terminal fed a virtual placement and
its cells, a piece a row, under the text; nothing without the placement;
a row erased taking its piece; a view scrolled back. `bench/images/apps.py`,
28 checks in a shell, plain tmux and `-CC`: ratatui-image's demo by its
own choice, Kitty with placeholders, shows the picture in its five panels
(107106 blue pixels, as by Sixel and iTerm2), and snacks.nvim told it is
in Ghostty shows it (35221 in a shell). snacks.nvim still shows nothing
unless told: it knows terminals by XTVERSION's name, and puritty's is not
on its list.

## IM10 · The user guide, drafted

Kept here, not in `docs/user/` (which `site/sync.py` publishes whole),
until the first protocol works; then it moves to `docs/user/images.md`.
*Moved, 2026-11-18: `docs/user/images.md`, after the tmux guide, with
what chafa, timg and snacks.nvim need told since they know terminals by
name (IM17, IM34). The memory limit below is not a setting: it is 320 MB
(`Main.imageLimit`), and the guide says so.*

> **# Images in the terminal**
>
> Programs can show pictures in puritty: an image viewer such as `chafa`
> or `timg`, a file manager such as `yazi`, plots from `gnuplot`. They
> send the picture in one of three ways, and puritty understands all
> three: **Sixel**, **Kitty graphics** and **iTerm2's inline images**.
> There is nothing to install or turn on; most programs ask the terminal
> which it supports and choose. Kitty's way includes its *placeholders*,
> which Neovim's snacks.nvim and the Rust programs built on ratatui-image
> use: the picture is drawn under special characters in the text, so it
> scrolls and is erased with the text around it. snacks.nvim only turns
> its pictures on for terminals it knows by name; start Neovim with
> `SNACKS_GHOSTTY=1` set to have it use them in puritty.
>
> **Over ssh** it works the same: the picture travels in the program's
> output.
>
> **In tmux.** With puritty's tmux integration (`tmux -CC`), pictures
> work in any tmux, from any of the three ways. Two things are tmux's,
> not puritty's: a picture shown before you attached, or before you
> reconnected, does not come back (tmux keeps only the text), and a
> program asks *tmux* which way to send pictures, so under an older tmux
> it may send none unless told (`chafa -f sixel`). A program that wraps
> its picture for tmux (`timg` does) works too, whatever tmux's
> `allow-passthrough` says. In plain tmux (without `-CC`), pictures need
> tmux 3.4 or later built with Sixel.
>
> **Text over a picture.** Text written over a Sixel or iTerm2 picture
> takes the picture's place in those cells, and erasing cells (`clear`,
> deleting a line) erases the picture there too, as in xterm. A Kitty
> picture stays until the program removes it or the screen is cleared;
> in tmux's panes (`tmux -CC`) it behaves as a Sixel picture does, so
> tmux's `clear` takes it.
>
> **Limits.** A remote program can't make puritty open your files: it
> must send the picture itself. Very large pictures are refused, and
> when pictures together use more memory than the limit in the settings
> (Advanced), the oldest ones no longer on screen go first.

## IM36 · The home page's picture: gnuplot's seashell (2026-11-18)

Gilbert, 2026-11-18: the home page should show the new graphics, with
gnuplot for one picture, and the script offered too.

- **The picture** (`docs/images/seashell.png`, copied to the site by
  `site/sync.py`): a seashell, a parametric surface lit by `pm3d`
  (`depthorder`, `lighting`) in a sunset palette, drawn by gnuplot 6.0.5's
  `kittycairo` in puritty on Xvfb, under the command that drew it, at
  144 dpi in Fira Code and Ghostty's colors, as the site's other shots
  are. `bench/images/programs.py --seashell` draws it again.
- **The script** (`site/static/plots/seashell.gp`) is the file readers
  download, and the shot is drawn from it, its `set term` line alone made
  the shot's size, so the two cannot drift apart. It is commented, its
  lines fit the page's box (68 characters at most, gnuplot's `\` for the
  long ones; the same picture as before they were broken), and it has a
  commented `sixelgd` line for a gnuplot built without cairo. Both
  terminal lines were run.
- **On the page**: the second feature, "Plots and pictures, right in the
  terminal", with "Show the script (seashell.gp)" folded under the
  picture (`<details>`, no script). The template reads the file into the
  fold (`load_data`) and links to it. A feature names one with
  `script`. The picture's column no longer widens when the fold opens
  (`min-width: 0`), and with it open the text stays at the top. Looked at
  in headless Chromium, dark and light, and at a phone's width.
- The features after it changed sides: the template alternates them by
  their place, and this one is second (Gilbert: fine).


## IM37 · A raw Kitty load is inflated only to its declared size (2026-11-23)

The code review's VI4, in part. Each decoder's limit is on the pixels it
makes, but its working storage is several times that. The review's
figure was ten times; measured here it is 2.4 to 5. Measured with
`harness/dump/core-dump` built with the app's limits (320 MB, Sixel and
iTerm2 on), peak RSS by `/usr/bin/time`:

| input | its bytes | pixels | peak |
|---|---|---|---|
| Kitty `f=32,o=z`, 5000 by 5000 | 130 KB | 100 MB | 263 MB |
| Kitty `f=32,o=z`, 10000 by 10000, past the 320 MB limit | 389 KB | 400 MB | 941 MB, then refused |
| Kitty `f=32,o=z`, declared 100 by 100, 400 MB of zeros | 389 KB | | 959 MB, then refused |
| iTerm2 JPEG, 4000 by 3000 | 189 KB | 48 MB | 241 MB |
| iTerm2 JPEG, 10000 by 8000 | 1.25 MB | 320 MB | 1.36 GB |
| iTerm2 GIF, 4000 by 3000 | 9.7 KB | 48 MB | 234 MB |
| iTerm2 GIF, 10000 by 8000 | 59 KB | 320 MB | 1.60 GB |

The two refused Kitty loads are pure waste. Ghostty inflates a load to
its 400 MiB before checking its size, and so did the core. Now
`Kitty.loadedWithin` does three things for a raw load (`f=24` or `f=32`):

- Wrong dimensions (none, or past 10,000) are answered as `sized`
  answers them, without inflating.
- A declared size past the store's limit is `ENOMEM`, as `addImage`
  answers it, without inflating. `a=q` is not held to the store, as
  before.
- Inflating stops one byte past the declared size. A stream that goes
  past it is `EINVAL: invalid data`, `sized`'s answer for a wrong length.

Ghostty's answers differ only for a stream that is corrupt or too long:
Ghostty may say "decompression failed" where the core now gives the size
answer. PNG (`f=100`) is as before: its size is in its header.

With these, the 10000-by-10000 load peaks at 11 MB and the 100-by-100
bomb at 12 MB, both answered at once. The 5000-by-5000 load is
unchanged (263 to 272 MB over runs).

**Left, for Gilbert** (he chose the rewrite, IM39): an image inside the limit still costs up to five
times its pixels while it is decoded. A JPEG or GIF of 320 MB of pixels,
from a file of 59 KB to 1.25 MB, peaks at 1.4 to 1.6 GB. There are two
ways:

- Decode into bytes rather than builders of words. That is a rewrite of
  `Vt.Jpeg`, `Vt.Gif`, `Vt.Png` and `Vt.Inflate`, and refuses nothing.
- Hold each decode to a working budget, which refuses images the limit
  now takes. At five times, a 1 GB budget refuses past 200 MB of pixels:
  50 megapixels, larger than most cameras' photos, smaller than the
  10000-by-8000 the dimensions allow.

Tested: vt's Replies suite, "a raw zlib load is held to its declared
size": six loads answered as before the change, each as Ghostty answers
it (longer than declared, exact, no width, too wide, past the store, a
query past the store). The replay gate's core side passes 357 of 357. It
could not be held to Ghostty on gmktec7: `vendor/ghostty` there is at
Ghostty's main branch (`d8619f1bc`), not v1.4.0, and the oracle's
patches do not apply (the six that did were reversed).


## IM38 · A picture's file on Windows must be on a drive of this machine (2026-11-24)

The rest of the code review's VI11. KG9's first fix (2026-11-22) refuses
a path that begins with two separators (`\\host\share`, `\\?\`, `\\.\`)
before it is opened. A mapped network drive is a share by another name:
`Z:\x.png` with `Z:` mapped makes Windows sign in to that server as the
user, as `\\host\share` would.

Now, before `realPath` opens anything, `ImageFile.read` asks
`Platform.localDrive`. On Windows this is the win32 package's
`Drives.isLocal`, `GetDriveTypeW` on the path's drive letter's root only.
A fixed, removable or optical drive, or a RAM disk, is local. A network
drive, a letter with no drive, and a path without a drive letter (`\x`,
which is on the current drive, whatever that is) are refused, `EPERM`.
On Linux every absolute path is local, network mounts being the
system's to make. After `realPath`, a resolved path that begins with two
separators is refused too, so a local link that leads to a share is not
read. Opening the link to resolve it may still reach the share. A remote
program cannot make such a link on this machine.

The setting's text (`[images] read_files`, English and Korean) now says
what KG9 says: the answers tell a program which files exist.

Tested: the app's `drives` suite, run on Linux and, through `units.py`,
on Windows (beelink1). On Windows: `C:\Windows\win.ini` and
`c:/Windows/win.ini` are local; `\Windows\win.ini` and `Windows\win.ini`
are not. On Linux: `/etc/hostname` and `/tmp/x.png` are local. A mapped
network drive was not made on beelink1 to try.

## IM39 · The decoders write bytes, and each image once (2026-11-25)

The rest of the code review's VI4, which IM37 left: an image inside the
limit still cost up to five times its pixels while it was decoded.
Gilbert chose the rewrite, which refuses nothing, over a working budget.

Natively an `Int` in an array is four bytes, an `Int16` two and a
`UInt8` one, and `Builder.toArray` freezes a builder in place, but
`Bytes.fromUInt8s` copies. The old decoders kept samples and indices as
`Int`s and built each image as a `Builder UInt8` copied into `Bytes` at
the end. Now:

- **Inflate** writes its output once, into a `Bytes.Builder` given the
  size the caller expects (PNG's rows, Kitty's declared size, four times
  the input for a compressed `f=100`), so it does not double as it grows
  and is not copied at the end. A distance is copied from a window of the
  last 32 KiB, a `Builder UInt8` beside it.
- **PNG** unfilters a row against the row above alone. Without
  interlacing each row is made RGBA as it is unfiltered and none is kept;
  with Adam7 each pass's rows are kept, a byte each, and the pixels are
  taken from them row by row.
- **JPEG** keeps its planes a byte a sample, and a progressive file's
  coefficients two bytes each, as libjpeg's and stb_image's `short`. Only
  a damaged file reaches past 16 bits, where they wrap as theirs do.
  The colours, and Exif's turn of them, are written into `Bytes` once.
- **GIF** keeps its colour indices a byte each and reads an interlaced
  frame's rows where they were decoded, rather than copying them into
  order. A first code past 255, which only 8-bit codes can send and no
  index is, now ends the data; before, it drew one clear pixel and went
  on.
- **iTerm2's** resampling writes `Bytes` too.

Measured as IM37 measured, `harness/dump/core-dump` built with the app's
limits (320 MB, Sixel and iTerm2 on), peak RSS by `/usr/bin/time`:

| input | its bytes | pixels | before | after |
|---|---|---|---|---|
| iTerm2 JPEG, 4000 by 3000 | 189 KB | 48 MB | 203 MB | 76 MB |
| iTerm2 JPEG, 10000 by 8000 | 1.25 MB | 320 MB | 1.36 GB | 448 MB |
| iTerm2 JPEG progressive, 10000 by 8000 | 9.2 MB | 320 MB | 1.88 GB | 751 MB |
| iTerm2 JPEG turned by Exif, 4000 by 3000 | 1.7 MB | 48 MB | 321 MB | 132 MB |
| iTerm2 GIF, 4000 by 3000 | 9.7 KB | 48 MB | 233 MB | 69 MB |
| iTerm2 GIF, 10000 by 8000 | 59 KB | 320 MB | 1.61 GB | 402 MB |
| iTerm2 PNG, 4000 by 3000 | 55 KB | 48 MB | 399 MB | 104 MB |
| iTerm2 PNG, 8900 by 8900 | 332 KB | 317 MB | 2.61 GB | 799 MB |
| Kitty `f=32,o=z`, 5000 by 5000 | 130 KB | 100 MB | 263 MB | 108 MB |

The largest is now 2.5 times its pixels, a progressive JPEG's: its
coefficients (1.5 a pixel at 4:2:0, two bytes each), its planes and the
pixels. A PNG keeps its inflated rows and its pixels, so about twice.

Time is the same or less for each, except the Kitty load: 1.02 s before,
1.12 s after (three runs each), since every byte inflated is also written
into the window. A first form made a record for each byte written and
took 1.35 s; the loops now carry the output and the window as two
arguments. The 8900-by-8900 PNG went from 7.84 s to 6.16 s.

Tested: 288 images, every one decoded to the same pixels before and
after (the dump's hash of them): JPEG baseline and progressive at
4:4:4, 4:2:2 and 4:2:0, grey, and each Exif orientation; PNG of every
colour type, 1-bit to 16-bit, a palette with tRNS, Adam7 of six kinds,
each also as a Kitty `f=100` load at one size; GIF plain and interlaced
with a transparent index; Kitty `f=32` and `f=24` with `o=z` at three
compression levels; at seven sizes from 1 by 1 to 101 by 67. vt's Gif
suite gains two: indices 7 and 200 by 8-bit codes, and the first code
past 255, which the old decoder fails. The vt suites pass 234 of 234 on
node, Linux and Windows; the replay gate's core side 358 of 358.

Sixel's painting (`Vt.Sixel`) still builds a `Builder UInt8` and copies
it into `Bytes`, twice its pixels at the end; the review did not name it
and it is left.

## IM40 · Inflate and PNG held as zlib and libpng hold them (2026-11-25)

The code review's VI16, VI17 and VI18.

**VI16, an incomplete code.** `Inflate` builds a Huffman code after
puff.c, but refused a set of lengths only when it was over-subscribed;
an incomplete one, some codes never given out, was used as it was.
puff.c and zlib refuse a dynamic block's code-length code unless it is
complete, and its literal/length and distance codes unless complete or
of one code at most, of length 1. Now `dynamicCode` does as they do; the
fixed block's distance code, 30 codes of length 5, is incomplete by the
format, and is built as before. A stream made by hand for it, "AAA" in a
dynamic block whose code-length code gives symbol 1 length 1 and 18
length 2, one code of length 2 left over: Python's zlib answers "invalid
code lengths set", and its twin with 17 given that code, "AAA". vt's
Replies suite loads both as Kitty's `f=24,o=z` (245): the twin `OK`, the
incomplete `EINVAL: decompression failed` as Ghostty (zlib) answers it;
the old code answered `OK` to both.

**VI17, PNG's chunks.** A PLTE not of one to 256 entries of three bytes,
a second IHDR, and a PLTE after the image data were taken; each is now
refused, as the PNG specification has them and libpng refuses them. An
index past the palette is drawn opaque black, as libpng draws it after
its benign error and as the core drew it until IM39: IM39's rewrite
wrote the palette's bytes through `Bytes.Builder.pushLast`, which keeps
the low eight bits of `byteAt`'s -1 for a byte past the end, where
`UInt8.fromInt` had made it 0, so such a pixel was white. The 288
images of IM39 had none. It is now a branch of its own. vt's Replies
suite holds the three refusals and the two palettes' `OK` (Kitty
`f=100`), its Iterm suite the black (247); the code before failed both,
its Kitty load answering `OK` to the four-byte PLTE and the late PLTE
and its pixel white. Pillow takes all three files that are now refused;
what wuffs, Ghostty's PNG decoder, answers is for nene's oracle.

**VI18, CRC-32.** Each chunk's CRC was worked eight steps a byte, and for
every chunk, though only a critical one's is checked. Now only a
critical chunk's is, a byte a step through zlib's table of 256. The
table is written out: made at the top level by 256 calls, it was more
than the refinement checker's memory ("JS heap out of memory"). A
2000-by-2000 PNG of noise (6.0 MB) through iTerm2: 0.47 to 0.48 s
before, 0.45 s after, the same pixels.

## IM41 · A shown image found by the id its key carries (2026-11-25)

The rest of the code review's VI9 (2026-11-22 took the masking out of
`hasKey`). `imageByKey` and `hasKey` found the image a placement's key
names by building every shown image's key and comparing, and the view
asks for every placement in view and every image it has sent, each
frame: with N images, N × N keys a frame. Now `shownByKey` reads the id
from the key (`0:ID:GENERATION[.ERASURES]`), takes that one image from
the store's `Dict`, and holds its key to the one wanted; an id that does
not read back as an `Int` (past 2^31 - 1) is found by every image's key
as before. The masked pixels are still made where an image is sent, and
not cached.

Measured with `harness/dump/core-dump` built to draw N frames of 100 by
40 after 300 Kitty images of 2 by 2 were placed (`a=T`): 1,000 frames
3.33 to 3.38 s before, 0.34 to 0.35 s after. The display lists are the
same, by a checksum of their bytes over three frames, for those 300 and
for five with ids 7, 2^31 - 1, 2^31, 4,000,000,000 and 2^32 - 1, one
of them written over so that its pixels are masked.

## IM42 · Every placement of a frame is drawn (2026-11-26)

The code review's X22. `pt_frame` kept a frame's image placements (record
0x0C) in an array of 256 and dropped the rest, though their rows were
counted as drawn: a frame with more (a grid of thumbnails, many small
Kitty placements redrawn after a resize) left the ones past 256 missing
until their cells were drawn again for another reason. The array now
grows, and is kept from frame to frame. No limit on placements is
documented, and none is meant.

**Tested**: `packages/text/tests/cases.sh` (renderer.md R25) gives
`pt_frame` an image of one pixel placed in 300 cells. Before, 256 were
drawn; now 300.

## IM43 · A picture's source offset, checked (2026-11-26)

The code review's X23 reckoned that an image's source origin, which
RENDER's Composite takes as an INT16, would wrap for an image taller
than 32,767 pixels scrolled past that. The core holds an image to 10,000
pixels a side (IM5), so the unscaled path's offset into it fits. The
scaled path's offset is in the target's pixels, which can be larger: a
placement of 2,500 rows is 40,000 pixels at 16 a row. **Measured**: the
pixel gate's new `image-iterm-scaled-far` shows a 2 by 300 image, red
over blue, 2,500 rows tall, so that only its last rows are on the screen;
it is drawn blue, its bottom, as it should be. Why it does not wrap (the
placement's source rectangle cut by the view, most likely) was not
traced. Left as it is, with the case pinned. Xvfb was also asked for a
pixmap of 1 by 32,768 and refused it (BadAlloc), as it gives 32,767: a
picture past that could not be made at all, which the core's limit keeps
from arising.

## IM44 · A temporary file always removed, and an image file read once (2026-11-26)

The code review's MB16, in part. `ImageFile.read` loads a file a program
names (Kitty's `t=f` and `t=t`). Its comment said a temporary file is
removed once its checks pass, read or not; the removal came only after a
read that worked, so a failed open, seek or read, "not a regular file"
and "too large" all left it. Now it is removed in every way the read
ends once its name and folder have passed. The file's kind and size,
taken from its path before it is opened, are checked again on the handle
opened, so another file put in its place between is not read; and the
read cuts its last piece to fit and puts the pieces together once,
where it put them together and then cut a copy, two copies of a load of
up to 400 MB.

Left: a FIFO put in the file's place between the check and the open
still holds the loop at the open, which no check before it can prevent
without an open that does not wait; and a load is still held to
Ghostty's 400 MB, not to the images' limit (320 MB).

**Tested** (the app's native suite, 631): a temporary file named for the
protocol in /tmp, mode 000 so that its open fails. Before, the read
failed and the file was there; now it fails and the file is gone.

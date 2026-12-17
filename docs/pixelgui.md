# PixelGUI in puritty

[PixelGUI](https://pixelgui.com/) (`@zenbu-labs/pixel` on npm, source in
`zenbu-labs/terminal-browser` under `pixel/`) is a library for graphical
programs in a terminal: React components laid out and drawn by a Rust
engine inside PixelGUI's own patched Electron, and every frame shown with
Kitty's graphics. Its site lists the terminals it supports; puritty is not
one. Gilbert, 2026-12-17: check that puritty works with it, correctly and
efficiently. This is what was found, what was changed, and what is left.

## PX1 · How it was run

PixelGUI's examples mostly load web pages or videos, and its tests are of
its own code, so the check uses an app of our own, `bench/pixelgui/app`
(PixelGUI 0.4.31 from npm): a line of text, six colored boxes and a bar
animated at 30 frames a second, then one frame held for screenshots; and,
with `PIX_SCENE=mouse`, six boxes lit by the pointer, a click count, and
every pointer event written to a file.

`bench/pixelgui/drive.py` runs puritty on Xvfb (100 × 30 cells, 900 × 510
pixels, 96 dpi) with the app under `rec.py`, a pty that relays both ways
and records what the app writes and what reaches it. It takes puritty's
CPU time from `/proc`, its diagnostic log with `only = "app"` (DG6),
screenshots once a second (`PURITTY_SHOT`), and with `--perf` a profile.
`apc.py` sums what a run sent: each Kitty command by kind, and the frames
(each between `?2026h` and `?2026l`). PixelGUI's own switches choose its
presenter (`TERMINAL_BROWSER_PRESENT`) and transport
(`TERMINAL_BROWSER_FRAMES`).

## PX2 · What PixelGUI asks, and what puritty answers

At start (`pixel-terminal/src/terminal.rs`, `pixel-kitty/src/lib.rs`):

- modes 1049, 25 off, 1003 (any motion), 1006 and 1016 (SGR in pixels),
  1004, 2004, 2048 (in-band resize), 2026 around each frame, 2031, 2033,
  and Kitty's keyboard flags 1 (`CSI > 1 u`);
- DA1, `CSI ? u`, DECRQM of 1016, 5522 and 2031, XTVERSION, OSC 10, 11 and
  4 for 0–15, `CSI 16 t`, and a Kitty graphics query `a=q,t=d`;
- the transport, asked in order: `a=q,t=s` of one pixel in a shared memory
  object, then `a=q,t=f` of a file it wrote; the first answered OK is used
  for every frame, else inline zlib (`t=d,o=z`, chunks of 4,096).

puritty answers all of them; nothing waits for a timeout (each would cost
300 ms). From the first question to the first frame: 129 ms.

PixelGUI chooses its presenter from XTVERSION's name
(`present/mod.rs`): Ghostty from 1.2, kitty, libghostty, monstar and rex
get `Patched` (each frame only the regions that changed, as images placed
over a base); any other name, puritty's among them, gets `Full` (the
whole window as one image, `a=T,i=1,p=1,C=1` at the top left, every
frame). PX7.

## PX3 · Correct

Every case below was checked in puritty, by screenshots and by what was
recorded:

- **Frames.** The held frame is the same to the pixel in all six ways
  PixelGUI can send it: `Full` or `Patched`, each inline, by file and by
  shared memory (KG10).
- **Resize.** The window grown from 900 × 510 to 1200 × 700 and shrunk to
  700 × 400 under the animation: redrawn at the new size, the bar's
  length right (mode 2048's report, then PixelGUI's own delete and clear
  when the frame shrinks).
- **Keys.** `q` (Kitty's keyboard protocol, flags 1) ended the app.
- **Exit.** PixelGUI's reset (`a=d,d=A`, the modes taken back, 1049 off)
  leaves the shell's screen as it was.

## PX4 · Cost

Ten seconds of the bar animated at 30 frames a second, then two of the
frame held; puritty's CPU time over the run (user and system, from
`/proc`), the bytes the app wrote, and the median frame. Before is the
build of `92e6f4c5` with KG10 (whose inline path is that commit's), after
is with PX5's checksum too.

| PixelGUI's presenter, transport | bytes sent | median frame | CPU before | CPU after |
|---|---|---|---|---|
| `Full`, inline zlib (**the default in puritty**) | 6.4 MB | 21,266 B | 3.81 s | **2.31 s** |
| `Full`, file (`read_files`) | 38 KB | 125 B | 0.77 s | 0.73 s |
| `Full`, shared memory (`read_shared_memory`) | 29 KB | 97 B | 0.74 s | 0.72 s |
| `Patched`, inline zlib | 2.9 MB | 9,708 B | 1.46 s | 0.97 s |
| `Patched`, temporary file (`read_files`) | 75 KB | 275 B | 0.42 s | 0.39 s |
| `Patched`, shared memory (`read_shared_memory`) | 55 KB | 203 B | 0.36 s | 0.35 s |

Each frame of `Full` is the whole 900 × 510 window, 1.8 MB of RGBA, which
inline is zlib's 21 KB and in base64 about 28 KB; puritty inflates and
checks all of it every frame. By file or shared memory it is a name, and
puritty reads the pixels. `Patched` sends only the bar's region and what
it overlaps. Growing the window to 1200 × 700 under `Full` inline raised
the cost by the area (5.66 s before PX5).

The same frames cost three to six times as much inline as by name, which
is why KG10 was built. Two things puritty does not choose: PixelGUI's
presenter (PX7), and whether the user turns on `read_files` or
`read_shared_memory`, both off by default (IM5, KG10).

## PX5 · Where puritty spent it: the checksum

A profile of puritty under `Full` inline frames (`--perf`, 999 Hz): 42% in
`Vt.Inflate.adler32`, 20% in `Bytes.Builder.pushLast`, 16% in the
collector's `minor_scan`, 9% in `Inflate.codes`. Each frame is 1.8 MB
inflated from 21 KB, and Adler-32 took two `modBy` a byte.

**Changed**: the sums are taken modulo 65,521 once a block of 2,000 bytes,
as zlib defers them (for 5,552, its bound for 32 bits unsigned). Within a
block the first sum stays below 65,521 + 255k and the second below
65,521 + 575,521k after k bytes, both under 2^31 at 2,000; the bounds are
written on the loop's arguments and the checker proves them (a bound made
false on purpose is refused). The checksum fell from 42% of the samples to
8%, and puritty's CPU over the run from 3.81 s to 2.31 s (PX4). The
replay corpus, whose dumps hold each picture's pixels as an Adler-32, still
passes 359 of 359 against Ghostty. A vt test sends
zlib data of 40,000 bytes of 255 (the largest sums) and of 4,004 bytes
across three blocks, each answered OK, and each with one bit of its
checksum changed refused; with the two sums swapped on purpose the test
fails.

**Left**: `Bytes.Builder.pushLast` makes a new 24-byte record for every
byte, though its builder is `taken` (the record's header written in the
function, which is not inlined), and those records are what the minor
collections scan. After the change `pushLast` is 42% and `minor_scan` 23%.
That is geng-lang's (`core` and the native backend), entered in its
register; Inflate is left as it is until it is decided there.

## PX6 · The mouse

The mouse scene with `--mouse`: the pointer moved over each box in turn,
two boxes clicked, 300 moves swept across the window 5 ms apart, a drag
from one box to the next, and the wheel three steps each way.

- every box had its enter and leave, in order; both clicks reached the box
  clicked;
- the 308 moves were 308 reports and 308 move events: none lost, none
  merged;
- positions in pixels (1016) as xdotool put the pointer, less the
  window's padding: PixelGUI's events are 0-based, the reports 1-based;
- the drag as a press, ten motions with the button down (32) and a
  release; the wheel as 64 and 65, PixelGUI's `deltaY` ±17, a row;
- puritty's CPU for the whole run, hovering redraws included: 0.16 s.

Nothing to change: the encoder is held to libghostty-vt's by the mouse
gate (`phase3-select.md` §4, `harness/mouse.py`), and PixelGUI reads what
it sends. PixelGUI's own `onDrag` did not fire, which is its own (a
draggable element, not the terminal's reports).

## PX7 · What PixelGUI could do

PixelGUI gives a terminal it does not know `Full`, as it should for one
nobody has tried; but the choice is by name only. puritty draws `Patched`
correctly in every transport (PX3), and with it sends less than half the
bytes inline. Written up for PixelGUI, not filed:
`upstream/pixelgui-unknown-terminal-gets-full-frames.md`. Until it is
taken up, `TERMINAL_BROWSER_PRESENT=patched` asks for it.

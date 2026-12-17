# A terminal PixelGUI does not know by name is sent every frame whole

**Repository:** `zenbu-labs/terminal-browser` (PixelGUI, `pixel/engine/crates/pixel-kitty`).

**Found against:** `@zenbu-labs/pixel` 0.4.31 from npm, and the repository
at `53032be` (2026-12-16), in puritty (`pixelgui.md` PX4, PX7). Not filed
(Gilbert decides). The tracker checked 2026-12-17 (181 issues): #411
(closed) made inline transport take `Patched` where `takes_patches` says
so, which is the rule this report is about; nothing asks for a terminal
outside the list.

## Summary

PixelGUI picks how to present frames from the terminal's name.
`present/mod.rs`'s `parse_xtversion` knows `ghostty`, `libghostty`,
`kitty`, `monstar` and `rex`; any other name is `Identity::Unknown`, whose
`takes_patches` is false, so `select` picks `Presenter::Full`: the whole
window sent as one image every frame, where a known terminal gets
`Presenter::Patched`, only the regions that changed. The comment says why
("otherwise its unsafe to use the overlaid image strategy"), which is
right for a terminal nobody has tried. But the choice is by name only, so
a terminal that does everything the patched presenter needs gets the full
one until it is added to the list.

## Reproduction

In a terminal that answers XTVERSION with a name not on the list (here
`puritty 0.5.1`) and draws Kitty's graphics, run any PixelGUI program that
animates part of its window. With the frame log on, or by counting the
bytes, every frame is the whole window:

| presenter | frames | bytes sent in 10 s (inline zlib) | terminal's CPU |
|---|---|---|---|
| `Full` (chosen) | 299 | 6.3 MB | 3.81 s |
| `Patched` (`TERMINAL_BROWSER_PRESENT=patched`) | 300 | 2.9 MB | 1.46 s |

A 900 × 510 pixel window with a bar 24 pixels high animating at 30 frames
a second; puritty's CPU before its own checksum fix (`pixelgui.md` PX5),
after which the two are 2.31 s and 0.97 s. Forced to `Patched`, puritty draws every held frame the same,
pixel for pixel, as `Full` does, with inline, file, temporary file and
shared memory transmission, and across window resizes.

## What would fix it

Either knowing more names (the patched presenter needs placements by id
and `p`, `z`, `C=1`, source rectangles `x y w h`, and a replaced
placement's image being freed, which any terminal that passes Ghostty's
or Kitty's graphics tests has), or asking instead of naming: the
`probe_frame_edits` query PixelGUI already has for animation could be
joined by a query that places two images by id and deletes one, answered
with `q=1`, before trusting a terminal with patches.

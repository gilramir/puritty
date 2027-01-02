# tmux and puritty: a survey of tmux 3.8 (2026-11-11)

Gilbert, 2026-11-11: analyze the latest tmux and survey what puritty's
integration with it could be. tmux control mode is already phase 4 and the
headline feature (`feature-plan.md` §1, `geng-plan.md` phase 4), and
`synthesis.md` §7 planned it from WezTerm's and Ghostty's code. That plan
left several questions "to be read from tmux's source when this is built".
This survey reads tmux 3.8 for them, records a real 3.8 session, and adds
the other half: tmux running *inside* puritty, which Gilbert does every day.
Sections are TM1, TM2, and so on; the questions for Gilbert are last
(TM10), each with a leaning.

What was measured is marked so. What was read in tmux's source has a
`file:line` into the 3.8 tag; what was reasoned and not run is marked
"inferred". Nothing here connected to another host or touched a tmux
server but the test's own sockets.

## TM1 · Which tmux

| | where | date | notes |
|---|---|---|---|
| **3.8** | tag `3.8` (7f2a35ad), cut from a release branch, so not in master's history | 2026-10-08 | what users get; what this survey reads |
| 3.8a | branch `release_3.8a`, `configure.ac` says 3.8a, no tag yet | last commit 2026-11-09 | 9 fixes past 3.8 (TM7) |
| master | f8426e7d, `configure.ac` says `next-3.9` | 2026-11-10 | 518 commits past 3.8, many of them master's copies of 3.8's fixes. Images are the big change (TM7) |
| nixpkgs-unstable | `tmux-3.8` | — | the binary measured here (`/nix/store/k111lnbq…-tmux-3.8`) |
| puritty's devbox | 3.7c | pinned 2026-10-23 | to move to 3.8 when phase 4 starts (`geng-plan.md` phase 4) |
| Gilbert's hosts | 3.6 | — | RHEL8 and RHEL9 (Q11); the floor stays 3.2 |

3.8's own changes that matter here: floating and modal panes grown up,
layouts as a JSON subset (`new-layouts`), hooks rebuilt on events with
monitors, built-in light and dark themes with the outer terminal's theme
reported to panes, OSC 133 turned into events, `pane_private_modes`,
`capture-pane -I`, `display-panes` as a mode, `mouse` on by default, and
the `active-pane` client flag removed.

## TM2 · Where puritty and tmux meet

1. **tmux inside puritty** (today). puritty is tmux's *outer terminal*:
   tmux asks it questions on attach and picks features from the answers.
   Small work, and it helps every tmux user now (TM4).
2. **tmux control mode** (phase 4). `tmux -CC` turns the pty into a line
   protocol; puritty draws each tmux window as a tab and each pane as a
   split, with its own scrollback, selection and search (TM5, TM6).
3. **Control mode through the built-in ssh client.** On Windows there is no
   local tmux, and reconnecting a dropped session is a product feature
   (`feature-plan.md` §2 item 6). `tmux -CC attach` over puritty's own ssh
   channel gives a session that outlives the connection, and on
   reconnect the window comes back as it was (TM8).

## TM3 · Measured on nene

The tools are in `bench/tmux/`: `record.py` records a `-CC` session from a
list of commands, and `attach.py` attaches an ordinary client on a pty,
answers its queries in one of three ways and times a lone Esc. Both use
their own socket (`-L puritty-bench-tmux`) and kill only that server.

**A control-mode recording**, 80×24, `-f /dev/null` (measured):

- Entry is `ESC P 1000 p` straight followed by the reply to the session's
  own command (`%begin … 0`), then `%sessions-changed`,
  `%session-changed $0 0`, `%window-renamed`, `%output`.
- After `refresh-client -f new-layouts`, `list-windows -F
  '#{window_layout}'` gives
  `{"V":2,"L":{"t":"h","w":80,"h":24,"x":0,"y":0,"c":[{"t":"p","w":40,"h":24,"x":0,"y":0,"l":0,"i":0,"I":"%0"},{"t":"p","w":39,"h":24,"x":41,"y":0,"a":true,"i":1,"I":"%1"}]}}`;
  before it, `8205,80x24,0,0{40x24,0,0,0,39x24,41,0,1}`.
- `new-pane` (floating) and `new-pane -O` (modal) add leaves with `"z"` to
  the same `"c"` array, and `%layout-change`'s last field becomes `*O`
  while a modal pane is open. With `!new-layouts` the same window is the
  old string with **the floating panes left out**; their `%output` still
  arrives.
- Bytes below 0x20 and `\` are octal-escaped. **Everything else, EUC-KR
  included, arrives raw**: `printf '\301\326\274\272'` came through
  `%output` byte for byte. `capture-pane` of the same line gives U+FFFD in
  their place: tmux's grid holds UTF-8 cells, so EUC-KR text in its history
  is lost (TM8).
- `pause-after=1` with a reader that stops for 3 s on `seq 1 3000000`:
  tmux sent `%pause %0` in 2 runs of 3, and after `refresh-client -A
  '%0:continue'` and `%continue %0`, no more output arrived. The bytes in
  between are gone and the pane has to be captured again (TM5.7).
- `refresh-client -A %0:continue` without quotes is `parse error: syntax
  error` in 3.8; quoted it works.
- `refresh-client -B 'dead:%0:#{pane_dead}'` gave
  `%subscription-changed dead $0 @0 0 %0 : 0`.

**A plain attach** with `TERM=xterm-256color` (measured). On attach,
tmux 3.8 sent: DA1 `CSI c`, DA2 `CSI > c`, XTVERSION `CSI > q`, DECRQM
`CSI ? 2026 $ p`, `CSI ? 996 n`, `OSC 10;?`, `OSC 11;?`, `CSI 18 t`,
`CSI 14 t` (and `CSI 22;0;0 t`, a title push). Each case was run three
times; a lone Esc reaches the pane after:

| the terminal answers | Esc 1 s after attach | Esc 6 s after | `client_theme` |
|---|---|---|---|
| nothing | 507 ms | 507 ms | (empty) |
| what puritty answers today: DA1, DA2, XTVERSION, DECRQM, 18t, 14t | 507 ms | 11–16 ms | (empty) |
| that, plus `OSC 10/11` colors and `CSI ? 997 ; 1 n` to 996 | 16 ms | 16 ms | dark |

The cause is in `tty_keys_next` (`tty-keys.c:1002-1009`): while any query
is unanswered, tmux waits 500 ms before taking an Esc as Esc, and a 5 s
timer gives up on them (`tty.c:312-323`). tmux asks for the colors again
after a theme report and after a resize 30 s or more since the last ask
(`tty.c:428-450`), so it is not only at attach.

## TM4 · tmux inside puritty

### TM4.1 · What tmux asks, and what puritty answers

| tmux sends | tmux uses it for | puritty today | gap |
|---|---|---|---|
| DA1 `CSI c` | parameters 4 sixel, 21 margins, 28 rectfill, 52 clipboard (`tty-keys.c:1515-1531`) | `CSI ?62;22c` (`vt/src/Vt/Dispatch.geng`, `primaryAttributes`) | claim **21**: puritty has DECSLRM (`vt-core.md` §VC13), and tmux then turns margins on. 52 is already given by the `xterm*` row |
| DA2 `CSI > c` | only 77 mintty, 84 tmux, 85 rxvt (`:1652-1663`) | `CSI >1;0;0c` | none needed |
| XTVERSION `CSI > q` | a fixed list of name prefixes: `iTerm2 `, `tmux `, `XTerm(`, `mintty `, `foot(`, `WezTerm `, `ghostty `, `Rio ` (`:1724-1739`); master adds `kitty(` | `DCS >|puritty ST` | no match, so no default feature list. Add a version (`puritty 0.1`): every prefix ends in a space or `(` |
| DECRQM `?2026` | sync | `CSI ?2026;2$y` | none: sync is detected |
| `OSC 10;?`, `OSC 11;?` | the background, to guess light or dark; and the Esc wait (TM3) | answered only after a program set the color (`vt/src/Vt/Osc.geng`, `dynamicColors`) | **answer from the configured look** |
| `CSI ? 996 n`, `CSI ? 2031 h` | the theme now, and on each change | 2031 recorded; 996 not answered, 997 never sent | **answer 996, and send `CSI ? 997 ; 1/2 n` under 2031 when the look changes** |
| `CSI 18 t`, `CSI 14 t` | cell size in pixels, for sixel | answered | none |
| `OSC 4;N;?` | a pane's palette question | answered | none |
| `OSC 52;;?` | `get-clipboard request` only | asked of the user, default deny | by design |

### TM4.2 · Features

tmux turns a feature on from its table of known terminals, the
`terminal-features` option (default `xterm*:clipboard:ccolor:cstyle:focus:title`),
terminfo, `COLORTERM`, and the replies above (`tty-features.c:509-529`,
`tty-term.c:618-683`). With `xterm-256color` and puritty's replies,
`client_termfeatures` was measured as
`bpaste,ccolor,clipboard,cstyle,focus,sync,title` (with 256 and RGB from
terminfo and `COLORTERM`).

| feature | escape | puritty supports | detected | to do |
|---|---|---|---|---|
| extkeys | `CSI >4;2m`, keys as `CSI 27;m;c~` | yes (modifyOtherKeys 2) | no | users set it (TM4.3) until a row exists |
| usstyle | `CSI 4:x m`, SGR 58/59 | yes, drawn | no | same |
| overline | SGR 53 | yes, drawn | no | same |
| margins | `?69`, DECSLRM | yes | no | DA1 21 |
| hyperlinks | OSC 8 | **no** (ignored; `vt-core.md` §VC9) | no | build OSC 8 first |
| osc7 | OSC 7 | yes, kept for a drop's folder (`sftp.md` FT29) | no | under `-CC` tmux keeps it as `pane_path`, which puritty asks for (FT23); a row is not needed for that |
| progressbar | OSC 9;4 | **no** (only `9;12`) | no | build first |
| rectfill | DECFRA | no | no | leave DA1 28 unclaimed |
| sixel | DCS sixel | no (after phase 4) | no | then DA1 4 |

`vt-core.md` §VC9's "not started" list is partly stale: OSC 52, OSC 133,
the kitty key flags and mode 2026 are built.

### TM4.3 · What to do

In order, all small:

1. Answer `OSC 10/11 ?` from the look's foreground and background when no
   program has set them. Measured effect: Esc waits 16 ms, not 507, for the
   first 5 s after attach, and tmux knows the background (TM3).
2. Answer `CSI ? 996 n` with `CSI ? 997 ; 1 n` (dark) or `; 2 n` (light),
   from the look's background, and send it unasked under mode 2031 when the
   look changes (config reload). tmux 3.8's themes and the panes' own 996
   then follow puritty.
3. Add 21 to DA1.
4. Give XTVERSION a version.
5. Until tmux knows puritty, say in the user guide:
   `set -as terminal-features 'xterm*:extkeys:usstyle:overline:margins'`
   and `set -g extended-keys on`.

A "puritty" row in tmux's `tty_default_features` and its XTVERSION list is
how Ghostty and Rio got theirs (TM10 question 3).

## TM5 · Control mode in 3.8: the protocol

This corrects and completes `synthesis.md` §7.1. Read from the 3.8 tag
unless marked.

### TM5.1 · Entry and exit

- `-CC` makes the client put the tty in raw mode with `ONLCR` and `ICRNL`
  (`client.c:343-358`), so lines reach puritty ending `\r\n` (inferred).
- The server writes `ESC P 1000 p` with no newline (`control.c:1025-1028`),
  then lines.
- Exit is `%exit` or `%exit <reason>` (`detached`, `server exited`,
  `too far behind`, …; `client.c:184-220`), then ST, `ESC \`
  (`client.c:425-429`). An empty line from puritty means detach
  (`control.c:712-715`).
- **tmux does not refuse `-CC` inside a tmux pane** (`cmd-new-session.c:190-198`):
  puritty guards against it itself.

### TM5.2 · Replies

- `%begin|%end|%error <time> <number> <flags>`. The number comes from one
  counter for the whole server (`cmd-queue.c:713`), so match by equality,
  not by counting. Flags is 1 for this client's own commands, 0 for the
  command on its argv and for hooks.
- `a ; b` on one line gives two blocks.
- **Notifications are held until the outermost `%end` (new in 3.8, issue
  5458; `control.c:530-580`), except `%message`, which is written at once.**
- `run-shell` (without `-b`) and `wait-for -E -v` write their output as
  bare lines *after* `%end` (inferred, `cmd-queue.c:652-656`), and hold
  the client's later commands meanwhile.
- More than 64 MiB of unread replies, or (without `pause-after`) pane
  output 300 s old, ends the client with `%exit too far behind`
  (`control.c:134-137`, `607-612`).
- **A pane's text can forge a reply line.** `capture-pane -p` output is
  written raw (`cmd-capture-pane.c:446`), so a captured line reading
  `%end <t> <n> 1` ends the block early (inferred). Capture with a line
  prefix (`-L` or `-F`), and start every `-F` format with a fixed literal.

### TM5.3 · Notifications

All of 3.8's, with what they carry (`control-notify.c`, `control.c`):
`%output`, `%extended-output %p <age-ms> : …`, `%pause`, `%continue`,
`%layout-change @w <layout> <visible layout> <flags>`,
`%window-pane-changed @w %p`, `%window-add`, `%window-close`,
`%window-renamed` and their `%unlinked-…` forms, `%session-changed`,
`%client-session-changed`, `%client-detached`, `%session-renamed $s name`
(the man page says `name` alone; the code sends the id too),
`%sessions-changed`, `%session-window-changed`, `%pane-mode-changed`,
`%paste-buffer-changed`, `%paste-buffer-deleted`,
`%subscription-changed`, `%config-error`, `%message`, `%exit`.

- None is new in 3.8. 3.8's new events (`pane-command-finished`,
  `window-zoomed`, `pane-moved`, …) reach a control client only through a
  hook or a subscription.
- Several are server-wide, not filtered to the client's session:
  `%window-pane-changed`, `%session-window-changed`, `%pane-mode-changed`,
  `%paste-buffer-*`, `%client-detached`. Filter by id.
- Unknown lines are logged and skipped, never fatal (WezTerm's mistake,
  `synthesis.md` §7.2).

### TM5.4 · `%output`

- The pty's bytes as the program wrote them, taken before tmux parses
  them (`window.c:1651-1655`), with bytes below 0x20 and `\` as `\ooo`
  (`control.c:829-840`). Measured: high bytes pass raw (TM3).
- One write can be split over several lines at any byte
  (`control.c:943-945`): a UTF-8 or escape sequence can straddle them.
  Unescape into a per-pane byte stream.
- **tmux has already answered the program's queries** (DA, DECRQM, OSC
  10/11, …; `input.c`). The pane's terminal in puritty must not answer
  what it sees in `%output`. Colors for a pane come from
  `refresh-client -r %p:<report>` (`cmd-refresh-client.c:140-173`).
- A mode's screen (copy mode, choose-tree, display-panes) is never in
  `%output`: `%pane-mode-changed` says a mode began, `#{pane_mode}` which,
  and `capture-pane -M` gives its text (inferred). A native client draws
  its own copy mode and search, which is what puritty wants anyway.

### TM5.5 · Client flags

`refresh-client -f` (or `attach -f`), comma-separated, `!` to clear
(`server-client.c:3100-3158`): `pause-after[=N]` (N in seconds),
`no-output`, `wait-exit`, `new-layouts` (3.8), `read-only`,
`ignore-size`, `no-detach-on-destroy`. **Unknown names are ignored without
an error**, so puritty can always send `new-layouts` and parse whichever
format comes back: JSON starts with `{` (`layout-custom.c:1106`). No
version check is needed for it.

### TM5.6 · Layouts

- **v1**: `CCCC,` and a cell: `WxH,X,Y` plus `,N` for a pane, `{…}` for
  left-right, `[…]` for top-bottom. The checksum is a 16-bit rotate-and-add
  over the text after the comma (`layout-custom.c:270-279`).
- **v2** (`new-layouts`): `{"V":2,"L":cell}`. A cell has `"t"` (`h`, `v`
  or `p` for a pane), `"w"`, `"h"`, `"x"`, `"y"`; a node has `"c"` with
  two or more children; a pane has `"a":true` (active) or `"l":n` (its
  place in the last-used list), `"i"` (index), `"z"` when floating, and
  `"I":"%id"` (`layout-custom.c:30-56`, `343-400`). Integers only, no
  null, depth at most 200 (`json.c`).
- **A floating pane is a sibling leaf inside the tiled tree**, with `"z"`:
  `z:0` is the topmost (`layout.c:1503-1527`, `layout-custom.c:312-338`).
  It is drawn over the tiled panes at its own `x,y`, not laid out by its
  parent. Focusing a floating pane raises it with only a
  `%window-pane-changed`, no `%layout-change` (inferred, `window.c:834-839`):
  puritty raises it on that.
- **Modal**: not in the layout. `%layout-change`'s flags field carries `O`
  (and `Z` for zoom); `#{window_modal_pane}` says which. While it is open,
  puritty sends keys only to it (keys sent with `send-keys -t` go wherever
  they are aimed; inferred).
- **Zoom**: the layout field is the saved, unzoomed tree; the visible
  field is what to draw.
- An old-layout client gets the tree with floating leaves removed, or
  `0000,` if nothing tiled is left (`layout-custom.c:445-553`); measured
  in TM3.

### TM5.7 · Sizing and flow control

- `refresh-client -C WxH` sizes the client; `-C @w:WxH` one window, `-C
  @w:` clears it; 1 to 10000 (`cmd-refresh-client.c:62-105`). A control
  client counts for sizing only after its first `-C` (`resize.c:109-112`).
  `window-size` defaults to `latest`. Floating panes are clamped back into
  a smaller window (`layout.c:772-800`).
- `pause-after=N`: a pane whose oldest unsent output is older than N s is
  paused, its queue thrown away, `%pause` sent (`control.c:601-606`).
  `refresh-client -A '%p:continue'` (or `on`) restarts from *now*; the
  bytes in between are lost (measured, TM3), so puritty captures the pane
  again on `%continue`.
- If every client is a control client that is behind on a pane, tmux stops
  reading that pane's pty and the program blocks (`server-client.c:2061-2129`).
  That is the right back-pressure for one slow link.

### TM5.8 · Rebuilding a pane

- `capture-pane -p -e -N -S - -E - -P -t %p` gives history, screen and any
  half-received escape; `-a` the saved alternate grid, `-I` (3.8) the time
  each line entered history, `-F` line flags, `-H` hyperlinks.
- 3.8's `#{pane_private_modes}` lists the DECSET modes that are on (1, 6,
  7, 12, 25, 1000-1006, 2004, 2026, 2031; `format.c:2156-2205`). With
  `cursor_x/y`, `cursor_shape`, `alternate_on`, `scroll_region_upper/lower`,
  `pane_tabs`, `keypad_flag` and the mouse flags, that is most of a
  pane's state in one `list-panes -F`. Not available: the current SGR pen,
  G0/G1, a DECSC on the main screen (inferred).
- **The attach race** (`synthesis.md` §7.3 item 6): reply lines queue
  behind earlier output, and output is queued and parsed in the same step
  (`control.c:466-483`, `window.c:1651-1655`). So everything before the
  capture's `%begin` is in the capture: drop it, apply the capture, feed
  the `-P` bytes, then carry on (inferred).

### TM5.9 · Input, subscriptions, OSC 133, images

- `send-keys -H` sends bytes as they are; invalid hex is skipped with no
  error (`cmd-send-keys.c:123-129`). A pane in a mode takes keys in the
  mode's table. Mouse reports are puritty's to encode for the pane's mode
  and send with `-H`; paste likewise, with the 200~/201~ brackets when
  2004 is on.
- `refresh-client -B name:what:format` polls a format each second and
  sends `%subscription-changed` when it changes (`monitor.c`). The value is
  raw, so a format that can hold a newline breaks the line (inferred).
- OSC 133 is in `%output` raw, so puritty sees prompt marks per pane
  itself, as it does for a local shell. That is better than 3.8's
  `pane-command-*` events, which a control client gets only as hooks.
- Sixel, Kitty and iTerm2 images arrive raw in `%output`. Images drawn
  before attach cannot be had again: `capture-pane` reads text only
  (inferred, TM7 for master).

## TM6 · What changes in phase 4's plan

`synthesis.md` §7.3 holds, with these changes from TM5:

1. **Send `new-layouts` always** and parse both formats by their first
   byte. Floating panes become surfaces over the tiled tree, ordered by
   `z`, raised on `%window-pane-changed`. The modal pane, from flag `O`,
   takes all keys while it is open.
2. **Match replies by number**, and treat bare lines after `%end` as
   belonging to that command. Prefix every capture and `-F` format.
3. **The pane terminals answer nothing.** Queries in `%output` were
   already answered by tmux. Puritty's look reaches the panes by
   `refresh-client -r` (colors) and its theme by the client's 997 (TM4).
4. **Flow control is `pause-after`** with a capture on `%continue`, which
   neither WezTerm nor Ghostty does.
5. **Guard `-CC` inside tmux** (`$TMUX` set in the shell that ran it, or
   tmux's own DCS arriving inside a pane's `%output`).
6. **Quote pane ids** in commands (`'%0:continue'`).
7. **Filter server-wide notifications** by session and window id.
8. **Copy mode and search are puritty's own** in control mode, on the
   pane's history from the capture plus what arrived since. tmux's modes
   do not reach the client.
9. The floor stays 3.2 (Q11). On 3.6, where Gilbert's hosts are, nothing
   above needs 3.8 except floating panes, which 3.6 does not have.

## TM7 · 3.8a and master

**3.8a** (not tagged yet): tmux respects terminfo `ncv` (measured:
`xterm-256color` has none, so nothing changes under puritty);
padding cells of compact wide characters are width 0; black and white
swapped in the light theme; crash fixes. No control-mode fix from master
is backported.

**master**, for a 3.9 with no date (inferred: early 2027 at 3.6 → 3.7 → 3.8's
pace):

- **Images, both ways.** tmux decodes Sixel and Kitty graphics into RGBA,
  keeps placements in the pane's grid (so they scroll, survive copy mode
  and reflow), and redraws them to each client in the best form it has:
  Kitty, then Sixel, then half-block text (`image-grid.c:178-203`). It
  takes Kitty's direct transmission only (no files or shared memory, which
  is also puritty's rule in `feature-plan.md` §5), no Unicode placeholders,
  no relative placements. To send puritty Kitty images, tmux must see the
  reply `ESC _ G i=31;OK ESC \` to its probe, or be told
  `terminal-features …:kittygraphics`. Built only with `--enable-images`.
  This changes `feature-plan.md` §5's order: with 3.9, the Kitty protocol
  is what survives tmux too, not only Sixel.
- **Control mode**: no new notifications or flags. `%layout-change` now
  also fires when border status or scrollbars change pane sizes
  (ecc43170); a control client's colors start unknown rather than black,
  which made tmux think a control client's terminal dark (e6211b41).
- **Outer terminal**: `kitty(` joins the XTVERSION list; Kitty's keyboard
  protocol is on an unmerged branch (`kitty-keys-autodetect`), so tmux
  still asks for modifyOtherKeys.
- **Branches to watch**, unmerged: `hidden-panes` (hide and show panes),
  `zoomed-floating-panes` (zoom recorded in layouts, which a v2 parser
  will meet), `new-pane-hooks`.

## TM8 · What the integration could be

Beyond phase 4's tabs and splits, each built on TM5:

- **Floating and modal panes as puritty's own overlays**, with a shadow
  and a title; dragging one sends `move-pane`/`resize-pane`. No other
  terminal draws tmux's floating panes natively.
- **Sessions in the host launcher.** Before attaching, puritty runs
  `tmux list-sessions -F …` on the host (over the built-in ssh, or `ssh`
  on Linux) and offers "attach main (3 windows)" or "new session" in the
  quick-connect list. A host entry's `command = "tmux new -A -s main"`
  (`settings.md` ST23) becomes a control-mode attach.
- **Reconnect is reattach.** When the ssh connection drops, the window
  keeps its tabs grayed, reconnects, and `attach -t` brings the panes back
  through TM5.8's capture. On Windows that is the PuTTY replacement's
  reconnect (`feature-plan.md` §2 item 6).
- **Per-pane prompt marks and progress** from OSC 133 and OSC 9;4 in
  `%output`: jump between commands in any pane, a tab's progress bar from
  its active pane.
- **The mouse indicator** of `feature-plan.md` §7, per pane, from
  `#{pane_private_modes}` and tmux's `mouse` and `set-clipboard` options
  read with `show-options`.
- **Clipboard**: `%paste-buffer-changed` tells puritty a tmux copy
  happened anywhere in the session, so it can offer it to the system
  clipboard without OSC 52 passing through.
- **The tmux settings window** of `feature-plan.md` §7, from
  `show-options -F` (3.8 made it take formats).
- **Theme follows the look**, both outside control mode (TM4.3) and in it.
- **EUC-KR.** tmux's grid is UTF-8, so an EUC-KR program inside tmux loses
  its text in tmux's own history and in an ordinary attach (measured, TM3,
  for capture). In control mode the live bytes pass raw, so puritty's
  charset filter would show them, but anything rebuilt from a capture
  (attach, `%continue`) would show U+FFFD. tmux cannot carry EUC-KR well
  either way; `cjk-and-thai.md` §10's colleagues need tmux's
  `LANG` to be UTF-8 with a converter in the pane, or no tmux.

## TM9 · Steps, in order

1. **TM4.3's five fixes** (small; any time; measured gain on every attach).
2. **Move devbox's tmux to 3.8** and record a corpus of control-mode
   sessions with `bench/tmux/record.py`: splits, floating, modal, zoom,
   pause, attach to a busy pane, EUC-KR, over a slow link.
3. **The protocol layer in pure Geng** (`geng-plan.md`'s `tmux-control`):
   line splitter, unescape into per-pane streams, reply matching, both
   layout parsers, notifications as a type, fuzzed with the recordings.
4. **PTY-less pane surfaces** and the tab and split tree, then floating
   and modal overlays.
5. **Attach and recovery**: capture, private modes, the race, `pause-after`.
6. **Over the built-in ssh**, then reconnect as reattach.
7. TM8's extras, each on its own.

## TM10 · Questions for Gilbert, with leanings

1. **TM4.3's fixes now, before phase 4?** Leaning yes: an afternoon's
   work, and the Esc wait is felt in vim inside tmux right after attach.
2. **The floor.** Keep 3.2, with `new-layouts` always sent (TM5.5)?
   Leaning yes: nothing else needs a version check.
3. **A "puritty" row upstream in tmux.** tmux takes GitHub issues and
   pull requests. Leaning: later, once puritty is released, as a request
   with the feature list puritty has then; until then the user-guide line
   in TM4.3.
4. **Images**: does 3.9's Kitty-to-Sixel translation move Kitty graphics
   ahead of Sixel in `feature-plan.md` §5? Leaning: keep Sixel first (tmux
   3.4 to 3.8 carry only it, and Gilbert's hosts run 3.6) and revisit when
   3.9 is released.
5. **EUC-KR and tmux**: do the colleagues on EUC-KR hosts run tmux there?
   If they do, TM8's last item needs a decision; if not, nothing to do.

**Gilbert's answers, 2026-11-11:** the leanings of questions 1 to 4 are
accepted. The colleagues do use tmux with EUC-KR (TM11).

## TM11 · EUC-KR through tmux, measured (2026-11-11)

`ko_KR.euckr` and `ko_KR.utf8` were built with `localedef` into a scratch
`LOCPATH` (for 2.7, with its own glibc 2.27's `localedef`). A program in a
pane printed `한글` as EUC-KR (`c7 d1 b1 db`) and as UTF-8, and an ordinary
client attached on a pty, with the server and the client each in either
locale. tmux 2.7 is nixpkgs 18.09's (RHEL8 packages 2.7), 3.6a nixos-25.11's
(Gilbert's hosts run 3.6), 3.4 Mint's, 3.8 nixpkgs-unstable's.

| tmux | EUC-KR from the pane reaches a UTF-8 client as | and `capture-pane` as | a client in `ko_KR.euckr` |
|---|---|---|---|
| 2.7 | nothing: the bytes are dropped | dropped | **refuses to start**: "need UTF-8 locale (LC_CTYPE) but have EUC-KR", `-u` or not |
| 3.4 | dropped | dropped | starts; every non-ASCII character, UTF-8 too, is `_` |
| 3.6a | `�` per invalid byte (three for the four bytes) | the same `�` | `_` |
| 3.8 | `�`, as 3.6a | `�` | `_` |

The server's own locale changed nothing. So **no tmux carries EUC-KR bytes
a program writes**: tmux decodes the pane as UTF-8 and keeps UTF-8 cells,
and it sends a client UTF-8 or nothing. Whatever the colleagues do, the
EUC-KR is turned into UTF-8 *before* tmux sees it, inside the pane (a
converter such as `luit` or `cocot` around the program or the ssh, or an
editor that converts files on reading, as vim's `fileencodings` does), and
the tmux client runs in a UTF-8 locale. Then the bytes puritty gets from
tmux are UTF-8, and puritty's EUC-KR setting (`cjk-and-thai.md` §10) must
be off for that session, in ordinary and in control mode alike. This is
inferred from the table; how the colleagues work is Gilbert's to confirm.

`cjk-and-thai.md` §10.4's open questions are answered here.

**Confirmed, 2026-11-11:** Gilbert asked the colleagues. They work in
EUC-KR by default and switch to UTF-8 to use tmux. So a session on such a
host is EUC-KR outside tmux and UTF-8 inside it, and puritty's character
set has to follow:

- **In control mode** puritty knows it is talking to tmux, so the session's
  panes are UTF-8 whatever the host's setting says. Nothing for the user to
  do (phase 4).
- **In an ordinary attach** puritty sees only bytes. Today the user changes
  the host's character set in the settings and back. Ideas, none built: a
  quick switch in the window's menu; or a host entry's `command` that runs
  tmux (`settings.md` ST23) marking that session UTF-8.

## TM12 · TM4.3 built (2026-11-11)

Gilbert accepted TM10's leanings, so the five fixes are in:

- **`Vt.Embedder`** (`vt/src/Vt/Term.geng`): what the embedder says of
  itself, its foreground and background, DA1's answer and XTVERSION's
  name. Without one (`ghosttyEmbedder`) every answer is libghostty-vt's as
  before, so the replay corpus and the oracle are untouched (`vt-core.md`
  V4). `Vt.withEmbedder` sets it.
- **OSC 10, 11 and 12 `?`** answer the program's color, else the
  embedder's (`Palette.dynamicColor`). The renderer keeps to the colors a
  program set (`Palette.programColor`), so a block cursor still takes the
  color of the text under it.
- **DSR 996** answers `CSI ? 997 ; 1 n` or `; 2 n` from the background OSC
  11 answers, light when its relative luminance is over half, and nothing
  when there is none. `withEmbedder` sends the same, unasked, under mode
  2031 when the side changes: puritty's settings reloaded with another
  background is sent at once (`applySettings`).
- **puritty's window** (`app/src/Main.geng`, `embedderOf`) gives the
  look's colors, DA1 `?62;21;22;52c` (21 margins, 52 OSC 52) and
  XTVERSION `puritty 0.1.0`.
- **The user guide** has `docs/user/tmux.md`, with TM4.3's line for
  `.tmux.conf` and the EUC-KR finding of TM11.

**Measured** with `bench/tmux/inside.py`: tmux 3.8 attached inside puritty
on Xvfb, a lone Esc typed with xdotool, timed until the pane shows it;
three runs each.

| puritty | Esc 1 s after attach | Esc 6 s after | `client_theme` | features tmux turned on |
|---|---|---|---|---|
| 9dc01c1, before | 503 ms | 17 ms | (empty) | bpaste, ccolor, clipboard, cstyle, focus, RGB, sync, title |
| with TM12 | 17 ms | — | dark | the same and **margins** |

The core's unit tests have a suite for it (`vt/tests/src/Embedder.geng`,
9 tests).

## TM13 · Phase 4 begun: the protocol package (2026-11-11)

*Gilbert, 2026-11-11:* he wants to see floating panes in puritty, natively,
so phase 4 starts. The steps, each tested and committed:

1. **devbox's tmux is 3.8** (`devbox.json`, a pinned nixpkgs-unstable
   commit). Done.
2. **`packages/tmux`**, pure Geng and runtime-free (`runtime = "any"`):
   - `Tmux.Control`: `feed` reads a terminal's bytes a read at a time.
     Outside control mode they come back as `Outside`; `ESC P 1000 p`
     gives `Entered`, then each line a `Notice` (every 3.8 notification of
     TM5.3, anything else `Unknown`) or, from `%begin` to the `%end` or
     `%error` of the same number, a `Reply` with its lines; `ESC \` at a
     line's start gives `Exited`. `%output` and `%extended-output` are
     `Output` with the pane's bytes unescaped (`\ooo`), raw high bytes
     kept. A partial line or a partial `ESC P 1000 p` waits for the next
     read. Scanning uses `Bytes.spanWithin`, 16 bytes at a time natively.
   - `Tmux.Layout`: both forms to one tree, the old by a small parser and
     3.8's JSON by `Json.Decode`; `panes`, `tiled`, and `floating` bottom
     first.
   - `Tmux.Command`: `send-keys -H` in commands of 256 bytes, the pane id
     quoted; `refresh-client -C` and `-f new-layouts`; `list-panes` with
     each line prefixed.
   - Tests (`packages/tmux/tests`, 22): two sessions recorded with tmux
     3.8 (`record.sh`, plain `sh` with a `$ ` prompt, `BARE` recordings
     with no markers), read whole and split at every byte; the layouts in
     both forms, nested and floating; the commands. Done.
3. **The app**: when `tmux -CC` starts on the pty, the window shows the
   tmux window's panes, tiled panes where tmux puts them with a divider
   between, floating panes over them with a border, the active pane's
   cursor; keys go to the active pane by `send-keys -H`; the window's size
   to tmux by `refresh-client -C`; `%exit` gives the terminal back.
4. Then: capture on attach and on `%continue`, `pause-after`, tmux windows
   as tabs, the mouse (focus, moving and resizing floating panes), and
   detach and reattach.

## TM14 · Step 3: tmux's panes in puritty's window (2026-11-11)

Built: `tmux -CC` run on puritty's terminal shows the tmux window's panes
in puritty's window, floating and modal panes included.

- **`app/src/TmuxMode.geng`** keeps the control mode's state: the reader
  (`Tmux.Control`), the window shown, a `Vt.Term` for each pane with its
  id beside it, the layout, the active pane, and the canvas. `Main.feed`
  gives every read to `TmuxMode.read` first: the terminal's own bytes go
  on to its core as before, each `%output` is fed to its pane's
  terminal (whose replies are dropped: tmux answered them, TM5.4), a
  `%layout-change` of the window shown sizes the panes' terminals to
  their boxes, `%window-pane-changed` moves the active pane. On entry
  puritty sends `refresh-client -f new-layouts`, `refresh-client -C` with
  the window's size, and asks for the window's id and layout.
- **Keys and pastes** (`Main.send`) go to the active pane as `send-keys
  -H` while control mode is on; a resize of the window becomes
  `refresh-client -C`.
- **The picture** is a canvas `Vt.Term` the size of the window, made
  again each frame by `TmuxMode.paint`: cleared, the tiled panes laid on
  with `Vt.compose`, the lines between them painted (`Vt.paint`), then
  each floating pane in a box, bottom first, so a box lies over what is
  under it; then the cursor at the active pane's. `draw` frames the
  canvas as it frames the terminal, so the renderer, its shadow and its
  scroll copies are unchanged. The title is `tmux: ` and the window's
  name.
- **`Vt.compose`** (new in the core): panes' screens laid on a terminal's
  screen at their places, by index into a `Builder` of terminals, which
  are only read; each cell's style and grapheme cluster interned into the
  canvas's own tables, so a style id means one style in the frame.
  `Vt.cursorOf` reads a pane's cursor. The canvas is kept between frames,
  so a style keeps its id and the renderer's diff draws only what
  changed.
- **The pane terminals live in an `Array.Builder`**, updated in place
  with `Builder.update`: Geng's ownership checker refuses a terminal
  rewritten inside `Array.map`, as an array only lends its elements.

**Shown** with `bench/tmux/show.py`, puritty on Xvfb running `tmux -CC
new-session` while a second client splits the window and opens a floating
and a modal pane: text typed with xdotool reached the active pane each
time, the right pane's green text and Hangul came through, the vertical
divider stops at the floating box, and the modal box lies over the
floating one.

**Not yet** (TM13 step 4): what the panes held before attaching (a
capture), `pause-after`, the session's other windows as tabs, the mouse
(focus by click, moving and resizing floating panes), scrollback and
selection within a pane, colors for the dividers and the active pane's
box, and puritty's own screen while tmux exits.

**Decided, Gilbert, 2026-11-11: floating panes stay inside the window.**
tmux keeps a floating pane within its window's area (it clamps each back
inside on a resize, `layout_clamp_floating_panes`), and puritty draws them
there, in boxes over the tiled panes. A floating pane is not pulled out into
a window of its own: tmux's coordinates would no longer say where it is, and
puritty has one window a process (`ssh-client.md` SC22). Step 4's mouse
moves and resizes them within the window, by `move-pane` and `resize-pane`.

## TM15 · Step 4.1: what the panes hold on attach (2026-11-11)

*Gilbert, 2026-11-11:* do all of step 4, in this order: what the panes hold
on attach, the mouse on panes, scrollback and selection within a pane,
tmux's windows as tabs, and slow links and safety.

Attaching to a session that was already running showed empty panes until
their programs wrote again. Now, on entry, puritty asks for the session's
panes (`list-panes -s`) and, for each, sends one line of three commands:
`display-message` with the pane's size, cursor, alternate screen, scroll
region and private modes (3.8's `#{pane_private_modes}`), `capture-pane
-a -q` for the main screen kept behind an alternate one, and `capture-pane
-p -e -J -S - -E -` for its history and screen with their colors. The
pane's terminal is made again from them: the main screen's lines, then the
alternate screen's after `?1049h`, then the modes, the region and the
cursor.

- **One line, one moment.** tmux runs a line's commands in turn before it
  reads a pane again, so the state and the captures are of one moment.
  Measured: with the cursor read by an earlier `list-panes`, a `less`
  resized by the attach had redrawn in between, its relative scrolling
  then lost a line, and puritty's copy of the pane drifted from tmux's.
  The reproduction (tmux 3.8 driven from Python, what puritty builds fed
  to `core-dump`) now ends as tmux's own capture of the pane does.
- **The attach race needs nothing more** (TM5.8): output a pane wrote
  before the capture's reply is in the capture, and the rebuilt terminal
  replaces whatever the pane's terminal held.
- **Replies are matched to commands** by a queue of what each command sent
  waits for (`Expect`), popped by each reply with flags 1; a reply with
  flags 0 is a command not puritty's (its first, a hook's). Keys and
  resizes put their own entries on it.
- **A reply's line may start with an escape**, as a capture with `-e`
  does: `Tmux.Control` took any `ESC` at a line's start for the end of
  control mode and skipped it, and drew `[1m` as text. Only `ESC \` ends
  it now (a test of its own).

Shown with `bench/tmux/show.py --scenario attach`: a session made before
attaching, with history and colors in one pane, `less` on the alternate
screen in another and a floating pane, came back as it was, and `less`
scrolled correctly after.

## TM16 · Step 4.2: the mouse on panes, and keys by the active pane (2026-11-11)

- **A click** makes the pane under the pointer active (`select-pane`),
  the topmost first: floating panes top down, then the tiled ones.
- **A floating pane's box**: a press on its top edge and a drag moves it,
  with `move-pane -t %N -X x -Y y`, the box's top left, border included,
  as tmux takes it (`cmd-join-pane.c`, `cmd_join_pane_move`); a press on
  its other edges resizes it, with `resize-pane -x -y`, whose sizes for a
  floating pane count the border's two lines (measured: `new-pane -x 30
  -y 6` makes a 28 by 4 pane, and a resize without the 2 grew a drag of
  6 by 2 by 4 by 0). Each is sent when the pointer reaches a new cell;
  tmux's `%layout-change` then moves the box.
- **A program that asked for the mouse** gets the event in its pane's own
  cells, encoded by its own modes (`Vt.Mouse.encode` over the pane's
  terminal), sent as `send-keys -H`; the pane a press began in keeps the
  mouse until every button is let go. Shift takes the mouse back for
  puritty, as without tmux.
- **Keys** are encoded by the active pane's modes (DECCKM, the keypad, the
  kitty flags, modifyOtherKeys), and bracketed paste and focus reports
  follow the active pane's 2004 and 1004: they had followed puritty's own
  terminal, which tmux's panes never set.
- **Every command puritty sends is queued** for its reply, `select-pane`
  and the drags included, so that the captures' replies keep their places.

**Checked against tmux** (`bench/tmux/show.py --scenario mouse`, reading
tmux's own state after each action): a click in the right pane made `%1`
active; a drag of the floating pane's top edge by 10 by 5 moved it from
4,2 to 14,7; a drag of its corner by 6 by 2 made it 34 by 6 from 28 by 4;
a click in the left pane, whose `cat -v` had set 1000, 1006 and DECCKM,
gave it `ESC [<0;6;26M` and `ESC [<0;6;26m` for the cell clicked, and Up
then gave `ESC O A`.

Not done here: dragging the line between tiled panes to resize them.

## TM17 · Step 4.3: scrollback and selection within a pane (2026-11-11)

- **Each pane has its own view.** The wheel over a pane whose program does
  not take the mouse scrolls that pane's view three rows, or on its
  alternate screen sends three arrow keys (by the pane's DECCKM), as
  puritty does without tmux; Shift+PgUp, PgDn, Home and End scroll the
  active pane's view; a key its program gets brings the view to the
  bottom; output keeps a view scrolled back on its rows. `Vt.compose` takes
  how far back each place is drawn, read by `rowsBetween` from the pane's
  scrollback as `viewAt` reads it; the cursor is drawn where its row has
  moved to, or not at all once it is scrolled out of the pane.
- **A selection lives in one pane**, in that pane's terminal: a drag, a
  double click for a word, a triple for a line (`Vt.wordAt`, `Vt.lineAt`,
  the word boundaries of the settings), its rows absolute as the core's
  `Point`s are, so it covers the pane's scrollback and joins its wrapped
  lines (`Vt.selectionText`). A drag that leaves the pane stays at its
  edge. Shift selects over a program that takes the mouse. Let go, its
  text is PRIMARY, and with `copy_to_clipboard` the clipboard (WS27);
  Ctrl+Shift+C copies it; the paste button pastes.
- **The highlight** is drawn in the canvas, not by the renderer: the new
  `Vt.invert` turns the inverse flag of a span's cells, right after the
  selection's pane is laid on, so a floating pane laid on later covers it
  as it covers the pane.
- **Ownership:** what `paint` reads of the state (each pane's place and
  view, the selection's spans) is read before the canvas is written, by
  helpers that only look; closures that held the whole state while its
  canvas was being written were refused.

**Checked** (`bench/tmux/show.py --scenario select`): three wheel steps over
the left pane, which had `seq` 200 lines, showed lines 163 to 192; a drag
over the right pane's first eleven cells made PRIMARY `hello world`; a
double click on the scrolled left pane made it `left`, highlighted, and
Ctrl+Shift+C put `left` on the clipboard; Return brought the view back to
line 200 and the prompt. The core's tests have a scrolled compose and
`invert` (94).

## TM18 · Step 4.4: tmux's windows as tabs (2026-11-11)

While control mode is on, puritty's first row is a tab bar: ` 0:editor │
1:logs │ + │`, the window shown inverse. tmux is told the window is a row
shorter (`refresh-client -C` with `rows - 1`), and the panes - **A click** on a tab is `select-window`; on `+`, `new-window`. Ctrl+Shift+T
  is `new-window` (puritty's own tab since `tabs.md` TB50), Ctrl+PgUp: the layout's panes are moved down where they are read for
drawing and for the pointer, and only what tells tmux a place (`move-pane
-Y`) takes the row off again.

- **The windows** come from `list-windows`, asked on attach and again on
  `%window-add`, `%window-close` and `%session-changed`; `%window-renamed`
  renames a tab in place. Windows of other sessions (`%unlinked-…`) are
  not shown.
- **A click** on a tab is `select-window`; on `+`, `new-window`. Ctrl+Shift+T
  is `new-window`, Ctrl+PgUp and Ctrl+PgDn `previous-window` and
  `next-window`; those keys no longer reach the pane.
- **No close button.** Closing a tmux window kills the programs in it, so
  the bar offers no click that does: a window closes when its programs end,
  or with tmux's `kill-window`.

**Checked against tmux** (`bench/tmux/show.py --scenario tabs`): attached
to a session of two windows, 0:editor active; a click on the second tab
made 1:logs active and showed its pane; `+` made a third and showed it;
Ctrl+PgUp went back to 1; Ctrl+Shift+T made a fourth; a rename from
another client showed on its tab. The mouse and select scenarios, moved
down a row, pass as before.

## TM19 · Step 4.5: slow links and safety (2026-11-11)

- **`pause-after=5`** is set with `new-layouts` on attach: a pane whose
  output puritty has not read for five seconds is paused by tmux and its
  backlog dropped, where without it tmux ends a client five minutes behind
  as "too far behind" (TM5.7). On `%pause`, puritty sends one line,
  `refresh-client -A '%N:continue'`, the pane's state and both its
  captures (TM15's line), so the pane is made again from one moment and
  goes on from there: what the paused pane printed shows, and nothing is
  drawn twice.
- **`tmux -CC` inside a pane** (tmux does not refuse it for a control
  client, TM5.1): when a pane's output starts control mode, puritty reads
  the rest of its output with a `Tmux.Control` reader of its own, so that
  the inner client's lines are dropped until its `ESC \`, and writes a
  line in the pane saying why and that an empty line (Enter) detaches it.
  *Changed by TM108:* puritty no longer sends that empty line itself, and
  the reader is strict: a line that is not tmux's ends it, shown.
- **When control mode ends with a reason**, `%exit REASON` (as "too far
  behind"), puritty writes it on the terminal it goes back to. Measured: a
  detach gives a bare `%exit`, then ST, so nothing is said for one.

**Checked** (`bench/tmux/show.py --scenario safety`): a pane paused by
another client's `refresh-client -t CLIENT -A '%0:pause'`, then given a
command, showed `written while paused`, as tmux's own capture of it ends;
`tmux -CC new-session` on another socket, run in the pane, left the inner
server with no client, and the pane only the note and its prompt; a
detach gave the shell its terminal back.

With this, TM13's step 4 is done. Left for later: dragging the line
between tiled panes, colors for the tab bar and the dividers, and `%exit`
reasons for a detach, which tmux does not send.

## TM20 · The lines between tiled panes dragged (2026-11-11)

A press on the line right of a tiled pane, outside every pane and box, and
a drag resize that pane's width, `resize-pane -t %N -x`; on the line below
it, its height, `-y`; tmux takes the room from the neighbor. A tiled
pane's size, unlike a floating one's, counts no border. `Drag` has a kind
now: the box moved, the box resized, the line right, the line below. (Since TM38 each edge of
a box resizes only its own way, and the pointer shows it.)

**Checked against tmux** (`bench/tmux/show.py --scenario lines`): with the
window split left and right and the right split again, the line right of
the left pane dragged 10 left made it 40 wide from 50 and the right column
59 from 49; the line below the top right pane dragged 3 down made it 17
high from 14 and the one below 11.

## TM21 · Colors for the tab bar, the lines and the boxes (2026-11-11)

What puritty draws around tmux's panes is written into the canvas in
color from the 256 (`drawText`, with autowrap off so nothing moves): the
tab bar a dark band (250 on 236), its active tab puritty's amber with dark
bold text (234 on 214); the lines between tiled panes a quiet gray (240);
a floating pane's box gray (245), and the active pane's box amber (214), so
the pane the keys go to is seen at once. They are fixed colors for now;
a light look, or a palette of the user's, may want them from the look.

## TM22 · The tab bar at the bottom, by default (2026-11-11)

*Gilbert, 2026-11-11, using tmux 3.8 with `-CC`:* the bar used to be at the
bottom, where tmux's status line is. `[tmux] tabs = "bottom"` (the default)
or `"top"` places it; the settings window has it on the Window page. At the
bottom, tmux's rows are the window's from the top, and the bar is the last
row; at the top, the panes are drawn a row down as in TM18. Only where the
panes are drawn, where the bar is drawn and clicked, and `move-pane -Y`
follow it; tmux is told a row less either way. The show.py scenarios now
click their tabs on the bottom row, and pass.

## TM23 · Typed keys go through tmux's key table (2026-11-11)

*Gilbert, 2026-11-11, using tmux -CC:* with plain `tmux` his prefix,
`C-a` from his tmux.conf, works; under `-CC` it did nothing, and there was
no way to control tmux from the keyboard.

**Why.** TM5.9 had keys sent as `send-keys -t pane -H`, which is what
iTerm2 does: the bytes go into the pane and no key table is looked at, so
neither the prefix nor a root binding (`bind -n`) ever fires. iTerm2's
users drive tmux from iTerm2's menus; a tmux user expects their bindings.
Every gate typed text and Enter, and made panes from a second tmux
client, so none pressed a binding.

**Now.** tmux 3.8's `send-keys -K` sends keys to the client, which looks
them up as keys typed at a terminal are (tmux(1), `send-keys`). Measured
by hand on a control client: `send-keys -K C-a '"'` split the pane;
`send-keys -K -H 01 22` did not, because `-H 01` is the character 0x01, not
the key C-a, so a key with Ctrl or Alt has to go by its name. Ten keys
sent as ten lines in one write, as one line of `;`, and as one command all
arrived in order.

A typed key (`TmuxMode.typed`) is sent as:

- a named key (arrows, Home, End, PPage, NPage, IC, DC, F1–F12, Tab,
  BTab, Enter, KPEnter, Escape, BSpace) by its name, with `C-`, `M-` and
  `S-` for its modifiers (`send-keys -K 'C-Up'`);
- a character with Ctrl by `C-` and its unshifted character, `S-` for
  Shift on a letter (`C-a`, `C-S-a`), Ctrl+Space as `C-Space`;
- a character with Alt by `M-` and the character typed (`M-x`, `M-!`);
- other text as its UTF-8 bytes through the client (`send-keys -K -H`),
  which reaches the pane whole (Korean measured) and is a binding's key
  after the prefix (`|` measured);
- a chord with Super, which tmux has no name for, as before, the pane's
  bytes with `-t pane -H`.

A key no binding takes goes to the active pane, encoded by tmux for that
pane's modes as for any client. Pastes and the mouse still go to the pane
with `-t pane -H`: a paste is not keys to look up, and puritty draws and
routes the mouse itself (TM16).

**Checked** in `bench/tmux/show.py --scenario prefix`, with his
tmux.conf (prefix C-a, `|` and `-` split, `"` unbound, vi copy mode, `bind
-n C-k` clearing the screen and history), each step read back from tmux:
typed `echo 한글 typed` arrives; `C-a |` makes 2 panes and `C-a -` 3; `C-a
"` leaves 3; `C-k` takes the history from 47 lines to 0; `C-a [` enters
copy mode and `q` leaves it. The build, tabs, select and mouse scenarios
give what they gave; packages/tmux 26 tests, app 102.

## TM24 · What tmux does for a keyboard user under -CC: survey and guard (2026-11-11)

*Gilbert, 2026-11-11, after TM23:* "Why did we miss this in our tmux
support? It makes me wonder if we are missing other tmux things." Then:
-CC must support tmux's right-click menu too; puritty is free to draw these
things its own way, as it draws the tabs, "but we should always have an
option for the user to choose our look vs a more traditional tmux look".
He drives tmux entirely from the keyboard.

### TM24.1 · How it was measured

`bench/tmux/bindings.py` starts tmux 3.8 with its default bindings (two
panes, two windows, a paste buffer), attaches a control client, and for
each of the 93 bindings of the `prefix` table sends `send-keys -K C-b
<key>`, as puritty sends keys since TM23. It records what the control
client is sent, and what changed (panes, windows, sessions, clients,
buffers) as a second client reads it. A prompt's binding is followed by
`probe` and Enter, a confirmation's by `y`. The root table is the mouse's
(30 bindings) and Gilbert's own `bind -n C-k`, done in TM23.

### TM24.2 · Found: four ways a binding can wedge or lose the client

- **`confirm-before` and `command-prompt` leave the control client
  answering nothing, for good.** Both return "wait", which holds the
  client's command queue until the prompt closes; a control client's keys
  arrive as commands on that same queue, so the `y` never reaches the
  prompt. Measured: after `send-keys -K C-b x`, `display -p still-here`
  had no reply, nor did anything after it. TM23 made this reachable: from
  2ddf18a to this section, `C-a x` (or `,`, `$`, `.`, `'`, `/`, `:`, `f`,
  `T`, `&`) under puritty froze the session's window.
- **`suspend-client` (`C-z`) makes tmux drop every key from that client**
  (`server-client.c` ignores a suspended client's keys), and nothing
  resumes a control client: measured, keys after it reached no pane, nor
  after `refresh-client`. `lock-client` is harmless (keys still arrive).
- **`display-message` writes `%message` inside the binding's own
  `%begin`/`%end` block** (flags 0), not as a notification, so puritty,
  which drops blocks that are not its own, never saw it. A binding's error
  (`can't find window: 5`) comes back the same way, as the block's
  `%error`.
- **Output that a terminal client shows in a view comes back as text** in
  the binding's block: `list-buffers` (`#`), `list-keys -N` (`?`),
  `show-messages` (`~`).

### TM24.3 · Every default binding, under -CC

| what happens | keys (prefix table) |
|---|---|
| works through the panes and layouts | Space ! " % * ; @ E ] c l n o p z { } arrows, M-1…M-7, M-o, M-arrows, C-o, C-arrows, C-b (send-prefix), `(` `)` (other session), d (detach: `%exit`), g (switch-client -T move) |
| tmux enters a mode puritty does not show (TM25.4) | [ PPage (copy mode), = (choose-buffer), C (customize), D (choose-client), s w (choose-tree), t (clock), Tab BTab (switch-mode in a floating pane) |
| said in the tab bar now (TM24.4) | i (display-message), errors: 0–9 for a missing window, L with no last session, M-n/M-p with no alert |
| output dropped; a terminal client shows a view | # (list-buffers), ? (list-keys -N), ~ (show-messages) |
| held back now (TM24.4); would wedge the client | $ ' , . / : f T (command-prompt), & x (confirm-before), C-z (suspend-client) |
| nothing for a control client | < > (display-menu: nothing sent, nothing changed; `display-popup` returns at once for a control client, `cmd-display-menu.c:594`), q (display-panes: a mode on the active pane that ends by itself, no numbers puritty could show), m (marks the pane: tmux has it, puritty draws no mark), M (clears it), S-arrows and DC (refresh-client -U/-D/-L/-R/-c: pan a client smaller than its window; a control client has the window's size) |
| nothing to see | r (refresh-client) |

Not measured by this probe, and on the list for TM25: tmux's status line
(`status-left`, `status-right`; a control client has none,
`status.c:104`), pane titles and `pane-border-status`, the bell and
activity flags a window's tab could show, copy mode's copy reaching the
system clipboard (`set-clipboard on`, `%paste-buffer-changed`), and the
root table's mouse bindings, which puritty does not send since it handles
the mouse itself (TM16).

### TM24.4 · The guard, now

- **Following tmux's key tables** (`packages/tmux` `Tmux.Bindings`): on
  attach puritty reads `list-keys` and `#{prefix} #{prefix2}
  #{repeat-time} #{version}`, and follows the table each key leaves the
  client in, as tmux does: the prefix to `prefix`, a binding back to
  `root`, a `bind -r` key keeping its table for `repeat-time`, and
  `switch-client -T` to the table it names.
- **Held back:** a key whose binding has `command-prompt`,
  `confirm-before` or `suspend-client` is not sent; puritty sends
  `switch-client -T root` when the prefix had moved tmux out of `root`,
  and says `puritty: x is confirm-before; tmux -CC shows no prompt yet`
  at the tab bar's right.
- **Said:** a `%message` or an `%error` in a block that is not puritty's
  is shown at the tab bar's right until the next key.
- **tmux before 3.4** has no `send-keys -K` (tmux CHANGES, 3.4; 3.8 fixed
  where those keys land in the input queue). puritty asks the version and
  sends keys to the pane as before TM23 on an older tmux; the prefix there
  says `tmux's key bindings under -CC need tmux 3.4 (send-keys -K)`.
  Measured on 3.3a (nixpkgs 23.05): typing had also been lost on it, since
  its layouts do not mark the active pane and puritty never learned it; the
  window query now asks `#{pane_id}` with the window.

**Checked:** packages/tmux 37 tests (Bindings 11: the escaped key, `-r`,
prefix and back, the confirmation and both prompts held, repeat and its
expiry, a repeating key not reaching a non-repeating binding,
`switch-client -T`, a plain root binding sent, suspend held, the version
rule). `bench/tmux/show.py --scenario prefix`, with Gilbert's tmux.conf,
on 3.8: `C-a x`, then `C-a ,`, then `C-a |` makes the fourth pane (tmux
still answers), the bar says why (TM25 asks them instead; the step now answers Escape to each); `C-a i` shows tmux's message; `C-a C-z`
then typing reaches the pane; `C-a 5` shows `can't find window: 5`. On
3.3a: typing reaches the pane and the bar says why the prefix does
nothing. The build, tabs, select, mouse, safety, lines and attach
scenarios give what they gave.

### TM24.5 · Plan, keyboard first, each with tmux's look as an option

One setting chooses the look of everything below: `[tmux] look =
"puritty"` (boxes over the panes, as the settings window's dialogs) or
`"tmux"` (on the bar's row and over the panes as a terminal client draws
them). Leaning: one setting, not one per feature; `[tmux] tabs` stays for
where the bar is.

1. **Prompts and confirmations, drawn by puritty** (the held keys today).
   puritty runs the binding itself instead of sending the key:
   `confirm-before -p text cmd` asks the text (its formats expanded by
   `display -p`) and on `y` runs `cmd`; `command-prompt` takes `-I`, `-p`,
   `-k` and the template, puritty edits the line (history, Tab for nothing
   at first) and runs the template with `%%`/`%1` replaced. A binding with
   more than these (`if-shell … { command-prompt … }`) is run as tmux
   would, puritty taking the prompt's part. tmux look: the prompt on the
   bar's row in `message-style`.
2. **Views:** what `#`, `?`, `~` and any binding's command print, in a box
   puritty scrolls (q or Escape closes); tmux look: over the active pane.
3. **Menus:** `display-menu` read from the binding (`<`, `>`, and the
   right-click's `MouseDown3Pane`, sent to puritty's mouse code), drawn at
   the place tmux would put it, run as chosen.
4. **`display-panes`** numbers over the panes, a digit choosing one.
5. **Status line:** `status-left` and `status-right` asked with
   `refresh-client -B` subscriptions, shown in the bar; tmux look draws
   `status-style` and the window list as tmux would.
6. **Marks and flags:** the marked pane, pane titles (`pane-border-status`),
   bell and activity on the tabs.

The order is by what a keyboard user meets first; 1 removes every held key.

## TM25 · tmux's prompts asked by puritty, and copy mode's table (2026-11-11)

Item 1 of TM24.5: the keys TM24 held back now open puritty's own prompt,
which runs what tmux would have run. Gilbert, 2026-11-11: "Ok, proceed".

### TM25.1 · Copy mode's keys were a second way to wedge the client

tmux looks a key up in the active pane's mode table while the client is in
`root` (`server-client.c:1531`): `copy-mode-vi` or `copy-mode` by
`mode-keys` (`window_copy_key_table`), the only modes with a table. There,
`/ ? :` and `f F t T` are `command-prompt -P` (3.8's prompt in the pane)
and the digits `command-prompt -NP`, which wait as `command-prompt` does.
Measured: after `send-keys -K C-b [` and `send-keys -K /`, the control
client answered nothing again. Gilbert sets `mode-keys vi`, so TM24's guard
missed his copy mode's search.

puritty now follows each pane's mode: `list-panes -s -F 'M #{pane_id}
#{pane_mode} #{mode-keys}'` on attach and, for one pane, on each
`%pane-mode-changed`. `Bindings.route` takes the active pane's table and
does what tmux does with it: the mode table first while in `root`; the
prefix from any table but `prefix`; a key bound nowhere in its table
looked for in `root` (TM24 did that only while repeating). A binding sent
that enters copy mode (`copy-mode`, `copy-mode -u`) sets the pane's table at
once, before tmux's notice, so that `C-a [ /` typed within a round trip is
looked up in copy mode.

### TM25.2 · The prompt

- **Read from the binding** (`packages/tmux` `Tmux.Syntax`): tmux's words,
  quotes, `{ … }` blocks and `;`, as `list-keys` writes them.
  `confirm-before`: `-p`, `-c`, `-y`, and the command; with no `-p`, tmux's
  own `Confirm 'cmd'? (y/n)`. `command-prompt`: `-p` and `-I` split at
  commas (`-l` not), `-1`, `-N`, `-k`, flags run together (`-1P`, `-NP`),
  the template a block or a string, and with none, the colon prompt whose
  answer is the command. The commands after the prompt in the binding run
  when it closes, answered or not, as tmux continues the queue.
- **Formats:** a question or first text holding `#` is expanded by
  `display-message -p` (`kill-pane #P?` shows `kill-pane 1?`); a first text
  that comes back after a key has changed the line does not replace it.
- **Keys** (`TmuxMode.promptKey`): a confirmation runs on its key, or Enter
  with `-y`; any other key says no. A line edits as tmux's emacs
  `status-keys` do: Left, Right, Home, End, C-a, C-e, C-b, C-f, BSpace, C-h,
  DC, C-d, C-u, C-k, C-w; Up and Down go through earlier answers; Enter
  answers; Escape, C-c, C-g cancel. `-1` takes a key's text, `-k` a key's
  name, `-N` digits, and any other key answers the count and then goes on
  as typed, so copy mode's `3k` sets the count and moves. Text from an input
  method or a paste goes into the line, a line end as a space.
- **Run:** each answer fills the template: `%%` (or `%%%`) the first
  answer once, `%1`…`%9` each theirs, in the word they are written in and
  inside blocks; a filled word is written again in single quotes, so what
  is typed is one argument and never tmux syntax (a name `a"; kill-server;
  'x` stays a name). The line is sent as puritty's own command; an error,
  or the first line of what it prints, shows at the bar.
- **Drawn** by `[tmux] look`: `"puritty"` (the default) in the window's
  question box (`Dialog`, SC23, which now has a caret inside the line), the
  pane's cursor hidden; `"tmux"` on the bar's row in tmux's default
  `message-style`, black on yellow, the caret after the text before it,
  wide characters placed by the core. In tmux's look, a message also takes
  the whole row, as on tmux's status line.

**Checked:** packages/tmux 51 tests (Syntax 12: both commands' flags,
defaults, run-together flags, several prompts and the commands after, a
binding that is no prompt, an answer that tries tmux syntax, `%1 %2`, a
word around `%%`, a string template, `;` inside a block; Bindings 13, two
new: copy mode's table, and root after the prefix). `bench/tmux/show.py
--scenario prompts`, Gilbert's tmux.conf, in each look, read back from
tmux: `C-a x` then `n` leaves 2 panes, then `y` 1; `C-a ,` with `editor 1`
renames the window, then `한글 창`; `C-a ,` Escape leaves it, tmux still
answering; `C-a :` `split-window -h` makes 2 panes; in copy mode `3 k`
moves the cursor from row 28 to 25; `/` `echo` finds `echo`; `q` leaves the
mode. App tests 104; every harness and tmux scenario as before.

### TM25.3 · Not yet

- `status-keys vi`: the line edits with emacs keys only.
- ~~`-i` (incremental search, copy mode's emacs table) answers once, on
  Enter, rather than on each key.~~ Done (TM40).
- Tab completion on the colon prompt.
- A binding whose prompt is inside another command (`if-shell … {
  command-prompt … }`) is still held back with a message (none of tmux's
  defaults is).
- tree mode's own questions (`x` in choose-tree) are tmux's `status_prompt`
  without a waiting command: they do not wedge the client but are not
  shown.

### TM25.4 · Found: tmux's modes are not drawn under -CC

The prompts scenario's pictures show copy mode as a plain pane: tmux sends
a control client a pane's output (`%output`), never a mode's screen. Copy
mode, view mode (`prefix ?`), choose-tree, the clock and the other modes
change what tmux does with keys, and TM24's table had them as working
because the probe read tmux's state, not the picture. TM24.3 is corrected.
What there is to draw them with, measured on 3.8: `capture-pane -M` gives
copy mode's backing screen, the pane's own lines, not the view with its
cursor, selection or position; the formats give the rest (`copy_cursor_x`,
`copy_cursor_y`, `scroll_position`, `selection_present` and the selection's
ends). For a keyboard user in vi copy mode this comes before TM24.5's menus.

## TM26 · What tmux prints, in a view (2026-11-11)

Item 2 of TM24.5. A terminal client shows what a command prints for it
(`list-keys -N` from `prefix ?`, `list-buffers` from `#`, `show-messages`
from `~`, anything run from the colon prompt) in view mode over the active
pane. A control client gets it as the lines of the command's block
instead: a key binding's block is flags 0 (TM24.2), a command puritty ran
from a prompt is its own (TM25, `ForRan`).

**Shown:** lines in either block open a view (`TmuxMode.View`), unless the
block holds `display-message`'s `%message`, which goes to the bar as
before; a command's error goes to the bar too. Tabs become spaces to the
next column of eight and other control characters spaces, so nothing
printed reaches the canvas as a sequence. While it is open the view takes
every key and drops what an input method commits or a paste brings; the
pane's cursor is hidden.

**Keys:** q, Escape and C-c close it; Up, Down, k, j, C-p, C-n, C-y, C-e
and Enter move a line; PPage, NPage, C-b, C-f, b, f and Space a page (the
view's rows less two, as tmux pages: measured 21 in a pane of 23 rows);
C-u and C-d half a page; g, Home and M-< the top; G, End and M-> the bottom.

**Drawn** by `[tmux] look` (TM25.2): `"puritty"` in a box over the panes as
wide as the longest line (40 columns at least, the window at most) and as
tall as its lines, amber edges on the tab bar's dark band, with "q: close"
and where it is (`28-54 of 89`) on the bottom edge. `"tmux"` over the
active pane, as tmux draws view mode, measured on 3.8 by a tmux client
inside another tmux: the lines from the pane's top, and `[N/M]` in
`mode-style` at its top right, M the lines that do not fit and N those
below the view, so it opens at `[M/M]` (`prefix ?` in 23 rows: `[70/70]`)
and G gives `[0/M]`. tmux 3.8 writes the top line's time before it
(`copy-mode-position-format`); puritty has no time for a line and leaves
it out.

**Checked:** `bench/tmux/show.py --scenario views`, Gilbert's tmux.conf,
in each look: `C-a ?` opens the view; `zzz`, `j j Next`, `G` move it and
`zzz` never reaches the pane; `q` closes it and typing reaches the pane
again; `C-a #` with a buffer set shows it; `C-a :` `list-windows` shows the
window; tmux answers after. Every picture looked at.

**Not yet:** the wheel does not scroll the view; a line wider than the view
is cut, where tmux's copy mode scrolls sideways; copy mode's search is not
offered inside the view.

## TM27 · tmux's menus, shown by puritty (2026-11-11)

Item 3 of TM24.5. `display-menu` does nothing for a control client
(`cmd-display-menu.c` returns at once), so `prefix <` (the window's menu),
`prefix >` (the pane's), the right button's menu and the `move` table's
(`prefix g` then `,` or `.`, an `if-shell -F` around one) showed nothing.

**Read** (`Tmux.Syntax.menuOf`, `ifFormatOf`): `display-menu`'s flags
(`-T -t -x -y` and the others that take a value) and its items, a name, a
key and a command each, or `''` alone for a line; `if-shell -F [-t] format
{ yes } [{ no }]`. `Tmux.Bindings.held` now holds a binding with
`display-menu`, as it holds a prompt.

**Run** (`TmuxMode.runLine`): a command line puritty runs for tmux as tmux
would. A prompt opens puritty's (TM25); a menu opens puritty's; an
`if-shell -F` asks tmux its format (`display-message -p -t pane`) and runs
the branch it gives (true unless empty or `0`); anything else is sent, each
command on its own line (tmux answers each command of a line with a block
of its own and stops at the first that fails, so one per line keeps the
answers counted; TM25's `closePrompt` now does the same). `-t =`, the
mouse's pane, which a control client has no event for, is made the pane's
id (`Syntax.retarget`); `send-keys -M` is left out, since puritty hands a
pane the mouse itself; `suspend-client` is still said, not run.

**Formats:** tmux expands a menu's title, names and commands when it shows
it (`menu_add_item`); puritty asks `display-message -p -t pane` for each
that holds a `#` and shows the menu when all have come back. `display-
message` also hands `%` to strftime, which made the Rename item's `%%` one
`%` (measured: the window was renamed `%`), so each `%` is sent as `%%`
(`noTime`, also for TM25's prompt texts). `mouse_word` and `mouse_line`
have no event to come from: puritty sets the pane's options
`@puritty_mouse_word` and `@puritty_mouse_line` from the cell clicked
(`Vt.wordAt`, `Vt.lineAt`) and reads the binding with those names instead,
so the right button over a word gives tmux's Search For, Type, Copy and
Paste items for it. From a key they are set empty, as tmux has no word
then.

**Shown** as tmux shows a menu (`menu.c`), measured on 3.8 with a tmux
client inside another tmux: a name expanded to nothing is a line, never
two together, none first or last; a name starting with `-` is dim, cannot
be chosen and has no key; the key in brackets at the right; from a key the
first item that can be chosen is chosen, from a click none. Placed by `-x`
and `-y`: `P` the pane's left with the menu's last row on the pane's last,
`W` at the window's tab, beside the bar, `M` at the clicked cell, `C` the
middle, `R` the right, a number as given; kept inside the panes' rows.
`[tmux] look = "tmux"`: single lines, the title in the middle of the top
edge, gray on dark, the chosen item black on yellow (`menu-selected-style`);
`"puritty"`: the view's amber box, the chosen item amber.

**Keys:** an item's own key runs it; Up, k, BTab and Down, j, Tab move;
Home, g and End, G; Enter or Space runs the chosen item; Escape, q, C-c
close. **Pointer:** a press inside chooses the item under it, letting go
over an item runs it once the pointer has been pressed or moved since the
menu opened (so letting go of the right click that opened it does not), a
press outside closes it, the wheel does nothing.

**The right button** (button 2 as puritty numbers them), over a pane whose
program does not take the mouse, without Shift, and when it is not the
paste button: tmux's own `MouseDown3Pane` binding, run as `if-shell -F -t
pane '#{mouse}' { binding }`, so it does nothing while tmux's `mouse` is
off, as in tmux.

**Checked:** packages/tmux 54 tests (Syntax 15: a menu's title, place and
items with a line and a disabled name; `-t =`, an empty command and
commands after; `if-shell -F`'s branches, a shell `if-shell` not read).
`bench/tmux/show.py --scenario menus`, Gilbert's tmux.conf, each look:
`C-a <` drawn at the tab with Swap Left and Right dim in one window, Down
Down to Mark; `n` opens the rename prompt and `renamed` names the window;
`C-a >` then `h` splits; Escape closes, tmux answering; `C-a >` Down Enter
splits; with `mouse on`, the right button over `wordy` shows Search For
wordy, Type wordy, Copy wordy, then `v` splits, `c` puts `wordy` in a
buffer, and a click on Zoom zooms. Every other scenario gives what it
gave. Every picture looked at.

**Not yet:** the pointer over an item does not mark it until a button is
pressed (puritty is told of motion only while a button is held); a style
in a name (`#[underscore]`) is left out, not drawn; `-O` (a menu that stays
open after its button is let go) and `-C` (the first item) are not read;
`MouseDown3Status` and the other status-line bindings are not offered,
since puritty's tab bar takes those clicks.

## TM28 · The panes' numbers, shown by puritty (2026-11-11)

Item 4 of TM24.5. `display-panes` (`prefix q`) draws on a terminal
client's own screen, which a control client has none of, so nothing was
shown and a digit typed after it went to the pane.

**Read** (`Tmux.Syntax.panesOf`): `-d` (how long, in ms), `-N` (no digit
chooses), the template (`select-pane -t '%%'` by default) and the commands
after it. `Tmux.Bindings.held` holds it, and `TmuxMode.runLine` runs it:
puritty asks `list-panes -F 'N #{pane_id} #{pane_index}'` for each pane's
index and shows them. `display-panes-time` is read as puritty attaches.

**Keys:** a digit that is a pane's index runs the template with it (filled
as a prompt's answer is, TM25) and closes the numbers; any other key closes
them and goes no further, as tmux's overlay takes it. **Time:** the
numbers close by themselves after `-d` or `display-panes-time`:
`TmuxMode.dueAt` is a time the loop wakes for (`Main.nextAt`), and
`TmuxMode.tick` closes them then, the window drawn again.

**Drawn** as tmux draws them, measured on 3.8 with a tmux client inside
another tmux: each index in `window_clock_table`'s digits, five cells
square and a cell apart, the first at the pane's middle less three cells a
digit and two rows up, in `display-panes-color` (blue) or
`display-panes-active-color` (red) for the active pane, with the pane's
size (`50x29`) at its top right in the same color; a pane too small for
the digits gets the index as text in its middle. `[tmux] look =
"puritty"`: the same digits, gray and the active pane's amber, without the
size.

**Checked:** packages/tmux 55 tests (Syntax 16: the default template; `-N
-d 3000`, a block and a command after). `bench/tmux/show.py --scenario
panes`, Gilbert's tmux.conf, each look, `display-panes-time` 3000 for the
pictures: `C-a q` shows 0, 1 and 2 over three panes, the active one's in
red or amber; `0` makes pane 0 active; after the time the numbers are gone
and typing reaches the pane. The prefix and menus scenarios give what they
gave.

**Not yet:** an index of two digits (ten panes or more) cannot be chosen,
as the first digit closes the numbers; tmux waits for the second.

## TM29 · tmux's status line (2026-11-11)

Item 5 of TM24.5. A control client has no status line (`status.c`), so
`status-left`, `status-right` and the window list as tmux formats them
were nowhere; puritty's tab bar showed the windows its own way.

**Asked** with subscriptions (`refresh-client -B`, tmux 3.2 on), sent as
puritty attaches: `#{T:status-left}` and `#{T:status-right}` (`T:` gives
strftime the result, so `%H:%M` is the time), `status-style`,
`window-status-separator`, the two lengths, and for every window (`@*`)
its `window-status-current-format` or `window-status-format`, expanded,
its matching style, and its flags. tmux sends each when it changes, at most
once a second; `Tmux.Control`'s `SubscriptionChanged` now carries the
window it is for (`-1` for none). Measured on 3.8: `status-style` is
`bg=themegreen,fg=themeblack`, the current window's style `underscore`,
the formats `#I:#W#{?window_flags,#{window_flags}, }`.

**Styles** (`Tmux.Style`): an option's style and a format's `#[…]` made
into SGR: named colors, `bright…`, `color…`, `#rrggbb`, 3.8's theme
names as the color they name, the attributes and their `no…`, `none`;
`default`, alone or as a color, is the base style's, as tmux takes a
window's `default` style to be the status line's and `#[default]` to go
back to it. What places text (`align`, `list`, `range`, `fill`) is left out.

**Drawn** by `[tmux] look`: `"tmux"` as tmux draws its status line,
compared with tmux 3.8 drawing in a tmux client inside another tmux: the
row in `status-style`, `status-left` cut to `status-left-length`, each
window's own text in its own style with the separator between,
`status-right` cut to its length at the right edge; a click on a window's
text selects it, as a tab did, and a menu placed at `W` goes to it.
`"puritty"`: the tabs as before, and `status-right` without its styles at
the bar's right, where what tmux or puritty says (TM24) goes in its place
until the next key.

**Checked:** packages/tmux 61 tests (Control 16: a subscription's name,
window and value; Style 5: theme, named, bright, 256 and RGB colors,
attributes on and off, a format's runs, `default` as the base's, strip).
`bench/tmux/show.py --scenario status`, Gilbert's tmux.conf, each look:
`[0] 0:first- 1:sh*` and `"nene" 13:46 11-Nov-26` as tmux shows them; then
`status-right` set to `#[fg=white,bg=red,bold] right #[default] %H:%M ` and
`status-left` to `#[fg=yellow]<#S> ` while attached, both drawn within a
second; in tmux's look a click on `0:first-` selects it. The tabs, prompts
and menus scenarios give what they gave.

**Not yet:** `status-justify` (centered or right window lists),
`status-position`, more than one status line (`status 2`) and `status off`
are not read: the bar stays where `[tmux] tabs` puts it; a wide character
counts one cell in the line's layout.

## TM30 · Marks, pane titles, bells and activity (2026-11-11)

Item 6 of TM24.5, the last. A terminal client shows these on its borders
and status line, which a control client has none of.

**Asked** with more subscriptions (TM29): `pane-border-status` and
`pane-border-style` for the session, and for every pane (`%*`) its
`pane-border-format` expanded (`T:`), its border's style (`E:` of
`pane-active-border-style` for the active pane, which in 3.8 is itself a
format: magenta when marked, green otherwise, `pane-border-style` for the
rest) and `pane_marked`. `SubscriptionChanged` now carries the pane too.
The windows' style subscription adds `window-status-bell-style` and
`window-status-activity-style` when the window's flag is set.

**Titles take a row tmux does not announce.** Measured on 3.8: with
`pane-border-status top`, panes on the window's top edge move down a row
and lose one, with `bottom` panes on its bottom edge lose their last row,
and the others' titles are on the line between panes; tmux sends no
`%layout-change` for any of it, the layout still giving the whole cell.
puritty places tiled panes so (`fitted`), sizes their terminals to it, and
sizes them again when the setting changes (`refit`).

**Drawn:** the title row as tmux draws it: the border's line along it, the
title from two cells in, the part after `#[align=right]` (3.8's `[f][z][x]`
buttons) at the right. In tmux's look the lines are in `pane-border-style`
and the active pane is framed in its own style; the marked pane is framed
in magenta in both looks. The tabs in puritty's look show a window's
alerts and marks after its name (`!` a bell, `#` activity, `~` silence,
`M` the marked pane, `Z` zoomed), a bell's tab white on red, activity's
amber; in tmux's look the window's own text carries its flags, in its bell
or activity style (`reverse` by default).

**Checked:** packages/tmux 61 tests (Control: a pane's subscription, `%2`
read as 2). `bench/tmux/show.py --scenario marks`, Gilbert's tmux.conf,
each look: `C-a m` marks the pane (tmux says `pane_marked` 1) and it is
framed in magenta; `pane-border-status top` set while attached moves both
panes down a row and shows `0 "nene"` and `1 "nene"` with `[f][z][x]` on
the line, as in a tmux client; `printf '\a'` in window 1 behind window 0
gives it `!` (tmux's flags `!-`), its tab red in puritty's look and
`1:sh!-` reversed in tmux's. Every other scenario gives what it gave.

**Not yet:** a click on the title's `[f]`, `[z]` and `[x]` does nothing
(tmux 3.8's `range=control` buttons); a floating pane's title is drawn
over its box but its own place is not changed; puritty does not ring or
flash for a bell in a pane it shows.

## TM31 · Copy mode drawn by puritty (2026-11-11)

TM25.4 found that tmux sends a control client a pane's output, never a
mode's screen, so copy mode looked like a plain pane: no cursor, no
selection, no scrolling. Gilbert uses vi copy mode from the keyboard.

**What tmux gives.** Measured on 3.8: `capture-pane -M` gives the pane's own
lines for copy mode, tree mode and clock mode alike, never what the mode
draws. The formats give copy mode's state: `scroll_position` (lines back
from the bottom), `history_size`, `copy_cursor_x` and `copy_cursor_y` (in
the pane), `selection_present`, the selection's ends
(`selection_start_x/y`, `selection_end_x/y`) in tmux's lines, 0 the
history's first, so the view's top line is `history_size` less
`scroll_position` (measured: after two lines up, a selection begun, a line
up and a page up, the end's line was 79 − 10 + 8 = 77), and
`rectangle_toggle`.

**Drawn from puritty's own copy of the pane.** puritty keeps every pane's
history (TM15, TM17), so copy mode is that history, scrolled: a pane in
copy mode (`copy-mode` or `copy-mode-vi` in its mode, TM25) is asked
`display-message -p -t pane 'C #{pane_id} #{scroll_position} …'` after
each key typed while it is the active pane, and when output reaches it.
A question already out is not asked twice: the pane is marked and asked
again when the answer comes, so the last answer is from after the last key
(found by the scenario: `Space k k $` typed at once left the picture one
key behind). The answer sets the pane's view back by `scroll_position`
(the bottoms of the two histories are the same screen, so the lines agree
however long either history is), puts the cursor at `copy_cursor_x/y`,
and inverts the selection, its ends included, by cells, or by columns for
a rectangle. `[scroll_position/history_size]` is at the pane's top right,
in `mode-style` in tmux's look and amber in puritty's. Leaving copy mode
(`%pane-mode-changed`) gives the pane back its own view.

**Checked:** `bench/tmux/show.py --scenario copy`, Gilbert's tmux.conf
(vi keys), each look, after 60 lines: `C-a [`; `k k k 0` puts the cursor
at 0,25 (tmux: `0/33 0,25`); `Space k k $` selects from `line 58` back to
the end of `line 56` (tmux: start 0,58, end 6,56) and the picture shows
exactly that; `C-b` scrolls to `[27/33]` with the selection grown up to
the cursor; `Enter` (3.8's vi table has no `y`) copies `6\nline 57\nl`
into tmux's buffer and leaves copy mode. Every other scenario gives what
it gave.

**Not yet:** ~~search matches are not marked (tmux highlights them)~~
(marked, TM41); a line
longer than the pane that tmux wrapped is where puritty wrapped it, which
is the same only when the pane's width has not changed since; lines beyond
puritty's own history (`[scrollback] lines`) cannot be shown. Tree mode,
the clock and tmux's other modes are not drawn (TM32).

## TM32 · The tree, the clock and tmux's other modes (2026-11-11)

The rest of TM25.4. tmux's other modes draw only on a terminal client's
screen, and `capture-pane -M` gives the pane's own lines for them too
(TM31), so there is nothing to mirror. Measured on 3.8, the default
bindings that enter one: `s` and `w` (`choose-tree -Zs`, `-Zw`), `t`
(`clock-mode`), `=` (`choose-buffer -Z`), `D` (`choose-client -Z`), `C`
(`customize-mode -Z`).

**The tree is puritty's.** `choose-tree` (and its old names
`choose-session`, `choose-window`) is held (`Tmux.Bindings.held`) and read
(`Tmux.Syntax.treeOf`: `-s`, `-w`, `-Z`, the template, by default
`switch-client -t '%%'`) and run by puritty, as menus are (TM27): it asks
`list-sessions` and `list-windows -a`, lists the sessions with an open
one's windows under it, folded (`-s`) or open (`-w`), the current session
or window chosen. Keys as tmux's tree mode takes them: Up, Down, k, j,
C-p, C-n, PPage, NPage, Home, End, g, G; Right and l open a session, Left
and h fold it; `+` and `-` open and fold all; Enter, or a row's digit,
runs the template with the row's id (`$1` a session, `@2` a window; tmux
takes either as `switch-client`'s target, measured); q, Escape and C-c
close it. Drawn in tmux's look as tmux lists it, `(0)` keys (since TM37 every
row's key, in both looks), `+`/`-`, the
windows joined by `├─>` and `└─>`, the chosen row in `mode-style`, over
every pane for `-Z`; in puritty's, the view's box. tmux's preview of the
chosen item, under the list, is not drawn.

**The clock is drawn.** Each pane's mode is kept by name with its table
(`modeLine`); a pane in `clock-mode` shows `HH:MM` in tmux's five-cell
digits and colon in `clock-mode-color` (blue; amber in puritty's look),
in the pane's middle, the cursor hidden. The time of day is tmux's: on
the first clock puritty asks `display-message -p 'D %H %M %S'` and keeps
its distance from the loop's clock, and `dueAt` wakes the loop as each
minute turns. tmux's own keys leave it, as before.

**The others are said.** A pane in `buffer-mode`, `client-mode`,
`options-mode`, or `tree-mode` entered some other way (another client, a
command) shows, in its middle, `tmux's buffer-mode is not drawn under -CC;
q leaves it`, the cursor hidden, since tmux has the pane's keys and the
pane would otherwise seem to take none.

**Checked:** packages/tmux 62 tests (Syntax 17: `-Zs`, `-Zw`, a template
with `choose-window`). `bench/tmux/show.py --scenario modes`, Gilbert's
tmux.conf, each look, two sessions: `C-a w Up Enter` goes from `main:1`
to `main:0`; `C-a s Up Enter` to `other:0`; `C-a s Escape` stays, tmux
answering; `C-a t` shows the time tmux gives (`14:26`) in its digits, and
q leaves `clock-mode`; `C-a =` with a buffer is `buffer-mode`, said, and
q leaves it. Every other scenario gives what it gave.

**Not yet:** the tree's preview (since TM35), tags (`t`), kill (`x`), sorting (`O`),
filters (`f`) and the panes level; choose-buffer, choose-client and
customize-mode are only said, not drawn.

## TM33 · The app's open checks, and a pane's box bounded (2026-11-11)

Part of `vt-core.md` §VC58's round (`geng checks` before local tabs). The
app's and packages' open checks, 27 of the 51, were sums and differences
over values nothing bounded:

- **`Tmux.Layout.Pane`** now carries a type invariant: its place and size
  0 to 16,384 on each axis, clamped as tmux's layout is read (`bounded`,
  both layout forms), and `down` keeps it below the bar. Every sum puritty
  makes from a pane's box is then inside `Int`, and the tabs to come, which
  will place panes too, inherit it.
- **Menus and views** (TM26, TM27): `menuPlace`, `menuBox` and `boxView`
  take the window's size, 1 to 1000, and promise their box inside it; the
  lines of a view are taken with `Array.dropFirst` instead of `top + r`;
  the pointer's cell and the bar's row are clamped where they are made.
- **The prompt's history** steps one back or one on without a sum that can
  wrap; `Tmux.Syntax.substitute` walks `%1` to `%9` by index.
- **`Window.decode`** (X11 and Windows alike) holds every read and step to
  the bytes left (`advance`), so a short or broken buffer ends the events
  instead of reading past it.
- **`Outbox.leading`** compares a piece against what is left of 64 KB;
  the settings window's host rows and suggestions clamp their indexes.

Checked with `geng checks`: 0 open (51 before); the tmux package's tests
(62); every tmux scenario of `bench/tmux/show.py` gives what it gave.

## TM34 · The panes' ids and terminals, held to the same count (2026-11-11)

`TmuxMode.State` keeps each pane's terminal in `panes` and its id at the
same index in `ids`. Nothing said they were as long as each other, so
`withPane` had to allow for an id with no terminal, and any update that
pushed to one and not the other would have shifted every pane after it
onto the wrong terminal. The record now carries the invariant
`Array.length ids == Builder.length panes`, which the compiler checks at
every place a `State` is built or updated (420 type invariant checks with
the others, 304 before). `sizePane` states that it keeps it, and the
layout's panes are sized by a loop, `sizeAll`, instead of a fold, since the
checker does not follow refinements through a function passed as a value
(geng-lang D829).

`withPane` still allows for the id not being found in `ids` at an index
the terminal list has: `core`'s `Array.findFirst` does not promise that
the index it answers is inside the array. That contract is `core`'s to add
(geng-lang `m4-proof-report.md` PR17).

Local tabs (`docs/terminator.md` TA3, `docs/research/reports/Terminal tabs
survey.md`) will hold the same shape, a list of sessions and the one
shown; their model should carry such invariants from its first line (the
shown tab inside the list, each tab's terminal beside its id) rather than
have them added afterwards.


## TM35 · The tree's preview (2026-11-12)

Gilbert, using `-CC` at work: "when I did prefix s to see my sessions
there was no preview of the panes like there normally is in a non -CC
tmux". TM32 had left it out.

**What tmux draws**, below the list: for a window, its panes laid out as
they are, each showing the part of its screen around the cursor; for a
session, its windows side by side, each its active pane, the current one
marked. puritty does the same with what it asks tmux.

*Corrected by TM88:* tmux draws a window's panes side by side, as a
session's windows, not where they are in the window; puritty's look keeps
them where they are, and tmux's look now draws them as tmux does.

**Asked.** When the tree has loaded, and after every key in it, puritty
looks at the chosen row; if it is not the row already previewed, it asks
`list-panes -t @W` (each pane's id, place, size, whether active, index)
or `list-windows -t $S` (each window's id, size, whether active, index and
name), and on the answer `capture-pane -p -t` each of them, at most
twelve. A window target captures its active pane, as tmux's own preview
of a session does. Each question carries the preview's serial
(`ForPreviewList`, `ForPreviewCapture`), so the replies for a row the user
has moved past are dropped, however fast the keys come.

**Drawn** (`drawPreview`). The list takes a third of the tree's height, or
fewer rows when there are fewer, then a line, then the preview: a
window's panes scaled from the window's cells to the area; a session's
windows side by side, as many as fit at ten cells or more. Each has a top
line with its label (the pane's index, or the window's `index:name`), the
active one's in the active color (tmux's green in tmux's look, amber in
puritty's), and below it the last lines of its capture with the blank
ones at the end dropped, so the text near the prompt shows, cut to the
width in cells (`clipCells`, with `Vt.Width`: Hangul and Han take two). A
tree too small for it (under 8 rows or 12 columns inside) has no
preview.

**Not yet:** the panes' colors (the capture is taken without `-e`, so the
text is drawn plain), and tmux's `v` (preview size) and its arrows across
a session's windows when there are more than fit.

**Checked:** `bench/tmux/show.py --scenario modes`, which now splits the
first window and writes a line in each pane and in the other session:
`C-a w` with `1: sh` chosen previews its one pane; Up to `0: first`
previews its two panes side by side, `left pane` and `right pane`, the
active pane's label amber; `C-a s` previews `main`'s two windows side by
side, `0:first` (its active pane) and `1:sh`; the same in tmux's look,
the active label green. Choosing still goes where it did (`main:0`,
`other:0`).

## TM36 · A filter for the views (2026-11-12)

Gilbert: "A search or filter would be nice in that tmux help panel. As a
user searches for terms, only those lines or items that have substring
that match show up." tmux's view mode has none; puritty draws the view
(TM26), so it can.

**Keys.** `/` in a view starts the filter. What is typed keeps the lines
that have it in them, ignoring case (`String.toLower` on both), from the
first; Backspace takes a character back and C-u all of them; Enter keeps
the filter and gives the keys back to moving (so `j`, Space and the rest
scroll what is left); Escape clears it, and Escape with a filter kept
clears it before a second closes the view. Text an input method commits,
or a paste, goes into the filter while it is typed (`typeInto`), so Hangul
filters too. Ctrl and Alt chords type nothing into it.

**Kept.** `View` holds every line (`all`) beside the lines shown
(`lines`), the filter and whether it is being typed; filtering is
`filtered`, from `all` each time, so a character taken back widens it
again.

**Drawn.** In puritty's look the box keeps the size every line gives it,
so it does not move as lines go, and its bottom edge says `/window  30 of
89`, with `Enter: keep  Esc: clear` while typing (`q: close  /: filter`
before). In tmux's look the same line is on the pane's last row in
`mode-style`, where tmux puts its own search prompt, and `[N/M]` counts
the lines kept.

**Checked:** `bench/tmux/show.py --scenario views`, Gilbert's tmux.conf,
each look: `C-a ?`, `/`, `windowx`, BackSpace shows `/window  30 of 89`
(his configuration binds the splits without notes, so `split` keeps
none, which a first try mistook for a fault); Enter and `j` scroll the 30;
Escape gives the 89 back; `q` closes; nothing typed reached the pane. The
other steps as before.

## TM37 · The tree's row keys (2026-11-12)

*Gilbert, 2026-11-12:* in `prefix s` tmux shows a number at each session,
and pressing it chooses the session; under -CC puritty did not draw them.

**What was wrong.** The keys were drawn only in tmux's look; puritty's
look, the default, had none, though the digits worked. tmux's keys go past
nine, and puritty's did not: measured on 3.4 and 3.8, with fourteen
sessions, through an attached client in a second tmux, tmux numbers the
rows `0` to `9` and then `M-a` to `M-z` (36 in all, the rows after that
have none), pads every key to the longest shown and puts one space after:
`(0) + s00` with ten rows or fewer, `(0)   + s00` and `(M-a) + s10` with
more. puritty's tmux look put two spaces after `(0)`.

**Now.** `treeRowKey` names a row's key as tmux does, `treeKey` takes the
digits and `M-a` to `M-z` by it, and both looks draw it: tmux's as tmux
does, in brackets and padded; puritty's in a column at the row's left
(`0`, `M-a`), the foot saying `Enter or a row's key: go`.

**Checked:** app tests 132. `bench/tmux/show.py --scenario modes` gains
fourteen sessions: in each look `C-a s 1` goes to `k01:0` and
`C-a s M-c` to `main:0`, tmux says; the pictures show the keys, tmux's
look as tmux draws it.

## TM38 · The pointer's shape over what can be dragged (2026-11-12)

*Gilbert, 2026-11-12, on Windows:* dragging the lines between panes works,
but the pointer stayed an I-beam over them, so nothing said a line could
be taken. The pointer should give that feedback.

**The shapes.** `Window.Pointer` had two, the I-beam and the arrow
(phase3-select.md §21). It has five more: a width resized, a height, both
(down and right, down and left) and a move. On Windows they are
`IDC_SIZEWE`, `IDC_SIZENS`, `IDC_SIZENWSE`, `IDC_SIZENESW` and
`IDC_SIZEALL`; on X the theme's `ew-resize`, `ns-resize`, `nwse-resize`,
`nesw-resize` and `move`, or their older names (`sb_h_double_arrow` and
so on), or the cursor font's glyphs when no theme answers, as the I-beam
and the arrow already were.

**Where.** `TmuxMode.pointerShape` answers by the same tests a press
makes: over the line right of a tiled pane, a width; below one, a height;
over a floating pane's box, the top edge (its corners too) a move, the
right and left edges a width, the bottom a height, the bottom corners
both; during a drag, the drag's, wherever the pointer is. The arrow over
tmux's tab bar, a menu, the tree, and a pane whose program takes the
mouse (Shift held gives the I-beam back); the I-beam over the rest of a
pane. Outside tmux, `Main.pointerShape` gives the arrow over puritty's
tab bar, the scroll bar, a menu and a question (the close question's
buttons, TB12).

**Motion for it.** The window sent motion with no button held only while
a program asked for every motion (mode 1003). It now sends it too while a
shape can change under a still button (`Main.hoverShapes`: tmux control
mode, the tab bar, the scroll bar, a menu or a question); such a motion
only moves `hover`, the pointer's place, and goes nowhere else, so what a
program or tmux is told is as before.

**The box's edges.** A box's right, bottom and left edges all resized
both its width and height, from its bottom right, and its left edge the
wrong way. A two-headed pointer there would have said otherwise, so each
edge now does what its shape says: the right edge the width, the bottom
the height, the left edge the width with the box's left following the
pointer (`move-pane -X` and `resize-pane -x` in one line), the bottom
corners both. The kinds are in `Drag`'s comment (4 to 7).

**Checked:** `bench/tmux/show.py --scenario pointers` on Xvfb with no
cursor theme reads the window's cursor through XFixes and names it by the
cursor-font glyph it matches: the left pane `text`, the line right of it
`width`, the line below the top right pane `height`, the box's top edge
`move`, right `width`, bottom `height`, bottom right corner `down-right`,
bottom left `down-left`, left `width`, inside it `text`, the tab bar
`arrow`, and a line's drag with the pointer off the line `width`. The
box's right edge dragged 5 right: `28x6` to `33x6`; its bottom 2 down:
`33x8`; its left 2 left: `4,2 33x8` to `2,2 35x8`. The `mouse` and `lines`
scenarios give what they gave; harness/pointer.py 54, mouse.py, select.py,
events.py 13 and the app tests 132 pass. On beelink1, GetCursorInfo over
the window: the I-beam over text, the arrow over the tab bar. The resize
shapes under tmux were not seen on Windows (no tmux there); they are the
same table's other entries.

## TM39 · Where puritty's -CC drawing falls short of tmux's: survey (2026-11-12)

Gilbert, 2026-11-12: "We had many issues today where our tmux -CC
rendering was missing things that regular tmux draws. … Do a survey
looking at tmux screens, or code, and see where our -CC rendering is
lacking." This is the survey; nothing is built.

**Two halves.** *Read*: everything tmux 3.8 draws on a client that is not
a pane's own output, from its source (`screen-redraw.c`, `status.c`,
`menu.c`, `popup.c`, `mode-tree.c` and the four modes, `window-copy.c`,
`window-clock.c`, `options-table.c`), each row against `TmuxMode.geng`
and TM24–TM38. *Measured*: about 55 scenes put side by side, a plain
client inside an outer tmux read with `capture-pane -p -e` over puritty
-CC's frame in tmux's look, same size and server state, on 3.8 and (15
scenes) 3.6a, which differ the same way. The notes are in
`research/research_notes/tmux -CC survey/` (`source.md`, file:line per
row; `measured.md`, per scene); the harness is `bench/tmux/compare/`
(`survey.py`, its scenes in `scenes.py`/`scenes2.py`, `pair.py` stacking
the two as one picture), writing to `.harness-work/tmux-compare/`.

**Why the gaps.** Not iTerm2's model: puritty sends keys through tmux's
tables (TM23), where iTerm2 does not. The gaps come from drawing tmux's
UI a piece at a time, each piece to tmux's *defaults*: puritty reads 12
formats by subscription (`statusSubscriptions`) and none of tmux's other
drawing options, so a user's `pane-border-lines`, `message-style`,
`status-justify` or `window-style` are not seen, and in tmux's look the
default colors are written in.

### TM39.1 · Matched

Status flags and styles (`* - Z ! # M`), zoom, the clock, menus opened by
keys, confirm and rename prompts, `display-message`, `prefix i`, prompt
history, remain-on-exit's `Pane is dead`, synchronize-panes, copy mode's
`[0/14]` and its selections (char, line, rectangle), border dragging,
floating panes.

### TM39.2 · The gaps, ranked for a keyboard user

Gilbert drives tmux by keyboard (`prefix s`/`w`, copy mode, the status
line), on 3.6 at work. *M* = seen side by side, *R* = read in source.

1. **Copy-mode search shows no matches** (M, R). tmux paints every match
   (`copy-mode-match-style`), the current one apart
   (`copy-mode-current-match-style`), and adds `(N results)`
   (`window-copy.c:5129`). puritty moves the cursor only. The count is a
   format (`search_count`); the highlighting means puritty searching its
   own copy of the history with the string it sent. Also: the `(search
   up)` and `(goto line)` prompts belong on the pane's last row, not the
   bar. Count and marks done (TM41), the prompts' place (TM42).
2. **emacs `C-r` in copy mode does not search** (M): tmux's cursor moved
   with each character typed and stayed after Enter; under puritty it
   did not move. A bug, not a missing drawing; first to look at. Fixed
   (TM40).
3. **The status window list overflows silently** (M, R). With many
   windows puritty draws from window 0, so the current one can be off
   the edge, with no `<`/`>` marks, and the list runs over
   status-right. tmux scrolls to keep the current window in view. Done
   (TM43).
4. **`prefix f` (find-window) is a dead end** (R): it enters tree mode
   with a filter (`cmd-find-window.c:107`), which puritty only says is
   not drawn. Done (TM45).
5. **The tree has no pane level** (M, R): no `+` on window rows, panes
   cannot be listed or chosen (`window-tree.c:360`). Done (TM44).
6. **The tree's other keys do nothing** (M, R): search `/ n N`, filter
   `f` (and the text typed after it is dropped, so its Enter switched
   session), kill `x` with its prompt, tags `t T C-t`, `:`, sort `O r`,
   preview `v`, swap `S-Up S-Down` (3.6), help `C-h` (3.7). `+`/`-` fold
   every row where tmux folds the current one. Search, filter and the
   folds done (TM44, TM45); tags, kill, `:`, marks, sort and `v` done
   (TM46); swap, help and 3.8's info view not yet.
7. **Tree rows and preview** (M, R): no window flags or titles in rows;
   the preview has no colors, its split is the reverse of tmux's (tmux
   gives the list ⅔), its title lacks `(sort: …)`; 3.8 draws `→` where
   puritty draws `─>` (3.6's `->` is closer).
8. **`prefix =`, `prefix C`, `prefix D`** (choose-buffer, customize-mode,
   choose-client): said, not drawn (known, TM32). Done: TM55 (`=`, `D`),
   TM62 (`C`).
9. **The command prompt** (R): no Tab completion, `C-p`/`C-n`, `C-y` or
   word motions; its history is puritty's, not tmux's (known, TM25).
   `status-keys vi`'s normal mode: Escape closes puritty's prompt (TM25.3).
10. **Borders** (M, R; done in tmux's look, TM48): junction cells (`┼ ├ ┬ ┴`) are gaps;
    `pane-border-lines` (double, heavy, simple, number, spaces) and
    `pane-border-indicators` (arrows) are not read; with two panes tmux
    colors half the divider, puritty all of it; the marked pane is a thin
    magenta line where tmux reverses the cells; in puritty's own look
    nothing marks a synchronized pane or one in a mode.
11. **`display-popup` draws nothing and says nothing** (M, R). A floating
    pane could stand in.
12. **Pane scrollbars** (3.6+, `pane-scrollbars`): not drawn (M); the
    pane keeps its full width where tmux gives a column.
13. **Styles not read** (M, R): `message-style`,
    `message-command-style`, `window-style`/`window-active-style`
    (dimmed inactive panes), the clock's and display-panes' colors,
    `clock-mode-style` (12-hour, seconds).
14. **The status line's own options** (M, R): `status-justify`,
    `status-position top`, `status 2`/off, a custom `status-format`
    (known, TM29). Justify and position done (TM49).
15. **`show-messages` (`prefix ~`)** (M): the log is mostly puritty's own
    control commands (`send-keys -K`, `refresh-client -B`, captures),
    lines cut at the edge, tmux's `message:` lines absent. tmux's log, so
    the fix is fewer and quieter commands, or puritty's own view of it.
    puritty's own commands left out of it (TM65).
16. **Smaller** (M): an error reads `parse error: unknown command: X`
    where tmux says `Unknown command: X`; a right press on the status
    line gives no window or session menu; display-panes' numbers in
    right-hand panes sit one cell left (fixed, TM65); the floating box's `[f][z][x]`
    sit two cells short of its right edge; messages' `display-time`
    expiry and a bell's sound in a shown pane were read (R), not seen.

### TM39.3 · Differences by design

- **A mouse drag in a pane** selects in puritty (TM17) and copies to the
  system clipboard; tmux's `mouse on` enters copy mode and makes a tmux
  buffer.
- **Escape closes a tmux prompt** in puritty; in tmux (3.6a and 3.8,
  measured) Escape does not cancel the emacs prompt, C-c does.
- **The wheel and the middle button over a pane** are puritty's (TM17),
  measured against a normal client by `keydiff.py input` (TM64): the
  wheel scrolls the pane's view, or sends arrows when its program is on
  the alternate screen. A normal client with tmux's `mouse off` sends
  arrows on either screen, because tmux puts its own terminal on the
  alternate screen. With `mouse on` it gives the wheel to tmux's binding,
  which sends a program on the alternate screen nothing. The middle
  button pastes the selection, where with `mouse on` a normal client
  runs tmux's `MouseDown2Pane` (`paste-buffer`, tmux's own buffer).

### TM39.4 · What the gaps share, for Gilbert

Three kinds of work, undecided:

- **Read the user's options** (items 10, 12–14 and part of 3): subscribe to the
  drawing options as the 12 status formats are (`refresh-client -B`; an
  option's name is a format, `#{pane-border-lines}`), so a change is
  seen when made, and draw from them instead of tmux's defaults.
  One change reaches many rows.
- **Finish the tree** (4–7, then 8): it is the mode Gilbert uses most;
  the view's filter (TM36) and the tree's keys (TM37) are the start.
- **Copy-mode search** (1, 2): the bug first, then the count, then the
  highlighting.

## TM40 · Incremental search: copy mode's emacs C-r and C-s (2026-11-12)

TM39's item 2, the first of its work. tmux's copy-mode `C-r` and `C-s`
are `command-prompt -i … { send -X search-backward-incremental -- '%%' }`
(3.6a and 3.8 alike). puritty read the prompt without its `-i` and ran
the command once, on Enter, with the bare line. tmux's
`window_copy_cmd_search_backward_incremental` (`window-copy.c:2936`)
takes the argument's first character as *which search*: `=` the line as
it is, `-` the next match up, `+` down. `3` was read as that character,
leaving an empty string, so nothing was searched and the cursor stayed.

**Now as tmux's prompt does** (`prompt.c`, `prompt_incremental_start`
and `prompt_key`): `Syntax.Prompt` keeps `incremental`. The command runs
as the prompt opens, with `=` and the empty line; after every change to
the line with `=`; on C-r with `-` and C-s with `+`, or, on an empty
line, with `=` and the first text (`-I '#{pane_search_string}'`, the last
search), which an incremental prompt does not put on the line. Enter
closes it with nothing more run, the line kept for Up; Escape, C-c and
C-g close it. Keys that move the caret run nothing (`TmuxMode.
incrementalKey`), since the same line again would go on to the next
match.

**Checked against tmux** (`bench/tmux/compare/survey.py --scenes scenes2
--only copy-emacs2,copy-emacs3`): the cursor after each key of `C-r 3`,
`C-r`, `C-r`, `BSpace`, `5`, Enter, `C-r C-r` (recall), `C-r`, `C-s`,
`C-c`, then a selection and `M-w`'s buffer, all equal to a plain
client's on 3.8. On 3.6a the search positions are equal too; the plain
3.6a client in that harness lost an `Up` and a `C-e` sent to it, so two
positions after the search differ there, puritty's being the right ones.
App tests 132, tmux package 62, `show.py` prompts, copy, prefix and modes
unchanged.

**Not matched yet:** in 3.8 the arrow keys and Page Up/Down in an
incremental prompt go on to copy mode with the prompt left open
(`prompt_check_move`); puritty keeps them for the line and its history.
A paste into the prompt changes the line without running the search.

## TM41 · A copy-mode search's matches marked, and counted (2026-11-12)

TM39's item 1. tmux marks every match of a copy-mode search in
`copy-mode-match-style` (black on cyan by default), the one at the cursor
in `copy-mode-current-match-style` (black on magenta), and its default
`copy-mode-position-format` (3.6a and 3.8 alike) says `(N results)` after
the position, `N+` when the count stopped early, `(timed out)` when the
search did.

**tmux does not hand the marks over**: `capture-pane -M` gives copy
mode's text without its styles (measured, 3.6a and 3.8). So puritty
finds them itself, in its own copy of the pane's rows
(`Search.matchesIn`), as tmux's `window_copy_search_marks` does: within a
row, left to right, not overlapping, ignoring case when the search has
no capitals (`window_copy_is_lowercase`). The search string, whether
marks are up, the count and its two flags come with copy mode's state
after each key (`copyFormat`: `search_present`, `search_count`,
`search_count_partial`, `search_timed_out`, `pane_search_string`), and
the position reads `[0/14] (14 results)`. The marks are drawn on tiled
panes before the floating boxes and on floating ones after.

**Checked side by side** (`bench/tmux/compare`, `copy-emacs2`,
`copy-wrapped-search`): the same cells marked as a plain client's, the
same current match, the same `(14 results)` and `(7 results)`. puritty
draws its cursor on the current match's first cell where the plain
capture shows none. Tests: `Search` (5), app 137; `show.py` copy and
prompts unchanged.

**Not matched:**
- vi's `/` and `?` (`search-forward`, `search-backward`) are regular
  expressions in tmux, and puritty has none: a search holding any of
  `. [ ] ( ) * + ? { } | ^ $ \` is not marked. Its count is still said.
- A match across a wrapped row's end is found by tmux and not by puritty.
- The styles are tmux's defaults, not the user's (TM39.4, reading the
  options).

## TM42 · A prompt asked in the pane (`command-prompt -P`) (2026-11-12)

The last of TM39's item 1. 3.8's copy-mode bindings ask their searches
and `(goto line)` with `command-prompt -P` (`key-bindings.c:579`), which
puts the prompt on the pane's last row rather than the status line; 3.6a's
have no `-P` and ask on the status line, as puritty did. `Syntax.Prompt`
keeps `inPane`, and in tmux's look such a prompt is drawn on the active
pane's last row (`TmuxMode.promptAt`), its text and one cell after it in
the message color and the rest of the row blank, as tmux draws it.
puritty's own look asks in its box either way.

**Checked side by side** (`bench/tmux/compare`, `copy-emacs`,
`copy-vi`): `(search up) 1` and `(goto line)` on the same row, colored
over the same cells. Tests: app 137, tmux package 62; `show.py`
prompts, copy and modes unchanged.

## TM43 · A status line too long for the window (2026-11-12)

TM39's item 3. puritty laid the windows out from window 0 and dropped
what passed the edge, and dropped status-right whenever the list
reached it, so with many windows the current one could be off the bar.
tmux's default `status-format` makes the windows a list
(`#[list=on]`, the current window `list=focus`, `<` and `>` as its
markers), and `format_draw_left` and `format_draw_put_list`
(`format-draw.c:125`, `:228`) fit it: the list gives way first, then
status-right from its start, then status-left; a list cut short is shown
from its focus's middle less half the width, kept within the list, with
`<` where windows are hidden on the left and `>` on the right, each
taking a cell of the list. `TmuxMode.tmuxBar` now does the same, and
the windows' click ranges move and are cut with the text they belong to.

**Checked side by side** (`bench/tmux/compare`, `status-overflow` and
`status-overflow-click`): with twelve long-named windows, window 6
current, `[main] <ong-window-name-5  6:a-rather-long-window-name-6*
7:a-rather-long-win>"nene" …` on both, and with window 11,
`[main] <e-9  10:…  11:a-rather-long-window-name-11*"nene" …`; a click on
window 7's text selects it on both, a click on `<` does nothing on both.
App tests 137; `show.py` status, tabs and mouse unchanged.

**Not yet** (TM29): `status-justify` other than left, the status line on
top, more than one line, a custom `status-format`.

## TM44 · The tree's rows as tmux's, and its pane level (2026-11-12)

TM39's item 5 and the rows of item 7. puritty listed sessions and
windows in a text of its own (`0: first* (3 panes)`), with no panes.
tmux's tree (`window-tree.c`, `mode-tree.c`) lists each session, an open
one's windows, and an open window's panes, and every window has its
panes to open, so every window row has a `+`.

**The rows' text is tmux's.** puritty asks the three lists with tmux's
own `WINDOW_TREE_DEFAULT_FORMAT` pieces (`TmuxMode.treeQueries`):
`#{session_windows} windows` with the group and `(attached)`; a window's
name and `window_flags` with its pane's title when it has one pane; a
pane's command and flags with its title. Those are the same in 3.6a and
3.8 but for a pane's flags: 3.8's `pane_flags` (`1: sh-` for the last
pane), 3.6a's `*` and `M`. tmux's version is kept at attach in tenths
(`State.version`, 36 or 38) for that and for the branch's arrow, `→` in
3.8 and `>` in 3.6a (measured). Fields are split at tabs, so names keep
their spaces.

**Drawn as tmux draws them:** a window's and a pane's number right-
aligned to the widest at its depth (`mode_tree_align`), the branch
`├─`/`└─`, a pane row's `│   ` or four spaces as its window is last or
not, `+`/`-` for a row with something to open. Keys as `mode_tree_key`:
Right, l and `+` open a row or go down from an open one; Left, h and `-`
close an open row, or close its parent and go there, or at the top go up
a row; M-+ and M-- open and close every session (before, `+` and `-` did
that). A pane's row chooses `%id`; its preview is that pane alone.

**Checked side by side** on 3.8 and 3.6a (`bench/tmux/compare`,
`choose-tree-s`, `tree-pane-choose`): the same rows, character for
character, in the session tree, its windows open, a window's panes open,
and `prefix w`; Enter on a pane row makes the same pane active; Left
from a pane row and again close the same rows. App tests 141;
`show.py` modes unchanged.

**Not matched:** tmux's `choose-tree -Z` zooms the pane while the tree is
up, so its window rows read `*Z`; puritty draws its tree over the window
without zooming. 3.8's colors in the rows (flags in grey, a marked
window magenta) are not drawn. Search, filter, tags, kill, sort and the
preview's proportions are TM39's items 4, 6 and 7, still to do.

## TM45 · The tree's search and filter, and find-window (2026-11-12)

TM39's items 4 and 6 (in part).

**Search** (`/`, `?`, C-s ask `(search) `; n and N again): as
`mode_tree_search_forward` and `_backward`, every session, window and
pane in the tree's order, folded or not, from the row after the chosen
one round to it, matched by name (a pane by its command, as
`window_tree_search` reads `osdep_get_name`), case ignored when the
search has no capitals; the rows above the match are opened.

**Filter** (f asks `(filter) ` with the filter as it is; `choose-tree
-f`): a tmux format tested on every pane. tmux tests it for puritty:
`list-panes -a -f FILTER` names the panes that pass, and a window is
kept with such a pane, a session with such a window. When none passes,
or tmux cannot read the filter, every row stays. After a change the
chosen row stays, or the first row is chosen when it was filtered out,
and a session or window that comes back is open (measured on 3.8).

**Start state by flags** (`window_tree_init`): `-s` every session
folded on the current one, `-w` the sessions open on the current window,
neither (`choose-tree`, `find-window`) everything open on the active
pane, or its window when it is the window's only pane. puritty treated
neither as `-w` before.

**find-window** (`prefix f`: `command-prompt { find-window -Z -- '%%' }`)
opens the tree with the filter `cmd-find-window.c` builds from the text
and its `-C`, `-N`, `-T`, `-i`, `-r` (`Syntax.findFilter`). The command
filled from a prompt's answer used to go straight to tmux; now one that
puritty runs itself (`runsHere`) runs in puritty (`closePrompt`), so the
tree opens.

**C-c no longer closes the tree**: tmux's tree closes on q, Escape and
C-g only (`mode_tree_key`), and C-g now does in puritty.

**Checked side by side** on 3.8 and 3.6a (`bench/tmux/compare`,
`tree-search-filter`): `/logs`, `/sec`, `n` going round, the filter
`#{==:#{session_name},other}`, clearing it, and `prefix f second`, the
same rows and the same chosen row at each; Enter after find-window lands
in the same session and window. Tests: tmux package 62 (find-window's
and `-f`'s filters), app 141; `show.py` modes and prompts unchanged.

**Not yet:** the tree's `(search)`/`(filter)` prompts take no history
of tmux's; `no matches` is not said in the preview's top line; tags,
kill, sort, `v`, swap and help.

## TM46 · The tree's kill, tags, commands, sort and preview (2026-11-12)

The rest of TM39's item 6, and item 7's list and preview proportions.
From `window_tree_key` and `mode_tree_key`:

- **x** asks `Kill session NAME? `, `Kill window N? ` or `Kill pane N? `
  (one key; `y` kills, as `window_tree_kill_each`); **X** asks `Kill N
  tagged? `; **:** asks `(current) ` or `(N tagged) ` for a command run
  with `%%` each target. **m** marks the row's pane (`select-pane -m`),
  **M** clears the mark; **H** goes back to the active pane's row.
  After each, the three lists are asked again with the rows kept open
  and the chosen row kept where it still is (`reloadTree`), as tmux
  rebuilds.
- **t** tags the row (its parents and children untagged) and goes down a
  row, or untags it; **T** untags all; **C-t** tags every session. A
  tagged row's name has a `*` after it.
- **O** turns the order: 3.6's `index`, `name`, `time`, 3.8's `index`,
  `name`, `activity`, `z` (`sortNames`); **r** reverses it. Sessions by
  id, windows by number, either by name, or by activity (most recent
  first, then by name, from `session_activity` and `window_activity`);
  panes by number always, as tmux's but for time (a pane's last use,
  which tmux does not say), `z` as index. Sessions sorted by id is new:
  puritty listed them in `list-sessions`'s order, by name; measured,
  tmux lists `zed`, `alpha`, `mid` as made, so `show.py modes`' `C-a s 1`
  now chooses `other`, its second session, not `k01`.
- **v** turns the preview: as tmux draws it, off, big, as
  `mode_tree_key`. The list's height is `mode_tree_set_height`'s: two
  thirds of the pane with the preview, half when the rows are fewer, all
  when that leaves under ten; a quarter with the big preview. The
  preview is a box whose top line says ` NAME (sort: ORDER)`, 3.8 adding
  ` (view: preview)`, and ` (filter: active)` or `no matches`.

**Checked side by side** on 3.8 (`bench/tmux/compare`, `choose-tree-s`,
`tree-kill`, `tree-session-order`): `v`, `t` and its move, the kill
questions and their effect (`other` killed, the chosen row then on
`spare`; two tagged rows killed with X, the chosen row on `1`), the
filter, `O`, the box's top line at the same row; and on 3.6a the same
but one step where the plain 3.6a client in the harness lost a Down
(tmux asked `Kill window 2?` from row 3 where its start row, the current
window, measured in `choose-tree-s`, puts four Downs at row 4). App
tests 141.

**Not yet:** S-Up/S-Down swap (3.6), C-h help (3.7), 3.8's `i` info
view, `<`/`>` scrolling the preview, the mouse in the tree; 3.8's colors
in the rows; the preview's inside is puritty's own drawing (each pane or
window with a label line), not tmux's (borders and a centered label box).

## TM47 · tmux's drawing options read: the styles (2026-11-12)

TM39.4's first kind of work, begun. One more subscription
(`puritty-opts`, `refresh-client -B`) carries tmux's drawing options,
tab between (`optionNames`): an option's name is a format, so tmux sends
the user's value whenever it changes, and an option a version lacks
comes as nothing and its default is used. The styles are drawn from it
(`colorsOf`): `message-style` for messages and prompts, `mode-style` for
the tree's chosen row, copy mode's position and the views' lines and the
modes' labels, `menu-selected-style` (or `mode-style`) for a menu's
chosen item, and `copy-mode-match-style` and
`copy-mode-current-match-style` for a search's marks. 3.8's theme names
(`themeyellow`) read as their colors.

**Checked** (`bench/tmux/compare`, `custom-message-style`): with
`message-style bg=red,fg=white` the prompt and `prefix i`'s message are
red on white. App tests 141; `show.py` prompts, menus, modes, copy
unchanged.

The other options in the list (border lines and indicators, the status
line's justify, position and lines, `window-style`, scrollbars, the
clock's and display-panes' colors) are read and waiting for their
drawing, which comes next.

## TM48 · The panes' borders drawn as tmux draws them (2026-11-12)

TM39's item 10, in tmux's look. puritty drew a line right of and below
each tiled pane, the active pane's frame over it in its color, and the
marked pane's frame magenta: the cells where lines meet were gaps, the
whole divider took the active color, and `pane-border-lines` and
`pane-border-indicators` were not read.

**Now cell by cell, as `screen-redraw.c`** (`Tmux.Borders.cells`, in the
tmux package with its own tests): a cell is a pane's border by
`screen_redraw_pane_border`, looking from the active pane round the
list; its glyph by which of its four neighbors are borders
(`screen_redraw_type_of_cell`: the corners, the joins and the cross) in
the set `pane-border-lines` names (single, double, heavy, simple,
number, spaces); its color `pane-active-border-style` when the cell is
the active pane's border and `pane-border-style` otherwise; with two
panes and `pane-border-indicators` `colour` (the default) or `both`,
each pane's side of the divider is its half, so the active color takes
half (`screen_redraw_two_panes`); the marked pane's border reversed; and
with `arrows` or `both`, an arrow on the active pane's border pointing
at it, one cell in. The window is the layout's size, not puritty's
canvas. Pane titles (`pane-border-status`) are drawn over the cells as
before. puritty's own look keeps its lines.

**Checked side by side** on 3.8 (`bench/tmux/compare`, `borders-2`,
`-3`, `-4`, `border-lines-double`, `-heavy`, `-simple`, `-number`,
`border-indicators-arrows`, `-both`, `marked`, `border-status-top`,
`-bottom`, `border-styles`): the joins, the half-colored divider of two
panes (rows 0 to 14 grey, 15 on green, as tmux's), double and heavy
lines and their joins, the digits of `number`, the arrows at the same
cells, the marked pane's reversed border. Tests: the tmux package's
`Borders` (7: glyphs, both halves, indicators off, a cross, double, an
arrow), 69 in all; app 141; `show.py` lines, marks and mouse unchanged
(the lines still drag).

**Not matched:** a pane's index for `number` is its place in the
window's list, which is its index unless panes were moved; scrollbars
(3.6) are not drawn, so their columns are not left; floating panes keep
puritty's boxes.

## TM49 · status-justify and status-position (2026-11-12)

Part of TM39's item 14, from the options TM47 reads. **status-justify**
places the window list as tmux 3.8 draws it (measured side by side): `left`
after status-left; `centre` centered between status-left's end and
status-right's start (`format_draw_centre`'s middle); `absolute-centre`
centered on the whole row; `right` against status-right, which stays at
the edge (not after it, as `format_draw_right` reads at first sight: the
list region is between the two sides). Trimming, the `<`/`>` marks and the
click ranges move with it (TM43).

**status-position** decides, in tmux's look, whether the bar is at the
top or the bottom, once tmux has said (`barPlaced`); until then, and in
puritty's own look, `[tmux] tabs` does as before (kept apart as
`barTopConfig`).

**Checked side by side** on 3.8 (`bench/tmux/compare`,
`status-justify-centre`, `-right`, `-absolute-centre`, `status-top`): the
list at the same column in each (35, 59 before `"nene"`, 42), and with
the status on top a click at row 10 picks the same pane on both. App
tests 141; `show.py` status, tabs, mouse and `status-overflow-click`
unchanged.

**Not yet:** `status off` and `status 2` to `5` change how many rows
tmux's panes have, which puritty tells tmux (`refresh-client -C`) and
does not yet vary; a custom `status-format` is not drawn (TM29).

## TM50 · Keys no binding takes go straight to the pane (2026-11-12)

Gilbert's open bug (Enter did nothing in Claude Code under `-CC`, other
keys fine; diagnostic log, DG1–DG5) found with the log and reproduced
here. puritty sends every named key with `send-keys -K` (TM23), so that
tmux's bindings fire. tmux keeps `-K`'s internal "sent" flag on a key no
binding takes, and its encoder then drops every key that is an escape
sequence (Down, F5: 3.7c and 3.8 drop it, 3.6a writes a wrong byte) and,
when the pane has extended keys (`extended-keys on`, which Claude Code's
setup advises, and the program asking for modifyOtherKeys, as Claude Code
does), Enter too. Text (`-K -H`), Backspace and C-c still arrived, which
is what Gilbert saw. Measured on 3.6a, 3.7c and 3.8 with a logging
program behind a control client; the report is
`upstream/tmux-send-keys-K-drops-keys.md`.

**Now:** in the root table, with the pane in no mode, a named key that is
not a prefix and has no root binding is sent to the pane by name
(`send-keys -t %N Name`, `Command.sendKeyTo`), which tmux encodes for the
pane's modes; a key a binding may take still goes `-K`, so the prefix,
`bind -n` and the modes' tables work as before.

**Checked** end to end (puritty on Xvfb, tmux 3.8, `extended-keys on`,
the pane in Ext 2): `a`, Enter, Down, Backspace, F5, C-c, `b`, Enter
arrive as `a`, `\r`, `\e[B`, `\x7f`, `\e[15~`, `\e[27;5;99~`, `b`, `\r`,
and `C-b c` still opens a window. Claude Code itself in tmux 3.8 behind a
control client ignored `-K Down` at its trust question where a normal
client's Down moved it. App tests 141, tmux package 69; `show.py` prefix,
prompts, copy, modes, menus unchanged.

**Confirmed by Gilbert** (2026-11-12): the pane reads `VT10x` before the
bad state and `Ext 2` in it, as the cause says. Still open: a
`send-keys Enter` from the prompt did not help there, though without
`-K` tmux delivers Enter in Ext 2 here; a Claude Code that had already
lost Enters may not have been taking keys. **The fix confirmed by
Gilbert at work** (2026-11-12, Windows preview 2026-11-12c from
`ace0f29`): Enter reaches Claude Code under `-CC`, and `prefix s` lists
the sessions in the order made (TM46).

## TM51 · The clock's style and color, display-panes' colors (2026-11-12)

The rest of TM39's item 13's colors. From the options TM47 reads:
`clock-mode-colour` colors the clock's blocks, `display-panes-colour`
and `display-panes-active-colour` the panes' numbers. `clock-mode-style`
is drawn as `window-clock.c` writes it: `24` `HH:MM`, `12` with `%l` (a
space before a one-digit hour) and `AM`/`PM`, either `-with-seconds`;
the big glyphs gain tmux's `:`, `A`, `P` and `M`, and with seconds the
clock is drawn again each second rather than each minute.

**Checked side by side** on 3.8 (`bench/tmux/compare`, `clock-12`,
`clock-24s`, `panes-colours`): ` 9:26 PM` in green, `21:26:32` a second
apart from tmux's capture, the numbers yellow and the active one magenta.
App tests 141; `show.py` panes unchanged.

## TM52 · window-style and window-active-style (2026-11-12)

TM39's item 13: configs that dim the inactive panes. tmux gives each pane
default colors, `window-style` and, for the active pane,
`window-active-style` laid over it (`tty_default_colours`); a cell with
no color of its own takes them. The terminal core's `compose` copied a
pane's cells with the canvas's defaults, so it gains `composeStyled`
(`compose` with no colors calls it): each place carries a foreground and
a background that cells take where they have none, colors as the core
holds them (`TmuxMode.vtColor` turns the SGR tmux's style parser writes
into them). In tmux's look only.

**Checked** (`bench/tmux/compare`, `window-style`, with
`fg=colour245,bg=colour236` and an active `bg=black`): the inactive panes
dimmed through, the active one black; tmux's capture cannot show it for
blank cells (`capture-pane` writes no colors for them), so its picture is
only a check on the cells with text. Core tests 94, app 141; `show.py`
attach and mouse.

**`show.py mouse` moved, and it should have earlier:** its last line,
what the left pane's `cat -v` got after Up, now ends `^[OA`. Before TM50
tmux dropped that Up (sent with `-K`), and the line, printed and not
checked, showed it missing on every run.

## TM53 · Pane scrollbars (2026-11-12)

TM39's item 12. `pane-scrollbars` (3.6) `on` takes the scrollbar's
columns out of each pane's layout cell (measured on 3.8: a 40-wide cell
is a 39-wide pane; with `pane-scrollbars-position left` the pane moves
right, and `pane-scrollbars-style`'s `width=` and `pad=` are the columns);
`modal` leaves the pane its width and shows the bar only in a mode.
puritty sized its panes from the cells, a column too wide, and drew no
bar.

**Now** (tmux's look): the panes are fitted as tmux fits them
(`fittedIn`, used for both their terminals' sizes and where they are
drawn), and refitted when the option changes; each bar is drawn as
`screen_redraw_draw_pane_scrollbar`: the track in the style, the slider
reversed, out of a mode at the bottom as tall as the screen's share of
screen and history, in copy mode where the view is (from copy mode's
`history_size` and `scroll_position`); none on the alternate screen. The
borders are worked out around the cells, scrollbar included, as tmux's
are (`withScrollbar`).

**Checked side by side** on 3.8 (`bench/tmux/compare`,
`pane-scrollbars`, `pane-scrollbars2`): the left pane's slider in the same
rows at the bottom and, in copy mode scrolled up, in the middle; the
right panes' full sliders (tmux draws them; `capture-pane` trims the
blank cells, so its picture leaves them out). App tests 141; `show.py`
lines and attach unchanged.

**Not matched:** out of a mode the history is puritty's own (its
scrollback setting), which can be shorter than tmux's; 3.8's `autohide`
is drawn as off.

## TM54 · status off, and two to five status lines (2026-11-12)

The rest of TM39's item 14. Under `-CC` puritty tells tmux its size
(`refresh-client -C`) less the status line's row, always one. Now the rows
are tmux's `status` (`statusRows`, in tmux's look): `off` none, so the
panes have every row and tmux's prompts and messages go over the last;
`2` to `5` that many, the lines after the first each `status-format[n]`
as tmux expands it (subscribed, `#{T:status-format[n]}`), drawn from the
left in its own styles on the terminal's colors (as 3.8 draws them,
measured), the list's `<` `>` markers left out. A change to `status`
sends tmux the new size. The panes' offset below a top status, a menu's
area, the zoomed tree and a floating box's drag all take the rows from
`statusRows`; clicks on the window list need a status line to be on.

**Checked side by side** on 3.8 (`bench/tmux/compare`, `status-off`,
`status-top-2lines`): tmux's window 100x30 with the status off and
100x28 with two lines on top, as a plain client's; the same rows of the
panes; the second line ` P: 0:[nene]*` on the terminal's background.
App tests 141; `show.py` status, tabs, mouse, menus unchanged.

**Not matched:** a list in a second line is not trimmed or kept around
its focus (TM43 does the first line's); `#[align=right]` and `centre`
in those lines are drawn from the left; a custom `status-format[0]` is
still not read (TM29).

## TM55 · choose-buffer and choose-client drawn by puritty (2026-11-12)

TM39's item 8 (in part). `prefix =` (`choose-buffer -Z`) and `prefix D`
(`choose-client -Z`) entered tmux's modes, which a control client does not
see; puritty only said so. Now held like `choose-tree` (`Bindings.held`)
and read (`Syntax.listOf`: `-f`, `-Z`, the template, tmux's defaults
`paste-buffer -p -b '%%'` and `detach-client -t '%%'`), the list is
puritty's (`Listing`), as tmux's mode tree draws a flat list:

- rows `name: text` with tmux's own default formats
  (`WINDOW_BUFFER_DEFAULT_FORMAT` `#{t/p:buffer_created}: #{buffer_sample}`,
  the client's `... : session #{session_name}`), each row's key;
- buffers newest first in tmux's own order (the order of `list-buffers`'
  answer: their created seconds can tie), by name, by size; clients by
  name, width, creation, activity; 3.8 calls the buffers' first order
  `creation`, 3.6 `time`;
- keys: the moves, row keys, `t T C-t`, `O r`, `v`, `/ n N`, `f` (tmux
  tests the filter, `list-buffers -f`), q, Escape, C-g; buffers: Enter
  and `p` paste and close, `P` paste the tagged, `d`/`D` delete; clients:
  Enter the command, `d`/`x`/`z` detach, detach and kill, suspend, with
  `D X Z` for the tagged; a control-mode client, puritty's own among them,
  is not suspended (tmux takes no key from it again, TM24). After each the
  list is asked again, the chosen name kept; with nothing left it closes;
- a buffer's preview is its first lines (`show-buffer`), under ` NAME
  (sort: ORDER)`.

**Checked side by side** on 3.8 (`bench/tmux/compare`, `buffers`,
`choose-client`): three buffers made in one second listed gamma, beta,
alpha as tmux lists them; `d` on beta, the chosen row then alpha; Enter
pasted `first text` and closed; the preview's top line and text; the
client row's form. Tests: tmux package 70 (`listOf`), app 141.
`show.py modes`' `C-a =` line now reads nothing for the pane's mode
(it read `buffer-mode`): tmux no longer enters it, puritty shows the list.

**Not yet:** `e` (edit a buffer), a client's preview (tmux draws its
screen), searching a buffer's contents rather than its sample,
customize-mode (`prefix C`, done in TM62).

## TM56 · display-popup as a modal floating pane (2026-11-12)

TM39's item 11. A popup is drawn on a client's screen as an overlay,
which a control client never gets: under `-CC` `display-popup` answers
`ok` and nothing shows (measured on 3.8). Now its bindings are held
(`Bindings.held`) and read (`Syntax.popupOf`: `-w`, `-h`, `-x`, `-y`,
`-d`, `-E`, the command), and on 3.8 puritty asks tmux for a modal
floating pane in its place (`new-pane -O`, which puritty draws, TM8):
the popup's size (half the window by default, `N%` as tmux takes it), its
place (`C`, the default, centered: half the space left, in `%` or cells),
its directory and command; without `-E` the pane waits for a key once
its command ends (`-k`), as a popup stays. The title is left out: `-T`
would be the pane's title, which the default status line shows. Before
3.8 there are no floating panes, and puritty says so at the bar.

**Checked side by side** on 3.8 (`bench/tmux/compare`, `popup`: `bind p
display-popup -E -T hello 'echo popped; sleep 4'`): the floating pane
where tmux's popup is, about its size, showing `popped`; the window two
panes, the second modal (`O` in its flags). Tests: tmux package 71
(`popupOf`), app 141.

**Not matched:** the popup's border styles and title, `-B` (no
border), `-x`/`-y` given as `P`, `M`, `W`, `S` or `R` (drawn centered),
`-e` environment, `-EE`.

## TM57 · The command prompt's Tab, C-p, C-n, words, C-t and C-u (2026-11-12)

TM39's item 9. From tmux's `prompt_key` (3.8) and `status_prompt_key`
(3.6a):

- **Tab** in the colon prompt completes the first word from tmux's
  commands (`list-commands`, asked once at attach): one match whole with
  a space after it, more as far as they agree; aliases are not completed
  (measured: `sel` gives `select-`, where the aliases would stop it at
  `select`). tmux shows a menu of the matches; puritty does not.
- **C-p** and **C-n** go back and on through the answers, as Up and Down.
- **M-b**/**C-Left** and **M-f**/**C-Right** move by words; **C-t** swaps
  the two characters before the caret.
- **C-u** clears the whole line, as both versions do; puritty deleted
  only what was before the caret.

**Checked side by side** on 3.8 (`bench/tmux/compare`, `command-prompt`):
`split-w` Tab gives `split-window `, C-u then `sel` Tab gives `select-`,
the history's Up. App tests 141; `show.py` prompts unchanged.

**Not yet:** C-y (tmux pastes its newest buffer, or 3.8 what C-k and
C-w removed), completion of options and targets, the matches' menu, vi
keys in the prompt (`status-keys vi`), tmux's own prompt history.

## TM58 · The status line's right button, and run -C (2026-11-12)

One of TM39's smaller items. tmux binds the right button on the status
line: `MouseDown3Status` (a window: its menu, `-t=` that window) and
`MouseDown3StatusLeft` (status-left: the session's menu, inside `run -C
"display-menu ..."`). puritty ran neither. Now a right press on tmux's
status line in tmux's look runs the binding for where it is (a window's
target `=` made that window's id; status-left; status-right), as a held
binding (TM27). `run -C` (and `run-shell -C`) runs its string as tmux
commands after tmux expands it as a format, which the session menu's
labels need (`#{?...}`); puritty has tmux expand it (`display-message
-p`) and then runs it here, so the menu inside shows.

**Checked side by side** on 3.8 (`bench/tmux/compare`, `status-menus`):
the session menu's items as tmux's (Renumber, Rename, Detach, New
Session, New Window), the window menu's for the window pressed. App tests
141; `show.py` menus unchanged.

## TM59 · Two of TM39's smaller items (2026-11-12)

- **Errors as tmux words them.** A control client is sent a parse error
  as `parse error: unknown command: x` (`control.c:679`); a client's
  status line shows `Unknown command: x`, the message's first letter a
  capital (`cmd-queue.c:881`). puritty showed the control text; now it
  shows the client's (`asTmuxSays`). Checked side by side on 3.8
  (`messages2`).
- **A pane title's right part at the pane's edge.** `pane-border-format`'s
  `#[align=right]` part (by default 3.8's `[f][z][x]` buttons with the
  mouse on) ended two cells short: puritty gave the title the pane's
  width less 4, where `screen_redraw_make_pane_status` gives `sx - 2`
  (with a scrollbar's width) from two cells in. Checked side by side
  (`title-buttons`): `[x]` ends at columns 49 and 99 on both.

**Not done:** display-panes' digits one cell off in right-hand panes:
3.8 draws them in a mode of its own (`window-panes.c`) with scaled
geometry, not yet read. Done (TM65).

## TM60 · The tree's swap and help (2026-11-12)

The last of TM39's item 6. **S-Up** and **S-Down** swap the chosen
window with its neighbor in the same session (`swap-window -d`), only
when sorted by index, as `window_tree_swap` refuses otherwise (swapping
indexes would not move the rows); the lists are asked again and the
chosen row follows the window. **C-h** (3.7 on) shows the keys as
`mode_tree_help_start`, `window_tree_help_lines` and
`mode_tree_help_end` list them, in puritty's view of printed lines
(tmux draws them in a box over the tree).

**Checked side by side** on 3.8 (`bench/tmux/compare`, `tree-swap`):
after S-Down on `0: first`, `0: two-`, `1: first*`, `2: three` on both,
the current window at index 1 on both. App tests 141.

**Not done from TM39's item 6:** 3.8's `i` (information in place of the
preview) and `<`/`>` (scrolling the previews). Done (TM65).

## TM61 · How the Enter bug got through, and the same kind found (2026-11-12)

Gilbert, 2026-11-12: "do an analysis of why we had that tmux -CC ENTER
bug; i.e., how did we miss it? how did we get it wrong? was our
code-reading not careful enough? … if we determine why we got this one
wrong, we can check to see if we made similar mistakes in other parts of
the code."

### What went wrong

**The change (TM23, 2026-11-11).** To make tmux's bindings fire, puritty
began sending every named key with `send-keys -K`, "as if typed by the
client". What was checked: the prefix and bindings fire, typed text
arrives. What was assumed: that a key no binding takes then goes to the
program exactly as a typed one. That was argued from the manual and from
the code we were changing (`cmd-send-keys.c`, the key-table lookup in
`server_client_key_callback`), and the reading stopped there. The bytes
are made further on, in `input_key` (`input-keys.c`), where the key still
carries `KEYC_SENT`: it is never the plain-byte case, its table lookup
fails, and an escape-sequence key counts as internal and is dropped;
Enter falls to the extended-keys encoder and, in Ext 2, nothing is
written (TM50). The code-reading was careful about the part we touched
and not about the path to where it mattered: **the bytes the program
receives**.

**The evidence that was there.** `show.py mouse` ends by printing what
the left pane's `cat -v` got after pressing Up. Since TM23 the line has
ended without `^[OA` on every run: Up never arrived. The line is printed,
not compared with anything, and read as "the mouse report arrived".

**The chase.** Gilbert's report began with a paste, so the work went to
pastes: the diagnostic log (DG1–DG4), and a Linux reproduction with a
logging stand-in that did not reproduce. The stand-in turned on no
extended keys and tmux had `extended-keys` off; and it was never compared
with a normal client, the one thing that would have shown every arrow
missing.

**The kind of mistake.** puritty stands in for a tmux client by sending
commands it believes equivalent to what a client does. Drawing got a
side-by-side oracle against a plain client today (TM39); input had none,
so each equivalence rested on reading, and reading stopped short.

### The same kind, looked for and found

A byte-level oracle for input, `bench/tmux/compare/keydiff.py`: the same
keys and mouse events by xdotool to puritty running a **normal** tmux
client and to puritty in **-CC**, a logging program in the pane asking
for the same modes, on 3.6a and 3.8, `extended-keys` on and off. Its first
version passed with nothing logged on either side (the log was unlinked
under the logger); it now stops when a run logs nothing, and it was run
against a build with TM50's fix turned off to see it fail (18 of 31 keys
lost on 3.8 with no modes at all: arrows, Home, End, PgUp, PgDn, Insert,
Delete, F-keys, Shift+Tab, keypad Enter; Enter too in Ext 2). Found and
fixed with it:

1. **Keypad Enter** (all versions, modes): `\n`, or `\eOM` in keypad mode,
   where a normal client gives `\r`; puritty now sends it as Enter.
2. **Mouse drags** (1002, 1003): no motion with a button held reached the
   program (1002), or it came as button 35, none held (1003): the tmux
   path gave a motion no button, where puritty's own path gives the
   lowest held (`lowestHeld`).
3. **Hover motions** (1003): never reached a pane. Main dropped a motion
   with no button held unless *its own* terminal asked for every motion;
   under `-CC` that terminal is the control channel, which never asks.
   Now it asks tmux mode whether a pane does (`TmuxMode.anyMotion`).
4. **3.6: a pane's modes at attach.** puritty learned them from
   `pane_private_modes`, which is 3.8's; on 3.6 it is empty, so a program
   that had turned on the mouse, cursor keys or the keypad before the
   attach got no mouse reports and the wrong keys until it turned them on
   again. Now 3.6's older flags fill in (`mouse_standard_flag`,
   `_button_`, `_all_`, `_sgr_`, `_utf8_`, `keypad_cursor_flag`,
   `keypad_flag`); `mouse_any_flag`, which reads as 1003, is any mouse
   mode at all (measured).

After them: 31 keys in 4 modes and 6 mouse events in 4 modes, the same
bytes as a normal client's on 3.6a and 3.8. Gates: app 141, tmux package
71, `pointer` 54, `mouse` 200,000, `select` 4, `events` 13; `show.py`
mouse, select, lines, pointers, attach.

**Still unchecked in the same way:** bracketed paste on 3.6 (no flag says
a program asked for it, so it is known only once the program asks after
the attach); pastes themselves (puritty adds the brackets and sends
bytes; a client sends its terminal's paste through tmux); focus events
(puritty sends `\e[I`/`\e[O`; tmux sends them with `focus-events` on
and the program asking); the wheel on the alternate screen; IME commits.
Each wants a case in `keydiff.py`. (Done for all but IME commits in TM64.)

### What changes in how we work

1. **Every place puritty stands in for a tmux client gets a byte-level
   comparison with a normal client in puritty**, on the oldest and newest
   tmux we support, before it is called done. `keydiff.py` is the start.
2. **A printed result is not a check.** A line that prints state is
   either compared with an expected value or it is not evidence;
   `show.py`'s lines are to become assertions, beginning with the mouse
   scenario's.
3. **A check is run against the bug once**, so that a check that sees
   nothing cannot pass, as this one's first version did.
4. **Read to the boundary.** A claim of equivalence from a manual or from
   the code being changed is a hypothesis until the code to the output
   (here, `input_key`) is read or the bytes are measured.

## TM62 · customize-mode drawn by puritty (2026-11-13)

TM39's item 8, the last of it. `prefix C` (`customize-mode -Z`) is tmux's
editor for its options, hooks, environment and key bindings: a tree of
them, the chosen one's description below, and keys that set, reset and
unset. tmux draws it only on a terminal client, so under `-CC` puritty
only said so. Gilbert asked for it (2026-11-13), and for a way into it
from puritty's menu, since few know it is there.

**What no command reports.** A control client can ask for the values in
force (`show-options`, `list-keys`, `show-environment`), but not for each
option's description, type, choices, unit and default, nor for each key's
default binding, which the mode shows and uses (`The default is:`, Enter
cycling a choice, `d`, 3.8's `C`). puritty carries them:
`Tmux.CustomizeTables`, generated by
`packages/tmux/tools/customize_tables.py` from tmux's own
`options-table.c` (through the C preprocessor, for the hook macros) and a
fresh server of the same version (`-f /dev/null`, every option unset
globally so that the default is the table's, as
`options_default_to_string` gives it, not what the server set at start,
such as `default-shell`). Gilbert asked for it to be stored compactly
(2026-11-13): the newest version whole, each older one as the rows that
differ from it, matched by option name or by table and key. Measured:
3.8 whole is 79 KB of source, 3.6 as differences 25 KB (84 options whose
type, scope or wording changed, the defaults and keys that differ, and
238 rows 3.6 lacks); the two whole were 152 KB. A version with no table
takes the newest at or below it (3.7 takes 3.6's); a new tmux needs the
script run with its source and binary.

The tables read keys in one form. 3.7 and later answer `list-keys -F`;
3.6 has no `-F`, so its text (`bind-key [-r] -T TABLE KEY COMMAND`) and
its notes (`list-keys -N -a -P ''`, per table) are read, both by the
generator in Python and by puritty in Geng. A test holds the two to each
other: puritty's reading of a recorded 3.6a server's own answers
(`tests/src/CustomizeRaw36.geng`, made by the same script) is every row
of the table with nothing changed. It was run once with the parser's
backslash handling broken, and failed (16 keys: `\;`, `\"`, `\$` …).

**What tmux is asked** (`TmuxMode.customizeAsk`), on opening and after
every change: where the pane is; `show-options -H` at each of the six
levels (`-s`, `-g`, the session's, `-gw`, the window's, the pane's);
`show-environment` global and the session's, each with `-h` for hidden
variables; the keys. The commands a key sends go first and the answers
come back in order, so the tree is always tmux's state after the change.
A value shown is unquoted as tmux's parser reads it; a key's command is
shown with ` ; ` between commands, as the mode prints it
(`cmd_list_print` unescaped), where `list-keys` writes ` \; `, and that
form is what `bind-key` reads back as two commands.

**The tree** (`Tmux.Customize.entries`), as `window_customize_build`: Server
Options, Session Options, Window & Pane Options; on 3.8 Session Hooks,
Window & Pane Hooks, Global Environment, Session Environment; a Key Table
section per table not empty, by name. In each options section the user
options of every level first, then the global level's, each with its
value from the lowest level that sets it and that level's name in reverse
(`(session main)`); an array's items under it; a key's Command, Note and
Repeat under it. All folded at first. The rows drawn as `mode_tree_draw`
draws them (branches, `→` on 3.8 and `>` on 3.6, `+`/`-`, a level's two
spaces when a sibling has children), 3.8's colors measured from the
harness's RGB: the prefix and values light grey (gray70), `+` green, `-`
red, the box's edges in `tree-mode-border-style`; the chosen row all in
`tree-mode-selection-style` (3.6 `mode-style`) save the level's reverse.
The list is the pane less the description's twelve rows
(`window_customize_height`), and it scrolls as tmux's does, the top row
moved only as far as the chosen row needs (`mode_tree_check_selected`).

**The description** (`Customize.preview`), written as
`screen_write_text` writes (each line to the last space that fits, a
blank line between parts, stopping at the box's foot as tmux's does):
an option's description, its kind and scope, the value, what it expands
to (asked of tmux for a string holding `#`, with `%` doubled since
`display-message` would read the time), its choices, an EXAMPLE in its
color or style, its default when different, and the values above its
level; a hook's fire count (`show-hooks -F`, 3.8); a key's note, table,
repeat (3.8 `Repeat: on`, 3.6 `This key does repeat.`), command and
default; a variable's value and the global one.

**The keys** (`customizeKey`, `Customize.act`): the moves, PPage and
NPage by the list's height, the row keys, Left/Right/`+`/`-`, M-+ and
M--, `t T C-t`, `/ ? C-s` and `n N` (by name, through folded rows too,
opening their parents), `f` (the filter: each row's variables written
into the format and every row answered `1` or `0` by one
`display-message`; none kept shows every row and says
`(filter: no matches)`), `c`, `v`, `H`, `C` (3.8), C-h (the keys, in
puritty's view, as TM60's tree), q, Escape, C-g. Then the mode's:

- Enter and `s` set at the row's level, `w` at the window's, `S` and
  `W` globally (`window_customize_set_option`'s rules: a window-only
  option set at a pane goes to the window); a flag flips and a choice
  moves on at once, anything else is asked with tmux's label
  (`(pane-base-index, for window 2) `);
- `d`/`D` reset to tmux's default at the row's level and every level
  above that sets it; a key to its default binding, or unbound when tmux
  has none; `u`/`U` unset; each asks `y` first, at once with `-y`;
- a key's Command and Note set by `bind-key -T TABLE [-r] [-N NOTE] KEY
  COMMAND`, its repeat and note kept; Repeat flipped the same way;
- Enter on a section's title (3.8) adds a user option or hook
  (`@name value`), a variable (`NAME=value`, `-NAME` removed) or a key
  (`KEY COMMAND`), with tmux's words for a wrong answer; `a` (3.8)
  changes an array item's key.

On 3.8 the questions are asked in the pane's last row, over the box's
foot, the rest of the row left as it is (`mode_tree_draw_prompt`); on
3.6 at the status line. The binding is held like the tree's
(`Bindings.held`, `Syntax.customizeOf`: `-f`, `-Z`, `-N`, `-y`), and
`:customize-mode` at the prompt opens it too.

**From the menu.** puritty's pop-up menu has **Customize tmux…** after
New local window while `-CC` is on (`Menu.popup`); it opens the mode on
the active pane over every pane, as `prefix C`. Windows' system menu
keeps its own items, whose places are fixed when it is made.

**Checked side by side** (`bench/tmux/compare/scenes2.py`:
`customize-open`, `-set`, `-add`, `-filter`, `-key`), on 3.8 and (the
first, second and last) 3.6a, every shot's text the same as tmux's
client's: the folded sections, an opened section, a found option with
its description, a choice cycled at the session's level and reset, the
reset question, a new user option, `C` with only what changed, a filter,
a variable, a hook with its fires, a key's three rows and its repeat
flipped. The changes are compared, not printed: a new `out` step runs a
command on both servers and says `same` or `DIFFERS` (TM61's second
rule): `status-justify` after Enter (`centre`) and after `d y` (unset),
`@mine hello`, and the whole prefix table and its notes after the
rebinding, all `same`. Tests: tmux package 93 (22 for customize), app
141; `show.py prompts` as before.

**Not yet:**
- `e` (an option, a key's command or a variable in an editor): tmux opens
  the editor in a popup on the client, which a control client has not;
  puritty says so. On 3.8 a floating pane could host it.
- The mouse in the mode (a click chooses a row, a double click sets it,
  the right button its menu): done (TM86, TM87).
- 3.8's monitor hooks and user hooks (`@name` hooks): no command says
  which options they are; they show as options.
- A filter's variables only where it names them as `#{name}`
  (`#{=5:option_name}` and the like are left for tmux to expand, which it
  cannot for these).
- A general one this showed: tmux 3.8's theme colors (`themeyellow` and
  the rest) are drawn here as tmux sends them (RGB, the dark theme's), but
  the rest of puritty's 3.8 drawing, prompts included, still takes them
  as the plain colors (`themeyellow` as yellow, TM47). Done (TM65).

## TM63 · show.py's lines are checks (2026-11-13)

TM61's second rule, done for `bench/tmux/show.py`: every result a
scenario reads back from tmux, which it printed for a reader to judge, is
now a check against what it should be (`check(label, got, want)`, `want` a
value or `that(description, test)`); each says `ok` or `FAIL`, the run
ends with `N checks, M failed` and status 1 on any failure. What is shown
only for the reader and claims nothing is a `note`. `build` and `attach`,
which only took pictures, check what they do (typed text in the pane, `jjjj`
in `less` after an attach).

Each want was taken from what the documents say should happen, not from
what the scenario printed, and the first run against them failed six:

- `modes`' `C-a s 1` and `C-a s M-c` chose `other` and `k10`, where the
  scenario's comment said `k01` and `main`. The comment predates TM46,
  which lists sessions in the order made (main, other, k00 …), as tmux
  does; the printed line had changed meaning since and nobody saw it.
  puritty is right; the want and the comment are fixed.
- `copy`'s buffer is from the end of one line to the first character of
  the line two below (`6\nline 57\nl`), which is what Space at column 0
  then `k k $` selects; the want expected three whole lines.
- `mouse`'s floating pane made by `new-pane -x 30 -y 6` is 28x4: the size
  is the box's. The program's line begins with the shell's `$ `.

After them: 138 checks in 17 scenarios, none failed. A failing check was
seen to end the run with status 1.

## TM64 · Pastes, focus and the wheel, byte for byte (2026-11-13)

TM61's unchecked list, taken up. `keydiff.py input` sends, to puritty
running a normal tmux client and to puritty in `-CC`: the clipboard by
Ctrl+Shift+V (one line, two lines, and a line of `" $ \ #{} ~`, Korean
and a tab), the selection by Shift+Insert and by the middle button,
focus leaving puritty's window and coming back, and the wheel; the
program asking for nothing, bracketed paste (2004), focus events (1004)
or the alternate screen, each set before puritty attaches; tmux's
`focus-events` on, its `mouse` off and on; 3.8 and 3.6a. `KD_ALL=1`
prints every event, not only those that differ, which is how the focus
events were seen to reach the program at all.

**Found: a pasted line end.** A paste of two lines gave the program
`line1\nline2` under a normal client and `line1\rline2` under `-CC`, on
both versions. A tmux client turns bracketed paste on in its terminal at
start (`tty_start_tty`, whatever the pane asks), so puritty encodes the
paste as a bracketed one (line ends kept), and tmux writes what came to
the pane as it is (`window_pane_paste`), leaving out the brackets the
program did not ask for. Under `-CC` puritty encoded it by the pane's own
mode, plain, which turns `\n` into `\r`, as xterm does.

**Found: 3.6, bracketed paste asked before the attach.** TM61's known gap,
measured: no brackets under `-CC` where a normal client had them.

**The fix, one for both:** under `-CC` a paste is given to tmux to make
(`TmuxMode.paste`, `Command.pasteBytes`): encoded as a bracketed paste,
put in a buffer of puritty's (`set-buffer`, a double-quoted word in which
every byte outside printable ASCII is an octal escape, so that it stays
on the command's one line; 1024 bytes a command, `-a` after the first),
then `paste-buffer -p -r -d` into the active pane: tmux brackets it where
the program asked, which tmux knows on every version, keeps the line ends
(`-r`) and drops the buffer. `PasteStart` and `PasteEnd` are no help:
`send-keys` types them as words on both versions (measured). The
diagnostic log shows a `set-buffer`'s text only as its length (DG5's
rule; a test holds it).

After it: every paste the same as a normal client's on 3.6a and 3.8, in
every mode, `mouse` on and off, the odd line included; focus events the
same on 3.8. `keydiff.py keys` and `mouse` on 3.8 still differ in
nothing. Tests: tmux package 96, app 142.

**Differences left, measured and kept:**
- the wheel and the middle button over a pane are puritty's
  (TM39.3, TM17);
- **3.6: focus events for a program that asked before the attach.** A
  control client is always focused to tmux (`CLIENT_FOCUSED`), so puritty
  sends `\e[I` and `\e[O` itself, only where it knows the program asked.
  3.6 has no flag that says so, and no command passes focus to tmux. Such
  a program gets its focus events once it asks again.

**Still unchecked:** IME commits (`keydiff` types Korean by keysym, not
through an input method); `harness/ime` could drive one.

## TM65 · tmux 3.8's theme colors everywhere, and three of TM39's leftovers (2026-11-13)

Gilbert's list after TM64: tmux 3.8's theme colors in all of puritty's
3.8 drawing, not customize mode's alone (TM62's last "not yet"); then
display-panes' digits a cell off in right-hand panes on 3.8 (TM59), tmux's
message log full of puritty's own commands (TM39 item 15), and the tree's
`i` and `<`/`>` (TM60).

**Dnene52: puritty's own commands are left out of tmux's message log as
puritty shows it.** tmux cannot be told not to log a client's commands,
and sending fewer would not remove the keys passed on, which are most of
them; so puritty filters the output it draws, and only lines its own
client wrote as `command:`, keeping the user's commands. The log in tmux
is unchanged: `show-messages` from another client still shows all of
them.

**Theme colors.** tmux 3.8 writes its default styles with theme names
(`message-style bg=themeyellow,fg=themeblack`, `status-style
bg=themegreen`, `menu-style bg=themedarkgrey,fg=themewhite`). Each name is
looked up per client (`server_client_update_theme_colours`): the `theme`
option picks the theme (`detect` from the terminal's reported theme or its
background, `light`, `dark`, or `terminal`, the plain ANSI colors), and
the name's option for that theme (`dark-theme-yellow`) is expanded for
the client, a format that gives `darkgoldenrod` to a client of 256 colors
or more and `yellow` to one of fewer. A control client has no terminal, so
`#{client_colours}` is empty for it: expanding `#{E:message-style}` there
gives the plain colors, which is what puritty drew (`themeyellow` as
yellow, TM47), where a terminal client in puritty is drawn dark gold.

What puritty does (`TmuxMode.themeOf`, `withStatus`, `themeAsked`):

- one more subscription, `puritty-theme`: `#{theme}` and the twenty
  `dark-theme-*` and `light-theme-*` options as they are set, so a
  change is seen when made; 3.6 sends nothing and nothing is asked;
- on each change, one `display-message -p` of the twenty with
  `#{client_colours}` written as `16777216`, as for a client of 24-bit
  color, which puritty is; a value tmux would not take as a color, or
  another theme name, is `default`, as tmux makes it;
- `theme detect` follows puritty's own background (`setBackground`, from
  the config, again on a settings reload): light when its red, green and
  blue add to more than 382, as `colour_totheme` reads a terminal's;
- the status line is kept as tmux sent it (`rawStatus`), and drawn
  (`status`) with every theme name in it written as its color
  (`Style.themed`): its formats, the windows' and panes' styles and
  titles, and the drawing options (TM47). Customize mode's colors (TM62)
  come from the same table, no longer from fixed dark-theme values.

`Tmux.Style` also reads the X11 color names tmux knows (`colour_byname`:
578 names, `gray0` to `gray100` rounded as tmux rounds them), generated
into `Tmux.ColorNames` by `packages/tmux/tools/color_names.py` from
tmux's `colour.c` (the same table in 3.6a and 3.8). Before it,
`fg=darkgoldenrod` in a user's style drew in the terminal's own color.

Three more options are read (`optionNames`): `menu-style` and
`menu-border-style` for menus (puritty had fixed colors close to 3.8's
defaults, so 3.6's menus were grey where 3.6 draws them in the terminal's
colors), and `tree-mode-border-style` for the tree's box. The tree's
preview labels take `tree-mode-preview-style`, expanded by tmux for each
window or pane in the preview's list (`#{E:…}`), so the active one is red
and the others blue on 3.8; before 3.8, display-panes' colors, as 3.6's
`window_tree_draw_session` draws them.

**Checked side by side** (`bench/tmux/compare`, the survey's 46 scenes on
3.8, the cells' backgrounds compared where tmux's are RGB or 256
colors): the prompt and messages darkgoldenrod (184,134,11), the status
line yellowgreen, the clock skyblue3, display-panes skyblue3 and
indianred, the menus and the tree box's edges gray15 (38,38,38), as
tmux's client. On 3.6a the prompt is still palette yellow (3.6a sends
`43`), display-panes as before, and the menus in the terminal's own
colors, as 3.6a's.

**display-panes on 3.8.** 3.8 draws the numbers in a mode of its own
(`window-panes.c`), which centers them as `(width − (6·digits − 1)) / 2`
and `(height − 5) / 2`, where 3.6's `cmd-display-panes.c` takes
`width/2 − 3·digits` and `height/2 − 2`: a cell apart on odd widths (a
right-hand pane of 49) and on even heights. puritty now places them by the
version, takes 3.8's larger threshold for the big digits (seven rows, as
`display-panes-format` takes one), and draws the letter that chooses panes
10 to 34 under the digits, as both versions do. Checked on 3.8 and 3.6a
(`display-panes`): the digits in the same cells as tmux's in all three
panes.

**tmux's message log.** tmux logs every command a client sends
(`cmdq_add_message`, once its config is read), with no flag to leave a
client out, and puritty sends many of its own: the keys it passes on
(`send-keys -K`), its questions, captures and subscriptions. A terminal
client sends none of them. puritty now leaves them out of `show-messages`'
output (`ownCommandsOut`, Dnene52): it learns its client name on attach
(`#{client_name}`), remembers the last 50 commands it ran for the user
(those sent as `ForRan`: a prompt's command, a menu item's, a binding's
line), and drops a line `TIME: NAME command: COMMAND` of its own unless
the command is one of those (compared without quotes and spacing, as tmux
prints a command its own way). Its key lines (`NAME key ~:
show-messages`) stay, as a terminal client's do. Checked (`messages`):
the log is the harness's commands, puritty's keys and the user's
`display-message "hello from tmux"`, where it was two screens of
puritty's.

**The tree's `<`, `>` and `i`.** `<` and `>` move the preview along a
session's windows when they do not all fit, as `window_tree_draw_session`
picks them (`sessionSpan`): all when each has 24 cells, else as many as
have, the current window among them, moved by the offset no further than
the first and last window; `<` and `>` drawn at the sides with a line
inside them. The offset goes back to 0 on another row, as tmux's. A
window's preview stays puritty's (its panes where they are, TM35), so
there they do nothing; in tmux's look they move a window's panes too
(TM88). `i` (3.8) shows the row's information in the
preview's place, `window_tree_draw_info`'s lines (a pane's, its window's,
its session's, as many as the row has), asked of tmux in one
`display-message -t ROW` and drawn with their styles, a line across
between the groups with `┼` where the labels' line meets it, and `(view:
info)` in the box's title. `C-h` lists `<`, `>` and (3.8) `i`. Checked side
by side (`scenes2.py`: `tree-info`, `tree-scroll`, 3.8): the session's,
window's and pane's information line for line as tmux's; with seven
windows, `>` shows windows 1 to 4 on both, four more `>` stop at 3 to 6,
`<` gives 2 to 5, the arrows in the same cells.

Tests: tmux package 99 (Style: X11 names and grey levels, theme names,
what is a color), app 142. `show.py`'s 17 scenarios: 138 checks, none
failed.

**Not yet:** (popup colors, display-panes' borders and the tree's
questions done in TM66)
- The message log has no `message:` lines for what tmux showed puritty
  (a control client is sent `%message`, which tmux does not log as a
  terminal client's status message), and a prompt's command reads
  `command:` where a terminal client's reads `key ::`. Kept: TM66.
- `<` and `>` on a window's preview: puritty draws a window's panes by
  its layout, all of them, where tmux puts them side by side and scrolls
  them as a session's windows.

## TM66 · The rest of TM65's list: questions in the mode, the tree's colors, popups, display-panes (2026-11-13)

**A mode's questions on 3.8.** Every question a mode tree asks on 3.8
(`mode_tree_set_prompt`: the tree's search, filter, kill, kill-tagged and
`:`, choose-buffer's and choose-client's search and filter, customize's)
is asked on the mode's own last row, or its first with `status-position
top`, the rest of the row left as it is (3.8's `message-style` fills only
where the prompt is not `IS_MODE`). Before 3.8 they stay at the status
line. The row is the mode's place (`modePlace`: the window less the
status line when zoomed, as `choose-tree -Zs` and `customize-mode -Z`
open, else its pane), so customize-mode, which asked on the active pane's
last row, now asks at the zoomed mode's foot. Checked side by side
(`choose-tree-s`: the kill and filter questions on the tree's last row,
no cell differing; on 3.6a still at the status line; `customize-set`,
`-add`, `-filter`: one cell each, the cursor).

**The tree's rows in 3.8's colors** (`MODE_TREE_PREFIX_FORMAT` and
`WINDOW_TREE_DEFAULT_FORMAT`): the key and branches light grey, `-` red
and `+` green, a window's flags and a session's `N windows` light grey, a
marked window or pane magenta, a floating pane underlined, a tagged row
cyan. puritty asks tmux for 3.8's formats with their style marks
(`treeQueries`) and draws the runs; puritty's look strips them. The
chosen row is all mode-style across the pane. Checked: every glyph with
an RGB color in the tree's first six rows the same color as tmux's, in
three scenes.

**What `capture-pane` cannot show.** The side-by-side harness reads the
inner client through the outer tmux's `capture-pane -p -e`, which leaves
out a line's cleared end, background and all (measured: `\e[43mab\e[K`
captures as `ab`, with or without `-N`). A highlight to the pane's edge
looks like one that stops at the text. puritty's own screenshot of a
plain tmux 3.8 client inside it shows the chosen row highlighted across
the pane, which is what puritty draws. The harness is right about every
cell with text in it.

**Popups in tmux's colors.** puritty's popup is a modal floating pane
(TM56). On the same command line as its `new-pane`, the new pane is given
`popup-style` as its `window-style` and `window-active-style`, and
`popup-border-style` as its border styles (`set -pF … '#{popup-style}'`),
so tmux holds the colors as pane options. puritty reads each pane's own
`window-style` (`puritty-pwstyle`, as tmux looks a pane option up from the
pane first) and, in tmux's look, draws a floating pane's frame in the
pane's own border style, as 3.8 does (puritty's look keeps amber and
grey). Checked (`popup`): the inside gray15 and the frame light grey on
gray15, as tmux's; 65 cells differ, the box's place a row and a column
apart (TM56) and the title not shown.

**display-panes' borders on 3.8.** While the numbers show, 3.8's mode
draws every border, and the floating frames, in
`display-panes-border-style` (gray15 under light grey), with no pane
titles; puritty does the same. Checked (`display-panes`, `borders-3`): no
cell differs.

**Kept: the message log's `message:` lines.** tmux does not log what it
tells a control client, and the log's times are minutes, so puritty
cannot put its own messages among tmux's lines in the order they came;
it adds none rather than guess.

Tests: app 142, tmux package 99; `show.py` modes, prompts, views, mouse,
menus, panes, marks, status, copy, pointers as before.

**Not yet:** a popup's `-T` title and `-B`; its box drawn where tmux's is
(TM56).

## TM67 · Copy mode's view kept while a key waits for tmux's answer (2026-11-13)

Gilbert, in `-CC` with a long `find` in a pane: `prefix [`, then `k`
held, and once the view scrolled past the screen it alternated between
the scrolled lines and the pane's live screen, "the ghost of the old info
flashing behind the scrolling contents".

**Why.** Every key puritty sends to the active pane brought that pane's
view back to the bottom, as a key typed into a program should
(`keys` and the binding path in `TmuxMode`). A key in copy mode is the
mode's, not the program's; the view is moved by tmux's answer to the copy
question (TM31), which comes a round trip after the key. So each `k`
drew the live screen for that round trip, and a held key alternated the
two.

**Now** a pane in copy mode keeps its view when a key is sent; tmux's
answer moves it, and leaving copy mode gives the pane its own view back
as before (`%pane-mode-changed`, TM31).

**Checked:** `show.py` copy (12 checks), modes and prompts (22 each), app
tests 142. The flash lasts one round trip, too short for a picture taken
by the harness to catch reliably, so it is not checked by a test yet: a
test of `TmuxMode`'s state for it is TM68's.

## TM68 · TmuxMode tested against a fake tmux (2026-11-13)

TM67's flash lasted one round trip, which no picture the harness takes
catches reliably, and `show.py` and `bench/tmux/compare` see only what
reaches a screen. Gilbert asked for tests of `TmuxMode`'s own state.

**Why it can be tested without tmux.** `TmuxMode` is pure: tmux's bytes go
in through `read`, keys through `typed`, `keys` and `paste`, and out come
its state and the command lines it would send. Its only tie to a platform
is two types of `Window`'s (the pointer's shapes and a pointer event), so
`app/tests/stub/Window.geng` declares just those, and the app's tests on
node compile `TmuxMode` as it is, with the tmux package as a dependency.

**`app/tests/src/FakeTmux.geng`**, a tmux server as control mode sees it:
one session (`$0`), one window (`@0`), its panes (`%0`), each with its lines
and, in copy mode, its scroll, cursor and the column the cursor keeps to.
It answers each command of a line puritty sends with a `%begin`/`%end`
block (parsing the line with the tmux package's own `Syntax.tokens`),
expands the `#{…}` formats from the model (`#{?…}` and `#{T:…}`-style
modifiers too), and acts on what changes it: `send-keys` in copy mode (by
`-X` command, by key name, and `-K -H 6b`, the hex form puritty sends a
letter in), `copy-mode`, `refresh-client -B` subscriptions (told at once).
A command it does not know is answered with nothing and listed in
`unknown`.

**`app/tests/src/TmuxTests.geng`**, the driver and the tests. A run holds
puritty's state, the fake, the command lines puritty sent that tmux has
not answered yet, and a clock; `deliver` feeds tmux's bytes to `read`,
`settle` answers what is held until puritty asks nothing more,
`typeKey` types a key, and `look` paints and reads puritty's screen as rows
of text. Holding the replies back is what lets a test see the moment
between a key and tmux's answer.

**Keeping the fake honest.** `app/tests/record-tmux.py` starts a real tmux
(3.8 by default) with the tests' pane (200 lines, no last newline), asks
puritty's questions (`windowQuery`, `tabsQuery`, `panesQuery`, the pane's
info, `modeFormat`, `copyFormat`) attached, in copy mode, and after 30 and
31 `cursor-up`s, and writes the answers into `app/tests/src/RealTmux.geng`.
A test asks the fake the same questions in the same states and requires
the same lines. Its first run found the fake wrong three times, and the
fake was fixed to match: tmux numbers a new server's ids from 0 (`$0`,
`@0`, `%0`); 3.8 gives the layout in its JSON form; copy mode's variables
are empty outside it (`C %0  176   `, not zeros); and the copy cursor keeps
its column until it moves, then is held to the line's last character in vi
mode (entering at column 8, past the end of `line 200`, it shows 8; one
line up, 7). Writing the fake also found it, not puritty, wrong once:
`#{pane_mode}` is `copy-mode` with vi keys too; `copy-mode-vi` is only the
key table.

**3.6a too.** The fake is made as one version (`FakeTmux.world`'s
`version`, `"3.8"` or `"3.6a"`, which `#{version}` gives), and
`record-tmux.py` records both tmuxes into `RealTmux.geng`, each answer
marked with its version (48 answers). Recorded, 3.6a differs from 3.8 in
two of puritty's questions and nowhere else: the layout is the old form,
`b25d,80x24,0,0,0`, its checksum tmux's `layout_checksum` (a 16-bit sum
rotated right by one before each character), which the fake computes; and
copy mode's cursor keeps its column when it moves (8 after 30 and 31
`cursor-up`s, where 3.8 holds it to 7). Forcing 3.8's hold onto 3.6a makes
the comparison fail on those two answers.

**The tests** (suite `TmuxMode`, 7):
- the fake answers as the recorded tmux 3.8 and 3.6a do, in all four
  states (48 answers);
- then on each version's fake:
  - attaching asks for nothing the fake does not know, and draws lines
    177 to 200;
  - 30 `k`s in copy mode scroll tmux to 7 and puritty shows `line 170` at
    the top with `[7/176]` at its right;
  - one more `k`, tmux's answer held: puritty still shows `line 170`; let
    through: `line 169`, `[8/176]`. **With TM67's fix taken out this test
    fails on both versions**: held, it shows `line 177`, the live screen
    behind `[7/176]`, the ghost Gilbert saw.

App tests 149, in under a second with the rest.

**Natively too** (`vt-core.md` §VC61): the same tests run as a native
program compiled against the real X11 `Window`, and as a Windows program
against win32's, all seven passing on each.

**Not yet:** one pane only; the
tree, prompts and menus came in TM69; customize-mode, the message log and
the status line are TmuxMode's that the fake does not yet answer for. Each new test widens
the fake and adds its questions to `record-tmux.py`.


## TM69 · The fake tmux widened: the tree, the prompt and the menus (2026-11-13)

TM68's fake answered what attaching and copy mode ask, and its key table
was six lines written by hand. This week's fixes were mostly in the tree,
the prompts and the menus, which no test reached.

**The recording is made as puritty asks.** `record-tmux.py` asks every
question through a control client (`tmux -C attach`), as puritty's own
client asks, with the flags puritty's sends when it attaches (`refresh-client
-f new-layouts,pause-after=5`). Asked through a separate `tmux` command
instead, as TM68's recording was, 3.8 gave `window_visible_layout` in its
JSON form; through a control client without those flags it gives the old
form, and with them the JSON form again, so the flags are part of what is
recorded. It records `list-keys` and `list-commands`' table whole (308 and
92 lines on 3.8, 267 and 90 on 3.6a), and writes what changes from run to
run as the fake gives it: the host's name `host`, the client's
`client-0`, the activity and creation times 1700000000, and those times
shown by `t/p:` `12:00`.

**The fake's bindings are tmux's.** `list-keys` is answered with the
version's recorded defaults, so `C-b s`, `C-b :` and `C-b <` reach puritty
as tmux binds them, and a binding tmux changes between versions changes in
the tests too (3.8's pane menu has Float, 3.6a's has Swap Up and Down).

**Every question a scenario asks is recorded.** The fake keeps every command
line as it was sent (`heard`). `TmuxTests.scenarios` names ten: attached,
copy mode, the tree of sessions and of windows, the tree closed, the
command prompt and one run, the window menu and its Rename, the pane menu.
A test runs each on each version and lists every line that only asks
(`display-message`, `list-*`, `capture-pane`) and is not in `RealTmux`,
ready to be added to `app/tests/tmux-questions.txt`, which `record-tmux.py`
puts to the real tmuxes. 61 lines there today, 85 answers a version in
all, and TM68's test holds the fake to every one.

**What holding it found in the fake**, each fixed:
- the variables the tree reads (`session_attached`, `session_windows`, the
  activity times, `pane_left`, `pane_flags`, which 3.6a does not have) and
  `pane_private_modes` (`7,25` on 3.8, unknown on 3.6a);
- the format language tmux's bindings use: `#{?#{…},a,b}` whose condition
  is a format, `!:`, `&&:`, `||:`, `==:`, `!=:`, `<:`, `>:`, `m/r:` (for
  the one-group patterns the bindings have), `=N:` and `=/N/end:`, `q:`,
  `t/p:`, `#{#{x}}`, the one-letter aliases (`#W`), user options (`@name`,
  which `set-option` keeps);
- `display-message` writes `%%` as `%` (`100%%` is `100%`);
- `capture-pane` without `-S` gives the screen, not the history too, and
  `-a` on a pane with no alternate screen gives one empty line;
- the selection's variables are empty while nothing is selected, not `0`;
- and the test read a reply without its empty lines, which tmux sends.

**The tests** (suite `TmuxMode`, 18: 2 over both versions, 8 on each):
the tree of sessions shows `main: 1 windows (attached)` and `q` closes it;
the tree of windows opens the session and shows `0: sh*`; the command
prompt opens (puritty's dialog, `promptBox`), shows what is typed and
sends it to tmux on Enter; the window menu shows tmux's nine items, and
its Rename opens a prompt holding the window's name (`#W` expanded by
tmux); the pane menu shows each version's items. App tests 160 on node,
natively and on Windows (`vt-core.md` §VC62's gate holds 160).

**Not yet:** more than one pane or window, customize mode, choose-buffer
and choose-client, the clock, display-panes, and the message log.



## TM70 · A `tmux -CC` that never attaches: its error shown, nothing asked (2026-11-13)

Gilbert, on the Windows preview, ssh'd into Linux and typed `tmux -CC
attacth-t main`. tmux printed `refresh-client`, `display-message`,
`list-panes` and more, and no error.

**What tmux writes** (measured, 3.8 and 3.6a): control mode begun, the
error as a bare line, `%exit`, control mode ended; no reply block:

    ESC P1000p unknown command: attacth-t \r\n %exit \r\n ESC \

An attach that fails as a command (`tmux -CC attach` with no server)
writes its error in the reply to that command, then `%exit`:

    ESC P1000p %begin T N 0 / no sessions / %error T N 0 / %exit / ESC \

**What puritty did.** On `ESC P1000p` it sent its attach questions at
once. tmux had already gone, so they reached the shell as typed lines,
which is what Gilbert saw; and the error, a line outside any block, was
read as an unknown notification and dropped.

**Now.** A successful attach always begins with the reply to the command
tmux was started with (`%begin … 0` … `%end`, measured with `attach` and
`new-session`), so puritty asks nothing until that reply ends well
(`starting` in `State`; `attachQueries`). Until then, lines outside a
block and an `%error` reply's lines are kept; when control mode ends
before attaching, they are written on the terminal, as tmux without `-CC`
would print them. Two tests feed tmux's measured bytes and require the
message on the terminal and nothing asked; on the code before, both fail
with puritty's eleven questions. On Xvfb, the built app running `tmux
-CC attacth-t main` in a shell shows `unknown command: attacth-t` and the
shell's prompt after it; `bench/tmux/show.py` attaches to a real tmux as
before (panes, splits, typing). App tests 162.

## TM71 · The cursor under `tmux -CC` before tmux 3.8 (2026-11-14)

Gilbert on gmktec7 (Linux Mint, tmux 3.4-1ubuntu0.1): under plain `tmux
attach` the cursor showed; under `tmux -CC attach` it never did, in any
pane, whatever the shell.

**Why.** A pane's terminal is made again from tmux's answer (TM5.8), its
private modes from `#{pane_private_modes}`; before 3.8 that format is
empty, and TM61 made the modes from tmux's older flags instead: the mouse
modes, the cursor keys and the keypad. Cursor shown (25), wrapping (7) and
origin mode (6) had no flag asked, so every pane on 3.4 or 3.6a was rebuilt
with its cursor hidden (`ESC[?25l`) and wrapping off. Under Xvfb it had
looked right only because the harness's tmux is 3.8 (devbox's), not the
system's 3.4.

**What changed:** the question asks `#{cursor_flag} #{wrap_flag}
#{origin_flag}` too, which 3.4 answers (`1 1 0` for a shell's pane, where
3.8 says `7,25`), and before 3.8 they give modes 25, 7 and 6. The tmux
answers are recorded again (`record-tmux.py`, 3.8 and 3.6a), and a test
holds the cursor shown after attaching on each.

## TM72 · puritty adapts to what each tmux takes, from 2.7 (2026-11-14)

Gilbert, after the version survey (`docs/tmux-versions.md`): `tmux -CC`
is to work on tmux 2.7, and puritty is to adapt itself to each tmux's
protocol. TV5 had measured that below 3.0 no typed key reached the shell.

**What this tmux takes, asked first.** When tmux attaches, puritty's first
question is `list-commands` with no format: every tmux from 2.7 answers it
with each command's usage line, `send-keys (send) [-HlXRM] …`, and a flag
in the usage is one this tmux takes, whatever its version says (RHEL10's
`next-3.4` is a 3.3a snapshot; a build from git says `master`).
`Tmux.Caps` reads them; the client's flags, its size and the status
line's subscriptions are sent once the answer is in, in the forms it
names. The command names for the prompt's Tab come from the same answer.
What is not a flag is still decided by the version (TM61's private modes,
3.8's JSON layouts, the menus 3.6a lacks).

| what | from | before it |
|---|---|---|
| typed bytes, `send-keys -H` | 3.0 | text by `send-keys -l --` (the `--` since `tmux-checks.md` TK9), in single quotes, a `'` as `"'"` and each `;` as its own `\;` word; each control byte by its key's name (`C-c`, `Escape`, `'C-\'`, `BSpace`) |
| the size, `refresh-client -C 80x24` | 3.0 | `-C 80,24` |
| keys through tmux's tables, `send-keys -K` | 3.4 | puritty follows the tables itself (`Bindings.route`, as TM24 does for `-K`): the prefix sends nothing, a bound key sends its binding's command (`\;` made `;`), an unbound key after the prefix or in a mode is dropped, as tmux drops it, and any other goes to the pane as bytes |
| the client's flags, `refresh-client -f` | 3.2 | none: no `pause-after` (a pane's backlog is not dropped) |
| the status line told, `refresh-client -B` | 3.2 | asked once a second (`pollsFor`): `display-message -p`, `list-windows -F`, `list-panes -s -F` with the same formats, each answer handled as the subscription would have told it |
| `#{T:option}` | 2.9 | the options' own text asked first and put in its place, which `display-message` expands, the time too (probed by `#{T:version}`) |
| list filters, `-f` | 3.2 (3.4 for clients) | on every version now: the filter in the `-F` format, and the rows kept whose value is neither empty nor `0`, as tmux's `-f` decides |

The 2.x way of quoting was measured through a control client on 2.7 and
2.9a: their parser reads no octal escape (`"\003"` gives `003`), takes
UTF-8 as it is, and drops a `;` that ends a word even in quotes.

**Checked:** the tmux suite 114 (fourteen for `Tmux.Caps`, the 2.x keys,
the sizes and a binding's line, from 2.7's, 3.0's and 3.8's usage lines);
the app tests 195, the fake tmux answering `list-commands` from the
recorded usage lines. Under Xvfb, on 2.7, 2.9a, 3.0, 3.1c, 3.2a, 3.3a, 3.4
and 3.8 built from their tarballs: `echo OK` typed and run, the prefix and
`%` splitting the window, `echo TWO;echo 'q'` typed in the new pane and run
whole, the prefix and `c` making a window (tmux's own `list-panes` after:
`0.0 0.1 1.0` on each); on 2.7, 2.8 and 2.9a the status line's right side
(`"nene" 16:45 14-Nov-26`) as on 3.8.

**Not yet:** menus, copy mode, customize mode and the trees on each
version (TV5); the tests' fake tmux answering as 2.7, 3.0, 3.2a and 3.4
(TV8's second leaning).


## TM73 · Replies kept in step when a line's command fails or runs others (2026-11-15)

puritty matches tmux's replies to its questions by counting: one per
command, in the order sent (TM5.2). Check 3 (`docs/tmux-checks.md` TK10)
measured how every dumped tmux answers a line of several commands, and
its explorer found three ways the count went wrong:

- a line's commands after one that fails are not run and get no reply, on
  every tmux. A pane closing during attach (between `list-panes` and its
  state-and-captures line), after a `%pause`, or under a popup's line left
  puritty waiting for replies that never came, and every later reply was
  read as the answer to the question before it;
- from 3.2, the commands `source-file` and `if-shell` run each answer as
  this client's, so `:source-file ~/.tmux.conf` at puritty's prompt gave
  two more replies than puritty waited for;
- a floating pane's left edge dragged sent two commands on one line and
  waited for one reply.

**Now** a line's commands after its first are marked as on its line; a
failing reply ends the line, and the others are taken as failed with
nothing said. A command run for the user that runs others (`source-file`,
`if-shell`, `run-shell -C`) is followed by `display-message -p
puritty-fence`, and what comes before the fence's reply is that command's
output, shown as such. The drag's line waits for a reply per command.
App tests 199.


## TM74 · A window's tab goes when tmux before 3.8 says the window closed as unlinked (2026-11-15)

Window 6 (docs/tmux-checks.md TK11): before 3.8 tmux tells a control client
`%unlinked-window-close`, not `%window-close`, when a window of its own
session closes, by its last pane's program ending or by `kill-window`.
puritty now asks the tabs again for an `%unlinked-window-close` of a window
that is one of its tabs, and renames a tab for `%unlinked-window-renamed`.
Its diagnostic log has a `tmux=` line, what it shows of tmux (tabs, the
window, its panes), each time that changes.


## TM75 · The window asked again after tmux's bindings and the user's commands (2026-11-15)

tmux does not tell a control client every change to a window's panes:
`rotate-window` says only which pane is active, on every tmux, and
`swap-pane` says nothing before 3.0 (docs/tmux-checks.md TK12.1). puritty
now asks the window (`windowQuery`) after each binding of tmux's runs (on
3.4 and later when the binding's block arrives, since `send-keys -K` runs
it after the next line; before 3.4 right after it sends the binding's
command) and after the commands the user runs at the prompt or from a
menu; not for keys in copy mode or the tree.


## TM76 · 2.7's conditions, and the status line's timer after its probe (2026-11-15)

Two faults on tmux 2.7, RHEL8's, found by the fake answering as each
recorded tmux (`docs/tmux-versions.md` TV10, `docs/tmux-checks.md` TK10.9):

- **A condition on a name 2.7 does not have is true there.**
  `#{?pane_marked,M,}` gives `M` on 2.7, which has no `pane_marked`; from
  2.8 it gives nothing. puritty's tree rows, status questions and info view
  wrote their conditions on bare names; each is now `#{?#{name},…}`,
  which every version takes as false for a name it does not have. A test
  holds every question puritty asks 2.7 in the scenarios to it: none tests
  a bare name 2.7 lacks, or a user option. With the fix taken out it names
  `#{?pane_marked`.
- **The status line's timer started before puritty knew `#{T:…}`.** The
  probe, `#{T:version}`, and the timer were started together; a poll
  before the probe's answer asked 2.7 for `#{T:status-left}` and the rest,
  which it answers empty. The timer now starts when the probe is answered.

App tests 244 (forty more from the four versions added, and the 2.7
check).


## TM77 · The tree as each tmux writes it (2026-11-15)

puritty asks tmux to write the tree's rows with the tree's own default
format (TM44), and used 3.6a's on every tmux before 3.8. tmux's source
(`window-tree.c`, `mode-tree.c`, every release from 2.7) has four:

| tmux | a window's row | a pane's row | a marked row |
|---|---|---|---|
| 2.7 to 3.1 | `name flags (N panes)`, and its pane's `"title"` when it has one pane | `command "title"` | as any other |
| 3.2 to 3.6 | `name flags`, and `: "title"` when it is not the host's | `command*M: "title"` | reversed |
| 3.7 | the same | `command` and `pane_flags`, a floating pane in italics | reversed |
| 3.8 | the same, in its theme's colors | the same, a floating pane underlined | magenta |

And two of the list's own: before 3.2 a row's key is `(0)  `, padded to
four, or six when there are more than ten rows (`(M-a) `), where from 3.2
the keys are padded to the longest and one space; and before 3.6 a window
with one pane has no row for it, so nothing to open (`+`).

puritty now asks for each version's format (`treeQueries`), drops a
window's only pane before 3.6, and writes the old keys in tmux's look.
**Checked:** `record-tmux.py` records each tmux's tree as it draws it
(`prefix w`, a client of its own in an outer tmux) with the menus, and a
test holds puritty's rows in tmux's look to them on all six recorded
versions: before the change 2.7, 3.0, 3.2a and 3.4 failed it ("(1) └─> +
0: sh*" where 3.4 draws "(1) └─> 0: sh*"); after, all pass. App tests
252.


## TM78 · A resize while attaching is kept (2026-11-15)

Found by the explorer (`docs/tmux-checks.md` TK10.10): puritty tells tmux
its size once it knows the form this tmux takes (`refresh-client -C 80x24`
from 3.0, `80,24` before, TM72), from the answer to `list-commands`. It
sent the size the window had when attaching began, so a window resized
before that answer (a window manager maximizing it as it opens) left tmux
at the old size until the next resize; and the resize itself was sent at
once, in 3.x's form, which 2.x refuses. Now a resize before the answer
resizes puritty's canvas and sends nothing (`capsKnown`), and the answer
sends the size the window has then (`wantedSize`).


## TM79 · `status off` on 2.7, the panes' letters, and a pane's `%N` filled whole (2026-11-15)

From going through the "Not yet" lists of this document against today's
code and each tmux's source. Several were done since they were written
(S-Up/S-Down and C-h in the tree, TM65; `status off` and `status 2` to `5`,
TM54); three were not as written, and three faults came up:

- **`status off` on 2.7 and 2.8** is the flag `0` (`1` on), where 2.9 and
  later write `off`. puritty took `0` as one status line, so under tmux's
  look on RHEL8's tmux a row was kept from the panes. `0` is now none. A
  test on each version, the fake answering `status` as that version writes
  it, requires tmux's window to be the whole of puritty's; with the fix
  taken out it fails on 2.7 alone.
- **The panes' numbers** (`prefix q`): TM28's "an index of two digits
  cannot be chosen, tmux waits for the second" was not so. No tmux waits:
  from 3.2 panes 10 to 35 are drawn and chosen as `a` to `z`
  (`cmd-display-panes.c`; 3.8's `window-panes.c`), and before 3.2 a pane
  from 10 up cannot be chosen at all. puritty drew the letter but took only
  digits; it now takes the letter from 3.2, and draws it only from 3.2.
  And the command is filled with the pane's id, `%5`, as every tmux fills
  it, where puritty put the key typed, which `select-pane -t` happened to
  take as an index. A test on each version: `3` chooses `%3`, and `b`
  `%11` from 3.2 and nothing before.
- **A template filled with an answer that holds `%` and a digit**
  (`Syntax.fill`): the first answer was put in for `%%`, then the whole
  result read again for `%1` to `%9`, so `%3` came out empty and `%11` as
  `%111`. The tree's choose command is filled with a pane row's target, so
  choosing a pane in the tree ran `switch-client -t ''` for `%2` to `%9`
  (only `%1` worked, by chance), and a window renamed `50%1 done` at the
  prompt lost its `%1`. tmux's `cmd_template_replace` reads the template
  once for each answer and never what it put in, each `%%` the next answer
  in turn. `fill` now does so across the template's words and blocks; the
  tmux suite holds `%3`, `%11`, `50%1 done` and two `%%` taking two
  answers (123).

App tests 264.


## TM80 · C-y at the prompt, and choose-buffer's `e` (2026-11-15)

**C-y**, as each tmux's (`status.c`'s `status_prompt_paste`; 3.8's
`prompt.c`), measured against the source of 2.7, 3.0 to 3.7c and 3.8:

- before 3.0, the newest buffer, read a byte at a time up to the first
  that is not printable ASCII;
- from 3.0, what C-w last cut (C-k saves nothing on any version, where
  TM39's list said 3.8 does), else the newest buffer up to its first
  control character, UTF-8 kept.

puritty keeps what C-w cut in the prompt (`Asking.cut`), and when C-y has
nothing of it to put in, asks tmux for the newest buffer (`show-buffer`,
`Command.showTopBuffer`) and puts its first line in at the caret when the
answer comes, if the prompt is still up; with no buffer tmux refuses it,
and nothing changes. Tests on each version: `abc def`, C-w, C-y gives
`abc def` from 3.0 and, on 2.7, `abc ` or with a buffer `abc hello w`;
with nothing cut, a buffer `hello wörld` and a second line gives `hello
wörld` from 3.0 and `hello w` on 2.7. With C-y taken out, all twelve fail.

**`e` in choose-buffer** says that editing is not done under `tmux -CC`,
as customize mode's `e` does: tmux edits a buffer in an editor popup on its
client's terminal, which a control client has not. *Gilbert, 2026-11-15:*
no editor of puritty's own for now; it may come later.

App tests 276.


## TM81 · choose-buffer searches a buffer's whole text; case by version (2026-11-15)

tmux's `window_buffer_search` (2.7 to 3.8) takes a buffer whose name holds
the search, or whose whole text does (`memmem` over the buffer's data);
puritty searched the sample in the row, so a match past the first line, or
past the sample's length, was not found. Now a search in choose-buffer
first asks tmux for the text of each buffer not yet in (`show-buffer -b
NAME`, one a buffer), keeps them in the list (`Listing.contents`, dropped
when the buffers are listed again), and searches name, then text, once the
last is in; `n` and `N` search the kept texts.

**Case**, from `mode-tree.c`: from 3.6 a search with no capitals ignores
case (`search_icase`); before 3.6 every search minds case. puritty ignored
case on every version, in the tree, in choose-buffer and choose-client,
and in customize mode; each now follows its tmux.

The fake answers `list-buffers` and `show-buffer -b`, its buffers named
as tmux names them (`buffer2` the newest). A test on each version:
`zebra`, on the second line of the middle buffer, chooses it; `two`
chooses `Two Bananas` from 3.6, and before it no row, the first staying
chosen. With the old search (the sample, case ignored on every version)
the first fails on every version and the second before 3.6.

App tests 282.


## TM82 · A popup's title, and each pane's own border status (2026-11-15)

**`-T`.** TM56 left a popup's title out, since the pane's title is what the
default status line shows. Measured on 3.8: a floating pane whose own
options are `pane-border-format TITLE` and `pane-border-status top` has the
title on its box's top line, `┌──title──`, one cell further in than a
popup's `┌─title─`, and the pane's title and the window's other panes
untouched. puritty now sets those two on the popup's pane, on the line
that makes it.

**Each pane's own `pane-border-status`.** puritty drew a title on a
floating pane's box only when the window's border status was top or
bottom, and read that status without a pane (`puritty-borders`), which
tmux answers for the current pane: once the modal popup was current, its
own `top` was taken for every pane's, and the tiled pane got a title row
over its first line (seen side by side). tmux draws each pane by its own
option, inherited from the window's. puritty now subscribes to each pane's
(`puritty-pstatus`), draws a pane's title by it, and lays out and draws the
tiled panes by theirs (`tiledBorderStatus`), the value without a pane only
until a pane's is told.

**Checked:** a test on each version: `display-popup -T hello -E true` at
the prompt gives, on 3.8, one `new-pane` line with the title and `top`,
and before 3.8 none. Side by side on 3.8 (`popup`, `-T title`): the title
on the box, and the tiled pane whole, where without the second fix its
first line was covered.

**Not yet:** `-B` (a floating pane has its box), `-x`/`-y` as `P`, `M`,
`W`, `S` or `R`, `-e`, `-EE`; the box a row down and a column right of a
popup's (TM56).

App tests 288.


## TM83 · The buttons in a pane's title (2026-11-15)

tmux 3.8's default `pane-border-format` ends, with `mouse` on, in three
buttons, `#[range=control|7][f]`, `[z]` and `[x]`, and a click on one is
the key `MouseDown1Control7` to `9` (`server-client.c`), bound in the root
table to floating or joining the pane, zooming it, and a menu to kill it
(`key-bindings.c`; the corpus's dumps write the root table as `USER`, the
dump's own user name having been `root`). TM59 drew them; a click did
nothing.

puritty now finds where a pane's title puts each `control|N` range
(`titleControls`: the title laid out as it is drawn, its part after
`#[align=right]` against the pane's right edge, shown when it fits), and a
left press on one runs the root table's `MouseDown1ControlN` with that pane
as the mouse's (`-t =`), before a press on a floating pane's box starts a
drag. Other ranges a title may have (a user's own) are left alone.

**Checked:** a test on each version: with `mouse on` and
`pane-border-status top`, the `z` of `[z]` on puritty's screen, clicked,
sends `resize-pane -Z` on 3.8; before 3.8 the default format has no
buttons.

`display-menu -O`, the kill menu's, is read since TM84.

App tests 294.


## TM84 · A menu's `-O` and `-C` (2026-11-15)

From `menu.c` and `cmd-display-menu.c` (3.8), and the usage lines of each
dumped tmux:

- **`-O`** (from 3.2): the menu stays open when the button that opened it is
  let go; a press on an item chooses it, a press outside closes it, and a
  release does neither; a line or a name that cannot be chosen keeps it
  open. 3.8's kill menu (`MouseDown1Control9`, TM83) has it.
- **`-C N`** (from 3.4): opened from the keyboard, item N is chosen, or the
  next that can be, going round; past the last, the last that can be; `-`
  none. Without it the first that can be, which puritty did already
  (measured: 3.4, 3.6a and 3.8 each highlight the window menu's first item
  that can be chosen).

`Syntax.menuOf` reads both (`stayOpen`, `start`), and the menu puritty
draws follows them (`readied`, `menuPointer`).

**Checked:** the tmux suite reads `-O -C 2`, `-C -` and neither (124); a
test on each version from 3.4: `-C 1` and Enter run the second item; with
`-O` a press on an item runs it, and without it a press runs nothing. With
the change taken out, Enter runs the first item and the press nothing.

App tests 300.


## TM85 · What is left (2026-11-16)

The -CC items not yet done, gathered from TM57's "not yet" and the
sections since:

- **`status-keys vi`** at the prompt: done (TM100).
- **tmux's own prompt history** (3.3 on), shared with other clients:
  done (TM89).
- **Completing options and targets** at the prompt, and the matches' menu:
  commands, options and layouts as each tmux, and 3.8's list, done
  (TM96); targets before 3.2 (TM97) and 3.2–3.7's menus (TM98) done.
- **The mouse** in the tree (choose-tree, choose-client, choose-buffer) and
  in customize mode: done (TM86, TM87).
- **`bell-action`** and **`visual-bell`**: done (TM99).
- **Editing a buffer** (choose-buffer's `e`): not under -CC for now (TM80).

## TM86 · The mouse in tmux's modes (2026-11-16)

The first of TM85's items. tmux's modes take the mouse in `mode_tree_key`
(`mode-tree.c`), the tree's preview in `window_tree_mouse`
(`window-tree.c`), read in every release from 2.7 to 3.8:

| from | what |
|---|---|
| 2.7 | a press (`MouseDown1Pane`) chooses the row under it; a double click (`DoubleClick1Pane`) chooses it and is Enter; the wheel is Up and Down, a row each; a press in the tree's preview chooses the window (a session's) or the pane (a window's) under it and is Enter, and on `<` or `>` is that key |
| 3.0 | the right button (`MouseDown3Pane`) chooses the row too and opens the mode's menu (`mode_tree_display_menu`): the mode's items on a row, Scroll Left, Scroll Right and Cancel outside the list |

puritty draws these modes, so it reads the press itself: `modeClick` finds
what is under it from the same frame the drawing uses (`treeFrame` and
`previewRects`, taken out of `drawTree` and `drawPreview`;
`modeListHeight`, the height rule `drawTree` and `drawListing` both had;
`customizeListHeight` and the customize mode's offset), and `modeClicked`
does it with the mode's own keys: the row made the chosen one as the keys
that move do, then Enter, Up, Down, `<` or `>` given to `treeKey`,
`listKey` or `customizeKey`. A press is the mode's when no prompt, menu,
printed lines or panes' numbers are over it; one off the list (the
preview of a list, the detail of customize mode) is kept and does
nothing, as tmux's.

**Not tied to tmux's `mouse` option.** tmux's client sends the mode the
mouse only with `mouse on`; puritty takes a click in a mode it draws
either way, since a click that does nothing in a window is only worse.
The right button's selection waits for 3.0, as tmux's; its menu is TM87.

**Checked:** three app tests on each of the six tmuxes (318): in
choose-buffer a press then Enter pastes the row pressed, a double click
pastes it, the wheel moves a row, the right button chooses only from 3.0;
a double click on the tree's session row sends what `g` and Enter send; a
press on a window in the session tree's preview chooses `@0`. With
`modeClick` switched off, all 18 fail. Side by side on real 3.8
(`bench/tmux/compare/scenes_mouse.py`): the same row chosen in the tree,
choose-buffer and customize-mode, and the same window (2) chosen from the
preview. The checker holds the new arithmetic, the cells held to 16384 as
`modePlace` holds them.

## TM87 · A mode's menu on the right button (2026-11-16)

From 3.0 a right press in a mode opens `mode_tree_display_menu`'s menu:
on a row, that row chosen and the mode's own items under its name; below
the last row, the chosen row's; off the list (the preview, customize
mode's detail), `mode_tree_menu_items`, Scroll Left, Scroll Right and
Cancel, with no title. Its left edge is half its width left of the
pointer, its top on the pointer's row. An item gives the mode its key
(`mode_tree_menu_callback`), so Cancel is `q` and closes the mode.

The items, read from every release from 3.0 to 3.8 (three sets):

| mode | 3.0–3.1 | 3.2–3.7 | 3.8 |
|---|---|---|---|
| tree | Select `E`, Expand `R`, Tag, Tag All, Tag None, Kill, Kill Tagged, Cancel | Select Enter, Expand Right, Mark `m`, the rest as before | as 3.2 |
| buffer | Paste, Paste Tagged, Tag, Tag All, Tag None, Delete, Delete Tagged, Cancel | the same | the same |
| client | Detach, Detach Tagged, Tag, Tag All, Tag None, Cancel | the same | the same |
| customize | (none: from 3.2) | Select, Expand, Tag, Tag All, Tag None, Cancel | adds Edit `e` and Changed Only `C` |

3.0 and 3.1's Select and Expand send `E` and `R`, which no mode key takes:
they do nothing there, and do nothing in puritty either. Tag All is
Ctrl-T, shown `C-t` before 3.5 and `[DC4]` from 3.5, when
`key_string_lookup_key` began naming C0 controls; its shortcut is C-t
either way. A menu (`Menuing.forMode`) whose items are keys: choosing one
gives `keyNamed` of it to `modeKeyed`, and the menu's keyboard takes an
item by the key it shows or the key it gives.

**Checked:** an app test on each tmux (324): the right button on buffer0
then `p` pastes buffer0 through the menu, and before 3.0 reaches the list
(buffer2); the menu shows Delete Tagged; a right press under the list
opens Scroll Right. With the menu not opened, it fails on the five from
3.0. Side by side on real 3.8 (`scenes_mouse.py`'s `mouse-menu-*`): the
buffer, tree, customize and outside menus each in tmux's place, with its
title, items, lines and keys (`[DC4]`). The harness's right press holds
the button, so each menu is its own scene.

## TM88 · The tree's preview in tmux's look, as tmux draws it (2026-11-16)

Gilbert, after TM86's side-by-side shots: fix the tmux look. What tmux
draws below the tree (`window_tree_draw_session`, `_window`, `_label`,
read in every release from 2.7 to 3.8):

- **A session's windows and a window's panes alike**: side by side, each
  its full height, a line between them, as many as fit at 24 cells each
  with `<` and `>` past them (the same span, `sessionSpan`, now a window's
  too in tmux's look, `previewSideBySide`; `<` and `>` move it).
- **A pane's row**: that pane's screen over the whole area, no label.
- **The label**, boxed in the middle of each item:

| | text | box |
|---|---|---|
| before 3.7 | ` index:name ` for a window (` index ` when wider than it), ` index ` for a pane, in display-panes' colors | its own width plus two, only with room on both sides; a pane's centred in the width each is given, a window's in its own |
| 3.7 on | `tree-mode-preview-format` as tmux expands it for the window or pane (default `#{?pane_format,#{pane_index}:#{pane_title},#{window_index}:#{window_name}}`), cut to the width less four, in `tree-mode-preview-style` | two cells wider each side, its inside cleared; 3.8's in `tree-mode-border-style` |

puritty draws each item's lines over its whole height in tmux's look
(`drawPreview`), the lines between, and `previewLabel`; from 3.7 it asks
the label as `#{E:tree-mode-preview-format}` in the preview's
`list-windows` and `list-panes`. puritty's look is unchanged: the label on
a line at the top, a window's panes where they are. The press on a pane
in the preview (TM86) reads the same layout (`previewRects` takes the
look).

**The fake** answers `tree-mode-preview-format` and `pane_format` (0 in
`list-windows`, 1 elsewhere), held to real answers recorded again
(`record-tmux.py`, whose pane now ends `sleep 600; exit 0`: this
machine's `sh` replaced itself with its last command, which made the
pane's command `sleep` in a fresh recording).

**Checked:** an app test on each tmux (330): in tmux's look the session
tree's window is labelled `│ 0:sh │`, a window's pane `│ 0:host │` on 3.8
and `│ 0 │` before 3.7, and no label on a line. Side by side on real 3.8
and 3.6a (`scenes_mouse.py`'s `tree-preview-labels`): a session's windows,
a window's three panes (3.8: `0:nene`, `1:nene`, `2:nene` in their
colors, the lines between) and a pane's row, each as tmux draws it. What
each item's lines show still differs a little: tmux shows the rows around
the cursor (`screen_write_preview`), puritty the last rows with text.

## TM89 · tmux's own prompt history (2026-11-16)

The second of TM85's items. tmux keeps what its prompts have had typed in
the server (`prompt-history.c`, before 3.8 `status.c`): every non-empty
answer on Enter, kept to `prompt-history-limit`, loaded from and saved to
`history-file`. Before 3.3 one list for every prompt, which no command
reads; from 3.3 a list per prompt type, which `show-prompt-history -T TYPE`
prints (`History for TYPE:`, a blank line, `N: line` oldest first, a
blank line; measured on 3.4, 3.6a and 3.8) and `clear-prompt-history`
clears. The types: `command`, `search`, `target` and `window-target` from
3.3, `command` and `search` in 3.8. `command-prompt -T` picks one
(`command` without it); confirm-before is `command`; the modes' searches
and filters are `search`, their value prompts `command`.

**No command adds to it.** Only tmux's own prompt does, and under `-CC`
puritty draws the prompt and runs what is typed itself. So what is typed
in puritty stays puritty's, for the connection, and reaches neither tmux's
other clients nor its `history-file`.

**Built.** A prompt that opens (one that was not open, or another than
the one open: one prompt's answer can open the next) asks
`show-prompt-history -T TYPE` when the server has the command
(`Command.promptHistoryKept`, from the commands it lists at attach, not
its version), from wherever it opened: a key (`typed`), a click (a menu's
item, `pointer`) or a reply (`read`). Up and Down go through tmux's list
and then what was typed here of that type (`historyFor`); what is typed is
kept by type (`promptKind`). Before 3.3 one list, `all`, as tmux's.
`Syntax.Prompt` keeps `-T` (`kind`).

**The fake** answers `show-prompt-history` as each tmux does, refusing it
before 3.3 (`parse error: unknown command`), from a history a test sets
(`promptHistory`), held to recordings of all six.

**Checked:** an app test on each tmux (336): a command typed here then
Up, Up: it, then tmux's; a `-T search` prompt's Up gives tmux's search,
not a command; before 3.3, puritty's own only. Without the question, it
fails on the three from 3.3. Side by side on real 3.8
(`bench/tmux/compare/scenes_history.py`, a server given a history file):
Up at `:` shows `set -g @seeded 1` and at the search prompt `needle` in
both.

## TM90 · A burst of a pane's output is drawn as it ends (2026-11-16)

Gilbert, 2026-11-16: in a pane running Claude Code in its scrolling (not
full-screen) mode with a long transcript, Ctrl-Z then `fg` scrolled the
pane's whole history past before it showed the end; puritty attached to
tmux without `-CC` did not. Coming back, such an app clears the screen and
its scrollback and prints its whole transcript again. A plain tmux client
sees only tmux's redraw of the screen as it ends; under `-CC` tmux hands
every byte to puritty as `%output`.

**Why it showed.** Each read of tmux's output made the frame urgent
(`Main.feed`, since TM14's first commit), so puritty drew a frame for every
chunk it read: the reprint drawn a few kilobytes at a time. Without tmux,
a read only marks a frame pending, drawn at most every `frameMs` (16 ms).

**Measured** (`bench/tmux/burst/run.sh`: puritty in Xvfb attached to tmux
3.8 by `-CC`, a stand-in printing 5000 colored lines, about 500 KB, then on
a key clearing and printing them all again): tmux handed the reprint over
in 131 reads within 40 ms; puritty drew about 176 frames more than without
the reprint (218 against 42 over the same 11 s). Xvfb draws fast, so here
it went by in a blink; on a real display, and over remote X, each frame
costs milliseconds and the reprint is seen scrolling for as long.

**Changed.** tmux's output now marks the frame pending, as a program's
own output does: the reprint costs 3 frames (9 against 6), and an idle
`-CC` window draws fewer frames too (6 against 42), since tmux's own
reads (subscriptions, the status line) no longer each force one. A key's
echo is not delayed: a frame is due at once when the last was more than
`frameMs` ago. `harness/puppet.py --all` holds puritty to every tmux from
2.7 to 3.8 after each step as before: 24 of 24.

**Not done** then, and done in TM169: synchronized output (mode 2026) per
pane under `-CC`. Without tmux, puritty holds frames while a program has
it set (`syncHeld`); under `-CC` the panes' own modes were not looked at. Claude Code asks whether the
terminal has it and, under tmux, waits for the answer before using it.

## TM91 · A selection goes when its pane changes under it (2026-11-16)

Gilbert, 2026-11-16: under `-CC`, rows selected with the mouse at zsh's
prompt stayed highlighted after `nano` started over them; attached
without `-CC` they went. Without tmux puritty drops a selection after
output when the screen is no longer the one it was made on (a program
entering or leaving the alternate screen), or when one of its rows still
on the screen has changed: each of its rows' hashes is kept when it is
made (`Main.kept`, `rowHashes`). Under `-CC` a pane's selection (`Sel`)
kept neither.

Now it keeps both (`alt`, `hashes`), and after each output of its pane
(`feedPane`) `selKept` drops it as `Main.kept` does. **Checked:** an app
test on each tmux (342): rows 2 to 4 of `%0` dragged over; the pane's
`ESC[?1049h` drops it, a character on another row keeps it, text written
on row 4 drops it. With the check taken out, the alternate screen and the
overwrite keep it.

## TM92 · Nothing is sent after what detaches this client (2026-11-16)

Gilbert, 2026-11-16: after `prefix d` under `-CC`,
`display-message -p 'W #{window_id} #{pane_id} #{window_visible_layout}
#{window_name}'` was found typed into his shell. That is `windowQuery`:
after a binding's command runs (a reply block not puritty's, `reply`) the
window is asked again, since tmux does not tell every change its bindings
make to the panes (TK12). For `detach-client` the reply comes as tmux
detaches; the question is written after the control client has stopped
reading, and the shell it leaves reads it.

**Changed.** A key whose binding, or a typed line, ends this client
(`endsClient`: `detach-client` or `detach` without `-a`, `kill-server`)
marks the state `ending`; the batch that carries it goes, and after it
`Main.sendCommands` sends nothing (logging it as `tmux-`) until `%exit`
resets the state. Any question in flight at that moment is covered, not
only this one.

**Checked:** an app test on each tmux (348): ending after `prefix d` and
after `detach` typed at the prompt, not after `prefix c` or
`detach-client -a`. Against real tmux 3.8 (puritty in Xvfb running
`tmux -CC attach; cat > FILE`, `prefix d` pressed by xdotool): the build
before wrote that line into the file on three runs of three, this one
nothing.

## TM93 · A reconnect starts outside tmux (2026-11-16)

Gilbert, 2026-11-16, on his Windows laptop with puritty's own ssh client:
moved off the docking station's ethernet to wifi and back, after half an
hour the tab said it was disconnected; R reconnected, and then the window
showed the old session, its text selectable, and nothing happened.

The connection dropped while `tmux -CC` was attached, so tmux never said
`%exit`, and nothing reset puritty's tmux state: not the session's
failure, nor R (`Main`, the lost screen's `r`). After the reconnect the new
shell's output went to `TmuxMode.read`, which takes only control-mode
lines, and every key went out as a tmux command (`send-keys -K -H …`):
the old panes stayed on the screen, and the shell read the commands.

**Changed.** R starts the new connection outside tmux (`freshTmux`, the
settings' look, bar and background, as a new tab starts), its selection
gone. While the session is down the old panes stay to be read.

**Checked:** `harness/sshwindow.py`'s `tmux-then-reconnect` (the built-in
client against a local sshd): the first connection attaches `tmux -CC`
and kills its sshd two seconds later; after R the second reads a line.
Before the change the line it read was `send-keys -K -H 68` (the `h` of
`hello`, sent to tmux); now `hello`. All 14 cases pass.

## TM94 · A paste reaches tmux 2.x as it was copied (2026-11-16)

Found chasing a paste Gilbert saw jumbled (below). Under `-CC` a paste is
given to tmux as a buffer (`set-buffer` with the text in one
double-quoted word, then `paste-buffer -p`, TM64), every byte that is not
printable ASCII written as an octal escape (`\012`). tmux 3.0's parser
(`cmd-parse.y`) reads those; 2.x's (`cmd-string.c`, 2.7 to 2.9a) knows only
`\e`, `\r`, `\n` and `\t` and drops the backslash from any other, so on
2.7 a paste's line ends arrived as the text `015012`, and UTF-8 (Korean)
as digits too. Measured with puritty in Xvfb, CRLF text on the clipboard
and Ctrl+Shift+V into a program that records what it reads.

`Command.quoteBytes` now writes Escape, CR, LF and Tab as those four
escapes, which every tmux reads, and valid UTF-8 as its characters, which
both parsers take as they are; only another byte (one not UTF-8, as an
EUC-KR pane's) is still octal, which 2.x cannot be given at all. Checked:
the tmux suite (125, a case for the four escapes and a byte in octal; the
UTF-8 case now as characters); measured again, 2.7 `-CC` gives the
recorder the clipboard's bytes exactly, line ends, a tab and Korean,
bracketed, as 3.8 `-CC` and plain tmux do.

What Gilbert saw was another thing (TM95).

## TM95 · A paste's line ends are CR, bracketed or not (2026-11-16)

Gilbert, 2026-11-16, on Windows with tmux 3.8 on the host: four lines
copied from Notepad and pasted into nano came out as one line of the first
three and one of the fourth, through tmux and through `-CC`; into nano
without tmux, and in xfce4-terminal and PuTTY with or without tmux, they
came out as copied. His nano does not turn on auto-indent.

**Why.** puritty encodes a paste as Ghostty does (`Vt.Paste`, held to
libghostty-vt by the paste gate): a line end goes as CR when the program
has not asked for bracketed paste, and as LF inside the brackets when it
has. Through tmux the program asking is tmux's client (every tmux turns
bracketed paste on in its terminal) or, under `-CC`, tmux is given the
paste as a buffer; tmux then brackets it only for a pane whose program
asked, and passes the LFs on as they are to one that did not. An LF is
Ctrl-J to that program, and to an older nano Ctrl-J is Justify, which
joined the pasted lines into one paragraph. Without tmux puritty saw that
nano had not asked and sent CR. Windows' clipboard reading makes CRLF LF
(`read_clipboard`), so the Windows build always pasted LFs.

Measured with `bench/tmux/paste/run.sh` (a recorder for the program,
turning bracketed paste on or not): with it off, the program got CR
without tmux and LF through tmux and through `-CC` (3.8).

**Changed.** `Main.lineEnds`, after `Vt.Paste`'s encoding: every LF goes as
CR, bracketed or not, as xterm, VTE (xfce4-terminal), PuTTY and Windows
Terminal paste, and CRLF as one CR. `Vt.Paste` stays Ghostty's, and its
gate with it; this is puritty's difference from Ghostty. **Checked:** the
recorder without brackets gets CR in all three ways; with brackets (a
newer nano) CR inside them, and a CRLF clipboard one CR a line; a real
nano, which asks for brackets, saves the four lines as copied in all three
ways and through puritty's own ssh client to tmux 3.8, plain and `-CC`.

*Without brackets CR LF was CR CR, and a CR LF split between two pieces two CRs, brackets or not: fixed 2026-11-25, `phase3-select.md` §28 (the code review's VS5).*

## TM96 · Tab at the prompt as each tmux completes (2026-11-16)

The third of TM85's items. TM57 completed a first word from the
commands' names and nothing else. What tmux's prompt completes, read in
every release (`status_prompt_complete`, `_list`; 3.8's
`prompt_complete`):

| tmux | a first word | another word | several matches, no further to go |
|---|---|---|---|
| 2.7, 2.8 | commands, options, layouts | the same | nothing |
| 2.9–3.1 | and `command-alias`'s names | the same | nothing |
| 3.2–3.4 | commands, their short aliases (`splitw`), `command-alias`'s | those, options, layouts | a menu |
| 3.5–3.7 | the same | the same, and the two `-mirrored` layouts | a menu |
| 3.8 | commands, `command-alias`'s | nothing | listed after the line, underlined |

Before 3.8 a word after `-t` or `-s` completes a session, then a window
(`session:name`, `session:index`; 3.2–3.7 in a window menu). TM57's
measurement that "tmux completes no alias" held for a first word with no
`command-alias` entry under it; 3.8 does complete `command-alias`'s names
(`spl` gives `split`, as `splitp` and `split-pane` match).

**Built.** `completions` gives the lists by version: the commands' names
and short aliases from `list-commands`' usage lines (TM72), the options
from customize-mode's tables for the version (`Customize.table`), the
layouts, and `command-alias`'s names, asked once at attach
(`show-options -g -v command-alias`; 2.7, which has no such option,
refuses it). `completed` completes the word at the caret (from the last
space), one match whole with a space after it, more as far as they agree;
on 3.8, when they agree no further, it keeps them (`Asking.matches`),
drawn after the line underlined while the caret is at its end, in
puritty's look in the box's hint line, and gone with the next key
(`prompt_clear_complete`).

**Checked:** an app test on each tmux (354): `spl` (`split-window ` on
2.7, `split` from 3.0), `select-` (3.8 lists `select-layout select-pane
select-window`), `set -g status-k` (`status-keys ` before 3.8, nothing on
3.8), `select-layout even-h` (`even-horizontal ` before 3.8). Side by
side on real 3.8 and 3.6a (`bench/tmux/compare/scenes_complete.py`): the
same line and, on 3.8, the same underlined list. The fake answers
`show-options` from the recordings.

**Not yet:** targets after `-t` and `-s`, and 3.2–3.7's menu of matches.

## TM97 · A `-t` word completed before 3.2 (2026-11-16)

Before 3.2 Tab on a word beginning `-t` or `-s` completes a target
(`status_prompt_complete`, the same from 2.7 to 3.1): a session's name,
`:` after one alone (a word ending `:` is matched without it); if no
session matches, a window, of the client's session for `:…` and of any
for `session:…`, by its name or else its index, a space after one alone;
more matches as far as they agree. 3.2 to 3.7 complete a session the same
way but give a window's in a menu; 3.8 completes no target.

puritty keeps neither every session nor their windows, so Tab on such a
word asks tmux (`display -p '#{session_name}'`, the client's session, and
`list-windows -a`; `client_session` in `list-windows -a` is empty on 3.4
and 3.6a, measured) and completes when the answer comes, if the line is
as it was (`ForTargets`, `targetCompleted`).

**Checked:** an app test on each tmux (360): `select-window -tma` gives
`-tmain:` and `select-window -t:s` gives `-t:sh ` on 2.7 and 3.0, and from
3.2 neither changes. Side by side on real 2.7
(`scenes_complete.py`'s `complete-target-*`, and its earlier scenes): the
same `-tmain:`, `-t:second `, `split-window ` and `status-keys `.

## TM98 · 3.2 to 3.7's menu of matches, and their targets (2026-11-16)

From 3.2 to 3.7, when Tab's matches agree no further than what is typed,
tmux opens a menu of them (`status_prompt_complete_list_menu`): at most
ten, the last ten when there are more, numbered from 0, over the status
line's row (under it when the status line is at the top), its left edge
two cells left of the word, the first item chosen; a key takes the menu,
and an item, by its digit or Enter, takes the word's place without a
space after it (`status_prompt_menu_callback`). A `-t` or `-s` word: with
no `:` a session, `name:`, the matches as far as they agree and the same
menu when no further; with `:` a window of that session (the client's for
`:…`) by its index, one alone written, more in a menu of
`session:index (name)` (`status_prompt_complete_window_menu`), each such
menu from after the `-t`.

**Built.** A menu that completes (`Menuing.completes`): its items' commands
are the text for the word (`wordReplaced`); it takes the keys before the
prompt does (`typedHere`). Tab on 3.2 to 3.7 opens it (`completionMenu`)
for the matches, and for a target when tmux's sessions and windows come
(`targetMenu`, asked as TM97 asks them).

**Checked:** an app test on each tmux (366): `select-` and Tab opens a
menu showing `select-window` on 3.2a, 3.4 and 3.6a, `1` making the line
`select-pane`; on the others no menu; TM97's test now has 3.2 to 3.7
completing `-tma` to `-tmain:`. Side by side on real 3.6a
(`scenes_complete.py`'s `complete-select`, `complete-window-menu`): the
same menus in the same place, with the same items, keys and first item
chosen, and `1` giving `-tmain:1`.

## TM99 · A bell as `bell-action`, `visual-bell` and `monitor-bell` say (2026-11-16)

The fourth of TM85's items. puritty sounded every pane's bell, whatever
tmux's options. tmux (`alerts_check_bell`, `alerts_action_applies`,
`alerts_set_message`, the same from 2.7 to 3.8): with the window's
`monitor-bell` off nothing; the window's tab is flagged (`!`) whatever
else; the session's `bell-action` (any, none, current, other) says
whether to alert; then `visual-bell` off sounds the client's bell, on
puts `Bell in current window` or `Bell in window N` on the status line in
its place, and both does both; once for a session however many panes
rang.

**Built.** The three options join those the status line asks (`optionNames`,
by subscription from 3.2, by the poll before). A read notes each pane's
bells before tmux's output and, for those that rang, applies tmux's rules
once (`bellsRung`): `TmuxMode.bells`, which `Main` sounds, counts the
bells allowed to sound (`audible`), and the message is said at the bar;
another window's number is asked of tmux (`display -t %N
'#{window_index}'`). `monitor-bell` is read for the window shown.

**Checked:** an app test on each tmux (372): pane `%0`'s `\a` sounds once
by default; with `visual-bell on` says `Bell in current window` and does
not sound; with `both` does both; with `bell-action none` or `other` or
`monitor-bell off` neither. Side by side on real 3.8
(`bench/tmux/compare/scenes_bell.py`): `Bell in current window` and, from
a window not shown, `Bell in window 1`.

## TM100 · `status-keys vi` at the prompt (2026-11-16)

The last of TM85's items. With `status-keys vi` tmux's prompt has vi's
modes (`status_prompt_translate_key`; 3.8's `prompt_translate_key`). In
insert mode the editing keys this tmux passes go as the emacs keys do,
Escape enters command mode with the caret one left, and any other key is
typed. In command mode: `h`, `l`, Backspace (left), `0`, `^`, `$`, `x`,
`X`, `D`, `d` (the line), `p` (as C-y), `j`, `k`; `i`, `a`, `A`, `I`, `s`,
`S`, `C` back to insert mode, some after an edit; anything else nothing.
What differs by version, read in every release:

| | 2.7–3.1 | 3.2 | 3.3–3.6 | 3.7–3.8 |
|---|---|---|---|---|
| insert mode passes | C-c, C-h, Tab, C-u, C-w, Enter, BSpace, DC, the arrows, Home, End | and C-g | and C-a, C-e, C-k, C-n, C-p, C-t, C-y, C-Left, C-Right | and C-v; C-[ as Escape |
| `q` (cancel) | no | yes | yes | yes |
| `w` `W` `e` `E` | each `M-f`: to the next separator, then back one | the same | vi's motions (`prompt_forward_word`, `_end_word`), `W` and `E` without separators | the same |
| `b` `B` | `M-b` | the same | `b` by the separators, `B` without | the same |
| Escape in command mode | back to insert mode | the same | the same | nothing |

The separators are the session's `word-separators` (by default ` -_@`
before 3.0, a space to 3.2, and from 3.3 the ASCII punctuation but `_`).
Command mode draws the prompt in `message-command-style`.

**Built.** `status-keys` and `word-separators` join the options the status
line asks; `Asking.commandMode`; `viKey` translates a key and gives it to
`emacsKey` (the prompt's keys as they were) or moves the caret itself
(`viForward`, `viEnd`, `viBackward`, and before 3.3 `oldForward`,
`oldBackward`). The recordings the fake answers from were made with
`$EDITOR` set to vim, so tmux recorded `status-keys` and `mode-keys` as
vi: `record-tmux.py` now starts its servers without `EDITOR` and
`VISUAL` and sets `mode-keys vi` itself, so what it records is the same
whoever runs it.

**Checked:** an app test on each tmux (378): `hello world`, Escape, `0`,
`x`, `A`, `!` give `ello world!`; `abc def`, Escape, `0`, `w`, `x` give
`abc ef` from 3.3 and `ab def` before; Escape, `q` closes the prompt from
3.2; C-a in insert mode moves from 3.3 and before it is not typed. Side by
side on real 3.8, 3.6a and 2.7 (`bench/tmux/compare/scenes_vi.py`): the
same lines and caret, `abc de-ghi` on 2.7 and `abc defghi` from 3.3 for
`0 w w x` over `abc def-ghi`, and command mode in `message-command-style`.
The harness waits a second after Escape, which tmux otherwise reads with
the next key as one Meta key.

The emacs word keys' separators were `docs/review.md` RV2, done in TM104.

## TM101 · Leaving copy mode left the view scrolled (2026-11-16)

Reported on 0.1.0 (Windows, ssh, tmux 3.8, prefix C-a): `prefix [`, C-b
(a page up in vi's copy mode), Enter; the pane stayed on the page it was
scrolled to, and only a key typed after it (or output) brought the
prompt back. tmux had left copy mode at the first Enter: the diagnostic
log shows `pane-mode-changed` and copy mode's state with no scroll
position.

**Why.** puritty asks copy mode's state after each key it sends in copy
mode, so a key that leaves it is answered with an empty state, and that
answer comes before the one to `pane-mode-changed`'s question. `copyLine`
took the empty state as the end of copy mode and dropped the pane's
`copy`, but kept `back`, how far the view is scrolled; the modes' answer
clears `back` only for the panes still in `copy`, so nothing did. Any key
that leaves copy mode did it (q, Enter after a motion); `prefix [` and
Enter straight away did not, since nothing was scrolled.

**Fixed:** the empty state clears `back` too. An app test on each tmux
(384): copy mode scrolled up, `q`, and the top row is the live screen's;
it failed before on each. Side by side on real 3.8
(`bench/tmux/compare/scenes_copyenter.py`, with prefix C-b and C-a, vi
and emacs keys): puritty's picture is tmux's after the Enter.

## TM102 · State left behind: a review after TM101 (2026-11-16)

TM101 was per-pane state that one path cleared and another did not. The
tmux code was read again for the same mistake: each piece of state kept
per pane or per session, where it is cleared, and whether an answer can
come in an order that leaves some of it behind, or reopen something
closed.

**Found and fixed:**

- **Control mode ending kept the session's state.** `Exited` cleared the
  panes, the prompt, a menu and the numbers, but not puritty's own views
  (the tree, a list, customize), copy mode's view and scroll, the panes'
  modes or a selection; and the window keeps the same state for the
  next `tmux -CC` in that shell (only a reconnect, TM93, made it anew).
  So a tree open when the session was killed or the client detached from
  elsewhere was drawn over the panes of the next attach, and took its
  keys. `Exited` now starts from `idle`, keeping only the settings (look,
  bar, background), the prompts' history, the clock, the serial and the
  bells already rung (the window rings on a rise in their count). An app
  test on each tmux (390): the tree open, `%exit`, attached again, and the
  top row is the live screen's; it failed before on each.
- **Another session's copy mode was not shown.** The panes' modes are
  asked on attach for the attached session only (`list-panes -s`); a
  `switch-client` to a session whose pane was already in copy mode drew
  it live, and keys went to copy mode unseen. `%session-changed` now asks
  them too. Side by side on real 3.8
  (`bench/tmux/compare/scenes_session.py`): the other session's pane in
  copy mode at `[27/34]` in both, and `q` leaves it in both.

**Read and found sound:** the answers for puritty's tree, lists and
customize update a view only while it is open (`Maybe.map` over it), so
one that comes after it closed does not reopen it; their previews carry a
serial. The prompt's answers check that a prompt is open. The window's
own scroll, search and selection belong to the terminal under tmux,
which control mode does not change.

**Left, then done in TM103:** a pane closed in copy mode kept and asked
about again; copy mode's label without the top line's time.

## TM103 · A pane closed in copy mode; the top line's time (2026-11-16)

TM102's two remaining items.

**A pane closed in copy mode.** tmux says nothing when a pane in copy
mode is killed (no `%pane-mode-changed`), so puritty kept it as in copy
mode, and each time another pane's mode changed it asked copy mode's
state of the dead pane again (`ForModes` asks it of every pane it has in
copy mode). tmux answers `ok` with every field empty. Measured with
`bench/tmux/compare/scenes_deadpane.py` and the diagnostic log, on real
3.8: a pane put in copy mode and killed, then `prefix [`, `q` twice in
the other: 3 questions about the dead pane before, 1 after. The copy
state's question now carries its pane (`ForCopy pane`), and an answer
with no pane id forgets that pane in every map kept by pane
(`forgetPane`: `copy`, `copyAsked`, `back`, `modes`, `paneModes`). A
closed pane not in copy mode still keeps its small entries in `modes`
and `paneModes` (tmux never gives its id again); nothing asks about it.

**The top line's time.** tmux's copy mode label, read in every release:

| | label |
|---|---|
| 2.7–3.3 | `[3/14]`; a search's count first: `(15 results) [3/14]` |
| 3.4–3.5 | the top line's time, with seconds, first: `(15 results) 21:39:52 [3/14]` |
| 3.6 on | `copy-mode-position-format`: `21:39 [3/14] (15 results)` |

From 3.6 the time is `#{t/p:top_line_time}` (empty for a line with no
time) and puritty now asks it with copy mode's state, a word before the
search string, and draws it first. Before 3.6 tmux has no
`top_line_time` (nor `search_count` before 3.5), so 3.4 and 3.5's time
and 3.4's count are not puritty's to show; 3.5's count is now drawn
first, as 3.5 does.

**Checked:** the app tests (390) with the recordings made again, which
give `12:00` for the fixed time 1700000000 (`timed` in the tests: 3.6a
and 3.8 show it, the others not). Side by side on real tmux
(`scenes_session.py`): 3.8 `21:39 [27/34]` in both; a search's label on
3.8 `[0/14] (15 results)` and 3.5a `(15 results) [0/14]` in both; 3.4
`(15 results) [0/14]` in tmux and `[0/14]` in puritty, as above.

## TM104 · The prompt's emacs word keys by `word-separators` (2026-11-16)

RV2, decided: as tmux. puritty's M-b, M-f, C-w and Ctrl+Left/Right at the
prompt stopped at spaces only. tmux's, read in every release:

| | 2.7–2.9 | 3.0–3.2 | 3.3 on |
|---|---|---|---|
| default `word-separators` | ` -_@` | a space | the ASCII punctuation but `_` |
| M-f | past separators, on to the next one | the same | `prompt_forward_word`: over the caret's class (separators or not) to a space or the other class, spaces skipped first |
| M-b, C-w | back over separators, to the word's start | the same | `prompt_backward_word`, C-w the same: a run of separators is a word |
| Ctrl+Left, Ctrl+Right | nothing | as M-b, M-f | as M-b, M-f |

`editLine` now takes the version and the separators (`wordRules`), with
the ports TM100 made for the vi keys (`oldForward`, `oldBackward`,
`viForward`, `viBackward`); before the options are known a version's
own default is used. **Checked:** an app test on each tmux (396):
M-f from the start of `a--b c`, M-b at the end of `a b--`, C-w after
`new-window -n my_logs`, Ctrl+Left in `ab c`, each with a mark typed
after; side by side on real 3.8, 3.2a and 2.7
(`bench/tmux/compare/scenes_words.py`), tmux's line and caret in each:
`aX--b c`, `a bX--`, `new-window -n `, `ab Xc` on 3.8; `a--bX c`,
`a Xb--`, `new-window -n `, `ab Xc` on 3.2a; and on 2.7 `my_` kept by
C-w and Ctrl+Left doing nothing.

## TM105 · Which detach ends this client (2026-11-21)

The code review's TA2: TM92's `endsClient` took any `detach-client`
without `-a` for this client leaving, so choose-client's Enter on another
client (`detach-client -t 'NAME'`), or `:detach-client -t /dev/pts/N`,
detached that one and left this one sending nothing, every key and resize
dropped until tmux was detached from somewhere else; and a detach tmux
refused left it so for good.

**Changed.** The flags are read as tmux's getopt reads them (letters run
together, `-t`, `-s` and `-E` taking the rest of the word or the next
word): a `-t` naming another client than this one (`#{client_name}`, asked
on attach) does not end it. A `-s` is still taken as this client's
session, since puritty does not hold the session's name to compare. And
when the reply to the line that would detach this client is `%error`,
nothing detached it: the state leaves `ending`, and commands go again.

**Checked:** an app test on each tmux: `-t` another client, `-Pt` another
client run together, `-t` this one, `-s`, and a refused detach.

## TM106 · A typed line tmux makes no command of (2026-11-21)

The code review's TA1. A line typed at the prompt was sent waiting for one
reply. tmux's parser (3.0 on) makes no command of a comment, an assignment
or a `%hidden` line, and sends no block for it; measured on 3.8 in control
mode: `FOO=bar`, `# a comment` and `%hidden X=1` each had no `%begin`, the
`display-message -p` after each its own. The line's wait then took the
reply to the window's question after it (shown in a view as the line's
output), and every later reply went to the question before its own, for
the rest of the session.

**Changed.** Every typed line is followed by the fence TK10 puts after a
line that runs commands (`display-message -p puritty-fence`), and the
fence's reply where the typed line's was waited for answers the line with
nothing. This does not depend on puritty's tokens agreeing with tmux's
parser. The fake tmux answers those three kinds of line with nothing from
3.0, as the blank line; what 2.x does with them was not run here.

**Checked:** an app test on each tmux (3.0 on: no view opened by a reply
not the line's), which on the build before opened one on each.

## TM107 · The pointer over a pane in copy mode (2026-11-21)

The code review's TB1. Whether the pointer was the pane's program's was
decided from the program's own modes alone: a pane whose program asked for
the mouse was sent its reports (`send-keys -H`), and the wheel on the
alternate screen three arrow keys, even with the pane in copy mode. tmux
gives keys sent to a pane in a mode to the mode's key table. **Measured on
3.8** (`send-keys -H` of an SGR wheel report to a pane in copy mode): with
`mode-keys emacs` its Escape ended copy mode and the rest went to the
program; with `vi` copy mode stayed and its keys ran copy-mode commands.

**Changed.** Over a pane in copy mode, without Shift, no report and no
arrow is sent: the wheel is copy mode's own scroll, `send-keys -t %N -X -N
5 scroll-up` (or `scroll-down`), as every tmux from 2.7 binds `WheelUpPane`
and `WheelDownPane` in copy-mode and copy-mode-vi (`Command.copyScroll`),
and copy mode's place is asked after it (TM31); a press or a drag is
puritty's own selection, as over a pane whose program does not take the
mouse. With Shift, puritty's selection as before.

**Checked:** an app test on each tmux: the wheel over a pane in copy mode
whose program asked for the mouse, and over one on the alternate screen,
scrolls copy mode five lines and sends the pane no bytes; on the build
before, it sent bytes and copy mode did not move. **Left:** Shift+PgUp
still scrolls puritty's own view of the pane (TB2), and a paste over a
pane in copy mode is not looked at here.


## TM108 · Control mode only when this tab started tmux -CC (2026-11-22)

The code review's TA3 (high) and TA15: control mode began on `ESC P 1000 p`
anywhere in the terminal's output, and from then the stream was believed.
A file shown with `cat`, or a remote service's output, could play tmux:
its `list-keys` answer became the bindings puritty follows, and on a tmux
without `send-keys -K` (TM50) a bound key wrote the binding's text to the
pty as a line, which the shell would run. In a pane, the same bytes made
puritty press Enter there (TM19). Gilbert's decision (2026-11-22): enter at
once only when this tab started it, and otherwise ask.

- **Expected**: `Tmux.Control`'s reader enters at once only when the entry
  is expected (`Control.expect`), and an expectation is used up by one
  entry. It is set when the tab's command starts `tmux -CC` (an ssh host's
  command, or puritty's own command line) and, outside control mode, on
  each Enter, from the line typed before it (`TmuxMode.typedOutside`):
  whether that line starts `tmux -CC` (`TmuxMode.startsTmux`: a word
  `tmux` or ending in `/tmux`, and after it a flag holding `CC`). Erasing
  keys (Backspace, Ctrl-U, Ctrl-C) are followed; any other control or
  escape sequence (an arrow, a recalled line) makes the line unknown, so
  a line recalled from history is asked about.
- **Asked**: an entry not expected gives `Asked`, and the bytes from it
  are held, whole, until `Control.answer`. The tab shows "Start tmux
  control mode?" (Enter or Start: start it; Esc or Show as text: the entry
  and the held bytes go to the terminal as output, and a later entry in
  them is asked again). Past 1 MiB held (TP3's bound), the bytes are the
  terminal's without an answer.
- **In a pane** (TA15): no key is sent; the note says an empty line
  detaches the inner client; and the nested reader is strict
  (`Control.strict`), so a line that is not a `%` line outside a reply
  ends it at once and is shown in the pane, where before it was dropped
  until an `ESC \` that a `cat`ed file never sends.

Tests: the tmux package's reader (five: asked and held, yes, no, an
expectation used up, the 1 MiB bound) and the app's `TmuxMode` suite
(asked and refused, asked and started, typed lines, `startsTmux`, the
pane's case on each tmux). Before, the pane's case sent `send-keys -H 0a`
to the pane and showed nothing of the line after.


## TM109 · Keys typed behind a binding wait for it to settle (2026-11-23)

The code review's TA4: from tmux 3.4 a named key no binding takes goes
`send-keys -t %<active>` (TM50), by the pane puritty believes active,
while text goes `send-keys -K`, to the pane tmux has active; before 3.4
every byte goes by puritty's belief. A binding that moves the active pane
(`prefix o`, `%`, `n`, `c`) is known to have done so only when
`%window-pane-changed` or the window's answer is read, a round trip
later. Typed ahead, `prefix o` then `ls` Enter put `ls` in the new pane
and Enter in the old one (3.4 and later), or all of it in the old one
(before).

Now a key that runs a binding of tmux's outside a mode (`way.ran`, the
mode table empty) starts a settle (`State.settling`), and the keys typed
while it lasts are held in order (`heldKeys`), not routed:

- **From 3.4** (`AwaitingBlock`): until the binding's block (flags 0)
  comes. That block asks the window again, as before (TK12), and the
  keys wait for its answer (`AwaitingWindow`); where no window is asked
  (the binding entered copy mode or the tree), they go at the block.
- **Before 3.4** (`AwaitingWindow`): puritty sends the binding's command
  and asks the window after it, and the keys wait for that answer.
- **When it ends**, the window answered with no other window question
  behind it, the held keys are routed in order as if typed then
  (`sendHeld`); one that is a binding again holds those after it.
- **Bound**: 2 s on the key clock (`settleMost`). Past it, the next key
  sends those held, then itself, by what is known, as before. Nothing is
  sent while no key comes, so a tmux that never answers keeps the keys
  until one is typed.

A paste is not held: it goes to the active pane as before. The diagnosis
names how many keys are held.

Test: "keys typed after a binding that moves the active pane, before tmux
has answered, all go to the pane it made active", on each tmux: `prefix
o`, `l`, `s`, Enter typed unanswered, then tmux's pane 1 active. Before,
on 3.4, 3.6a and 3.8 Enter went `send-keys -t '%0'`, and on 2.7, 3.0 and
3.2a all three went to `%0`; now none goes to `%0`. The app's 526 tests
pass.


## TM110 · A pane that is gone is forgotten (2026-11-23)

The code review's TA8: a terminal was made for every pane of the session
and every `%output` id, and nothing took one out: `ids` and `panes`, and
`info`, `nested`, `scans` and the status line's per-pane values, only
grew. A closed pane kept its terminal and scrollback, a `switch-client`
kept the old session's, and each paint and read walked them all. TM103's
`forgetPane` cleared five maps, for a pane that closed in copy mode.

Now `forgetGone` takes every pane a list of the session's panes does not
name out of all of them at once: the terminal (moved out of the builder
in a loop, `keepPanes`, so the compiler still sees as many ids as
terminals, TM34), `info`, `nested`, `scans`, the status line's, and
`forgetPane`'s five. The list is `panesQuery`'s answer:

- **On attach and on `%session-changed`** (`ForPanes`), as before; a pane
  it does not name, the last session's, is forgotten.
- **When a pane may have gone** (`ForLiving`, the same question with no
  capture after it): on `%window-close`, on `%unlinked-window-close` of
  this session's, and on a `%layout-change` of the shown window that no
  longer places a pane the last one did (closed, or moved by
  `break-pane`, which the list then still names).

A pane is listed if it lives when tmux answers, and tmux writes a pane's
output and the answer in one stream in order, so a pane forgotten is one
that closed. The diagnosis names the terminals kept.

Test: "a pane that closes is forgotten, its terminal with it", on each
tmux: two panes, the second closed by its layout. With `ForPanes` and
`ForLiving` forgetting nothing (the old behaviour) the diagnosis said
`terminals kept: 2 (%0 %1)` after, on all six; now `1 (%0)`. The
finding's other half, one record per pane in place of the parallel maps,
is not done.


## TM111 · A version that is not one is estimated from what tmux takes (2026-11-23)

The code review's TB7: `versionOf` gives 0 for what is not a version and
the state keeps it, and about thirty tests read `version == 0 ||
version >= N` (0 as the newest, as before tmux has answered) while a
handful read `version >= N` alone (0 as the oldest). OpenBSD's base tmux
says `openbsd-7.6` for `#{version}`, so a whole session there was drawn
half as 3.8 and half as 3.6, and customize-mode's keys were asked by
`Caps` (`customizeAsk`) and read by version (`customizeGot`), two ways.

Now the version is never 0 once tmux has answered: `versionFrom` takes
the parsed version, or for one that does not parse, `estimated` from the
caps `list-commands` gave (asked first, so known by then): the oldest
recorded tmux that has all it says it takes.

| mark | version |
|---|---|
| `new-pane` | 3.8 |
| `list-keys -F` | 3.7 |
| `copy-mode -d` | 3.6 |
| `send-keys -K` | 3.4 |
| `display-popup` | 3.2 |
| `display-menu` | 3.0 |
| none of them | 2.7 |

The marks are each the first of the recorded `list-commands` (2.7, 3.0,
3.2a, 3.4, 3.6a, 3.8) to have it; a tmux between two (3.3a, 3.5a) is
taken as the older, which never asks for what it lacks. `customizeGot`
goes by `Caps.has "list-keys" "F"`, as `customizeAsk` does. Before tmux
answers, 0 is still the newest, as `Caps.assumed` is.

Test: "a version that is not one is taken as the oldest tmux with what
this one takes", on each tmux: its recorded `list-commands` and
`openbsd-7.6` give 3.8, 3.6, 3.4, 3.2, 3.0 and 2.7 in turn, as its own
version does; before, 0 on all six. The app's 538 tests pass.


## TM112 · `[tmux] start = "always"` (2026-11-23)

Gilbert, 2026-11-23: TM108's question needs a setting, and he will set it
to start without asking. `[tmux] start` is `"ask"` (the default, TM108)
or `"always"`, on the Window page, applied at once. With `"always"`,
`TmuxMode.setStart True` makes `readHere` mark the reader's entry as
expected before each read (`Control.expect True`), so every `ESC P 1000
p` enters control mode at once, a second after a first has ended too; a
question already up when the setting changes stays until answered. The
user guide (`docs/user/tmux.md`) says when puritty asks and how to turn
it off; it had not said so since TM108.

Test: "with [tmux] start = "always", control mode starts at once, never
asked, and again after it ends", on each tmux: the same commands as an
expected entry, and none asked; with the flag ignored (as before) it was
asked both times. The app's 548 tests pass.


## TM113 · A layout change sizes panes as they are drawn (2026-11-23)

The code review's TA11. TM53 said `fittedIn`, a pane's cell less its
title's row and, with `pane-scrollbars on`, its scrollbar's columns, was
"used for both their terminals' sizes and where they are drawn"; drawing
(`placedPanes`) and `refit` used it, but every `%layout-change` and every
window answer went through `applyLayout`, which fitted titles only, by
`fitted`, and with the border status of the layout before. Under tmux's
look with scrollbars, each split, resize or window change made every
pane's terminal a column wider than tmux's pane until an option change
called `refit`, and a full-width line wrapped a column late.

Now `applyLayout` sets the new layout and the active pane and calls
`refit`, so one function, `fittedIn`, sizes and places a pane; `fitted`
is gone.

Test: "with pane-scrollbars on, a layout change sizes each pane's
terminal to its cell less the scrollbar", on each tmux: three panes, the
third closed. Before, on 3.6a and 3.8 the two left were 39 and 40 wide
with scrollbars as without; now 38 and 39. On the older four, which have
no `pane-scrollbars`, the same as without.


## TM114 · The key tables read again after a command that changes them (2026-11-23)

The code review's TA12. puritty routes every key by its copy of tmux's
tables (TM24): which go straight to the pane, which bindings it runs
itself, which table the client is in. The tables and the prefixes were
read once, on attach, so after `prefix r` reloading a changed tmux.conf,
`:bind -n F5 …` or `:set -g prefix C-a`, a new root binding's key still
went to the pane by id, a key newly bound to `command-prompt` was sent to
tmux, and a changed prefix was not followed.

Now `changesKeys` says whether a command line may change them:
`bind-key`, `unbind-key`, `source-file`, a command that runs others
(`if-shell`, `run-shell -C`), or `set-option` of `prefix`, `prefix2` or
`repeat-time`, by name or alias. After such a command the user runs (the
command prompt, a typed line, a binding puritty runs itself),
`sendAsking` asks `list-keys` and the prefixes again (`keysQueries`); a
binding tmux runs (from 3.4, `send-keys -K`) sets `rereadKeys`, and its
block asks them; before 3.4 they are asked behind the binding's command.

Test: "a command that binds a key or sets the prefix has the key tables
read again", on each tmux: `bind -n F5 send-keys hi` and `set -g prefix
C-a` from the command prompt each ask both again, `display-message hi`
neither; before, none was asked. The fake tmux's recorded tables have no
binding that runs `source-file`, so the binding path is read, not run.


## TM115 · A window not shown has its panes sized too (2026-11-23)

The code review's TA13. A resize makes tmux send `%layout-change` for
every window of the session (TK10.10), and those of windows not shown
were dropped: their panes' output went on into terminals of the old
size, and a program there redrawing for the new size drew into the wrong
one, shown garbled when the window was shown, until it redrew again.

Now `sizeHidden` sizes the panes a hidden window's layout names
(`fittedIn`, `sizeAll`), making a terminal for one that has none yet, and
leaves the shown window's layout as it is.

Test: "a resize sizes the panes of windows not shown too", on each tmux:
a second window added, puritty's window made 100 by 31. Before, its pane
had no terminal after the resize (one made later by its output is made
80 by 24); now 100 by 30, as the shown pane.


## TM116 · A binding's commands each waited for, before 3.4 (2026-11-23)

The code review's TA6. Before tmux 3.4 puritty sends a binding's command
itself (TM72), as one line with ` ; ` between its commands
(`Command.bindingLine`), and waited for one reply; tmux answers each
command (TK10.1). The window asked right after the binding was answered
by the second command's block and its own reply came when nothing waited
for it, and every question asked during the burst was answered by the
wrong block until the queue emptied. `source-file` in a binding had no
fence either.

Now `sentBinding` waits for a reply for each of the line's commands, on
the line's one number (a failing one ends the line, TK10), and sends a
fence after a line that runs commands of its own (`runsCommands`), as a
typed line has.

Test: "a binding of two commands sent by puritty (before 3.4) waits for
both replies", on each tmux, with `prefix z` bound to `display-message
one \; display-message two` (the fake tmux takes bindings a test adds,
`extraKeys`). Before, on 2.7, 3.0 and 3.2a, one reply came that no
question waited for; now none. From 3.4 tmux runs the binding, as before.


## TM117 · Shift+PgUp in copy mode is copy mode's (2026-11-23)

The code review's TB2, its second half (TM107 made the wheel copy mode's
own scroll). Shift+PgUp, PgDn, Home and End scrolled puritty's view of
the active pane whatever its mode. In copy mode the view is tmux's
(`copyLine` sets it from tmux's answer) and the copy cursor, the
`[N/M]` mark and the selection are drawn from tmux's state, so after
Shift+PgUp the text moved and they stayed, the highlight over the wrong
text, until the next answer snapped the view back.

Now `scrollKey` leaves a pane in copy mode alone and the key goes on to
tmux as any other key, for copy mode's table to take or not.

Test: "Shift+PgUp over a pane in copy mode is not puritty's scroll", on
each tmux: in copy mode the key is not used for puritty's scroll
(before, it was); outside, it is, as before.


## TM118 · Text from tmux is drawn inert (2026-11-23)

The code review's TB6. The canvas is a `Vt.Term`, and what puritty draws
of tmux's (the status line's parts, window texts, tree and list rows,
menu items, messages, prompt labels) went in by `drawText` as tmux sent
it. tmux escapes control characters in some values but not in
`%subscription-changed` values, nor, before 3.4, in what `list-*` and
`display-message` print, so `status-left '#{b:pane_current_path}'` over
a directory whose name held `ESC ( 0` or `ESC [ ? 1049 h` ran it in the
canvas: a charset, insert mode or the alternate screen set, and the
window drawn wrongly until control mode ended.

Now `drawText`, the canvas's one way in for text, writes each control
character (C0, DEL, C1) as a space (`inert`), one for one so that widths
hold, as `shownLine` does for the views.

Test: "text from tmux drawn in the window has its control characters as
spaces", on each tmux: `status-left` set to `L ESC(0 qq ESC(B` under
tmux's look. Before, the status line showed `L──`, DEC's line drawing
chosen; now `L (0qq (B`.


## TM119 · A capture asks for as much history as the terminal keeps (2026-11-23)

The code review's TA10. `recapture` asked `capture-pane -p -e -J -S - -E
-`: the pane's whole history, on attach and again after every `%pause`,
into a terminal whose scrollback budget is 1,000 rows
(`Vt.scrollbackBytesFor`). With `history-limit 50000`, an attach moved
fifty times what was kept. After a `%pause`, which means puritty is
already five seconds behind on that pane, it asked for all of it again
on the same slow link.

Now `TmuxMode.historyRows` (1000) is both the terminal's budget and what
a capture asks for: `-S -1000`. `Command.capture` takes the number of
history lines. Making the budget the user's own scrollback setting, as
TM53 says it is, is left. It is a change to every pane's terminal, not to
what is asked.

A history capture fed whole is also deep work for node: on the old
question, the test below with 1,500 lines of history overflowed node's
stack in `Vt.Parse` (geng-lang's open item for top-level tail-call
groups, from VPN1), and even 1,100 did with the new one. The shipped
build is native and is not affected. The test uses 300 lines.

Tested: TmuxTests "a pane is captured with as much history as its
terminal keeps", on all six versions. Before, both captures asked `-S -
-E -`; now `-S -1000 -E -`. `tmux-questions.txt` names the new questions,
and `record-tmux.py` recorded them again from tmux 3.8 (devbox), and
3.6a, 3.4, 3.2a, 3.0 and 2.7 built by `tmux-versions/releases.sh` on
gmktec7. `RealTmux.geng` changed only in the 13 questions' text. The
answers are the same, the pane's 200 lines all being within 1,000.

`releases.sh` also rewrote `corpus/tmux/VERSION` for the five versions it
built: much shorter `answers.txt`, and `variables.txt` deleted because
`variables.py` wants the 2.8 tarball. Those files were restored. The
binaries were all that was needed.


## TM120 · A reply is held to 64 MiB (2026-11-23)

The rest of the code review's TP3. The first part (2026-11-22) bounded a
line not yet ended, and the lines in doubt, at 1 MiB (`Control.heldMost`):
past it control mode is left as `ESC \` leaves it, and the bytes are the
terminal's. A reply's lines were not bounded. After `ESC P 1000 p` and
`%begin`, any program's output, or a server that is not tmux, could send
lines that never reach `%end`, and every one was kept.

Now `Block` counts its bytes, and past `Control.replyMost`, 64 MiB, the
reply is dropped the same way: `Exited`, then the reply's lines (each
with its newline), the lines in doubt and the held line, as `Outside`.
The largest replies puritty asks for are a paste buffer (`show-buffer`)
and a capture, now at most 1000 rows of history (TM119), so 64 MiB is
far past anything tmux sends it.

Still as it was: a line not yet ended is copied whole on each read until
it ends or reaches 1 MiB. That costs at most about 8 MB of copying per
line in 64 KiB reads, and is bounded.

Tested: the tmux package's Control suite, "a reply that does not end is
held to 64 MiB": 65 lines of 1 MiB after `%begin`. Before, all were held,
control mode on; now control mode is left at the 65th, and 65 MiB is the
terminal's. 146 of 146.


## TM121 · A popup's title is expanded once (2026-11-24)

The code review's TB4. On 3.8 a popup is a floating pane, and its `-T`
title became the pane's `pane-border-format` (TM82), set with `set-option
-p -F`. `-F` expands the format once and stores the result. tmux then
expands the stored option again each time it draws the border, and again
for puritty's own subscription, `#{T:pane-border-format}`. Whatever text
the title named was then expanded as a format. A directory named
`#(...)` under `-T '#{pane_current_path}'` had tmux run the command on
the tmux host, and a name with a `#` in it was drawn wrongly even with no
one trying. (The review's example, `#{pane_title}`, does not carry it on
3.8: tmux turns a `#` in a title a program sets into `_`.)

Now the title is set with `Command.setPaneFormatUnexpanded`, `set-option
-p NAME FORMAT` without `-F`. The format is kept as given and expanded
once, each time tmux draws it. Like `-F`, it applies to the new pane,
the current one for the commands after `new-pane` on the line.

One difference from tmux's own popup is kept: `display-popup -T` expands
the title once when the popup opens, while a pane's border format is
expanded at each draw, so the title follows what it names (the pane's
title, its directory).

Tested: TmuxTests "a popup's -T title is set as a format tmux expands
once", `display-popup -T '#{pane_title}' -E true` on each version. On
3.8, before: `set-option -p -F pane-border-format '#{pane_title}'`; now
`set-option -p pane-border-format '#{pane_title}'`. Before 3.8 no floating
pane is made, as before.

Measured on tmux 3.8 (devbox's): a pane in a directory named
`a#{session_name}b`, its `pane-border-format` set to
`#{b:pane_current_path}` each way, then `display -p
'#{T:pane-border-format}'`, as puritty's subscription asks. With `-F`,
`a0b`: the name expanded again. Without it, `a#{session_name}b`.


## TM122 · customize-mode's filter is asked with list-panes (2026-11-24)

The code review's TB5. The filter (`f`) is one format over every row
(`Customize.filterFormat`: each row's values written in, `#{?FILTER,1,0}`
a row), several hundred rows long. It went to tmux through `display-message
-p`, which gives its whole format to strftime first, into a buffer of
8192 bytes, and answers the empty string when it does not fit. Any `%` in
a value written in (`status-right`'s `%H:%M`, the default bindings' `%%`)
made a filter that names `#{option_value}` or `#{key_command}` come back
empty: "no matches", and every row shown. A `%` of the filter's own was
changed by strftime before it was compared.

Measured on tmux 3.8 with a format of that shape, 300 rows and one `%H`,
10,523 bytes: `display-message -p` answered the empty string, and so did
the same with every `%` doubled. Doubling does not help, since the
strftime buffer is the limit.

Now `Customize.filterQuery` asks `list-panes -t PANE -F
'#{?#{==:#{pane_id},PANE},=ROWS,}'`. `list-panes -F` expands its format
with no strftime. Every pane of the window gets a line, but only this
pane's takes the branch with the rows, and tmux expands only the branch
it takes. `Customize.filterAnswers` reads the line that starts with `=`.
Measured the same way: this pane's line held all 301 answers (`=` then
301 `1`s, the `%H` row compared as written), and the window's other pane
gave an empty line.

Tested: the tmux package's Customize suite, "the filter is asked with
list-panes, for this pane only, and its line read back". 147 of 147.
FakeTmux has no customize-mode, so the app's tests do not run the
filter.


## TM123 · A reply closes only on its own %end (2026-11-24)

The rest of the code review's TP2 that can be closed in the reader. tmux
writes a value a pane's program chose (`#{pane_current_path}`,
`#{pane_current_command}`, a window's name) raw in a reply, newlines and
all. Measured on tmux 3.8: in a directory named `x`, newline, `%end 1 1
1`, newline, `y`, a control client's `display -p
'#{pane_current_path}'` reply holds the line `%end 1 1 1`. `Control.line`
closed a reply on any `%end` or `%error` with its number. A pane's
program that guessed the number closed the reply early, and the lines
after it were read as notifications (`%output` for another pane,
`%exit`).

tmux has no way to escape that newline: `#{q:}` keeps it on every 3.x
here, a `#{s/…/…/}` pattern cannot hold `[[:cntrl:]]` (its colon ends
the modifier) and reads `\n` as `n`, and 2.7 has no `s/`. So the reader
holds the guard to more. tmux's `%end` and `%error` repeat their
`%begin`'s time, number and flags. In `corpus/tmux/` every one of them,
in all six versions' `lines.txt`, matches a `%begin` exactly. `Block` now
keeps `%begin`'s time and flags, and a guard closes it only when all
three match. To close a reply early, a folder's name must now name the
second at which puritty asked, which its program cannot see.

Left: a value's newline still adds lines inside the reply. A row puritty
reads from a reply (a tree mode's `P` row) can be forged that way, and
shows in that list. That needs the reply's rows held to what was asked,
query by query.

Tested: the tmux package's Control suite, "a reply is closed only by an
%end that repeats its %begin's time, number and flags". Before, the
reply closed at the forged `%end 1 5 1` and `y` became a stray line; now
the reply holds all three lines. 148 of 148.


## TM124 · An attach asks for its panes once (2026-11-24)

The code review's TA9. tmux writes `%session-changed $0 0` right after
the attach command's reply (TM3; a tmux 3.8 control client shows it
there). `attachQueries` runs on that reply and asks for the window, the
tabs, the panes and their modes. The `%session-changed` handler then
asked the same four again, and each `ForPanes` answer sends a capture of
every pane: every pane was captured, sent and parsed twice on each
attach, and its terminal built twice. `State` held no session, so it
could not tell that notification from a `switch-client`.

Now `State.sessionId` keeps the session, -1 until `%session-changed`
says which. One for the same session (or the first), while a panes
question is still waiting (`isPanesAsk`), only records it. Another
session's still asks all four, as TM102 has it. FakeTmux's start now
writes the `%session-changed` that tmux writes, which its attach lacked,
so its tests attach as tmux's clients do.

Tested: TmuxTests "an attach asks for its panes once", on each version.
With the start tmux writes and the old handler: `list-panes -s -F 'P
#{pane_id}'` asked twice and four captures of the one pane; now once and
two (the saved screen's and the history's). The rest of the suite is
unchanged: 605 of 605.

## TM125 · A frame made once: tmux's colors, its bar, a preview line's start (2026-11-24)

The code review's TB10, in part. `paint` runs at every frame under
control mode, and some of its work was done more than once a frame, or
over more than is drawn:

- **The colors** (`colorsOf`, twelve styles parsed from tmux's options)
  were made at each use: once a pane for the mode and number overlays,
  for each search match drawn (`searchMarks`), and for the message and
  prompt. Now `paint` makes them once and passes them down.
- **tmux's bar** (`tmuxBar`) was made twice a frame in tmux's look: once
  for the tab hits (`tabsOf`) and once for its pieces. Now once, both
  taken from it.
- **A preview line** in choose-buffer's box (`drawListing`) was sanitised
  whole (`shownLine`, a character array built over the whole line) and
  then cut to the box; a buffer whose first line is a copied minified file
  walked megabytes a frame. The tree's preview did the same twice a piece.
  Now each takes only the line's start that can fill the box
  (`aboutCells`: 4 characters a cell and 64 more, since a tab is at most
  eight cells and a character is no cell only when it is a combining
  mark) before sanitising it.

**Measured** for the preview only (app suite, new, tmux 3.8's fake):
choose-buffer opened over a buffer whose first line is 1,000,000
characters, thirty frames painted: the box shows its start and no row is
wider than the window; the test took 3,361 ms on node before and 109 ms
now. The colors and the bar were changed by reading, not measured.

**Not done here**: the tree's rows (`treeRows`, made twice a frame, each
sorting and filtering every session's windows and panes) and
customize-mode's rows (every option, key and variable made to show forty)
would be kept in the state and made again when what they show changes; that
is a change to the state's shape, left for when the code is restructured.

## TM126 · `list-keys` read one way, and an escaped reply's text kept (2026-11-26)

The code review's TP6 and TP8.

**TP6.** `Bindings.bindingOf`, which follows tmux's key tables, split a
`list-keys` line on spaces, dropped the empty words to get past the
columns' padding, and joined the command again: `send-keys "a  b"` was
kept as `send-keys "a b"`, which puritty itself sends on a tmux before
3.4, and a held prompt's padded text lost its spaces. It also took a key
as written, so one `list-keys` prints in quotes (`'"'`) was kept quoted
and never matched. `Customize.bindLine` already read the line by
position. Both now use `Customize.listedBinding`: the flags, the table
and the key (unquoted) by position, and the command's text as printed,
its spaces and its ` \; ` kept; `bindLine` shows ` \; ` as ` ; `, as
before.

**TP8.** `Control.unescape` dropped the text before a backslash not
followed by three octal digits: `ab\9c` gave `\9c`. tmux writes a
backslash as `\134`, so only a stream not tmux's own met it. The search
moves on and the text is kept.

**Tested** (tmux suite, 150): a binding with two spaces in a quoted
argument, padding inside another and a separator, and a key printed in
quotes; the old reader gave `send-keys "a b" \; display-message " x "`
and no binding for the quoted key. `unescape "ab\9c and \x\012"`; the
old code gave `\x` and the line end. The suite's expected count was 145
in `units.py` while the suite held 148 since 2026-11-24's TM123 (TP2),
TP3's reply bound and the customize filter: the `tmux` units gate had
been failing since then, unrun. It is 150 now.

## TM127 · A layout's nesting bounded, and a split's box clamped (2026-11-26)

The code review's TP10. Both of `Layout`'s readers go down a level for
each `{` or `[` on the stack (the old form's `oldCell`, `oldRest` and
`children`; the JSON's `Decode.lazy`, and the JSON parser before it),
and a layout comes from whatever speaks control mode: `ESC P 1000 p`
printed in a pane, then a `%layout-change` nested deep. `Layout.parse`
now counts the brackets' depth in one pass first and refuses a layout
past 512 (`mostDepth`: 512 levels of the old form, 256 of the JSON),
far past any window: each level is two panes or more. A split's box is
clamped as a pane's was (`bounded`, 0 to 16384); it was any number.

**Measured** (the tmux suite, a split of one child 100,000 deep): with
the old code the node run died, `RangeError: Maximum call stack size
exceeded` in `oldRest`, `oldCell` and `children`; the native Linux and
Windows runs read it without a crash, and kept a split 99999 cells wide.
Now each refuses both forms 100,000 deep, reads the old form 500 deep
and the JSON 200 deep, and clamps the split to 16384 (151).

## TM128 · A notification inside a reply: not seen (2026-11-26)

The code review's TP9 says a notification that comes with a reply open
is kept as a reply line, and asked for a measurement first: a binding's
`run-shell 'sleep 5'` sent by puritty, a pane printing meanwhile.
Measured (`tmux -C` attached, a pane printing a line every 0.3 s; each
line timed as it came), tmux 3.4 (Ubuntu's) and 3.8 (devbox's):

| asked | 3.4 | 3.8 |
|---|---|---|
| `run-shell 'echo a; sleep 1.5; echo b'` | `%begin` and `%end` at once; the output went to the pane's view mode (`%pane-mode-changed`) | `%begin` and `%end` at once; `a` and `b` bare 1.5 s later, after the `%end` (TM5.2) |
| `wait-for` a channel signalled 1.5 s later | `%begin` and `%end` at once | the same |

Every `%output` line, twenty in each, came outside any reply, at its
0.3 s. No command kept a reply open while a pane printed, so nothing was
held in a reply, and `Control` is left as it is: reading a reply's lines
of a notification's shape as notifications would take a reply's own
lines that begin so (a `display-message` of a pane's text) for them.
Not measured: tmux before 3.4. TP9 checked, left.

## TM129 · A paste's `;` on tmux 2.x (2026-11-26)

The code review's TP7. A paste goes to tmux as `set-buffer` lines of
1024 bytes each (TM64), each piece one double-quoted word (TM94). tmux
2.x's `cmd_list_parse` reads a word whose text ends in `;` as the end of
a command and drops the `;`, unless a backslash comes before it, when
the two are a `;`; `sendBytesPlain` already sends a `;` as `\;` for it,
but `pasteBytes`, used on every tmux, did not. On 2.7 to 2.9a a paste of
`select 1;` reached the program as `select 1`, a piece ending at a `;`
lost it, and a paste ending `\;` lost its backslash.

`Command.pasteBytes` now takes whether this tmux reads commands as 2.x
does (the app passes no `send-keys -H`, as for `sendBytesPlain`), and on
one a piece ending in `;` ends `\;` inside its quotes: 2.x's parser
reads `\;`, and `cmd_list_parse` a `;`. 3.0's parser does not split a
quoted word, so 3.x is sent what it was.

**Tested** through the model of 2.7's parser (`Tmux27`, TK9), which now
also runs `set-buffer` and says what the buffer holds: on 2.x,
`select 1;`, `a\;`, 1023 bytes then `;y` (a `;` at the first piece's
end) and `a;b` all arrive whole; with 3.x's quoting the model gives
`select 1`, `a;` and the 1023 bytes then `y` (152). Not run against a
real tmux 2.x.

## TM130 · A word with a line end stays on its line (2026-11-26)

The code review's TP12. Control mode is a command a line, and
`Command.quote`, which every value puritty passes to tmux goes through,
single-quoted it and escaped only `'`: a line end in a value ended the
line inside the quote, and tmux ran the rest as a command of its own. No
caller passes one today, but values come from prompt answers, the
pane's screen (`@puritty_mouse_word`), buffer and client names and the
clipboard. Now text holding LF, CR or NUL is written double-quoted, as
`quoteBytes` writes a paste (TM94): `\n`, `\r`, `\t`, `\e`, octal for
the rest, `"`, `\`, `$` and `~` escaped; other text is single-quoted as
before. The option names `globalValue`, `setPaneOption`, `setPaneFormat`
and `setPaneFormatUnexpanded` took bare go through `quoteName`: bare when
the name is only letters, digits, `-`, `_` and `@`, as every name
puritty passes is, and quoted otherwise.

The first version double-quoted any control character and quoted every
name. The app suite then failed 84 of 622 on all three targets: the list
formats use a tab as their field separator, so every query's text
changed, and TM69's recorded questions and the scenarios, which match a
command by its text, no longer matched. A tab or an Escape inside single
quotes is kept by tmux as it is, so only what ends or cuts the line
switches the quoting, and the commands puritty sends today are the same
bytes as before.

**Measured**, tmux 3.4 and 3.8 under `tmux -C`: `set-option -g @tp12
"a\nkill-server"`, what `quote` now writes, stores the two lines as the
option's value (`show-options -gv` gives `a` and `kill-server`), and the
server is still there. **Tested** (tmux suite, 153): a line end; a tab,
a quote, `$`, Escape and CR together; a tab and Escape alone, still
single-quoted; a `'`; a pane option whose value has CR LF; a
`show-options` name holding a line end. The old `quote` wrote the line
ends raw inside single quotes and the name bare (152 of 153).

## TM131 · A color's number held to tmux's range, and its digit names (2026-11-26)

The code review's TP15. `Style.color` took `colourN` and `colorN` for any
number `String.toInt` read: `colour999` was drawn as `38;5;999`,
`colour-5` as `38;5;-5`, and `isColor`, which customize mode asks, said
yes to both. tmux's `colour_fromstring` (read in the 2.7 and 3.6a
sources) takes N through `strtonum(…, 0, 255)`, so neither is a color
there. It also takes `0` to `7` and `90` to `97` as the eight colors and
their bright forms (`fg=1`, `bg=92`), which puritty dropped. Now N is
held to 0..255 and the digit names are taken, compared before the
`theme` prefix is dropped, as tmux compares them with `strcmp`.

**Tested** (tmux suite, 154): `colour0` and `color255` are colors,
`colour256`, `colour-5` and `colour999` are not, `7` and `97` are, `8`
and `98` are not, and `fg=1 bg=92` draws as `fg=red bg=brightgreen`.
The old `color` took all three numbers out of range, none of the digit
names, and drew `fg=1 bg=92` as a plain reset (153 of 154).

## TM132 · Theme names in expanded text only inside `#[…]` (2026-11-26)

The code review's TP14. `Style.themed` (TM65) writes tmux 3.8's theme
names as the client theme's colors by replacing the words in the whole
string. That is right for a style option's value, which is all style,
and wrong for text a format expanded, which holds window names, pane
titles and commands besides its `#[…]`: a window named `themeblack` was
shown in the status line and the tree as `gray5`. `Style.themedText`
replaces only inside each `#[…]`, and leaves a `#[` with no `]` as it
is. The status line's left, right, separator, window texts, pane titles
and extra lines, the tree's rows and the tree's preview lines take it;
the styles and the colour options keep `themed`.

**Tested** (tmux suite, 155): in the dark theme
`#[fg=themelightgrey]themeblack: use themered here#[fg=themegreen]y`
gives `#[fg=gray70]themeblack: use themered here#[fg=yellowgreen]y`;
text with no `#[` and an unclosed `#[fg=themered` are unchanged. The
same three through the old `themed` gave `gray5: use indianred here`,
`plain yellowgreen` and `#[fg=indianred` (154 of 155).

## TM133 · tmux's escapes read as tmux reads them (2026-11-26)

The code review's TP11. `Syntax.word`, which reads `list-keys` and
`show-options` lines (customize mode's values and bindings, and `fill`'s
templates), took the character after a `\` as itself. That is right for
`\\`, `\"`, `\$` and `\;`, and wrong for the C-style escapes tmux prints a
control character with: `"a\tb"` read as `atb`, and customize mode showed
that and wrote it back. Now `Syntax.escapeOf` decodes them as tmux 3's
`yylex_token_escape` does (read in the 3.6a source): `\a \b \e \f \n \r
\s \t \v`, three octal digits whose first is 0 to 3, `\u` with four hex
digits and `\U` with eight; anything else is itself. As in tmux, this
holds outside single quotes, unquoted words too. Where tmux refuses a
malformed octal or `\u`, the characters are taken as they are; an octal
byte from 0x80 up is taken as the character with that code, not as a raw
byte.

What is written back can say them: since TM130, `Command.quote`
double-quotes a line end, and leaves a tab, an Escape or a BEL inside
single quotes.

**Measured**, tmux 3.4 and 3.8 under `tmux -C`: `set-option -g @tp11
'a<TAB>b<ESC>c<BEL>d'`, with the characters raw inside single quotes, is
stored whole (3.8's `show-options -gv` gives the raw bytes), and
`show-options -g @tp11` prints `@tp11 a\tb\033c\ad`, with escapes and no
quotes, on both. **Tested** (tmux suite, 157): that line reads as
`a<TAB>b<ESC>c<BEL>d`; a double-quoted word with `\t \e \n \s`, octal
`\101`, `é` and `\U0001F600`; an unquoted `x\ty`; `'a\tb'` kept as
it is in single quotes; `\\ \" \$`; and `\9`, a short `\u00zz` and
`\400`, which are not escapes, taken as their characters. The old `word`
read the double-quoted one as `atbens101u00e9U0001F600` (155 of 156).

## TM134 · An undoubled ESC in a passthrough envelope is dropped (2026-11-26)

The code review's TP17. Inside tmux's passthrough envelope (`ESC P
tmux; … ESC \`) a program doubles each ESC. `Passthrough.split` kept an
ESC that was not doubled, with a comment saying tmux passes it so; that
had not been measured. tmux's `dcs_escape` state (3.6a's `input.c`)
drops the ESC and keeps the byte after it, `ESC ESC` giving one ESC and
`ESC \` ending the envelope. Now `split` does the same.

**Measured**, tmux 3.4 and 3.8 with `allow-passthrough on`, a pane
printing `ESC P tmux; QQ1 ESC X QQ2 ESC ESC QQ3 ESC \` under `script`:
both write `QQ1 X QQ2 ESC QQ3` to the outer terminal. **Tested** (tmux
suite, 158): those bytes give the one inside part `QQ1XQQ2 ESC QQ3`,
whole and cut between two reads at every byte; the old `split` kept the
ESC before `X` (157 of 158).

## TM135 · One answer to whether `send-keys -K` is there (2026-11-26)

The code review's TP19. `Bindings.prefixesOf` also worked out from the
version number whether the server has `send-keys -K` (`hasSendKeysK`,
with `leadingDigits`), and the app dropped that answer: it sets
`byTable` from `Caps.has "send-keys" "K"`, read from the server's own
usage (TM72). A second, different answer to a question `Caps` answers
(a patched or `next-` build would differ) is gone, with its test.
`indexOf` and `byteAt`, the same twenty lines in `Tmux.Control` and
`Tmux.Passthrough`, are now one copy in `Tmux.ByteSearch`, which the
package does not expose. Tmux suite 157; the checks hold as before.

## TM136 · The tmux package's test gaps (2026-11-26)

The code review's TP20 listed cases the tmux suite lacked. The fixes
since have added most of them: text before a bare backslash in
`unescape` (TP8), a reply line that starts with `ESC \` (TP2), a line
that never ends (TP3), a layout nested past 512 (TP10), a 2.x paste
piece ending in `;` (TP7), two spaces in a quoted argument of a binding
(TP6), and a word not a command's name (TP5). Three more now: a reply
line of 300,000 bytes fed in 300 reads of 1,000 is read as the one line;
a paste piece after the first that begins with `~` has it escaped; and a
prompt command's name inside a quoted argument (`display-message
"command-prompt"`, a `send-keys` string, an option's value) is not held.
Each passed when written; they hold what was already so. Tmux suite 160.

## TM137 · A paste's quoting measured, left as it is (2026-11-26)

The code review's TP16 reckoned that `quoteFrom`, which appends to a
String a byte at a time and slices for every byte, would cost some
500 MB of copying for a 1 MB paste. **Measured** (scratch bench, the
core's passes, gmktec7): `Command.pasteBytes` over 1 MiB of shell-like
text (quotes, `$`, `~`, a tab, a line end, Korean and accented UTF-8;
1,132,122 characters of commands) takes 19 to 23 ms native (three
runs) and 106 to 127 ms on node (two programs of three runs). A paste is
one act of the user's, so the code is left as it is: a saving of a
tenth of a second on node, for a rare act, does not buy a rewrite.

## TM138 · A border's four colors made once a frame; the options table measured, left (2026-11-26)

The code review's TP18. `Borders.cells`, which draws tmux's pane
borders in tmux's look every frame, ran `Style.apply` and `Style.sgr`
over the border styles for each border cell, though a cell can take only
four colors: the active pane's border or another's, marked or not. They
are now made once a call. `Customize.table`, which builds the option
table from its text on each call (up to three times a Tab in the
command prompt's completion), is left as it is.

**Measured** (scratch bench as TM137, gmktec7), a hundred calls each:
`Borders.cells` for a 2×2 window of 200×60, 19 ms native and 65 to 86 ms
on node before, 6 to 7 ms native and 18 to 34 ms on node after, the same
25,900 characters of cells. `Customize.table` 68 to 71 ms native and 230
to 261 ms on node, so 0.7 ms and 2.5 ms a table: under 8 ms for a Tab on
node, which does not buy keeping the table in the state.

## TM139 · A nested `tmux -CC` found though tmux cut its entry; ESC looked at by its next byte (2026-11-26)

The code review's TP13. Inside a pane, `Control.startsControl` looked for
a nested client's `ESC P 1000 p` in each `%output` on its own, so an
entry tmux cut between two `%output` lines (tmux cuts a pane's output
anywhere) was missed: the pane's terminal took `ESC P 10…` as the start
of a DCS, and the nested client's control lines went to it. Now
`Control.carryEntry` holds the start of the entry an output ends with,
up to six bytes from an ESC, and the app (`TmuxMode.outputOutside`)
joins it to the pane's next output before looking, as `feed`'s own hold
does outside tmux. The hold is kept by pane (`entryHeld`) and dropped
with the pane.

Besides, for each ESC `outside` and `startsFrom` sliced seven bytes and
compared them with the entry; they now look at the byte after the ESC
first and slice only for `P`.

**Tested**: the tmux suite (161) on `carryEntry` (a partial entry held,
then made whole; `ESC [`, a lone ESC, `ESC P x`, a part still short),
and the app suite (628, the test run for six tmux versions): `before
ESC P 10` then `00p` in two `%output`
lines shows the text and says a nested `tmux -CC` is not shown. The old
code did not find it (0 of 6). **Measured** (scratch bench as TM137):
`Control.feed` outside control mode over 520,000 bytes of colored
output, an ESC every 7 to 13 bytes, in 32 KiB reads: 1 to 2 ms native
and 5 to 12 ms on node before, 0 to 1 ms and 2 to 7 ms after.

## TM140 · choose-buffer's and choose-client's rows in each tmux's words (2026-11-26)

The code review's TB8. The lists puritty draws for `choose-buffer` and
`choose-client` (TM55) asked their rows' text with 3.2's formats,
`#{t/p:buffer_created}: #{buffer_sample}` and `#{t/p:client_activity}:
session #{session_name}`, on every tmux; `t/p:` is from 3.2 (TV10), and
before it is empty, so on RHEL 8's 2.7 every row read `buffer0: : text`.
`listQuery` now takes the version and asks, before 3.2, the formats
those releases' lists use (`WINDOW_BUFFER_DEFAULT_FORMAT` and
`WINDOW_CLIENT_DEFAULT_FORMAT`, read in 2.7's and 3.0's sources):
`#{buffer_size} bytes (#{t:buffer_created})` and `session
#{session_name} (#{client_width}x#{client_height}, #{t:client_activity})`;
an unknown version is taken as new, as `treeQueries` takes it.

**Tested** (the app suite, 637): the command asked on 2.7, 3.0 and 3.1
has the older words and no `t/p:`, and on 3.2 and 3.8 the newer. The format check (TK8) lists `client_height`, newly asked, as every
dumped tmux has it.

## TM141 · A pane gone in copy mode is forgotten on every tmux (2026-11-26)

The code review's TA17. TM103 forgets a pane that closed in copy mode
when the question about its copy mode comes back with every field empty,
which is how tmux from 3.2 answers about a pane that is gone. Before 3.2
the question is an `%error` (TK10.1), which read as no line at all: the
pane was not forgotten, the question stayed asked, and copy mode's
state, its modes and its view stayed kept for it. Now an `%error`
answer forgets it too.

**Tested** (the app suite, 643: the test on each of the six tmux
versions): copy mode in pane 0, output that asks about it, and the
question answered `%error`: the pane is forgotten
(`TmuxMode.copyKept`). Without the change it was kept.

## TM142 · A clock not on the screen does not wake the loop (2026-11-26)

The code review's TB13. A pane in clock mode is drawn again as the
minute turns (TM32), which `dueAt` asked of every pane whose mode was
ever `clock-mode`, shown or not; and tmux sends no `%pane-mode-changed`
for a pane that is gone, so a clock in a pane killed from another, or in
a window not shown, woke the loop every minute (every second with
`clock-mode-style 24-with-seconds`) and drew everything again. The maps
kept by pane are already pruned when a pane leaves the layout shown
(TM110's `forgetGone`); `clockAt`, split out of `dueAt`, now looks only
at the panes of the window shown.

**Tested** (the app suite, 649: the test on each of the six tmux
versions): pane 0 in clock mode, its time of day answered as tmux
answers it; shown, the clock is due; the other window shown, none is.
Before, the hidden clock was due in 60,000 ms.

## TM143 · Nothing written after tmux ends control mode (2026-11-26)

The code review's TA14. TM92 stops writing once the user's own detach
has gone, since tmux reads nothing more and what was written would be
typed into the shell control mode leaves. When tmux ended the client
otherwise ("too far behind", a detach or a kill from elsewhere), what an
earlier event of the same read had asked (copy mode's question for
output in copy mode, a window's query, a status poll) was still
written. Now `%exit` marks the client as ending and drops what the read
had asked so far, so nothing goes between it and tmux's `ESC \`, in the
same read or the next; and the end of control mode drops it too.

**Tested** (the app suite, 655: the test on each of the six tmux
versions): copy mode in pane 0, then one read holding output for that
pane and `%exit too far behind`: nothing is held to write, and the
client is ending. Before, copy mode's question was held to be written.

## TM144 · A changed look tells tmux its size again (2026-11-26)

The code review's TA20. The rows of the window that are not tmux's
panes are tmux's status lines in tmux's look (`status` off, or 2 to 5)
and the tab bar's one in puritty's (TM54). A settings reload that
switched the look placed the bar again but told tmux nothing, so tmux's
window stayed a row or more taller or shorter than the room puritty drew
it in until the next resize. Now the reload, when the look changed,
sends the size as a resize does (`Main.relooked`, `TmuxMode.resized`).

**Tested**: nothing fails on the code before; the reload is `Main`'s,
which the unit suites do not reach, and the reload gate has no tmux case.
The app builds and its suites pass.

## TM145 · What a read or the pointer stamps is stamped with now (2026-11-26)

The code review's TB12. TmuxMode keeps the loop's time (`clock`), and it
was set only by a key and by a tick. On the other paths what was stamped
took the last tick's time, 0 before the first: the time of day a clock
asks for (TM32) was stamped so, and the clock showed a wrong time for the
session; the panes' numbers chosen from a menu with the mouse minutes
after the last key closed at the first tick; and before 3.2 the next
status poll could be dated far in the clock's past. Now Main gives the
time before a read, a pointer's event and a drag
(`TmuxMode.clockedAt`), as it has it at each.

**Tested**: nothing fails on the code before; the tmux tests feed reads
without the loop's time, and setting it in them would move every timed
test. The app builds and its suites pass.

## TM146 · A mode puritty draws closes with its pane (2026-11-26)

The code review's TB14, in part. The tree, a list, customize mode, a
menu and the panes' numbers are puritty's own, which tmux does not know
of, and were closed only by a key. When their pane left the layout
shown (killed from the tree itself, or another window shown by another
client) nothing was drawn but every key still went to them; zoomed, the
tree stayed over the other window. `applyLayout` now closes any of them
whose pane is not in the new layout.

Left: the lists are not asked again on `%sessions-changed`,
`%window-add` or `%paste-buffer-changed`, so a row can name a target
that is gone until the list is moved in.

**Tested** (the app suite, 661: the test on each of the six tmux
versions): the tree opened with `prefix s`, then the other window shown
by another client: the tree is gone. Before, it was still drawn.

## TM147 · No new status poll while the last is unanswered (2026-11-27)

The code review's TA16 and TB9, in part. Before 3.2 puritty asks the
status line's parts every second (TM29), about twenty commands, and it
sent each second's whether or not the last second's had been answered:
over a stalled link, or with tmux blocked behind `wait-for`, twenty a
second piled up, each reply then copying the queue. Now a poll that is
due while one of the last poll's answers (`ForPoll`, `ForRawOptions`) is
still awaited is put off a second.

Left of TB9: the poll is still twenty lines, not one, and the session's
formats are not merged into one `display-message`.

**Tested** (the app suite, 667): on tmux 3.0, two ticks a minute apart
with nothing answered between: the first sends the poll, the second
nothing. Before, the second sent 20 commands more.

## TM148 · The mouse's word and line unset when nothing reads them (2026-11-27)

The code review's TB15. A binding puritty runs from a right click that
names `mouse_word` or `mouse_line` (tmux's pane menu does) has them set
first as the pane's options `@puritty_mouse_word` and
`@puritty_mouse_line` (TM86), since tmux has no mouse event of this
client's to read them from; they were never unset, so a line of the
pane's screen, a password typed at a prompt among them, stayed on the
pane for its life, in `show-options -p`, in customize mode and in what a
session-saving plugin writes. Now the state notes the pane they were set
on, and once nothing that may read them is open (a menu, a prompt, the
tree, a list, customize mode, a binding's branch awaited) the loop is
woken at once and both are unset (`set-option -u -p -t PANE`). A menu's
item is sent as it is chosen, before the menu closes, so it reads them
first.

**Tested** (the app suite, 673: the test on each of the six tmux
versions): the pane menu opened with `prefix >` and closed with Escape,
then a tick: it unsets both, from 3.0; 2.7 has no pane menu and sets
none. Before, nothing unset them.

## TM149 · Rows cut and padded by cells (2026-11-27)

The code review's TB11, in part. 3.8's tree rows, the preview and
customize mode cut their text by cells (`clipCells`), but the older
tree rows, choose-buffer's and choose-client's rows, the prompt's line,
a message on the bar, a view's lines and the list's filter line cut and
padded by characters: a Korean window name or buffer sample made a row
up to twice its place, drawn over the pane to its right, since autowrap
is off. Those now go through `clipCells`, which cuts to the cells there
are and pads to them.

Left: a menu's width and its items, and the tab bar's and the status
line's layout and the bar's click targets (`hits`), are still measured
by characters; TM29 lists the status line's.

**Tested**: nothing fails on the code before; no test draws wide text in
a mode beside another pane. The app builds and its suites pass.

## TM150 · The views and the cell measure out of TmuxMode (2026-11-28)

The code review's TB19, its first step: the pure parts move out first,
without touching `State`. Two modules:

- **`Cells`** measures text in a terminal's cells: a wide character two,
  a control character none, the rest one. TmuxMode had four copies:
  `clipCells` (TM149), `cellCount`, `textCells` and `takeCells` built on
  it. `Search` had a fifth, which counted a control character as a cell.
  A search query is typed through `printableText` and a row's text has no
  control characters, so that difference never showed. All five now call
  `Cells.char`, `count`, `take` and `clip`.
- **`TmuxView`** holds what tmux printed for this client, shown as a view
  (TM26): `View`, `viewOf`, `filtered`, the keys that move it and its two
  boxes, tmux's look and puritty's. It read nothing of `State`, only two
  names besides: `lookupName`, which `viewKey` now takes as its first
  argument from its one caller, and the tab bar's rows, which `boxView`
  now takes. `tmuxView` takes any record with a `mode` color, not the
  whole `Colors`.

TmuxMode is 18,042 lines from 18,509. Next, as TB19 orders them: the
status line, the borders and the menus, then the tree.

**Tested.** Three new app tests for `Cells` (688): a wide character
against a control character, a wide character that does not fit at the
edge left out whole, and nothing taken past the first character that does
not fit. The tmux suites (161) and the explorer run the views and the
moved measures as before.

## TM151 · The status line, the borders, the menus and the numbers out of TmuxMode (2026-11-28)

TB19's second step, again the parts that read nothing of `State`. Five
more modules:

- **`TmuxStatus`**: `StatusLine` and `Colors`, the drawing options by name
  (`optionNames`), `colorsOf`, what is subscribed to and how a reply is
  laid into the line (`statusSubscriptions`, `subscribed`,
  `themedStatus`, `timeOptions`, `tiledBorderStatus`), and the styled runs
  laid and cut on a row (`takeRuns`, `laidRuns`, `runsWidth`,
  `clipPiece`).
- **`TmuxBorders`**: `paneBorders` and `frameOf`.
- **`TmuxMenu`**: `Menuing`, `MenuRow`, `readied`, `menuRows`, `drawMenu`
  and `unstyled`. `menuPlace`, `menuKey` and `menuPointer` read `State`
  and stay. TB19's return shape for them (chosen, closed or still open,
  in place of calling `runLine`) is a change to how they work, left for
  its own step.
- **`TmuxNumbers`**: `Numbering`, `paneNumber`, `bigDigit` and
  `modeOverlay`. `numberKey`, `clockText` and `dayNow` read `State` and
  stay.
- **`TmuxLook`**: the thirteen colors puritty draws with under control
  mode, gathered from `TmuxMode`, `TmuxView` and `TmuxStatus` so the
  split modules share one set.

Nothing in them changed, except where each now gets its names from.
TmuxMode is 16,772 lines, down from 18,509 before TM150. What is left of TB19 reads
`State`: the tab bar and the extra status rows (`tabsOf`, `tmuxBar`,
`extraStatus`), the polls and the theme (`pollsFor`, `themeOf`), the
title controls and the scrollbars, the menus' and numbers' keys, and then
the tree and the lists.

**Tested.** The unit gate's tmux suites (161), the explorer and the app
suites, which draw every one of these. The checks have 0 new and 0 gone.

## TM152 · The keys' names, the expectations, the diagnostics and the prompt's editing out of TmuxMode (2026-11-28)

The code review's TA21, the groups it numbers 4 to 6 and the part of 1
that is a type, again only what reads nothing of `State`:

- **`TmuxKeys`** (TA21's 6): `keyName`, `namedKey`, `lookupName` and
  `byName`. `keyByTable` reads the key tables in `State` and stays.
  TmuxMode no longer exposes `keyName`, which nothing outside used.
- **`TmuxExpect`**: the `Expect` type and its `Context`, so that the
  diagnostics and the prompt can name an expectation without importing
  TmuxMode. The queue itself (`expecting`, `sendAsking`, `replied`) is
  `State` and stays. TA21's 1, a module that alone can send a command,
  begins here.
- **`TmuxDiag`** (TA21's 4): `describe`, `noticeLine`, `expectName` and
  `withoutSearch`. `traced` adds to the reply accumulator, and
  `viewLine` and `diagnose` read `State`, so all three stay.
- **`TmuxPrompt`** (TA21's 5): `Asking`, a prompt opened and stepped
  (`opening`, `stepTo`), the incremental prompts' tests, the word
  motions by version (`viForward`, `oldForward`, `oldBackward`, `viEnd`,
  `viBackward`), completion (`completed`, `caretWord`, `targetWord`,
  `targetCompleted`, `wordReplaced`, `completionMatches`), `insert`,
  `editLine` and `noTime`. The keys (`promptKey`, `viKey`, `emacsKey`),
  the completion menus and `answer` send commands through `State` and
  stay.

Nothing in them changed except where each gets its names. TmuxMode is
15,331 lines, down from 18,509 before TM150.

**Tested.** As TM151: the unit gate's tmux suites, explorer and app
suites; checks 0 new, 0 gone; `tmux-formats` 175 of 175; `tmux-commands`
0 new.

## TM153 · The tree and the lists page by the rows they show, and a kill takes `Y` (2026-11-29)

The code review's TB18. tmux's `mode_tree_key` moves PPage and NPage by
the list's height as it is drawn; puritty's tree and lists moved by ten
whatever their height, and only customize-mode by its own. The tree's
kill questions took only `y`, where tmux's read the answer's first
letter lowered, so `Y` kills too.

`modeRows` places the mode as it is drawn now (`modePlace`, over the
layout's tiled and floating panes) and answers its list's rows: the
tree's by `treeFrame`, a list's by `modeListHeight`, both as the drawing
and the pointer take them; 10 while there is no layout. The tree's and a
list's paging keys move by it. The kill answers compare the lowered
answer.

Two tests on each tmux version, twelve, 798: choose-buffer over thirty
buffers in the test window, whose list shows sixteen, PageDown and Enter
paste `buffer13` (`buffer19` before, ten rows); the tree's `x` then `y`
or `Y` kills and `n` does not (`Y` did not before). The key is given
the bytes a window gives it: a key with none is passed over by
`typedHere`, which is why the first try saw no move at all.

`harness/puppet.py`, puritty attached to real tmux 2.7 to 3.8, passes
every step on each.

The rest of TB18, one key function shared by the three modes, is part of
TmuxMode's split (TA21, TB19).

## TM154 · The modes stack as tmux stacks a pane's, and a question's purpose and a drag's kind are types (2026-11-29)

The code review's TB17. The tree, a list and customize-mode were three
`Maybe`s, and each of seven places that sends a key or a click to a mode
took them in a fixed order, the tree first. Drawing took the reverse: all
three were drawn, customize-mode last. So with `choose-tree \; choose-buffer`
on one key (or customize-mode opened from the menu over the tree), the
list was drawn over the tree while Enter chose in the tree.

tmux keeps a pane's modes as a stack (`window_pane_set_mode`, 2.9 to 3.8):
a mode opened goes on top; one already under another comes up as it was;
one already on top is left alone, its new arguments too; leaving the top
one shows the one under it. Before 2.9 (2.7's and 2.8's) a pane holds one
mode, and opening another while it is open does nothing. `choose-tree`
and the others only call it (3.8's `cmd-choose-tree.c`), so a mode refused
is a command that did nothing, and the rest of the line runs.

`State.modeOrder` holds the kinds opened (`ModeKind`), the latest first;
`shownMode` is the first kind in it whose mode is open, as `Shown`
(`ShownTree`, `ShownList`, `ShownCustomize`, `NoMode`), which the seven
places match on. Closing a mode needs no change to the order, since a
kind counts only while its field is open. A mode is drawn when it is the
latest open on its pane (`onTop`). The three openers ask `modeOpening`,
which answers `Fresh`, `Raised` or `Refused` by the version and the modes
open on the pane; choose-buffer's and choose-client's lists are two modes
in tmux, and puritty keeps one list, so the other kind replaces it, as
before. Not done: tmux's stack is per pane, and puritty keeps one mode of
each kind for the window, so a tree opened on a second pane replaces the
first's; and copy-mode and the clock, which tmux stacks with these, are
outside this order.

The rest of TB17: a mode's question was a number, `purpose`, from 0 to
24, compared in four places, an unknown one falling through to the tree's
filter. It is `TmuxPrompt.Purpose`: `Plain`, or `Tree`, `List` or
`Customize` with each mode's own questions (`TreeAsk`, `ListAsk`,
`CustomizeAsk`), and the answer is a `when`. A drag's kind was 0 to 7; it
is `DragKind` (`MoveBox`, `BoxBottomRight`, `TiledRight`, `TiledBelow`,
`BoxRight`, `BoxBottom`, `BoxLeft`, `BoxBottomLeft`), and the drag's
commands and its pointer shape are `when`s over it.

One test on each of the six versions (805): a key bound to
`choose-tree \; choose-buffer`, then Enter, pastes from 2.9's on and
the next Enter chooses in the tree; on 2.7 the first Enter is the tree's.
With the fixed order put back it fails on 3.8. puppet.py against real
tmux: 48 of 48 steps on each of its six versions.

## TM155 · The tree, the lists and customize-mode out of TmuxMode, their records and drawing (2026-11-29)

The code review's TA21 (its group 9) and TB19, again only what reads
nothing of `State`. Each drawn mode already had its own record; each is
now a module with it:

- **`TmuxTree`**: `Tree`, `TreeRow`, `Preview` and `PreviewItem`; the
  rows from what tmux listed (`treeRows`, `treeLoaded`, `kept`,
  `keepSelected`), the questions asked of tmux (`treeQueries`), search
  and order, and the drawing with its preview (`drawTree`,
  `drawPreview`, `previewRects`, `drawInfo`). 26 definitions.
- **`TmuxListing`**: `Listing` and `ListRow`, the rows, the questions
  (`listQuery`, `listFilterQuery`), search, sort and `drawListing`. 10.
  `listQuery` was exposed by TmuxMode for PickerTests, which now import
  it from here.
- **`TmuxCustomize`**: `Customizing`, the rows shown and their placing
  (`customizeShown`, `customizeAt`, `customizePlaced`), and
  `drawCustomize`. 6.

The group each moved was closed by reading what its definitions name
(a definition that names one left behind cannot move without it); each
imports only what it uses and exposes what the others use. What reads
`State` stays: the modes' keys (`treeKey`, `listKey`, `customizeKey`),
their questions answered, their reloads and customize-mode's asks.
TmuxMode is 12,979 lines, from 15,549 (17,377 when reviewed).

Nothing changed in what puritty does: 811 app tests on node, linux and
windows, the checks with no entry new or gone, the Windows build.

## TM156 · A pane is forgotten whole in one place, and where the split of TmuxMode stops (2026-11-30)

The code review's TA21 said per-pane state lives in nine maps and that
"forget a pane" cleared five. Read again: `forgetGone`, which a listing
calls with the panes it holds, cleared four maps and the terminal itself
and then the other five through `forgetPane`, so it forgot all of them,
and leaving control mode starts from `idle` (TM102), so a new server's
`%0` inherits nothing. The one path that forgets a pane in part is a
question answered as for a pane that is gone (TA17), and it does so on
purpose: before 3.2 that answer is an `%error`, which is not proof, and
output for a pane with no terminal would start a blank one.

The forgetting is now said once. `forgetPanes` takes which panes are
gone and forgets each whole, the terminal, its info and status, its
nested reader, held entry and scan; it calls `forgetPanesIn` for its
scroll back, modes and copy mode, which is also all that the question's
path (`forgetModes`) forgets. One `Dict Int Pane` in place of the nine
maps (TA21's 2) is left: it touches about 86 places, and with no path
found that forgets in part by mistake, the change would buy only its
shape.

**Where the split stops.** TM150 to TM152 and TM155 moved out what reads
nothing of `State`. What is left reads it, and could leave TmuxMode only
after `State` and the eleven types it names (334 lines) did, which is
possible; but the functions would not follow. The reply handler
(`replied`) calls into every group TA21 lists, copy mode, the modes'
answers, the keys, the menus and the forgetting, and the modes' keys call
`runLine`, which runs any command and so calls back into all of them.
Splitting those is a redesign of how the groups call one another (the
handler and the runner given to each group's module as functions), not
a move, and is left for a decision of its own.

## TM157 · What a tmux stream, a window's name and an option can no longer make puritty do (2026-11-30)

Four findings of the security review (`code-review/16-security.md`) were
in tmux mode, and fixed:

- **P2.** A control stream naming panes it never made made a terminal for
  each. A session keeps at most 1,024 panes (`maxPanes`); output or a
  layout for one past that makes nothing.
- **P8.** An entry expected after a line holding `tmux -CC` stayed
  expected until it came, so if that tmux failed, an entry a later program
  wrote started control mode unasked. The expectation now ends at the second
  line feed shown without it (the echo of the line is the first).
- **P9.** Customize mode showed a string option expanded through
  `display-message`, which runs a `#(…)` in it; a program in a pane sets
  `@` options. A value holding `#(`, `E:` or `T:` is shown as it is.
- **P10.** Tab before 3.2 wrote a window's name into the prompt as it was,
  and a program names its window: `x; kill-server` became a second command.
  A name with a character tmux's parser reads goes in single quotes, one
  holding `'` is not completed, and a shared prefix stops before such a
  character. Stock tmux writes the name as it is.

P1 (`start = "always"`, TM112) and P6 (a guessable `%end`) are left for
Gilbert.

## TM158 · A forged reply guard ends control mode, said in the strip (2026-11-30)

The security review's P6 (`code-review/16-security.md`). A program whose
text tmux returns in a reply, a pane's screen to `capture-pane -p` or a
buffer it set by OSC 52 to `show-buffer`, could print `%end TIME NUMBER 1`
and end the reply early; the rest was read as tmux's stream.
`harness/endguard.py` measured it on all 25 tmuxes, and that names,
titles and paths cannot carry the newline it needs.

`Tmux.Control.Reader` keeps `closedUpTo`, the highest reply number closed
since control mode was entered (begun again at each entry: the reader
outlives one session, and another server numbers from its own start; kept
across one, the next `tmux -CC` in the tab had its first replies taken for
forgeries, which the app's suite found).
tmux's numbers rise across a client's replies (the survey records them on
each tmux), and it never repeats a guard, so a `%begin`, `%end` or
`%error` at or below it is a forgery: the new event `Forged`. tmux's own
guard for the forged reply comes after whatever the program wrote, a fake
`%begin` too, so every forgery is seen. `TmuxMode` sends `detach-client`
(`Command.detachSelf`, no target: puritty's own client), once a session
(`leaving`: a reader taking every later guard for a forgery would ask on
each, which a test whose fake tmux numbered below the last reply turned
into a loop without end), and keeps the reason, through `Exited`, for
`takeLeftWhy`, which `Main.feedRead` puts in
the strip as a failure notice. Its lines before the real guard are not
undone. The tmux package's suite has a test (164); the app's runs one on
each version. Two app tests answered a question by hand with a fixed reply
number (900, 902) below the fake's, which real tmux cannot do; they take
the fake's next number now.

## TM159 · "Always start it" in the question (2026-12-02)

Gilbert starts `tmux -CC attach` by a shell alias, which the tab cannot
tell from any output, so TM108's question comes each time: it needs a
checkbox to always allow it, unticked to begin with. It has one, "Always
start it from now on, in every tab, without asking". Started with it
ticked, `[tmux] start = "always"` (TM112) is written, an edit in place
(`SettingsFile.change`), and the settings are read again at once; a write
refused is said in the note bar, and control mode starts all the same.

- **Only with Start.** Ticked and shown as text, nothing is written.
- **Tab, then Space**, as the ssh questions' checkbox (PW10), or a click:
  a Space typed as the box comes up ticks nothing.
- Unticked each time the question comes up, in each tab.

**Tested.** `harness/tmuxentry.py` (new), on Linux, a local tab with the
alias: the Space, the tick and Esc, the box unticked the next time, a
click and Enter, the file's other lines kept, and the next start not asked
about. Its pictures before, ticked, asked again and started were looked
at. Not run on Windows, nor in an ssh tab.

## TM160 · Search in the active pane (2026-12-02)

Ctrl+Shift+F did nothing under `-CC`. Its bar (`phase3-select.md` §23) now
searches the active pane's terminal, whose rows puritty has: a match is
selected in its pane and the pane's view scrolled to it, so Ctrl+Shift+C
copies it, and the search is `Search`'s as on a tab (`TmuxMode.searchFind`,
`searchTyped`, `searchShown`).

- The pane is the active one at each key: another pane made active, the
  match and what was missed go, and the next key searches there.
- Not in copy mode, whose view and search are tmux's, nor with one of
  tmux's screens or prompts up; the key goes on to tmux as before. The
  bar closes at the next key when the pane comes to be in one.
- **What is searched is what puritty keeps: 1,000 rows of a pane**
  (`historyRows`, TM119), of tmux's `history-limit`, 2,000 by default. A
  query found nowhere says in how many lines. *Gilbert, 2026-12-02:* for
  now a search goes no deeper than what puritty keeps.

**Tested.** `harness/tmuxsearch.py` (new), tmux 3.8, two panes: the newest
match and the older, the copy, nothing typed reaching the program, the
other pane's own match, the count, and no bar in copy mode; six pictures
looked at. The app suite: a search's matches, on each tmux.

## TM161 · The map of the sessions (2026-12-02)

`tmux-wishes.md` TW5. Every session a row, its windows along it, their panes
in their own shapes with their text. It opens by **Ctrl+Shift+M**
(`[keys] map`) or the `⊞` at the end of puritty's tab bar (tmux's own look
has no button). `TmuxMap` is pure: lines of tmux's answer in, commands and
where to go out; `TmuxMode.mapStepped` sends them.

- **What it shows is what tmux last said** (`list-panes -a`, one line a
  pane; each pane's text by `capture-pane`, once a map). It is asked again
  after each move, and at a notice of a layout, a window or a session.
- A pane to another's quarter nearest an edge (0.28) joins it there, to its
  middle swaps, to a gap or the row's end is a window; a window by its name
  to a gap. By keys too. The rail at the bottom shows the command.
- A click chooses, a double click or Enter goes there and closes the map,
  a press that moves 5 px, scaled, is a drag.
- **Never a command that ends a server**: `-a` and `-b` of `break-pane` and
  `move-window` only when tmux's own usage lines have them (3.2), and a
  name for `break-pane` on 3.7, or before the version is known. Before 3.2,
  a free index and then `swap-window`s.
- **The last window or pane of the session puritty is in is not moved out
  of it**: the session would end, and control mode with it. Floating panes
  are neither moved nor landed on.
- **Undo** (`u`, the last move only, while the map is up): a swap again, a
  window moved back, a pane joined back and the layouts from before. None
  when a window or session closed with its last pane, or when a window's
  screen order is not tmux's list's. A window put back is in its place, its
  index not always the old one (`renumber-windows` aside).
- It is under every box and the menu, as the file view is.

**Found on the way, by running old releases**: an undo by `join-pane -b`
put the panes back in the wrong order on 3.1c, and an undo of a window's
move aimed at the index the move had just taken. Both fixed; a pane is put
back after the one before it, and a first one swapped into place.

**Tested.** `harness/tmuxmap.py [TMUX]` (new), a real tmux, two sessions:
eight moves by the mouse, each held to `tmux list-panes` and each put back
with `u` and held to the panes and layouts from before, a window's last
pane by the keys, Esc on the way, a 2-pixel click, find, the refused last
window, the double click, the button, typing reaching no pane. It passes on
2.7, 3.1c, 3.2, 3.7 and 3.8. Pictures looked at. The app suite: six. **Not
run**: Windows; the map over a file tab or under the menu; a floating pane;
a linked window; more sessions than fit the window (scrolling).

## TM162 · The keys shown after the prefix (2026-12-02)

`tmux-wishes.md` TW4. The prefix and no key for a second, and the keys of
the table the client waits in are shown in a box over the bottom of the
panes, above the bar: the prefix's, or one a binding opens by
`switch-client -T`. `TmuxHint` reads and draws them; `TmuxMode` times them.

- **It takes no key and delays none**: it is looked at after the key has
  gone its way (`hintTimed`). Any key that makes bytes takes it away, as a
  press does. A repeat's time is not waited in.
- The words are tmux's notes: `list-keys -F` from 3.7, `list-keys -N -a`
  from 3.1, and before 3.1 the commands, from the bindings puritty has. They
  are asked for the first time they are due, and again after the bindings
  are read again.
- Not shown over a box, the map, a file tab, the menu or the search bar.
- `[tmux] key_hints = false` turns it off.
- tmux 3.5's `prefix-timeout`, off by default, is not followed: with it set
  the box stays past the time tmux has left the table.

**Found by it: before 3.0 `list-keys` prints the keys `"` and `'` bare**,
and puritty read each as the start of a quoted key, so `prefix "` did
nothing on 2.7 to 2.9a. A quote with a space after it is the key now.

**Tested.** `harness/tmuxhint.py [TMUX]` (new), a real tmux: nothing at
0.4 s, shown after a second, the key after it splits and takes it away, a
quick key, Esc, a click, a binding's table, and off; on 2.7, 2.9a, 3.0a,
3.1, 3.7 and 3.8, the first failing on 2.7 before the quote keys. Pictures
of 2.7, 3.1, 3.7 and 3.8 looked at. **Not run**: Windows.

## TM163 · Claude Code's state in tmux's panes (2026-12-02)

`tmux-wishes.md` TW2. Each pane's terminal keeps its Program Status
records already (`Vt.Status`, `claude-code.md` CL7), and under `-CC` every
pane of the session has one. What was missing was the report: Claude Code
asks tmux, which does not answer, so it sends none. A hook sends it:
`assets/claude-code/puritty-status.sh`, given in `docs/user/claude-code.md`,
writes `OSC 7501` to the pane's tty, named by
`tmux display-message -p -t "$TMUX_PANE" '#{pane_tty}'`; a hook has no
`/dev/tty` (TW2's measurement).

- `TmuxMode.agentSeen`: a pane's most pressing state, compared after each
  of its outputs; a change asks once which window each pane is in
  (`list-panes -s`, `ForAgentPanes`), as does a layout or window change
  while any pane reports.
- tmux's tabs (puritty's look) begin with the mark of their window's
  most pressing state. puritty's tab shows the session's.
- `Notices` takes the window shown as the tab and each other tmux window as
  a tab of its own (`Main.tmuxWindowTab`), never shown: a window not looked
  at that comes to wait on the user, finish or fail asks for attention.
- `working` stays until `Stop` or `SessionEnd`; a pane closed takes its
  records with it.

**Tested.** `harness/tmuxagent.py` (new), on tmux 2.7, 3.1c, 3.7 and 3.8
(the pane's `tmux` the server's own: another version's is refused): the script run in a
pane of a window not shown, as a hook is (`setsid`, its input a pipe):
working, waiting, done on that window's tab, attention asked twice in the
log, the window shown, the clear. Pictures looked at. The app suite: a
pane's report in a window not shown, then cleared, on each tmux.
**Not run**: a real Claude Code with the hooks (its events were measured
firing, TW2, but not this script); puritty's own bar with another of its
tabs shown; Windows.

## TM164 · A pane's own mark (2026-12-02)

*Gilbert, 2026-12-02:* a badge in the pane, and the mark in its title too.
In a window of two panes or more, a pane reporting a state (TM163) has its
mark in its top right cell, over its text, colored: amber waiting, red
failed, green done, grey working. Where the panes' titles are on the
borders (`pane-border-status` top or bottom) the mark begins the title
instead (`TmuxBorders.paneBorders`' `markOf`), in either look, and no
badge is drawn. One pane alone has none: the tab says it.

**Tested.** `harness/tmuxagent.py`, tmux 3.8: a window split, one pane
waiting, the badge in its corner; titles turned on, the mark before the
title and no badge. Pictures looked at.

## TM165 · The map's picture, and boxes half scrolled out (2026-12-02)

*Gilbert, 2026-12-02:* a picture like the mock-up for the home page's tmux
section. `docs/images/tmux-map.py` makes it: tmux 3.8 with the mock-up's
sessions, each pane a script run by `exec -a NAME` (tmux names a pane's
command by its command line's first word), the map opened and Claude's pane
held over the next window's. It runs with a home of its own:
puritty restores the last window's size from its state, so with the user's
it took that size, and an `open/` marker of its run was left there (taken
out). `docs/images/tmux-panes.py` passes `--config PATH`, which the
arguments do not take (`--config=PATH`), so it is drawn with no settings;
not changed here.

**Found by it**: with the map scrolled, a session's cards scrolled
partly out stood over the next session's row. The X11 side draws a box's
negative place at 0 (`SettingsGui.box` sends `max 0 y`) and clips only
text, so a clip did not cut the boxes. The map cuts its boxes to the rows'
part itself (`cutBox`, `cutFramed`). A test holds every card inside its
session's row at four scrolls.

## TM166 · A key to the next one waiting, and a window looked at stays seen (2026-12-03)

*Gilbert, 2026-12-02:* from the survey's ideas, a key that goes to the
next pane waiting on you. **Ctrl+Shift+J** (`[keys] next_waiting`): under
`-CC`, the next pane whose program reports `blocked` (TM163), after the
active one in the order of tmux's windows and then the panes' ids, round
to the first, its window and pane selected (`TmuxMode.nextWaiting`,
`paneGone`); when no other pane waits, or not under `-CC`, the next of
puritty's tabs after the shown one whose state is `blocked`; else the
note "Nothing else is waiting on you".

**Found on the way**: TM163 counted the tmux window shown as puritty's
tab and each other as a tab of its own. A window looked at dropped out of
`Notices`' record while it was shown, so leaving it made its state news
again, and the window asked for attention a second time. Each tmux window
is now noticed by its own id, the shown one too, and that id is what is
looked at (`Main.lookedAt`).

**Tested.** `harness/tmuxagent.py`, tmux 3.8: a pane waiting in a window
not shown, Ctrl+Shift+J goes there; again, nothing else waiting, it stays
and says so (the picture looked at); back to the first window, the
attention asked is counted once for waiting and once for done, where it
was three before the fix. **Not run**: between puritty's own tabs.

## TM167 · Search every pane (2026-12-03)

`tmux-wishes.md` TW3's second step, *Gilbert, 2026-12-02*: "the search
across every pane". In the search bar under `-CC`, Ctrl+Shift+F again opens
a list over the terminal with the bar's query (`TmuxFind`, pure): the
session's panes are asked (`list-panes -s`), then each one's text,
`capture-pane -p -J -S -999` (`Command.captureText`): its last 1,000 lines
and screen, as deep as puritty keeps a pane's (TM160), and the same for
each pane, whether puritty has its terminal or not. Every line with the
query, case aside, is a row: the window's index and name, the program, and
the line with the query lit, the windows in their order and each pane's
newest lines first, at most 1,000.

- Typing narrows the list, Up, Down and the pages choose, the wheel
  scrolls, a click chooses and a second within 400 ms goes there.
- **Enter goes there**: the pane's window and it selected, and the query
  found in the pane's own rows from the bottom, selected and scrolled to,
  with the search bar open on it (`TmuxMode.findStepped`,
  `searchShownIn`). A line older than the pane's rows here has no match
  there, and the bar says so.
- The lines are read once, when the list opens; what comes after is not in
  it.

**Found on the way**: `SettingsGui.field` leaves its box's clip set, so
nothing drawn after it showed; the list ends it (`noClip`).

**Tested.** `harness/tmuxsearch.py`, tmux 3.8, a third window whose pane
says `far-needle`: the key twice, the list's one row (the picture looked
at), Enter, and the client is in that window with the match selected and
the bar open. The app suite, 877: the lines of two panes in their order,
and Enter's pane.

## TM168 · What tmux says stands out, on every tmux (2026-12-03)

*Gilbert, 2026-12-03*, on gmktec7 (tmux 3.4) with Claude Code zoomed in
one pane of the only window: prefix-p and prefix-n did nothing he could
see. The diagnostic log showed tmux answering both, `no previous window`
and `no next window`, and puritty putting them at the tab bar's right
(TM24.4). He did not see them.

**Measured** on Xvfb (`harness/tmuxsaid.py`, a session of one window):

- On 3.4 and later the message was there, but in the bar's own gray, the
  look `status-right` has (TM29), at the far end of a 211-column bar from
  where he was typing. tmux's own client shows a message in
  `message-style`, black on yellow by default, over its status line.
- Before 3.4 nothing was shown at all. There puritty sends a binding as
  its command (TM72), and waited for each reply as one that says nothing
  (`ForNothing`), so tmux's `%error` was read and dropped. A
  `display-message` aimed at a control client, before 3.4, is sent to it
  as nothing at all (an empty block, measured on 2.9, 3.2, 3.3a; 3.4
  sends `%message`), so there is nothing to show there.

**Now:**

- In puritty's look, what tmux or puritty said is drawn in tmux's
  `message-style` (`colors.message`, read as the prompt's is, TM47), with
  a cell of it each side, at the bar's right. `status-right`, when nothing
  is said, keeps the bar's color. tmux's look already drew both its own
  way.
- Before 3.4, a binding's replies are read as a typed command's
  (`sentBinding`, `ForRan`): an error at the bar's right, as above, and
  what a binding printed in a view, as 3.4's binding blocks already were
  (`notOurs`, TM26).
- It stays until the next key, as before (TM24.4).

**Tested.** `harness/tmuxsaid.py`, on tmux 2.7, 2.9, 3.2, 3.3a, 3.4 and
3.8: `status-right` not in `message-style`; prefix-n with one window shows
`no next window` in it; the next key takes it away; from 3.4, a binding's
`display-message` shows in it. On 3.4 before the change, the first
picture showed the message in the bar's gray, and on 3.2 nothing.

## TM169 · Synchronized output in tmux's panes (2026-12-03)

TM90's "not done", which Gilbert chose to do next on 2026-12-03, since
Claude Code, in a tmux pane every day, redraws with it.

**Before:** without tmux, a program that sets mode 2026 holds the
window's frame until it resets it, or `frames.sync_timeout_ms` (150 ms)
after the first read it held back (`Main.syncHeld`, `Frame.due`). Under
`-CC` the hold was read from the outer terminal, which sees only tmux's
control stream, so a pane's own 2026 never held a frame: its half-drawn
screen was shown whenever a frame fell due in the middle of it.

**Measured first:** tmux passes the mode on in `%output` (`\033[?2026h`
and `l`, as written, on 3.4 and 3.8), so each pane's terminal records
it. What a program is told is tmux's: asked `CSI ? 2026 $ p` in a pane,
3.4 and 3.6a do not answer at all, and 3.8 answers `CSI ? 2026 ; 2 $ y`
(known, reset). A program that asks first, as Claude Code does (TM90),
uses 2026 in a pane only on tmux 3.8.

**Now:** the frame waits on synchronized output when the program has it
set, or, under tmux control mode, when a pane on the screen has
(`Main.heldBy`, `TmuxMode.syncHeld`): the window's tiled panes as they
are shown, so a zoomed one alone, and its floating ones. A pane in
another window, or hidden behind a zoom, holds nothing back. The hold is
the window's, as a terminal's screen is one picture, and has the same
timeout: a pane that sets 2026 and never resets it holds the frame
`sync_timeout_ms` at most, then is drawn.

**Tested.** `harness/tmuxsync.py`, on tmux 2.7, 3.2, 3.4 and 3.8, with
`sync_timeout_ms = 3000`: a pane that sets 2026, prints a red block and
waits 1.5 s is drawn without the block until it resets 2026, and with it
after; a pane in another window holding 2026 does not hold this one's
output; a pane that never resets it is held at 1.5 s and drawn at 5 s.
Against the build before the change, the two held checks fail. The app
suite, 884 (one test on each of the six tmuxes: a pane's 2026 set and
reset through `%output`, `TmuxMode.syncHeld` before and after).

## TM170 · A key whose name tmux does not know goes as its bytes (2026-12-03)

*Gilbert, 2026-12-03*, on gmktec7 (tmux 3.4): after `prefix |` he
pressed Backspace with Shift held, and the new pane's shell showed
`S-BSpace`. The diagnostic log: puritty sent `send-keys -t '%5'
'S-BSpace'`, as it sends a key no binding takes from 3.4 on (TM50).

**Measured** on every release from 2.7 to 3.8
(`packages/tmux/tests/record-keynames.py`): each name `TmuxKeys.keyName`
can make, 650 of them, given to `send-keys` in a pane whose program
records what it reads. A name a release does not know is typed out as
its letters (3.2 on) or sends nothing (2.7 to 3.1):

| releases | names not known | among them |
|---|---|---|
| 2.7 to 3.1c | 91 | `S-BSpace`, `C-BSpace`, `C-S-a` to `C-S-z`, `C-Escape`, `S-Space`, `C-{` |
| 3.2 to 3.3a | 151 to 152 | those, `S-Tab`, `S-Enter`, `C-Tab`, `C-Enter`, `C-0` to `C-9` but `C-2` and `C-6`, `C-!`, `C-;` and the like |
| 3.4 | 147 | as 3.3, less `C-Tab` and `C-S-Tab` and their `C-M-` forms |
| 3.5 to 3.6b | 22 | `C-BSpace`, `C-Escape`, `C-KPEnter`, `C-#` to `C-&`, `C-*`, with `S-` and with `M-` (`C-M-Escape` comes as ESC and the letters) |
| 3.7 to 3.8 | 24 | those, and `S-KPEnter`, `M-S-KPEnter`, `C-M-KPEnter` and `C-M-S-KPEnter` |

So on 3.4, the tmux of Ubuntu 24.04 and of gmktec7, Shift+Backspace,
Ctrl+Shift+a letter, Ctrl+a digit, Shift+Tab's chords and the rest
reached the pane as their names, or not at all; on every tmux,
Ctrl+Backspace and Ctrl+Escape did not reach it.

**Now:** each release's names are `corpus/tmux/<release>/unknown-keys.txt`,
and `packages/tmux/tests/gen-keynames.py` writes `Tmux.KeyNames` from
them, by version in tenths (a tenth's releases joined, a version not yet
known read as the newest; the unit gate's `tmux-keynames` holds it to the
corpus). A key whose name the attached tmux does not know is sent as
puritty sends it without tmux (`Keys.encode`, the pane's modes), straight
to the pane (`send-keys -H`): Shift+Backspace `\x7f`, Ctrl+Backspace
`\x08`, Ctrl+Escape `CSI 27;5;27~`. After the prefix such a key is
dropped and the client sent back to the root table, as tmux drops a key
after the prefix that no binding takes; in a mode, the mode drops it. No
binding can name it, so none is lost. Before 3.4 keys already went as
their bytes (TM72), and nothing changes there.

**Tested.** `harness/tmuxkeynames.py`, on tmux 2.7, 3.2, 3.4, 3.6a and
3.8: Shift+Backspace, Ctrl+Backspace, Ctrl+Shift+A, Ctrl+1 and
Ctrl+Escape each reach the pane's program as bytes and never as a name;
after the prefix, Shift+Backspace is dropped and the `c` typed next is the
program's, with one window still. Against the build before the change, on
3.4: `S-BSpace` and `C-S-a` arrived as letters, and Ctrl+Backspace,
Ctrl+1 and Ctrl+Escape as nothing. The tmux suite, 166: `S-BSpace`,
`C-BSpace`, `C-S-a` and `BSpace` across six versions.

## TM171 · Keys checked everywhere: a binding by tmux's own spelling, and the tab keys' settings (2026-12-03)

*Gilbert, 2026-12-03*, after TM170: how was it missed, with so much
tested on so many tmuxes, and what else is like it? It was missed because
the tests looked at what puritty sends, not at what tmux makes of it:
`FakeTmux` took any key name, and the harnesses on real tmuxes pressed a
handful of keys, mostly without modifiers. tmux takes a name it does not
know without an error, so nothing failed. The answer is to check the
boundary for every key, on every tmux, from both sides.

**What `list-keys` prints.** The recorder (`record-keynames.py`) also
binds each name a release knows and reads back how `list-keys` prints it,
as puritty reads bindings: `corpus/tmux/<release>/listed-keys.txt`. From
2.7 to 3.4, 90 to 94 names are printed otherwise: `C-M-a` as `M-C-a` (all
the `C-M-` letters and punctuation), `C-M-Space` and `C-M-@` as `M-C-@`,
`C-@` as `C-Space`, `C-i` as `Tab`, `C-m` as `Enter`, `C-[` as `Escape`;
from 3.5, none. `show-options` prints a prefix the same way (`set -g
prefix C-M-a` reads back `M-C-a` on 3.4). puritty looked a binding up by
its own spelling, so a user's `bind -n C-M-a` was not found before 3.5:
before 3.4 the key went to the pane as bytes and the binding never ran,
and on 3.4 the key went straight to the pane (`send-keys -t`, TM50)
instead of through tmux's tables. `Tmux.KeyNames.listedAs` gives the name
as the attached tmux prints it, and `keyRouted` looks bindings and the
prefix up by it. (3.7's `list-keys -T table` leaves out a table made after
the server started; puritty reads plain `list-keys`, and so does the
recorder.)

**The measurement, corrected.** Two faults in TM170's recorder, found by
the harness below: a name ending in `;` was cut at it (tmux ends a
command at a trailing `;` in an argument), so `C-;` and `C-M-;` were
never really sent (both unknown from 3.2 to 3.4); and a name was counted
unknown only when its letters came alone, but 3.5 on put ESC before them
for the `C-M-` forms of the names they lack with `C-` (`C-M-Escape`,
`C-M-BSpace`, `C-M-#`). TM170's table has the corrected counts.

**TM170 was too broad.** What TM170 measured is not which names tmux
knows but which keys it cannot give a pane by name: `bind` takes
`S-BSpace`, `C-S-a`, `C-1`, `C-BSpace` and `C-Escape` on 3.4 and 3.8
alike, and `send-keys -K` with the name runs the binding. A key with no
binding is what tmux types out as letters, or drops. So TM170's rule (a key
whose name tmux cannot give a pane always goes as bytes) lost a user's
`bind -n C-S-a` on 3.4: puritty sent Ctrl+Shift+A's bytes, which tmux read
as `C-a`. Now such a key goes as bytes only when no binding takes it in
the table the client is in (the pane's mode table at root in a mode) or as
the prefix, looked up by tmux's spelling; otherwise by name with `-K`, as
any key. The recorder reads `list-keys` for every name too, not only
those tmux can give a pane: 3.4 lists `C-S-a` as `S-C-a`; a name `bind`
refuses (`C-$` before 3.2) is left out.

**A strict fake.** `FakeTmux`'s `send-keys` records each key name its
tmux would not know (`World.mangled`, from the corpus). An app test
presses every chord puritty names (the named keys, letters, digits and
punctuation, with each of Shift, Ctrl and Alt; 637 of them) at root, after
the prefix and in copy mode, on each of the six recorded tmuxes, and
requires nothing mangled (a name by `-K` is mangled only when no table
binds it); another binds Ctrl+Alt+A, Ctrl+Alt+Space, Ctrl+Shift+A,
Shift+Backspace and Ctrl+Backspace in root by the name each tmux lists
them with and requires the binding to run. Without TM170 the first fails
on 3.4, 3.6a and 3.8; without the lookup by tmux's spelling the second
fails on 2.7, 3.0, 3.2a and 3.4, and with TM170's rule as it was, on 3.4,
3.6a and 3.8.

**Every chord on a real tmux.** `harness/tmuxkeysall.py` presses every
chord through puritty under `-CC`, with puritty's own shortcuts set to
none: with nothing bound, each must reach the pane's program as bytes and
never as a name's letters; then each named-key and letter chord is bound
in root (`set -g @hit`) and must run its binding. Its first run found a
third bug: under `-CC` the tab keys were fixed chords. `TmuxMode.tabKey`
matched Ctrl+Shift+T, Ctrl+PgUp and Ctrl+PgDn whatever `[keys]` said, so
`new_tab = ""` still made a tmux window, and a `new_tab` moved to another
chord did nothing under tmux. Main now matches the `new_tab`,
`previous_tab` and `next_tab` entries, as it does without tmux, and hands
`tabKey` which was pressed.

Its runs drove the corrections above as well: Ctrl+Alt+; arriving as
`C-M-;` on 3.4, and `C-M-Escape` as ESC and its letters on 3.8, showed the
recorder's faults; phase B on 3.4 lost every Ctrl+Shift letter, which
showed TM170's rule too broad. (Its first phase B bound each chord with
puritty attached, and nothing ran: see the end of this section. Names
tmux takes as one key, `C-i` and Tab, keep only the last binding, so only
a binding `list-keys` still shows is tried.)

**Tested**, on the final build: `harness/tmuxkeysall.py` on 2.7, 3.3a,
3.4, 3.6a and 3.8, 434 chords each, none reaching the pane as a name's
letters, and every root binding running (406 on 2.7, 414 on 3.3a and 3.4,
422 on 3.6a and 3.8). Ctrl+Alt+F1 to F12 reach the pane as nothing on
every tmux, so before puritty's tmux path; not looked into further.
`harness/tmuxkeynames.py` still passes. The app suite, 896.

**Not done: a change to the keys from outside.** puritty reads tmux's
tables and prefixes on attach and after its own commands that may change
them (TM114). `tmux source-file` or `tmux bind` typed in a pane's shell,
or run by another client, changes them with no notification, and puritty
routes by its old copy until it attaches again: a new root binding's key
goes straight to the pane, a changed prefix is not followed. The harness
binds before puritty attaches for that reason. Polling `list-keys`, or
reading it again after a `tmux` command ends in a pane or when the window
is focused, were weighed; *Gilbert, 2026-12-03*: leave it, and say so in
`docs/user/tmux.md` (Keys) with what to do instead.

## TM172 · A paste that starts with `-` reached no pane (2026-12-04)

Reported from puritty 0.3.0 on Windows, over ssh to tmux -CC: a command
line selected in one pane and pasted into another arrived when it was its
first line, and not at all when it was its second, `--namespace foo
--okta-secret-file`. The selection was right; the paste was refused.

A paste goes to tmux as `set-buffer -b puritty-paste DATA` (and `-a` for
each 1,024 bytes after), then `paste-buffer`. DATA is quoted, but quotes
are the parser's: the command still sees a word starting with `-`, takes it
for flags, and refuses the command (3.3 on: `invalid flag --`; before:
its usage). `paste-buffer` then finds no buffer, and nothing is pasted. It
is TK9's fault for typed keys (`tmux-checks.md`), on the second path that
carries the user's text as a word, which `keys27` did not send.

**Fix**: `--` before DATA in both shapes (`setBufferFirst`,
`setBufferAppend`), as `sendLiteral` has. Run against every tmux the
harness builds, 2.7 to 3.8 (33 releases): without `--`, each refuses
`set-buffer -b p "--namespace foo"`; with it, each sets the buffer, and
`-a -- " --x"` adds to it. The tmux tests hold both shapes to `--`, with
the reported line as a test, and `Tmux27`'s model of 2.7 now takes a
`set-buffer` only in that form. The other shapes that end in free words
carry puritty's own names and formats, or keys, and tmux takes a lone `-`
key as a key on every path tried (`send-keys`, `-K`, `bind-key`,
`unbind-key`); no key name otherwise starts with `-`.

## TM173 · The drift check: a pane held to tmux's screen (2026-12-04)

Gilbert's `-CC` panes stopped drawing on 0.3.0 (Windows, ssh, Claude Code
in a pane, 2026-12-03). It did not come back on purpose. The log he
marked had no `%pause`, and the explorer found nothing more: not the
pause (`tmux-checks.md` TK19), and not as a loop (TK19.5). The log only
says what puritty read, so it cannot show the moment a pane stops
matching tmux. This check can. Gilbert, 2026-12-04: off by default, and
he turns it on where he uses it.

**`[debug] drift`**, with `[debug] log` (`Main` passes on both,
`TmuxMode.setDrift`). Every 5 s (`driftMs`) puritty asks tmux for each
pane it keeps a terminal of, as `capture-pane -p -t %N` (`ForDrift`).
It does not ask while an earlier question is still unanswered. It holds
the reply to the pane's rows (`paneScreen`), each row trimmed of trailing
spaces (`TmuxDrift.differing`). The time is in `dueAt`, so the loop
wakes for it.

**When it is written** (`TmuxDrift.seen`): a difference at one check
alone is puritty behind, with its output still on the way. If the same
rows differ at the next check, and tmux's screen is the one kept from the
check before, the pane is written in the log once:

```
drift %3: rows 0,1,2,22 of 29 differ from tmux's, tmux's unchanged, for 5.0 s; its last output read 41 s ago, synchronized output (2026) set
```

The line ends with the states that hold or change what the pane draws
(`driftContext`):
- when its output was last read;
- synchronized output set;
- the alternate screen;
- copy mode;
- a nested `-CC`;
- an envelope's scan or a held entry;
- replies still awaited;
- whether it is the active pane.

When the pane matches again, `drift %3 gone after 50.0 s` is written.
The notes go out with what tmux said in `read`'s trace, so they sit
among tmux's lines in the log. Only row numbers and times are written,
never what the rows hold (DG10).

**Tested** (`TmuxTests`, on each of the six tmuxes):
- tmux's top row changes and its output is kept from puritty: nothing
  at the first check, the line at the second, nothing at the third, and
  `gone after 15.0 s` once puritty draws the row;
- with tmux's screen changing at each check, nothing is written;
- with the check off, nothing is written and nothing is asked.

The app suite has 928 tests (two tests on each of the six tmuxes).

**A compiler bug it set off.** With the check in, the app tests built
for Windows crashed in `TmuxMode`'s suite (an access violation, on
beelink1 and under Wine). The build before it passed. The check had only
moved when the nursery was collected. The fault was in the Geng compiler's
C backend: a record update allocated its copy before it made the record
it copies, so a collection in between scanned fields that were never set.
It is fixed in geng-lang `m3-memory.md` §MM25 (Dnene92). With the fixed
compiler, the Windows run passes 928 of 928.

## TM174 · A pane's desktop notification is shown (2026-12-05)

Gilbert, 2026-12-05, using `tmux -CC` from Windows to Linux at work: he
had never seen a popup when Claude Code asked for his attention. Claude
Code was set to send one, but none was shown.

**Why.** A pane's terminal kept the notifications its program asked for
(OSC 9, 777 and 99, `docs/claude-code.md` CL8), up to 16 of them, and
nothing took them. `Main.noticesShown` took them only from the window's
own terminal and from each tab's. A pane's bells were counted
(`TmuxMode.bells`), but its notifications were missed when tmux's panes
got terminals of their own.

**What changed.** `TmuxMode.takeNotices` takes each pane's
notifications, in the panes' order, and empties the pane's list.
`noticesShown` takes them from the session's tmux and from each tab's,
together with that tab's own. The usual rules then apply: the newest one
is shown, at most one every 3 seconds, and none with `[notifications]
desktop = false`. A notification with no title of its own, such as an
OSC 9, is given the name of its pane's tmux window. When that window is
not known yet, it gets the tab's label instead.

tmux passes a pane's output to a control client as it is, whatever
`allow-passthrough` says (`docs/images.md`). So Claude Code's
notification reaches the pane with nothing set in `tmux.conf`. This
was measured on tmux 3.4 with no configuration (`allow-passthrough` off):
a pane's `printf '\033]777;notify;Claude Code;needs you\007'` came to
the control client as `%output %0 \033]777;notify;Claude Code;needs
you\007`. Claude
Code's `preferredNotifChannel` still has to be one of the three that
puritty shows.

**Tested** (`TmuxTests`, on each of the six tmuxes):
- an OSC 777 in a pane is taken once, with its own title;
- a second take finds nothing;
- an OSC 9 in a pane whose window is known is titled `sh`, the window's
  name.

The app suite has 946 tests.

## TM175 · A reply whose `%end` was lost is cut (2026-12-06)

`ssh-client.md` SC49's freeze: a read the loop dropped held a reply's
`%end`. `Control.line` closes a reply only on an `%end` or `%error` that
repeats its `%begin`'s time, number and flags (TM123). Every later line
went into the reply, the next replies' guards too, and nothing would have
come out before `replyMost`, 64 MiB. Keys still went to tmux, but nothing
from tmux was shown.

tmux sends one reply at a time, its numbers rising. So a guard inside a
reply with a higher number, at the same second or after, means the open
reply's `%end` was lost:

- **a `%begin`**: the open reply is cut, a failed `Reply` with the lines
  it has, after a `Cut` event that the log writes. The new reply is read.
- **an `%end` or `%error`**: its `%begin` was lost too. The open reply
  is cut as above, and this one is a failed reply with no lines.

Each reply tmux sent stays one reply, so `TmuxMode`, which matches replies
to its questions in order, does not lose its place. A cut reply answers
its question as failed.

A program can write such a line into a reply, for example in a capture
of its pane, but it gains nothing from it. tmux's own `%end` for the reply
follows, at or below the highest number closed, and is `Forged` (P6):
puritty leaves tmux, as it does today for a guard it has already seen.

**Tested** (`TmuxSuites`, 171 tests):
- a reply cut at the next `%begin`, then that reply read, then a
  notification;
- a reply cut at a lost `%begin`'s `%end`, each reply still one;
- a later `%begin` a program wrote, then tmux's `%end` for the open
  reply, `Forged`;
- a lower number, or an earlier second, still a line of the reply.

## TM176 · Copy mode holds still while output comes in (2026-12-09)

**The bug (Gilbert, 2026-12-09).** puritty on Windows, ssh to Linux,
`tmux -CC`, and Claude Code streaming in a pane. `prefix [` and scrolling
back did not hold the view: as output came in, what he was reading
scrolled away. Plain tmux does not do that.

**Why.** tmux's copy mode works on a copy of the pane taken when it
begins (`window_copy_clone_screen`), and later output does not change it.
Measured on 3.4:
- Ten lines printed while in copy mode leave `scroll_position` at 0.
- The copy cursor stays on `line 29`.
- `history-bottom` lands on the screen as it was when copy mode began.
- But `history_size` grows by ten: it is the pane's own history, not
  the copy's.

TM31 drew copy mode from puritty's own copy of the pane, set back by
`scroll_position` from the bottom. That bottom moves with every line of
`%output`. It failed in two ways:
- At the bottom (`scroll_position` 0, just after `prefix [`), the view
  followed the live screen, since only a view already scrolled back
  was kept on its rows as output came in (`feedTerm`).
- Scrolled back, tmux's answer to the next question set the view back
  to `scroll_position` again, one row further off for each line that
  had come in.

**The fix: copy mode's view is counted from where its copy ends.**
- When tmux says a pane's mode changed (`%pane-mode-changed`, in the same
  stream as the pane's `%output`), puritty notes the rows the pane has pushed
  into its history (`Vt.rowsPushed`, `modeAt`).
- When copy mode begins, that count is its `base`. The view is set back
  by `scroll_position` plus the rows pushed since `base`, both when
  tmux answers and as output comes in (`feedTerm`).
- The copy's history is `history_size` less the rows pushed since,
  taken at the first answer and kept. The selection's rows and the
  slider are counted on it, as tmux counts them.

**Checked:** a test in `TmuxTests`, on each of the six tmuxes the fake
answers as:
- Copy mode entered, then five lines in: the view's rows are the same.
- Scrolled back seven with `k`, then five lines in: the top row is still
  `line 170` at `[7/176]`.
- Without the change, all six fail both ways.

**Not yet:**
- A row the program rewrites in place, below the history, shows the new
  text. puritty keeps the live screen, not tmux's copy of it. A status
  line that Claude Code redraws will change under the view; lines that
  scroll in will not.
- `refresh-from-pane` takes a new copy without saying so. The view is
  then off by the rows pushed since copy mode began, until copy mode is
  left and entered again.

## TM177 · A button for a floating pane, and a × that closes the map (2026-12-10)

**Asked (Gilbert, 2026-12-10).** In `tmux -CC`, a button beside the `+` and
the map's `⊞` that opens a floating pane. And the map had no way to close it
by the pointer, only Esc. He asked for an × that can't be taken for the
window's own, such as one in a circle.

**The button.**
- `◳` sits between `+` and `⊞` in puritty's look of the tab bar. A click
  sends `new-pane` (`Command.newFloatingPane`), as 3.8's own `prefix *`
  binding does. tmux places and sizes the pane itself.
- It is shown only once the tmux's commands are known and include
  `new-pane`, so only on 3.8 and later. Before that it would send a command
  the server refuses.
- The glyph is U+25F3, a square with a small one in its corner. Fira Code
  has it; it has neither `⊞` nor `⧉`.
- tmux's own look of the bar draws no buttons, so it gets none here either.

**The ×.** The map draws a round button at its top right, 28 pixels across
at 17-pixel cells: a circle in the field color, with an × in it. Under the
pointer the circle turns the error red. A press on it closes the map as Esc
does (`Shut`). It keeps clear of the find box and Undo on a narrow window:
its left edge is never left of 542 pixels, scaled.

**Checked:**
- `MapTests`: a press on the × closes the map, and one 30 pixels to its
  left does nothing.
- `TmuxTests`, on each of the six tmuxes the fake answers as: on 3.8 the
  bar shows `◳`, and a click on it sends `new-pane`. Before 3.8 it is not
  there.

## TM178 · A view scrolled back stays put when the focus goes and comes back (2026-12-11)

**Found (Gilbert, 2026-12-11, puritty on Windows).** In `tmux -CC`, a pane
scrolled back with the wheel to copy some text. Alt+Tab to another program
to paste it, Alt+Tab back, and the pane was at its live screen again.

**Why.** A program that asks for focus reports (1004, as Claude Code and vim
do) is sent `\e[I` and `\e[O` by puritty itself (TM64). The report went by
`Main.send`, through `TmuxMode.keys`, as a paste or a key does. `keys`
treats its bytes as typed, and typing brings the pane's view to the bottom
(TM67). So losing the focus was enough to undo the scroll. The Alt key
itself was not the cause: a key that makes no bytes sends nothing and
moves nothing.

The same path had a second fault. In copy mode, the report went to tmux as
`send-keys` bytes, which copy mode takes as its own keys. tmux itself
writes a focus report past the mode, straight to the pane.

**The fix.** `TmuxMode.focusReport`, used by `Main.sendFocusReport`, sends
the report's bytes and leaves the view where it is. It sends nothing to a
pane in copy mode or another of tmux's modes. Such a program misses that
one report. Without control mode the report goes to the pty as before.

**Checked:** `TmuxTests`, on each of the six tmuxes the fake answers as.
With 1004 asked for, the wheel scrolls the view back. A report out and one
in leave the same top row. The report was sent. In copy mode nothing was
sent and the pane stays in copy mode. With `TmuxMode.keys` put back in its
place the test fails: the top row is the live screen's, and the report
reached copy mode.

**Reported again the same day: every other time.** Gilbert, on Windows:
scroll back, click another program on the other monitor, and the view
stays. Click back in puritty, and the view moves. Scroll back again, click
the other program, and the view goes to the bottom. It happens every
other round.

His Windows build predates the fix: 62344d2 was not pushed yet, and the
newest `puritty.exe` built here is from 2026-11-27. Replayed against the
fake tmux on all six versions, through the old path (`TmuxMode.keys`), the
view goes to the bottom at every focus change, both out and in. The view
moving when he clicked back fits the report sent on the way in. What the
replay does not give is "every other round". puritty sends a report only
while it knows the pane's program asked for 1004. Under 3.6 it does not
know of a request made before the attach until the program asks again
(TM64). So a program that turns 1004 on and off would make the old path
move the view only some of the time. That part is not measured. Through
`focusReport` the view stays put whatever the program asks, so the fix
covers it either way.

**Checked:** a second `TmuxTests` case runs three rounds of the wheel, the
focus out, the focus in, and a click and release in the pane. It holds the
top row after each step (174 five times, then 171, then 168, as the wheel
moves it). Through `TmuxMode.keys` it fails: the view drops to the live
screen at each focus-out.

## TM179 · Ctrl still held on the key after the prefix (2026-12-11)

*Gilbert, on Windows through an Omnissa Horizon VDI session:* under
`tmux -CC` he moves between two panes with `prefix ;`. Typed quickly, it
does nothing.

**Why.** Typed quickly, Ctrl is still down when `;` goes down. puritty
named the key `C-;` (`TmuxKeys.keyName`: Ctrl on a character is `C-` and
the character) and sent it by that name. tmux has no `C-;` binding in the
prefix table, so it dropped the key and went back to the root table.
Measured on tmux 3.8 with a control client: `send-keys -K C-b`, then
`send-keys -K ';'` changes the active pane, and `send-keys -K 'C-;'`
leaves it. A terminal without extended keys has no control character for
Ctrl+`;` and gives tmux a plain `;`, as xterm does, so there the same
fingers work. The VDI only makes the overlap more likely.

**Now.** `TmuxMode.ctrlLetGo` drops Ctrl from a key on a character with no
control character (not a letter, Space, `@[\]^_?/` or a digit 2 to 8) when
the table the key is looked up in binds the plain character and not its
`C-` name. It runs where a key is routed (`keyByTable`), so a key held
while a binding settles (TM109) is looked at against the table it is
replayed in. Shift, Alt or Super with it leaves the key alone, and so does
a `C-;` bound in that table, which still gets `C-;`.

**Checked:** a `TmuxTests` case on all six versions. After the prefix,
answered or not yet answered, Ctrl+`;` sends what `;` sends, and `;`
sends something. With `C-;` bound in the prefix table, Ctrl+`;` sends
something else. Without `ctrlLetGo`, both of the first two comparisons
fail on every version. App suite: 983 passed. fmt clean.

## TM180 · The prefix again inside `repeat-time` (2026-12-12)

*Gilbert, on 0.5.0:* under `tmux -CC`, `prefix Left` then `prefix Right`
typed quickly does not move the focus back; waiting a moment between them
does.

**Why.** tmux binds the arrows after the prefix with `-r`, so after
`prefix Left` the client stays in the prefix table for `repeat-time`
(500 ms), and puritty's `Bindings.route` follows it there. The prefix typed
again inside that time found `prefix C-b` (`send-prefix`), which does not
repeat; puritty dropped it, looked the key up in `root`, found nothing, and
put the client in `root`. tmux, given the key by `send-keys -K`, does what
`server-client.c` does: a key with no repeating binding while repeating
sends the client back to `root` and looks it up again from
`table_changed`, where the prefix is checked first, and the client is in
the prefix table. puritty, thinking it in `root` with nothing bound, sent
`Right` straight to the pane (`nobodyBinds`, TM50); before 3.4, where
puritty runs the binding itself, it did not run `prefix Right`'s. Past the 500 ms the
prefix is the prefix again, which is why waiting worked.

**Now.** `route` goes back to `root` as tmux does: when the table has no
binding for the key, outside `root` or while repeating, or has one that
does not repeat while repeating. There the prefix is looked for first,
then a binding in `root`. So a root binding without `-r` typed inside
`repeat-time` runs as well, where it used to go to the pane.

**Checked:** a `TmuxTests` case on all six versions. `Right` after a
quick `prefix Left`, prefix, sends what it sends after a lone prefix. From
3.4 the `prefix Left` binding's block (flags 0) is given in both orders:
before the second prefix, and after it, while the prefix is held behind
the binding (TM109) and replayed with the time it was typed. Without the
fix, both comparisons fail on every version. App suite: 998 passed; the
tmux package's: 171 passed. fmt clean.

## TM181 · Ctrl let go of after the prefix, by a setting (2026-12-14)

*Gilbert, on 0.5.1 through his VDI:* under `tmux -CC`, `prefix [` typed
quickly sometimes does not enter copy mode.

**Why.** His diagnostic log of 2026-12-14 (prefix `C-a`) has nine
`prefix [` that did nothing, each a `Ctrl+[` 100 to 197 ms after `Ctrl+A`,
sent as `send-keys -K 'C-['`; each that worked was a plain `[`, 238 ms or
more after it. puritty reads the modifiers from `GetKeyboardState` at the
key's message (`packages/win32`'s `key_message`), in step with the queue,
so Windows had Ctrl down when `[` went down. A `[Console]::ReadKey` loop
in Windows Terminal, no puritty in it, showed the same: one `Oem4` with
`Control` (KeyChar 27) of about 26 `Ctrl+A [`, 81 ms after the `A`; and
again on a Windows machine with no VDI. He is sure he let go of Ctrl
first; the release still came after `[`'s press. TM179 drops such a Ctrl
only from a character with no control character, as a terminal would give
tmux the plain character; `Ctrl+[` is ESC there too, which tmux reads as
Escape and has no binding for after the prefix, so this is no bug of
puritty's, and dropping it by default would not be what a terminal does.

**Now.** `[tmux] ctrl_overlap_ms` (0, off, by default; 0 to 1000).
`TmuxMode.tableTimed` keeps the time of the key that left the client in a
table other than root and not repeating (`tableFrom`), and `ctrlLetGo`
drops Ctrl from a Ctrl-only key on any character, a letter or `[` too,
typed within that many ms of it, while the client is still in that table,
when the table binds the plain character and neither its `C-` name nor
the name tmux gives its control character (`Escape` for `[`, `BSpace` for
`?` and `8`, `C-Space` for `@` and `2`, `Tab` for `i`, `Enter` for `m`,
and `C-\`, `C-]`, `C-^`, `C-_` for `4` to `7`). A key unbound in a table
other than root does nothing there, so only a key that did nothing
changes. Root and the modes' tables are left alone: an unbound `C-[` in
root goes to the pane as ESC. Shift, Alt or Super held with it leave it
as it is, so `prefix %` typed with Ctrl still down is not covered; so
does a prefix key, typed again.

**Checked:** a `TmuxTests` case on all six versions, with the setting at
200: `Ctrl+[` 30 ms after the prefix sends what `[` sends; at 0, or 330 ms
after the prefix, or with `prefix Escape` bound, it does not; `Ctrl+O`,
bound, does not send what `o` does. With the time check taken out, it
fails on every version. App suite: 1004 passed. fmt clean.

## TM182 · customize-mode's headings under the mouse (2026-12-28)

Gilbert, trying "Customize tmux…" from the menu for the first time, under
`tmux -CC` from Windows: a double click on Server Options asked for a "New
user option", and he could not tell what the screen was for.

That is tmux's: `mode_tree_key` makes a double click `\r`, and on 3.8 Enter
on a section's title is `window_customize_add_current`. But puritty offers
the mode from a menu to someone who has not read tmux's manual, and all of
it is folded at first.

- **A double click on a section's title, or on a key's row**, opens it when
  folded and folds it when open: Right or Left in Enter's place
  (`TmuxCustomize.customizeFolds`). Before 3.8, and on a key's row, Enter
  did nothing there. Enter typed is tmux's still, and so is a double click
  on an option. This is a difference from tmux in both looks.
- **The foot** of puritty's look names the chosen row's keys (`footOf`):
  Right or Left where there is something to open, what Enter does there,
  `/` and F1; as many as fit, and always `q`. It said Enter, d, u, C-h and q
  on every row. In tmux's look nothing is added, as it is compared with
  tmux's own screen.

**Tested**: a `TmuxTests` case on each version, and
`harness/tmuxcustomize.py` (new), real double clicks with tmux 3.2a, 3.4,
3.6a and 3.8 at once; the pictures looked at on 3.8. The app's suite is
1028.

## TM183 · A control client with no UTF-8 (2026-12-31)

tmux's map was empty on the Android emulator: its `sshd` gives the shell no
`LANG`. tmux then takes its client as one that has no UTF-8, and writes `_`
for every byte of a command's answer that is not printable ASCII
(`cmdq_print`, `utf8_sanitize`). Measured with 3.4:

| what tmux sends | such a client gets |
|---|---|
| a command's answer: `display-message`, the lists, `show-options`, `show-buffer` | `_` for a tab, and for each character that is not ASCII |
| `capture-pane -p`, `%output` | as it is |
| a notification: `%window-renamed`, `%subscription-changed` | as it is |

puritty parted the fields of its answers by tabs, so on every system and not
only on Android the map, choose-tree, the lists of buffers and clients, the
search of every pane, the keys shown after the prefix and customize-mode's keys
found nothing in them; nor did the status line before 3.2, which is asked for
and not told.

**A format goes out with `<|~|>` where its tabs are** (`Command.quoteFormat`), and the
answer's are made tabs again in the one place replies come to
(`TmuxMode.replied`), but not in a pane's screen or a buffer's text, which are not
puritty's. So what reads the answers is as it was. A subscription keeps
its tabs. A name with `<|~|>` in it would be read wrong, as one with a tab was.

**What is still lost** is tmux's: a name that is not ASCII has `_` in what is asked for, and
so has a buffer's text. `tmux -u -CC` has neither, and the user's guide says so. puritty does not
start tmux, so it cannot give `-u` itself.

**Tested**: the 56 questions with fields asked again of 2.7, 3.0, 3.2a, 3.4,
3.6a and 3.8 by `record-tmux.py`; a test that no question puritty asks holds a
tab; and `harness/tmuxmap.py --no-utf8`, 28 of 28.


## TM184 · A recalled `tmux -CC` is read from the screen (2026-12-31)

Gilbert, on a Chromebook: `tmux -CC attach`, prefix d, `tmux -CC attach`
again, and puritty asked "Start tmux control mode?", though it was started
there. In a real zsh over ssh the line typed again is not asked about, and
the one brought back with Up is: TM108 follows what is typed and knows
nothing of a line after an arrow, and asked on purpose. Recalling the
attach after a detach is what one does, so that was wrong.

At Enter, a line that is unknown is now read from the screen: the
cursor's line, with the rows it wraps over, from where the cursor was at
the line's first key. What was there before is left out, for a file shown
with no newline at its end could put `tmux -CC` before the prompt. The
place is kept as rows below the line's first and a column, which scrolling
and Ctrl-L leave as they are.

**Still asked**: an alias or a script, whose line says nothing of `tmux
-CC`; a line recalled and entered before the shell has shown it; one
pasted; and a prompt drawn again at another width.

**Tested**: a unit test of seven screens, two with such a file's words, and
zsh over ssh on Xvfb, where Up and Enter asked before.


## TM185 · puritty's menu, by a lambda on the bar (2027-01-01)

**Asked (Gilbert, 2027-01-01).** A small lambda left of the windows on the bar
of `tmux -CC`, that opens the menu Ctrl and the right button do, which is
easier; drawn rather than taken from the screen's font.

- **The bar begins with it**, three cells and a `│`, in puritty's look. A click
  with the left or the right button opens the menu with its foot on the bar,
  or under a bar at the top; another closes it. tmux's own look has no
  buttons, so none here, as with TM177's.
- **Drawn** (`Lambda.draw`) from the strokes of the icon at small sizes,
  `app/icon/puritty-small.svg`, each pixel as much of the ink as the stroke
  covers of it. A terminal's font may have no λ.
- **Its ink is the bar's**, the `+`'s and `⊞`'s gray, not the icon's amber
  (#FFB000): the shown window's tab is #FFAF00, and next to it the two would
  read as one. Under the pointer, or with the menu open, it is white on a
  lighter ground.
- While a prompt of tmux's is asked on the bar it is not there. On Windows the
  menu opens on the button's release, as Ctrl and the right button's does
  (`settings.md` ST40).

**Tested.** `TmuxTests`, on each of the six tmuxes: the bar begins with it, a
press on it sends tmux nothing, and it is gone while a prompt is asked.
`harness/tmuxmap.py` with tmux 3.8: it is drawn with smooth edges, lit under the
pointer, and opens and closes the menu, leaving nothing.


## TM186 · What a new window writes before its size is known (2027-01-01)

Gilbert, on the Chromebook over ssh: a new window of `tmux -CC` had zsh's `%` at
the left and the prompt at column 80 of 158.

A window's layout is asked for when tmux says it is shown, so what its
program writes first can be read before the answer. Its terminal was then made
80 by 24. zsh begins with a mark and blanks to the end of the line, then a
carriage return and its prompt: 158 columns of it wrapped at 80, the prompt
went on the second row, and the resize to 158 joined the two rows. A local tmux
mostly answers first; a slow link does not, and a window made unseen
(`new-window -d`) never did.

- **The guess is the size puritty asked tmux for** (`wantedSize`), which a window
  made by this client has.
- **A guess that was wrong is mended.** Another client may have sized the
  window. Each guess is kept (`guessed`) until the layout says the pane's size;
  if it is another, the pane is read again with its history (`recapture`, as
  after a pause), unless that is asked already.

**Tested.** `TmuxTests`, on each of the six tmuxes: such a prompt is at the left;
a pane of the size guessed is not read again, one of another is, once.
`harness/tmuxmap.py` with tmux 3.8: a window made unseen, then shown, which the
build before draws as Gilbert's picture.

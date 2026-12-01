# 16 · A security review of the terminal side (2026-11-30)

Gilbert asked, on 2026-11-30, for a review of all of Geng's and puritty's
source for security problems, and for the ones that need no decision of his
to be fixed. This file is the terminal side: what a program in a pane, a
host, a tmux server, a dropped file or a link can make puritty do. The SSH
client's findings are `docs/ssh-client.md` SC47; Geng's are geng-lang's
`docs/security-review-2026-11-30.md`. The earlier code reviews (01 to 15)
were taken as known, and each finding below was checked against the code
before anything was changed.

The attacker throughout is the bytes a terminal is given: a program's
output, a host's, a tmux server's, or a name (a file's, a window's) a program
chose.

### P1 · Control mode is entered without asking, by default
- Where: `app/src/TmuxMode.geng`, `[tmux] start = "always"` (`docs/tmux.md` TM112)
- What: any program that prints `ESC P1000p` puts the tab in control mode
  when it is not asked about. TM112 chose "always" as the default.
- **Not done, Gilbert's.** Recommended: ask unless there is evidence the
  user started tmux (P8's expectation, a line typed with `tmux -CC` in it).

### P2 · A control stream could make terminals without bound
- Where: `app/src/TmuxMode.geng`, `feedPane`, `sizePane`
- What: each `%output` or layout naming a pane not seen made a terminal for
  it, so a stream naming a million panes made a million terminals.
- **Fixed.** A session keeps at most 1,024 panes (`maxPanes`); a pane past
  that is not made. Test: "a stream naming more panes than a session keeps
  makes no more terminals than that", on all six tmux versions.

### P3 · A cluster no font has asked the platform on every cell
- Where: `packages/text/src/Ext/puritty_text.c`, `fallback`
- What: the cache is keyed by a cluster's code points (X14), so a program
  printing a letter followed each time by a different set of marks that no
  font has asked fontconfig once a cell, synchronously, about a millisecond
  each: a screen of them took seconds a frame. The cache also grew without
  bound.
- **Fixed.** A cluster that no face has has each of its code points asked
  about alone, once ever (`fnone`); a later cluster holding one that no face
  has is answered without a question. Both tables are begun again past
  65,536 entries. By reading and by the gates: puritty's tests do not reach
  the fallback, which needs the platform's fonts.

### P4 · Kitty placements and tiny images without bound
- Where: `vt/src/Vt/Kitty.geng`, the placement path, `addImage`
- What: each new placement walks all the others, and placements that move
  no cursor (`C=1`) or are virtual (`U=1`) are never pruned, so 100,000
  `a=p` made the parser's work grow with their square. The image limit
  counts pixels, so a million 1x1 images fit under it.
- **Fixed.** A screen holds 4,096 placements (`maxPlacements`) and 4,096
  images (`maxImages`); one past either is refused with `ENOMEM`, as Kitty
  refuses past its memory. Two tests in vt's KittyFiles; vt passes 252.

### P5 · A dropped file's name ran commands in fish and PowerShell
- Where: `app/src/Drop.geng`, `quoted`
- What: on POSIX a name went in single quotes with `'` as `'\''`. fish reads
  `\'` inside single quotes as an escaped quote, so a file named
  `a\'; calc #` ran `calc` when dropped on a fish tab. On Windows a name went
  in double quotes, and PowerShell (the default, V54) expands `$(…)` inside
  them: `$(calc).txt` ran `calc`.
- **Fixed.** On POSIX, `'` and `\` are written as `\'` and `\\` outside the
  quotes, which sh, bash, zsh and fish all read the same way. On Windows a name holding `$`
  or a backtick goes in single quotes with `'` doubled; other names keep the double
  quotes, which `cmd` reads too. Two tests.

### P6 · The control-mode entry's `%end` can be guessed
- What: a program that can guess the command number can end a reply early
  with a `%end` line of its own.
- **Not done, Gilbert's:** a fix changes how commands are numbered, which
  tmux decides, or reads every reply's guard line too.

### P7 · Synthetic X events were taken as the user's
- Where: `packages/x11/src/Ext/puritty_x11.c`, `drain`
- What: any X client could `XSendEvent` a key press to the window, which
  then typed into the shell. xterm drops them by default (`allowSendEvents`).
- **Fixed** (Gilbert asked for it, 2026-11-30). A key, button or motion
  event with the sent bit is dropped before the input method sees it, and
  the diagnostic log says so once; `PURITTY_SENT_EVENTS=1` takes them.
  Measured with `xdotool` on Xvfb, a shell running `cat > file`: text sent
  with `type --window` to an unfocused window reached the file before, and
  does not now, and does with the variable; text through XTEST arrives
  in all three. `xdotool --window` uses XTEST when the window has focus,
  so the puppets type either way (`puppet.py` 3.8 passes 48 of 48 with
  the variable and without); they set it so that a run whose window lost
  focus still types. `puppet.py` (3.8, 2.7), `ime.py` (16 of 16),
  `compose.py` and `keymaps.py` pass on the new build. A client using XTEST
  is told apart from the user by no window, so this narrows the hole and
  does not close it. Windows has the same shape (a message posted to the
  window, or `SendInput`), and is not changed.

### P8 · An expected control-mode entry stayed expected
- Where: `packages/tmux/src/Tmux/Control.geng`, `expect`
- What: after a line holding `tmux -CC` was typed, control mode was expected
  until it came. If that tmux failed, an entry any program wrote later (a
  background job, `wall`) started control mode unasked.
- **Fixed.** The expectation ends at the second line feed the terminal shows
  without the entry (the echo of the line is the first). Two tests in the
  tmux package's suite, now 163.

### P9 · Selecting an option in customize mode ran what it said
- Where: `app/src/TmuxMode.geng`, the customize detail's expansion
- What: a string option whose value held `#` was sent to `display-message`
  to be shown expanded. `#(…)` there runs a shell command, and a `@` option
  is set by any program in a pane.
- **Fixed.** A value holding `#(`, `E:` or `T:` (which expand another option)
  is shown as it is. By reading: no test reaches the detail's expansion.

### P10 · A completed window name was read as commands
- Where: `app/src/TmuxPrompt.geng`, `targetCompleted`
- What: a program names its window (`allow-rename`), and Tab before 3.2
  wrote the name into the line as it was, so a window named
  `x; kill-server` ran `kill-server` when the user pressed Enter on what
  looked like a target. Stock tmux does the same.
- **Fixed.** A name with a character tmux's parser reads (a space, `;`,
  quotes, `\`, `$`, `~`, `#`, braces) is completed in single quotes; one
  holding `'` is not completed; a prefix shared by several stops before
  such a character. Test.

### P11 · A selection piece longer than the server takes
- Where: `packages/x11/src/Ext/puritty_x11.c`, `PIECE`
- What: answers went in 256 KiB pieces; without BIG-REQUESTS the longest
  request is 262,140 bytes, and xcb closes the connection on a longer one,
  the window going with it: a large paste request ended puritty.
- **Fixed.** A piece is the smaller of 256 KiB and the server's longest
  request less a header. By reading: no server here lacks BIG-REQUESTS.

### P12 · Unchecked allocations on Windows
- Where: `packages/win32/src/Ext/puritty_win32.c`, nine `malloc`, `calloc`
  and `realloc` calls
- **Fixed.** Each goes through `must()`, a crash that says so, as
  puritty-x11's do, rather than a write through NULL.

### P13 · A `mailto:` link could attach a file
- Where: `app/src/Links.geng`, `click`
- What: a Ctrl+click opened a `mailto:` at once; some mail programs attach
  the file a `?attach=` names (CVE-2020-11879), and `body=` and `cc=` are
  the program's words.
- **Fixed.** A `mailto:` with a query is shown first and opened by a second
  Ctrl+click, as a `file:` link is; one without opens at once. Test.

### P14 · OSC 52 wrote the clipboard from any tab
- What: a program in any tab, shown or not, focused window or not, replaced
  the clipboard; a hidden tab's writes were kept and made when it was
  shown (MB6).
- **Fixed** (Gilbert's decision, 2026-11-30). A write is kept only when
  `[clipboard] osc52_write` is `"allow"` (the default), the tab is the one
  shown and the window has focus; otherwise it is dropped when the program
  makes it (`ClipQueue.admitted`), and the diagnostic log says so. Reads
  keep `osc52_read`. Test: "a write is dropped when made where a program
  may not write, and a read kept". `docs/user/copy-and-paste.md` says it.

## Gilbert's decisions (2026-11-30)

Walked through one by one after the fixes. F1 is built (`docs/ssh-client.md`
SC48) and P14 (above); P6 is next.

- **F1:** a login with nothing proved is refused by default, as PuTTY's
  `SshNoTrivialAuth` does; a host setting allows it for a server meant to
  work so.
- **P14:** an OSC 52 write is taken only from the tab shown while the
  window has focus, and `[clipboard] osc52_write = "allow" | "deny"`
  (default `"allow"`) turns writes off.
- **P1:** `start = "always"` stays as it is: the setting is the user's
  choice, and the user guide says what it allows.
- **P6:** measured first: across the 33 tmuxes, each field puritty asks
  for set from inside a pane to text holding a newline and `%end`, and
  what each version writes recorded; a field that gets through is asked for
  quoted (`#{q:}`, or another form where a version lacks it) and decoded.
  If none gets through, that is written down and P6 closed.

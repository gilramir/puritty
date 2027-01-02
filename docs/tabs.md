# Local tabs

Several sessions in one puritty window, each a local shell or an ssh
session, with a tab bar and keys to move between them. Gilbert, 2026-11-11:
"Let's do tabs first", after the survey (`docs/research/reports/Terminal
tabs survey.md`), Terminator's notes (`docs/terminator.md` TA1 to TA4) and
the checks round that prepared for it (`vt-core.md` §VC58, §VC59,
`tmux.md` TM33, TM34).

## TB1 · What the first version does, and the order

The survey's must-do list, ranked, and what Gilbert saw on his colleague's
screen (TA4: ten to twenty tabs, each renamed to a letter or two, cycled
from the keyboard, some running tmux), give the first version:

1. **Several sessions in one window** (step 1). `Ctrl+Shift+T` opens a tab:
   the shell, or in an ssh tab another session to the same host;
   `Ctrl+Shift+W` closes the active tab; `Ctrl+PgUp` and `Ctrl+PgDn` go to
   the tab before and after, `Ctrl+Shift+PgUp` and `Ctrl+Shift+PgDn` move
   it. A tab whose program ends closes; the window closes with its last
   tab. Each tab keeps its own terminal, scrollback, selection, search,
   character set and colors (an ssh host's own, `[hosts.NAME]`), and its
   ssh session or tmux control mode; background tabs keep reading, so
   nothing waits behind the one shown.
2. **The bar** (step 1). A row of the window below the terminal, shown
   while there are two tabs or more (`[tabs] bar = "auto"`, or
   `"always"`). Each tab as wide as its title, which is the host's name for
   an ssh tab, else the program's title, and the user's name once renamed.
   The active tab unmistakable in both looks: puritty's (the tmux tab bar's
   colors, TM22) and a plain one, square tabs as most terminals draw
   them (`[tabs] look = "plain"`, as `[tmux] look`).
   A click selects a tab; a middle click closes it (`[tabs]
   middle_click_closes`, on).
3. **Marks** (step 1). A background tab that rang its bell shows `!` and
   red, one that printed shows its activity, as tmux's tabs do (TM30).
4. **Rename** (step 2). One key away (`Ctrl+Shift+R`) and a double click on
   the tab: a name of one letter is the colleague's normal; it stays over
   whatever the program sets as its title, and an empty name gives the
   program's title back.
5. **Closing safely** (step 2). Asked only when it matters: an ssh tab whose
   connection is open, a local tab whose shell is running something in the
   foreground. Needs the foreground process of a pseudo terminal from
   `os` (Linux: `tcgetpgrp` on the pty against the shell's process group).
6. **New tab where I am** (step 2). A local tab opens in the active one's
   directory: OSC 7 when the shell says it, else the shell's own directory
   (Linux: `/proc/PID/cwd`), from `os`.
7. **Every tab key rebindable and removable** (step 3), the survey's first
   must-do: a `[keys]` table naming each action's chord, an empty one for
   none, so that Ctrl+PgUp and the others can go back to vim or tmux.

After the first version, in the survey's order: per-host tab colors,
restore on restart, reopening a closed tab, broadcast to several tabs,
dragging to reorder, the bar at the top, "move this tab to a new window"
as a reconnect. Tear-off and tab groups are not planned (the survey's
"must avoid").

## TB2 · How it is built

**One window, several sessions, the shown one in the model.** `Main.Model`
holds the window's state and the active session's (its terminal,
scrollback, selection, ssh screen, tmux state, character set, outbox). A
new field holds the other tabs, each its `Backend` and its session's
fields. Switching tabs swaps them: the active session's fields go into its
tab, the chosen tab's come out, and the window draws every cell. Feeding a
background tab swaps it in for the feed and out again, so every path that
reads a session (`feed`, the ssh notices, tmux control mode) is the one
code, not a second copy for background tabs. The loop races every tab's
`read` and, where its outbox is not empty, its `writable`, beside the
window's events and the timer, as it races the one backend now.

**The bar is a row the terminal gives up.** With the bar shown, each tab's
terminal is one row shorter than the window, and the bar is drawn in the
last row as overlay records after the cells, as the scrollbar and the
dialogs are (`Dialog`). Every tab's terminal and backend are told the
size, shown or not, so that a switch needs no resize.

**Keys under tmux control mode.** A tab running `tmux -CC` has tmux's
windows as its own tabs (TM18), and today `Ctrl+Shift+T` and
`Ctrl+PgUp/PgDn` act on them. *Leaning:* in such a tab they keep acting on
tmux's windows, and the local tabs are reached with the bar, or with the
same keys plus Alt; once `[keys]` exists, each is the user's to set.
To be settled with Gilbert.

**The bar's place.** At the bottom in the first version, as tmux's is by
default; at the top later (the frame's cells would move down a row, which
`Vt.View` does not do yet).

**Invariants from the first line** (`tmux.md` TM34): the tabs' list and the
index of the shown one are a record whose type says the index is inside
the list, and each tab's fields are one record, never parallel arrays.

## TB3 · Step 1, built (2026-11-11)

TB1's items 1 to 3 are built, in `app/src/Main.geng` (its TABS section)
and `vt`; the user's side is `docs/user/tabs.md`.

**How the model holds them.** `Model` keeps the shown session as before,
with `tab : TabInfo` (id, name, host, the marks) and `remote`, the
shown tab's `Backend`. The others are a `Tab` record each (the session's
fields and its `TabInfo`), in `tabs : Builder (Maybe Tab)`, a slot per tab
that is `Nothing` once the tab is shown or closed, and `order : Array Int`,
the tabs' ids in the bar's order, the shown one's among them. Not TB2's
"one record whose type says the index is inside": a `Tab` holds values
written in place (the terminal, the outbox), and an `Array` of them can be
neither sliced nor popped under ownership, so the slots are reached with
`Builder.swap` and `Builder.get` by an index found from the id, and every
lookup that misses (`slotOf`, `shownAt`) answers `Nothing` and the action
is dropped, never a crash. Each tab's fields are one record (`Tab`), as
TB2 asked.

**One code for every tab.** `atTab id work` swaps a hidden tab into the
model, runs `work` (the same `feed`, ssh notices and tmux code the shown
tab runs), and swaps it back; the loop races each hidden tab's `read`, and
its `writable` while its outbox holds bytes (`Behind`, `BehindWritable`).
A hidden tab's output sets its activity mark, and a bell its bell mark,
from a count of BELs the terminal now keeps (`Vt.Term.bells`, wrapping at
a million), compared before and after the feed.

**Size.** The window's rows (`windowRows`) are the terminal's plus the
bar's (`barRows`: one with two tabs or more, or with `[tabs] bar =
"always"`). `relayout` gives every tab, shown or not, the same columns and
rows, terminal and backend, so a switch draws without a resize. The bar is
drawn as overlay records after the cells, in the row below the terminal,
which `Vt.View` gives room for with `shadowIn cols rows windowRows` (the
size record names the window's rows, not the terminal's; a change of
the terminal's own size keeps the bar's rows below it, docs/renderer.md
R35).

**Keys.** As TB1 lists them, with TB2's leaning taken: in a tab under
`tmux -CC`, Ctrl+Shift+T and Ctrl+PgUp/PgDn stay tmux's, and Ctrl+Alt+
PgUp/PgDn go to puritty's tab before and after, from any tab. With one
tab, Ctrl+PgUp/PgDn go to the program, as before tabs. Gilbert,
2026-11-11: "The keys are fine for now"; `[keys]` (step 3) makes them the
user's.

**Settings.** `[tabs] bar` (`"auto"`, `"always"`), `[tabs] look`
(`"puritty"`, `"plain"`) and `[tabs] middle_click_closes` (on), on the
settings window's Window page, in English and Korean, each applying at
once (a change of `bar` lays every tab out again).

**Measured.** `bench/tabs/show.py` on Xvfb, with `/bin/sh` in each tab:
three tabs each wrote its own file; Ctrl+PgUp then typing wrote in the
second tab's shell; a background job's output and bell marked its tab red
with `!`; Ctrl+Shift+PgUp moved the shown tab; Ctrl+Shift+W closed one
and the next shown took the keys; `exit` closed its tab, and the last
`exit` ended puritty. The same with `--tabs 'bar = "always"\nlook =
"plain"'`: the bar shown over one tab from the start, square tabs. On
Windows (beelink1, `cmd.exe`, keys sent with `keybd_event`): Ctrl+Shift+T
opened a second `cmd.exe` on the bar, Ctrl+PgUp went back to the first
(each wrote its file), and two Ctrl+Shift+W ended puritty. Every gate the
change could move passes unchanged: view, pixels, replay, keys, mouse,
events, ime, settings, hosts, sshwindow, ssh, reload, the app's 104 unit
tests, perf within its record, and every tmux scenario.

**Not yet.** Steps 2 and 3 (rename, asking before closing, a new tab in
the same directory, `[keys]`), and everything after the first version.

## TB4 · Step 2, built (2026-11-11)

TB1's items 4 to 6.

**Rename.** Ctrl+Shift+R, or a second click on the same tab within half a
second, opens a box over the screen (`Dialog`, as the ssh questions are)
holding the tab's name; Enter names it, Esc leaves it, and an empty name
gives the program's title back. The box takes the keys and what the IME
commits while it is up; a name is kept to 40 characters with control
characters dropped. The name is the tab's `TabInfo.name`, which the label
already put before the host's and the title (TB3), so a tab named `dm`
running tmux stays `dm`. Measured: Ctrl+Shift+R then `dm` and a double
click on another tab then `a` gave the bar `a`, `dm`, and the named tab's
shell took the next line.

**Closing safely.** Ctrl+Shift+W and a middle click (which shows the tab
first) ask only when it matters: an ssh tab whose session is up (started,
not ended, not failed), or a local tab with a program in front of its
shell, named in the question ("sleep is running in it."). An idle shell
closes at once, as the survey asks. When puritty cannot tell, it asks and
says why. Enter or Y closes; Esc or N keeps it. `[tabs]
ask_before_closing` (on) turns the asking off. What runs in front comes
from geng-lang's new `Os.Process.foreground` (`m3-os.md` §OS32,
Dnene45): the terminal's foreground process group against its session on
Linux, the newest running child of the shell on Windows; `Backend.busy`
asks it, and an ssh backend answers `Nothing`. Closing the window itself
does not ask yet.

**New tab where I am.** A new local tab starts in the shown tab's
directory: `Backend.directory`, from `Os.Process.directory` (§OS33,
Dnene46): `/proc/SID/cwd` on Linux, the process's current directory read
from it on Windows, so `cmd`'s `cd` counts and PowerShell's `Set-Location`
does not (a PowerShell tab's new tab opens where it started). When it
cannot be read, the program's own directory, as before. An ssh tab's new
tab is another session to the host, in the host's home. OSC 7 is not read:
the shell's own directory needs no shell setup, and OSC 7 would only add a
remote shell's directory, which a local new tab cannot use.

**Measured.** `bench/tabs/show.py`, extended: `cd /usr/share` then
Ctrl+Shift+T, and the new tab's `pwd` said `/usr/share`; `sleep 30` then
Ctrl+Shift+W asked "sleep is running in it.", Esc kept the tab and its
shell took the next line after Ctrl+C, and the idle shell then closed at
once. On Windows (beelink1, `cmd.exe`): `cd /d C:\Windows` then
Ctrl+Shift+T, and the new tab's `cd` said `C:\Windows`; `ping -n 30` then
Ctrl+Shift+W asked "PING.EXE is running in it.", Esc kept it, and after
Ctrl+C the idle tab closed at once, then the last.

**Seen, not done.** On Windows a `cmd.exe` tab's label is its title,
`C:\WINDOWS\system32\cmd.exe` cut to 24 characters; a name, or the
program's file name for a title that is a path, would read better.

## TB5 · puritty's own text in the interface font (2026-11-11)

*Gilbert, 2026-11-11:* the "Close this tab?" box was in the terminal's
monospace font; puritty's own messages should be in a proportional one, as
the settings window's are, to set them apart from the terminal's text, and
the tab names too.

Every one of them was already drawn with the settings window's text
records (`SettingsGui.text`, `Dialog`), which ask for the *interface
font*, but only the settings window told the renderer which font that is
(`Text.interfaceFont`, `settings-gui.md`); in the terminal's window the
renderer fell back to the terminal's font. The window now names it at its
start, before anything is drawn: Segoe UI on Windows, `sans-serif` on
Linux (`Platform.interfaceFont`). That moves all of puritty's own text over
the terminal at once: the ssh questions and the ssh screen's box (SC23),
the search bar, the rename box, the question before closing, tmux's
prompts in puritty's look (TM25), and the tab bar, whose tabs were already
measured in it (`Text.width`) and now fit their names exactly.

**Measured.** `bench/tabs/show.py`'s pictures on Xvfb, and a screenshot on
beelink1: the question and the tab names proportional, the terminal's text
monospace. No gate moved: pixels 46, view 345, sshwindow 9, reload 15,
hosts 13, ime 14, events 13 — none of them pictures puritty's own text in
the terminal's window, which is why the fallback went unseen.

## TB6 · Step 3, built: the `[keys]` table (2026-11-11)

TB1's item 7, the survey's first must-do: every key puritty takes for
itself is named in `[keys]`, and an empty entry gives the key back to the
program, so that a user whose tmux or vim wants Ctrl+PgUp, or the
colleague's tmux prefix, loses nothing to puritty.

| entry | default | |
|---|---|---|
| `new_tab` | Ctrl+Shift+T | puritty's under `tmux -CC` too (TB50) |
| `close_tab` | Ctrl+Shift+W | |
| `rename_tab` | Ctrl+Shift+R | |
| `color_tab` | none | TB9: the tab's menu has it |
| `reopen_tab` | Ctrl+Alt+Shift+T | TB11; with nothing to reopen, the program's |
| `next_tab`, `previous_tab` | Ctrl+PageDown, Ctrl+PageUp | tmux's windows under `tmux -CC`; the program's with one tab |
| `next_tab_always`, `previous_tab_always` | Ctrl+Alt+PageDown, Ctrl+Alt+PageUp | puritty's tabs from any tab |
| `move_tab_right`, `move_tab_left` | Ctrl+Shift+PageDown, Ctrl+Shift+PageUp | |
| `copy`, `paste` | Ctrl+Shift+C, Ctrl+Shift+V | |
| `paste_selection` | Shift+Insert | |
| `search` | Ctrl+Shift+F | |
| `settings` | Ctrl+Comma | |

Copy, paste, search and the settings are in it as well as the tabs' keys:
they take keys from programs the same way, and the table cost nothing more
for them.

**Names.** `Chord` (`app/src/Chord.geng`) reads `Ctrl`, `Shift`, `Alt`,
`Super` (or `Control`, `Win`) in any order and case, then a letter, a
digit, a named key (`PageUp`/`PgUp`, `Home`, `Insert`, `Tab`, `Comma`,
`F1` to `F24`, and the others in its table) or one punctuation character;
`Ctrl++` is Ctrl and the plus key. It writes them back one way
(`Ctrl+Alt+Shift+Super+Key`), which is what the settings window shows and
writes. A key matches with exactly its modifiers; a letter in either case;
punctuation by the key its unshifted character is, so `Ctrl+Shift+Comma`
holds where Shift makes the comma `<`; the keypad's Insert, PageUp and
PageDown are those keys. A name that is no key is reported with its line,
in English and Korean, and the default kept, as every setting's is. When
two entries name one key, the first in `tabAction`'s order has it.

**The settings window** has a Keys page, between Clipboard and Program,
each entry a text field (`Schema.KeyChord`) checked as it is typed. The
settings gate's way to the Hosts page passes one page more, and the unit
tests count the pages from `Schema.pages` rather than a number. A field
that takes the key pressed, as Windows Terminal's does, would be kinder
than typing a name; not built.

**Measured.** `bench/tabs/keys.py` on Xvfb with `new_tab = "Ctrl+Alt+N"`
and `next_tab = ""`: Ctrl+Shift+T and Ctrl+PageDown reached the shell
(`cat -v` read `^[[116;6u^[[6;5~`, the keys as the program's), Ctrl+Alt+N
opened a tab whose shell took the next line, and Ctrl+PageUp, still
bound, went back. With the defaults, `bench/tabs/show.py` and
`bench/search/show.py` (Ctrl+Shift+F, Ctrl+Shift+C) are unchanged; the
app's tests are 110 with `Chord`'s six; settings 20, keys, paste, select
and pointer pass.

## TB7 · Step 2's loose ends (2026-11-11)

**Closing the window asks too.** The close button, or the system closing
the window (`Window.Close`: X11's `WM_DELETE_WINDOW`, Windows' `WM_CLOSE`),
now asks as Ctrl+Shift+W does (TB4), over every tab, shown or not: each
busy tab is a line of the question, its label and what runs in it
("dm: sleep is running", "box: the ssh session to box is open"), six at
most and "and N more". With no tab busy, or `[tabs] ask_before_closing`
off, the window closes at once. `busyWhy` is the one test for a tab, shown
or hidden.

**A failed ssh tab's Esc closes the tab, not the window.** On the ssh
screen, Esc, or Enter after a failure, set the window's `closed`, which
with tabs ended every other tab too. It is `closeShown` now: that tab
goes, and the window only with its last. The loop goes on with the
backend of the tab then shown, not the one that went.

**A Windows program's path in a title is cut to its name.** `cmd.exe`
titles itself with its path (`C:\WINDOWS\system32\cmd.exe`, and
`... - ping -n 30 127.0.0.1` while a command runs), which the bar cut to
24 characters of the path. `shortTitle` puts the program's name for a
first part that is a path ending in `.exe`: `cmd`, `cmd - ping -n 30
127.0.`. Other titles are as they were.

**A regression from step 3, found here.** The hosts gate's two cases that
reach the Hosts page by its place in the settings window's sidebar
(`double-click-host`, `settings-connects`) failed since the Keys page
(TB6) moved it a row down; the gate was not run then. They now take eight
Downs and click at 321, and pass (13).

**Measured.** `bench/tabs/show.py`: with `sleep 30` in a tab not shown,
the window's close request (`bench/tabs/wmclose.py`, the client message a
window manager sends, since Xvfb has none and xdotool's `windowquit` asks
one) brought "Close the window? dm: sleep is running", Esc kept it; a
second puritty with an idle shell closed at once. On Windows (beelink1,
PowerShell's `CloseMainWindow`): "cmd - ping -n 30 127.0.: PING.EXE is
running", the bar reading `cmd - ping -n 30 127.0.` and `cmd`, and Esc
kept the window. sshwindow 9, hosts 13, events 13, the app's 110 tests.

## TB8 · An ssh tab's session ending, and dropping (2026-11-11)

**`exit` in an ssh tab ended the whole window.** `sshNoticed` set the
window's `closed` when a session ended as it should, which was right with
one session a window and wrong with tabs: `exit` typed into an ssh tab,
shown or not, ended puritty and every other tab, with status 0. Measured
on the code before this (`bench/tabs/ssh.py`): after `exit` in the second
of two ssh tabs, "puritty is ended, status 0", the first tab's shell gone.
Now the callers decide (`endsSession`): the shown tab goes by
`closeShown`, which ends the window only with its last tab, its ssh exit
status the window's as before; a tab not shown goes by `endTab`.

**A dropped session keeps its tab** (the survey's must-do 4, and its
must-avoid "closing an ssh tab the moment the connection drops"). A
session ends as it should only with its shell's exit status
(`Session.Exited`) before `Session.Ended`. One that ends without it
dropped: the network went, the server or its session process was killed.
It keeps its tab and its scrollback, with puritty's screen up ("The
session could not go on", Enter to close, R to connect again), as a
failure to connect did already. This holds with one tab too: a dropped
connection used to close the window; it now waits for Enter or R.

**The bar marks it.** A tab whose session failed or dropped shows `×`
before its name, in red (`0xFF6B6B` on a background tab, dark red on the
shown tab's amber), until it reconnects (`sessionLost`).

**Measured,** `bench/tabs/ssh.py` against a local sshd: two ssh tabs, `exit`
in the shown one closes it and the window stays; `exit` after `sleep 2` in
a tab not shown closes that one, and the shown tab's shell takes the next
line; a third tab's `kill -9 $PPID` drops its connection: the window stays,
the bar reads `box` and `× box`, and R reconnects it, its shell writing
the next file, the mark gone; `exit 5` in the last tab ends puritty with
status 5. sshwindow 9 and hosts 13 pass, unchanged.

## TB9 · Per-host tab colors (2026-11-12)

The survey's first item after the first version (its "should" list, item
1): "Per-host tab color from the host list, settable per tab at runtime",
as MobaXterm, Royal TS and Windows Terminal's `tabColor` do it, and as
GNOME Terminal, Konsole (since 2011) and Terminator users have asked, a
red tab for production their usual case. Gilbert, 2026-11-12: "Next on the
tabs survey's list is per-host tab colours"; and in American spelling
(`settings.md` ST31).

**A host's color.** `[hosts.NAME.colors] tab = "#rrggbb"`, beside the
host's `foreground` and `background`, and **Tab** on its page of the
settings window. Every tab of the host takes it: the window's first, and
each Ctrl+Shift+T opens there. A tab keeps its host's name
(`TabInfo.hostName`), from `Config.hostName`, which `Hosts.session` sets
for any host's window whichever client connects: the built-in client's
`config.remote` was not enough, since an OpenSSH host's window starts its
new tabs by running its `ssh` command again and knows no host otherwise.
The color is looked up in the settings in force each time the bar is
drawn, so a change in the settings window recolors the tabs at once.

**A tab's own.** `TabColor` is the host's, one picked, or none over the
host's. A box asks (`Dialog`, now with a row of swatches and `swatchAt`
for a click): eight colors on keys 1 to 8, 0 for none, H for the host's in
a host's tab, the one in use framed; a click on a swatch picks it, Esc or
a press elsewhere leaves. It is reached three ways:

- the menu has **Rename tab…** and **Tab color…** after New window, so
  Ctrl and the right button reach them anywhere, and the Windows system
  menu has them too (built for Windows, not yet tried there);
- the **right button on a tab** shows that tab and opens the menu over it;
- `[keys] color_tab`, **empty by default**: the survey's first must-do is
  keys not taken from programs, and Windows Terminal binds no key to its
  color picker either.

Restoring tabs (the next item) will carry the picked color with the name.

**How a colored tab is drawn.** Filled with its color; the tab shown at
full strength with a line of its text's color along its top, the others
three fifths the color over the bar's gray. Its text is dark on a light
color and white on a dark one (`Dialog.contrast`). Its marks move to a dot
at its end, since a red fill would hide the bell's red tab: red ringed in
white for the bell, the text's color for output; the `!` and `×` before
its name stay. A tab without a color is drawn as before, in both looks.

**The menu's order moved the hosts gate.** Its `menu-connects` case went
four items down to reach the first host; with the two tab items it goes
six (`harness/hosts.py`).

**Measured,** `bench/tabs/color.py` on Xvfb, reading the bar's fills from
the window's picture: a built-in-client host `prod` with `tab =
"#c62828"` against the local sshd, two tabs, both red (`#c62828` shown,
`#862727` not); the right button on the first tab, Tab color…, 4: green
`#2e7d32`, and its shell took the next line; the key (`Ctrl+Alt+K` set
for the run), 0: amber, as an uncolored tab shown; a bell in the red tab
not shown: its dot; H: red again; the file's color changed to `#6a1b9a`:
both tabs purple, without a restart; an OpenSSH host `lab` (a stand-in
`ssh` running a shell) with `#1565c0`: its two tabs blue. App tests 112,
with two for the host's `tab` (read; a value that is no color reported and
left out).

## TB10 · Restoring tabs when puritty starts (2026-11-12, Dnene50)

The survey's second item after the first version: "Restore tabs on
restart, in order, with names and colors, by reconnecting host entries"
(Ghostty's session manager, 689 votes; Windows Terminal's persist and
restore, 254). Gilbert, 2026-11-12, on four questions:

- **Off by default**, as Windows Terminal: `[tabs] restore = true`, on the
  Window page, in English and Korean, applying at once (on: the window's
  tabs are saved from then; off: what it saved is forgotten).
- **A window closed by its button comes back only when it was the last
  open**, since closing the last is quitting (Ptyxis, Windows Terminal).
- **A restored ssh window connects every tab at once**, so tmux and logs
  in background tabs run and mark the bar.
- **Scrollback is not kept in this step**, only where each tab was; to be
  measured before it is (Windows Terminal's 178-vote request).

**One process to a window.** puritty has no process that owns every
window, so each window keeps files of its own in the state directory
(`$XDG_STATE_HOME/puritty/windows`, `~/.local/state/...`, or
`%LOCALAPPDATA%\puritty\windows`): `ID.toml`, its tabs, and `ID.lock`,
locked for the window's life with geng-lang's new `Os.File.tryLock`
(`m3-os.md` §OS35, Dnene49). A lock that can be taken says that window is
gone, however it ended, a crash or a kill included, with no pid to be
reused. A plain `puritty`, with restoring on, claims the first saved
window whose lock it can take: it keeps the lock and becomes that window,
so two starting at once never claim the same one. When another waits, it
starts `puritty restore`, which claims one and starts the next in turn,
or, finding none, ends without a window. `puritty --host`, `shell`, `ssh`
and the host list start what they ask for and do not claim; a window
started with a program on the command line is not kept.
*2026-12-31*: a session the host list became was not kept either, by an
oversight; it is now, on every system. On Android the first window always
begins so (`android.md` AN18).

**What is kept** (`app/src/RestoreFile.geng`, its tests in the app's
suite): the window's host, if its tabs are sessions to one (a window's
tabs are all one host's, or all local); its columns and rows; which tab is
shown; and each tab's name, its color (TB9: absent for the host's, `#rrggbb`,
or `none`) and, for a local tab, the directory its shell is in, read as
Ctrl+Shift+T reads it (TB4). The window looks every five seconds and
writes only when something changed, to a file beside the state and moved
over it, so a crash leaves the last whole state. A `cd` is kept within
five seconds; so is everything else.

**How it ends** (`savedAtEnd`): a window lost, as at logout when the
display goes, is saved once more and kept; one closed by its button (the
window's close, or Enter on the question before closing it) keeps its
state only when `Restore.others` finds no other window's lock held, and
otherwise forgets it; one whose last tab ended, by `exit` or Ctrl+Shift+W,
forgets it. Windows' logoff sends `WM_QUERYENDSESSION`, which puritty
leaves to the system, so the process ends as killed, and is kept. A
desktop that closes windows one by one with `WM_DELETE_WINDOW` at logout
would keep only the last of them; none tried here does.

**A restored window** starts as `--host` would for its host (its look,
its client), at its size; its first tab in its directory; then its other
tabs (`openTabWith`, Ctrl+Shift+T's code with a directory, name and color
given), and shows the one that was shown.

**Found on the way: two logins at once corrupted PuTTY's curves**
(`ssh-client.md` SC25). The first restored host window failed both
logins, the server refusing two signatures; PuTTY's elliptic curves are
not safe to use from two threads, and ssh-crypto signs on threads. One
lock over them fixed it.

**Measured,** `bench/tabs/restore.py` on Xvfb, the state directory under
the work directory, and only the puritty processes it started ever
killed (each carries its `XDG_STATE_HOME`): three local tabs in three
directories, the second `dm` and green and shown, killed with SIGKILL,
and `puritty` again: the same three, the shown tab's shell in the second
directory, the others in theirs, one window. Closed by its button as the
only window: its state kept, and the next start brings it back. Every
shell ended with `exit`: nothing kept, and the next start is one shell in
the program's directory. Two windows, one closed by its button while the
other runs: that one forgotten, one kept. Two killed: one start opens
both. A host window of the built-in client, tabs `web` and `db`, killed:
restored, both log in, and each shell writes its file. `puritty restore`
with nothing waiting ends with status 0 and no window. App tests 116, with
four for the file's format.

On Windows (beelink1, in the desktop session, its own `LOCALAPPDATA` and
`--config` so that nothing of the user's is touched, `cmd.exe` in each
tab): a saved window of three tabs in `C:\Windows`, `C:\Users` and
`C:\Windows\System32`, two of them named and colored, opened again, and
five seconds later the window had written it back with each `cmd.exe`'s
directory read from the process (TB4), the names, the colors and the
shown tab as saved. Killed (puritty first, then the programs its tabs
left): its files kept, and the next start claimed them and restored it
again. `CloseMainWindow` with it the only window: kept, and restored on
the next start. A first try killed the tabs' programs first; puritty saw
every tab end and forgot the window, as it should.

**A host window's host is its tabs'.** The window's host is read from
its tab (`TabInfo.hostName`), not from the settings in force: a settings
change reloads them from the file, which names no host, and a host's
window saved after one was saved as local, its ssh processes' directories
for its tabs'. The measurement edits the settings file under a host's
window and reads the state back: still `host = "box"`.

**Seen, and fixed after: a settings change dropped a host window's
look.** The same reload gave the window the file's colors and font, not
its host's (`settings.md` ST32).

**Not kept either:** a window that the host list turned into a session.

**Seen, and changed: every restored tab lit at once.** Each restored tab
not shown printed its prompt after it was hidden, and so was marked as
having printed (TB1 item 3): fifteen restored tabs would open fifteen
dots. For the first three seconds of a restored window, what its tabs
print does not mark them (`quietUntil`); a bell still does. The Windows
picture before showed a dot on the hidden `win` tab, and after, none.

## TB11 · Opening a closed tab again (2026-11-12, Dnene51)

The survey's third item after the first version: "Reopen closed tab ...
keeping its scrollback for a short window", as Ptyxis and xfce4-terminal
(Ctrl+Shift+Alt+T, Ctrl+Shift+D), Warp (60 s) and iTerm2 (5 s) do it; the
requests are "mostly to get back lost scrollback rather than the
directory". Gilbert, 2026-11-12: "work on reopening a closed tab".

**Dnene51: the program ends on close; the tab's screen is kept.** Two
models exist. iTerm2, Warp and Ghostty's undo keep the closed tab's
program running, hidden, for some seconds, and undo brings the live
session back. xfce and Ptyxis start a new session where the tab was. The
first means a close does not close: a `vim` with changes, a build, an ssh
session the user meant to end keep running, and get their hangup later,
when the user has moved on. puritty takes the second, with what the
requests ask for added: closing ends the program at once, as before, and
keeps the tab itself, its terminal with its screen and scrollback, its
name and color, and, for a local tab, the directory its shell was in,
read before the kill. Reopening starts a new program there (a host's tab:
a new session to the host) under the old screen.

*Made so, 2026-11-21* (the code review's MB1): "ends the program at once"
had been one `SIGTERM` to the program started, which an interactive shell
ignores and which never reached the job in front of it, and the
terminal's descriptor was kept for the window's life, so no hangup came
either. A tab that goes, closed or ended, now has its terminal closed
(`Backend.hangUp`): the hangup goes to what runs on it, as a terminal
emulator's closing sends it, then `SIGTERM` to the program, and the
program is waited for beside the window. **Checked** on Xvfb, the shell an
interactive bash (`bash --norc -i`): a second tab opened and closed by
Ctrl+Shift+W left two shells and two pseudo terminals open in the build
before, one and one after; a tab ended by `exit` left two pseudo
terminals before, one after.

**Kept: the last five, for ten minutes each.** A tab's scrollback is up
to `[scrollback] lines` of it, so the kept tabs are bounded in number
(`closedSlots`, the oldest giving way to a sixth) and in time
(`closedKeepMs`): the window wakes when the first kept tab's ten minutes
are up and lets it go. Ten minutes is longer than Warp's minute, since
the loss is noticed when the scrollback is wanted, not at once. Tabs
closed by Ctrl+Shift+W, the middle button or a dropped ssh tab's Enter,
and tabs whose program ended (`exit`), shown or not, are kept; the last
tab's close ends the window, which keeps nothing.

**The key and the menu.** `[keys] reopen_tab`, Ctrl+Alt+Shift+T by
default, as Ptyxis binds it, a chord no program is likely to want; with
nothing to reopen, the key goes to the program. The menu has **Reopen
closed tab** after Tab color…, which moves the hosts gate's menu case a
row down again.

**The reopened tab** (`reopened`): the kept terminal, brought out of what
its program left it in by feeding it the sequences that leave the
alternate screen, stop mouse reports (1000, 1002, 1003, 1006, 1015), focus
reports and bracketed paste, and DECSTR; then a dim line, *(closed, and
opened again)*, and the new program's output after it. Its session fields
(the ssh screen, tmux control mode, the outbox, selection, search) are a
new tab's. It opens after the last tab, shown, by `openTabWith` with the
kept tab.

**Measured,** `bench/tabs/reopen.py` on Xvfb: three tabs in three
directories, the one in `dirs/one` closed, then the one in `dirs/two`:
the shell left wrote `dirs/three`, Ctrl+Alt+Shift+T's tab wrote
`dirs/two`, the next `dirs/one`. A tab with `seq 1 300` behind it and
`vi` up, closed and reopened: the picture shows 282 to 300 and `$ vi`
above the note, `vi`'s screen gone, and the new shell wrote its directory.
From the menu: the same. A host's tab of the built-in client against the
local sshd, closed and reopened: connected again, its shell wrote its
file. App tests 116.

## TB12 · The close question takes the mouse (2026-11-12)

Gilbert: "when I click close on the terminal, a Close the window?
dialogue comes up. It needs a clickable button too. I used the mouse to
click on the window decorations close button, so my mouse is in hand and
I want to confirm the Close the window? question with my mouse."

`Dialog` boxes can now have buttons (`Dialog.Button`), drawn at the right
of the last row beside the keys' hint, the first filled in the accent
color as the answer Enter gives; `Dialog.buttonAt` says which one a point
is on. The close question, for a tab (TB4) and for the window (TB7), has
**Close** and **Keep it**; `closeAnswer` is what Enter or Y, Esc or N, and
the buttons all do. While the question is up it takes the pointer: a
left press on a button answers it, and no press reaches the terminal under
it (before, a click there went to the terminal or the program). The other
boxes (the ssh client's questions, rename, color) have none yet.

**Checked:** on Xvfb, a tab running `sleep 1000`, Ctrl+Shift+W: the box
shows its two buttons; a click on Keep it leaves the window and `sleep`
running; Ctrl+Shift+W again and a click on Close ends the window, status
0. App tests 132; the settings, hosts, reload, events, ime, sshwindow and
pointer gates as before.

## TB13 · "New tab" in the menu (2026-11-12)

Gilbert: the menu (Ctrl+right-click, a right-click on the tab bar, and
on Windows the system menu) should offer "New tab" as it offers "New
window". It is now the item before New window and does what Ctrl+Shift+T
does (`new_tab`): a tab of puritty's after the last (`openTab`), or under
`tmux -CC` tmux's new window (`TmuxMode.newWindow`). Checked under `-CC`
on Xvfb with tmux 3.8: the menu's third item takes the session from one
window to two. *Changed by TB50:* it is puritty's under `-CC` too.


## TB14 · The tab order could keep the shown tab's place (survey, 2026-11-13)

Gilbert asked to look into §VC63's note: the tab order's fallbacks run
only when it is empty, which it never is, and no rule says so.

**What there is.** `Model.order` is the tabs' ids in bar order, and the
shown tab's place in it is searched for each time (`shownAt`, a
`findFirst` of `m.tab.id`, `withDefault 0`), five readers: the restore
file's `shown`, `neighborId` (Ctrl+PageUp/PageDown), moving a tab, and
closing the shown one. Five writers: the first tab (`[ 0 ]`), a new tab
(`pushLast`), a move (`keepIf` the shown id out, then put back at `to`),
closing the shown tab (switch to the next, then `keepIf` the closed id
out), and closing one not shown (`keepIf`).

**Why no rule holds now.** The fact that matters is that the shown tab's
id is in the order, and a predicate cannot say an array holds a value
(`refinements.md`: no element predicates). A weaker one, the order not
empty, cannot be shown either: the two closings remove with `keepIf`,
which promises a result no longer than its array (TO21), not one shorter
by exactly one, and nothing says the removed id was present once.

**What would hold.** Keep the place, not search for it:

```gren
, order : Array Int
, shown : Int where 0 <= shown && shown < Array.length order
```

a field predicate on `Model`, asked at each write of either:

| writer | the new `shown` | how the rule is shown |
|---|---|---|
| first tab | `0`, order `[ 0 ]` | a literal array's length |
| new tab, shown | `Array.length m.order`, after `pushLast` | `pushLast` adds one |
| move by `by` | `to`, where `to = modBy n (shown + by)` | `modBy` of a nonempty length |
| close the shown | the next's place, with the closed one removed at `shown` (`Array.remove`, which would say its length is one less) | removal at a known index |
| close another | `shown`, less one when the removed place was before it | the same |

Then `neighborId` is `Array.getProven (modBy n (m.shown + by)) m.order`
with no default, `shownAt` goes, and the shown tab is in the order by
construction (`order[shown]` is set where `tab` is), not by search. What
it costs: removing by place rather than by id at the two closings (each
already knows the place, or finds it once), and the five writers keeping
`shown` in the same update as `order`, which the invariant enforces.

**Not decided.** It would remove three `withDefault`s and a search per
switch; the gain is the guarantee more than the count. A length contract
on `Array.remove`, for an index inside the array, is a `core` addition
(the primitive under it, `primRemove`, already has one).


## TB15 · The tab order keeps the shown tab's place (2026-11-13)

TB14 built, as Gilbert asked. `Model` keeps `shown`, the shown tab's
place in `order`, as a field with the rule `0 <= shown && shown <
Array.length order`, asked at each of its writes, so the order is never
empty and a read at a place needs no default. `shownAt` reads it rather
than searching; `neighborId` reads the order with `Array.getProven`, its
step one either way (`TabOrder.around` in place of `modBy`, which promises
nothing).

**The arithmetic is a module of its own,** `app/src/TabOrder.geng`, which
the app tests reach and `Main` cannot be built into: `moved` (the shown
tab one place along, round past the ends), `closedShown` (the next tab's
id and place, the closed one removed at its place) and `removed` (a tab
not shown, by its id; the place moved back when it was before). Each
answers an order and a place inside it, by its result refinement.
`showTab` sets the place with `core`'s new `Array.findIndex` (geng-lang
`m4-refine-t1.md` TO22), and a new tab's place is the old length, set
with its `pushLast`. Closing the shown tab now asks two tabs or more of
its caller (`dropShown`), which both callers test (`tabCount`, which now
says it is the order's length).

**A mistake the checker could not see, and the tests now do.** The first
`moved` joined its pieces with `Array.append`, which puts its first
argument last (`append [1, 2, 3] [4, 5, 6] == [4, 5, 6, 1, 2, 3]`): the
length was right, so every rule held, and `bench/tabs/show.py`'s picture
showed the moved tab first instead of second. It is `Array.prepend`, and
the tests' moves (`TabOrder`, 8) fail with `append`, with the order the
picture showed.

**Checked.** `geng checks`: 1,985 hold (1,948 before), 0 open, nothing
new; `neighborId`'s and `shownAt`'s defaults are gone. `bench/tabs`'
`show`, `keys`, `reopen` and `restore` as before. `reopen`'s third step,
reopening from the menu, had pressed Down five times since TB13 put "New
tab" above "Reopen closed tab", and reopened nothing; it presses six now.
App tests 170 on node, natively and on Windows.

## TB16 · A tab that does not start says so in the window (2026-11-13)

Gilbert, on `docs/ssh-client.md` SC27's open question: a new tab that
does not start "needs to show in a window of some sort where the user can
see it". It had been said only on standard error, which a window started
from a desktop does not show.

**Now:** a box over the shown tab, in the dialogs' look (`Dialog`, SC23),
titled "The new tab did not start", with the reason in lines of at most
60 characters, an OK button and "Enter or Esc: close this". While it is
up it takes the keys (Enter, Esc or Space close it; any other key is
ignored) and the pointer (only OK answers), so nothing typed or clicked
reaches the terminal under it. It comes before the close question and
the rename and color boxes. The line on standard error stays, for a log.

**Found while testing it:** a shell in a directory that was removed
(`mkdir d; cd d; rmdir d`) made every new tab fail. Linux reads the
directory as `…/d (deleted)`, and starting a program there fails ("spawn
…/d (deleted): No such file or directory"). TB4 says a new tab starts in
the shown tab's directory "or the program's own when that cannot be
read"; one that cannot be started in is now the same: the start is tried
again in the program's own.

**Measured** on Xvfb (a scratch script with xdotool): before the second
fix, Ctrl+Shift+T in a removed directory put up the box with the spawn's
reason, letters typed then did not reach the shell, and Enter took the
box away; after it, the same keys open a second tab. `geng checks`: 0 new.
Not yet a harness case.

## TB17 · A reopened tab: no old bell, and its screen kept above (2026-11-14)

Gilbert, testing on Windows: a reopened tab showed its old content, rang
the bell its old program had rung, and then the screen was cleared.

- **The bell.** The window rings when every terminal's bells add up to
  more than it has heard; a closed tab's leave the total, which is taken as
  it is, and a reopened tab brought them back, so the total rose. Its bells
  are now counted as heard when it reopens (`reopenTab`).
- **The cleared screen.** A new PowerShell under ConPTY clears the screen
  it starts on, which took the old screen with it; bash leaves it. Now the
  old screen scrolls wholly into the scrollback after the "(closed, and
  opened again)" line, so the new program starts on an empty screen and
  the old one is a Shift+PgUp away, on Windows as on Linux.
- **The line itself** overwrote the old program's second row: the soft
  reset before it left the cursor at the top. It is now written after the
  row the cursor was on.

**Checked** (Xvfb, `bell = "apple2"`, the log on): a tab printing two
lines and a BEL, closed with Ctrl+Shift+W and reopened with
Ctrl+Alt+Shift+T: one bell in the log, the screen empty with a prompt, and
Shift+PgUp showing the command, both lines, the old prompt and the dim
line under them.

## TB18 · The window's close question: in the log, and a second click closes (2026-11-15)

Gilbert closed a window attached to tmux by its close button and saw it
go on showing tmux's panes, as if the click were lost; his log had all five
clicks (`window close asked`) and the window ending a minute and a half
later, when he answered the question, but not when the question showed,
since puritty does not log what it draws. Now:

- the log says `close  question shown: …` (the busy tabs, as the box
  names them) when the question goes up, and `close  question answered:
  close` or `stay` when it goes;
- the close button again while the window's question is up is a yes
  (`close  asked again while the question was up: closed`), as a window
  manager's second request to close usually means; the hint says so
  ("Enter, or close it again: close it").

Not done: dimming the window behind the question, which would draw every
cell again while it is up, a burst of traffic over remote X (Gilbert).

## TB19 · A reconnected session: the old modes reset, its screen kept (2026-11-17)

Gilbert, on 0.1.1 on Windows, the built-in ssh client: the dock's
cable came loose, the connection dropped, and after R (TB8) the old
session's last command was still on the screen with the new zsh prompt
under it; he asked whether the screen should have been cleared.

**What the references do.** PuTTY's Restart Session calls
`term_pwron(term, false)` (`windows/window.c`): every mode back to power
on, the screen not cleared. Windows Terminal's Restart connection calls
`HardResetWithoutErase`, `HardReset(false)` (`adaptDispatch.cpp`): the
same, and "the cursor should stay where the previous shell left it". So
the screen Gilbert saw is what both do; Gilbert, 2026-11-17: "keep the
mode reset and leave the old screen in place". (A first version pushed
the screen into the scrollback as TB17's reopened tab does; that was
undone.)

**What was wrong.** R kept every mode the old session had set, where both
reset them: had the drop come inside vim or less, the new shell would
have started with the cursor hidden, the mouse reporting, bracketed
paste, scroll margins or the alternate screen. Now R makes the terminal
as RIS would (`Vt.restarted`, in `Vt.Modes`), keeping the screen, the
scrollback (with the styles their rows name) and the cursor; on the
alternate screen, the main screen comes back first as 1049 brings it,
with its cursor, as PuTTY swaps back. The view goes to the bottom.

**Checked:** three unit tests (the screen, scrollback and cursor kept;
the mouse, keys, cursor's visibility, pen and margins as new; from the
alternate screen); and `bench/tabs/ssh.py`, whose dropped tab now echoes
a line and hides the cursor before `kill -9 $PPID`: after R, the old
lines stay, the new prompt is under them, and the cursor shows.


## TB20 · The box drawn is the dialog that answers (2026-11-23)

The code review's MA4 and MB2. Each dialog is a field of its own, so two
can be up at once: a question raised by the host (send the dropped
files? write the pasted picture? the SFTP conflict) or a close asked
while another is up. `dialogUp`, which the keys and the presses go by,
takes them as the tab not starting, the drop, the conflict, the picker,
the chooser, the picture, closing, control mode, renaming, the color box;
`draw` took them in another order, closing second and control mode
third. With the drop's question up and the window's close button
pressed, the window drew "Close the window?" while Enter sent the files.

Now `draw` renders the box of `dialogUp m`, so the box drawn is the one
answered, and a dialog raised while another is up waits behind it in
that one order (a close question after the question already up).

Not measured end to end. The drop gate (`harness/drop.py`) would be the
place: its file manager, nemo, now opens no window on gmktec7's Xvfb
(only its 10×10 leader), so every drop case fails there before this
change, the existing `tmux-ask-yes` among them, and the case written for
this was taken out again. On the way, the gate's tmux cases press Enter
at TM108's question, since their host's command is a script that runs
`tmux -CC` (the question is right for it, and was new since TM108).


## TB21 · A hidden tab's output draws a frame only when its marks change (2026-11-24)

The code review's MA7 and MB5. `Main.behind` fed a hidden tab's reads and
set the window's `urgent`, which `frameAt` answers at once (V31, meant for
a key). So every chunk a background tab read cost a frame of the shown
tab: the bar, the title and the frame built and sent again. The shown
tab's own output is held to one frame each `frames.every_ms`.

Now `behind` compares the tab's marks in the bar, whether it printed and
whether it rang (`marksOf`), before and after the read, and asks for a
frame at once only when they changed. The first read after the tab is
left lights its mark at once, as before. Later reads change nothing the
window shows. A notice from a hidden ssh tab still asks for a frame, as
it may change what its label says.

Measured with a scratch probe on Xvfb: puritty with two tabs, the shown
one idle, the hidden one a Python loop that writes `line\n` and sleeps a
millisecond, about a thousand small reads a second. puritty's user and
system CPU over 5 s, from `/proc`, three runs each:

| | CPU in 5 s |
|---|---|
| before | 0.54, 0.53, 0.70 s |
| now | 0.36, 0.19, 0.38 s |

With `yes` in the hidden tab, the reads are large and the parsing is the
cost: about 6 MB/s through the hidden tab before and after, the same as
with the tab shown.

## TB22 · A busy tab leaves the others their turns (2026-11-24)

The code review's MA8. The window's loop races the shown tab's read
against the window's events, the timer, the writes waiting, the settings
file's changes and each hidden tab's read and write, and natively the
race answers the first of the ready tasks in the order they are listed
(docs/sftp.md FT25). The shown tab's read was always first. FT25 gave
the window's events a look after every read (`windowToo`), but nothing
else had one: while the shown tab's program printed without a pause,
the hidden tabs were not read, so their programs blocked on a full pty,
and the timer's work waited too.

Now every other race lists the shown tab's read last (`shownLast` in the
model, flipped at each race), so whatever else is ready wins that turn.
When nothing else is ready the race waits for the read as before, so a
busy tab alone loses nothing.

**Tested** by `harness/starve.py`, new: a window whose first tab waits
4 s and then writes 200 KB to its terminal and makes a file, while the
second, shown, runs `yes`. Before, the file was not there after 10 s
(with the second tab quiet instead, it was there in 0.5 s); now in 0.5
to 1 s, in three runs. Its second case changes the settings file's title
while `yes` runs: the window's title followed in 1 to 5 s before as now,
so the settings were not starved in this test. The shown tab's own speed
is the same: 50 MB of `yes` text took 1.12 to 1.14 s with the build
before and with this one, two runs each.

## TB23 · A restored window shows the tab that was shown (2026-11-26)

The code review's MA19. A restored window (TB10) opens its saved tabs in
order and then shows the one that was shown, which the state keeps as a
place in the saved order. The place was taken for the tab's id, "ids are
given in order from 0", but a tab that does not start takes no id, and
every tab after it then had an id one below its place: the window showed
the tab after the one that was shown, or stayed on the last opened. Now
the fold keeps, for each saved tab, the id it opened with or none, and
the place is looked up there; when the shown tab is the one that did not
start, the first is shown.

**Tested**: nothing fails on the code before. A restored tab whose folder
is gone opens in the program's own (TB4) rather than failing, and a
local start fails outright only when the program itself cannot start,
the same for every tab; no gate makes one tab of several fail.
`bench/tabs/restore.py` gives what TB10 records: the shown tab's shell in
the second directory, the others in theirs, and a host window's two tabs
logged in.

## TB24 · A program that closes its terminal does not hold the window (2026-11-26)

The code review's MA23. An empty read from the shown tab's terminal is
taken as its program's end. With other tabs the loop then waited for the
program's exit inside its turn before closing the tab, and with the last
it waited before ending: a program that closed its terminal and carried
on (`exec >/dev/null 2>&1 </dev/null; sleep 600`, a shell function that
puts itself in the background) held the window, every tab and its events
with it, until it ended. Now a tab not the last is hung up at once
(`hangUp`: the terminal closed, the program killed if it still runs, its
exit taken off the loop, as a closed tab's is), and the last waits a
second for its program's exit, then kills it and ends with the status it
ends with.

**Tested**: `harness/closedterm.py`, a program that closes its terminal
and sleeps a minute. Two tabs, the second's: the first shown 0.4 s after
the second opened; before, not within 20 s. One tab: puritty ended after
1.4 s; before, not within 20 s.

## TB25 · A closed tab that does not open again is still kept (2026-11-26)

The code review's MB14. Ctrl+Alt+Shift+T takes the newest closed tab out
of the ones kept (TB11, ten minutes) and opens it again with its
terminal and scrollback. When its program did not start, the window said
so, but the tab was already out of the kept ones and was dropped with
it: the scrollback the user wanted back was gone on the first try.
`openTabWith` now takes the whole closed record, and on a failed start
puts it back among the kept, with the bells counted for it taken back.

**Tested**: `harness/reopenfail.py` opens a second tab and closes it,
lowers puritty's soft limit of processes to 1 (`prlimit`) so that no
program can start, reopens (refused: "spawn sh: Resource temporarily
unavailable"), puts the limit back, closes the box and reopens again.
Before, the second try had nothing to reopen; now the window shows two
tabs again.

## TB26 · A window starting keeps its lock file (2026-11-26)

The code review's MB11. A window that keeps its tabs (TB10) makes
`ID.lock` and locks it, and saves `ID.toml` every few seconds. `fresh`
took no notice of whether its lock was taken; and a window closing by
its button, asking whether others run, took every other lock it could
and removed a lock file with no state beside it, left by a window that
ended. A window starting, between making its lock file and saving its
first state, was such a file: it was removed, and the starting window
held a lock on a file no longer there, so the next puritty to start
restored its tabs while it ran, and both wrote its state. Now a lock
file with no state made in the last ten seconds is a window starting:
left, and counted as running. And `fresh` that cannot take its lock
tries another id, five in all.

*Replaced, 2026-12-03* (TB49, `tla.md` TL3): the ten seconds were a timing
assumption, which TLC found a trace past. A new window's lock file is now
locked before it is in place, and the young rule is gone.

**Tested** (the app's native suite, 633): beside a fresh window's files,
a new lock file with no state; `Restore.others` must answer that a
window runs and leave the file. Before, it answered none and removed it.
`bench/tabs/restore.py` as TB10 records.

## TB27 · A window whose loop fails is still taken out of the count of those open (2026-11-28)

The code review's MA11. The window's loop is one `Task`, and a backend
call that failed, on the shown tab or a hidden one, failed it. `finish`
ran only after the loop ended well, so a failure skipped all of it:
the window's size remembered, the tabs saved, the log's last line, the
other tabs' programs ended, and `SessionFile.end`, which keeps the count
of open windows that SG16 and `savedAtEnd` read. That count stayed one
too high.

`runWith` now writes `SessionFile.end` when the loop fails, then fails as
before. The rest of `finish` needs the model, which the failure does not
carry. Making the loop's error carry it would touch every step of the
loop. As 2026-11-24's check found, no backend call can fail today: `kill`
and `waitForExit` are `Task x`, and a pty's read answers end of input for
`EIO`. So that is not done until one can.

**Not made to fail.** Without a failing backend call the path cannot be
run, so it is checked by reading. The window gates that read the session
file pass as before: `reload.py` 20, `settings.py` 20, and
`bench/tabs/restore.py` as TB10 records it.

## TB28 · The shown tab is one field, `session : Tab` (2026-11-28)

The code review's MA12, its first step. The shown tab's session was
twenty-one loose fields of `Main.Model` beside `Tab`, which repeated
them, and `swapTab` copied each one by name both ways, about fifty
lines. A field added to `Model` and not to `swapTab` was shared by every
tab without a word. Now `Model` holds the shown tab as one field,
`session : Tab`, and `swapTab` is one exchange:
`{ old = m.session, model = { m | session = t } }`. `Model` has 75
fields, from 95.

**How it is written.** A read is `m.session.term`. An update writes
the session as a record of its own:

    { m | session = { m.session | term = Vt.feed chunk m.session.term }, urgent = True }

Geng's ownership checker accepts that shape and the in-place pass
writes it in place: a prototype of the terminal's builder two records
down took 600,000 steps in 0.00 s and 4.6 MB, each step fresh in
`GENG_INPLACE_REPORT`. Two other shapes are refused, both rightly:
binding `sh = m.session` and then handing `m` on whole in another
branch, which takes the session twice, and binding it after a part of
it was taken (`poke m.session.term` first). The first try wrote every
update through such a binding and left thirty functions refused; the
form above leaves none.

**One thing to watch.** `{ m.session | … }` takes the whole session, the
fields it keeps too, so a sibling field of the same update cannot read
`m.session.tmux` after it. `paste` read it in its log line, and reads it
once beforehand now (`tmuxOn`).

**What it leaves.** `freshTab` and `reopened` still list the session's
fields to reset; `freshTab` is a record literal, so a new field of
`Tab` cannot be left out of it. The modules MA12 and MB19 name come
next, each over the fields it reads.

## TB29 · The tab bar is a module, `TabBar` (2026-11-28)

The code review's MB19, the first of its splits. What a tab is called
(`label`, `shortTitle`), where each sits in the bar (`place`), how the bar
is drawn (`paint`, `mix`) and which tab a press lands on (`at`) are
`app/src/TabBar.geng`, pure over the tabs' marks and the cell's size. Main
keeps `barTabs`, which reads the model: the order, the shown tab's
session, the hidden tabs' labels, each tab's color. Nothing drawn changes;
the code is moved, and the hit test, which Main wrote inline in
`barPress`, is the module's `at`.

`label` takes any record with `name`, `host` and `bell`, so a `TabInfo`
is handed in as it is. Five app tests hold the rules a tab's name follows
(given name, host's, title cut to a Windows program's name and to 24
characters, "shell", "! " once it rang), where two tabs sit and that a
press in the two pixels between lands on neither, and `mix`.

## TB30 · The closed tabs' slots are a module, `ClosedTabs` (2026-11-28)

MB19's second split. TB11's five slots, each a tab closed in the last ten
minutes or nothing, are `app/src/ClosedTabs.geng`: `keep` (a free slot,
else the oldest's), `take` (the one closed last, its slot freed), `due`
and `expire` (ten minutes after each closed). The module is generic over
any record with the time it closed, `at`, so `Main`'s `Closed`, which
holds the whole `Tab`, goes in as it is, and the tests use a name and a
time. Main's `keepClosed`, `closedWaiting`, `closedDue`, `expireClosed`
and `reopenTab` are one line each over `m.closedTabs`, where they walked
the slots themselves.

A `taken` mark is refused on a record of a type parameter: what generic
code does with a value written in place is worked out from its body, so
`keep`'s closed tab is unmarked and its slots are `taken`.

Five app tests: a sixth closed tab takes the oldest's place; the one
opened again is the one closed last and its slot is used next; none
closed is none due; a tab is let go at ten minutes and not a millisecond
before; and the oldest is found by `Clock`'s difference across the
clock's start over, where `<` would pick the wrong one.

## TB31 · The left button's selection is a module, `Selecting` (2026-11-28)

MB19's third split. `app/src/Selecting.geng` holds the selection
(phase3-select.md §14): `start` (a press's cell, word or line),
`extended` (a drag's head, the first word or line kept on the far side),
`isClick` and `made` (letting go: nothing, or the text and each row's
hash), `kept` (after output), `matched` (a search's match, made at once),
`pointAt` and `highlight`. They are pure over the terminal, the view's
distance back and the word boundaries; `Main.selecting` keeps the clicks,
the held buttons and the model, and calls them.

`Selection.mode` was an `Int`, 0, 1 or 2, as MB19 noted; it is a type,
`ByCells`, `ByWords`, `ByLines`, and `modeOf` turns a press's count into
one. A search's match was a selection literal in `found`, which wrote
`mode = 0` by hand; it is `matched` now.

Seven app tests: the three modes; a press by cells and by words; a drag by
words back past the first word; a click and a made selection's text
across two rows; kept after a write below it and lost after one over its
row; the pointer's point clamped and counted back; the highlight from
the earlier end whichever way the selection was made.

## TB32 · puritty's own ssh screen is a module, `SshScreen` (2026-11-28)

MB19's fourth split. `app/src/SshScreen.geng` holds the screen
(docs/ssh-client.md SC23, SC29) and what goes with it: its notices
(`noticed`, `endsSession`, `commandFailed`), its text made safe
(`cleanText`), the question as a box (`dialog`, with PW8's "Remember")
and the screen as a terminal (`asTerm`), and its keys. A key is what
MB19 asked for: `key` answers a `Keyed` (an answer for the session, with
the line said and the screen after it; the screen changed; connect
again; close; nothing), and `Main.sshKey` does it: sends the answer,
calls `reconnect`, closes the tab. The store's say on whether an answer
may be remembered comes in as a function, `Remembered.offered` with the
settings. Typing into the question (`edit`, `printable`) is one function
for the keys and for a paste, which were two.

Main keeps what touches the model and the world: `sshAsked` (it reads
the store), `rememberChanges` (it writes it), `sshAnswered` and the
reconnect, which starts a new tmux state and a restarted terminal.

The module has no unit tests. `Ssh.Session` is `runtime = "os"`, and
the app's suite runs on node too. (Wrong: the suite runs natively on
Linux and Windows as well, and native-only suites already had their
place; TB44 gives the module thirteen.) The window gate `harness/sshwindow.py`
drives the screen against a local sshd: 35 cases among them a changed
key trusted once and in place of the old, a declined key, a passphrase
typed, pasted and wrong then right, a reconnect, and a command that
fails or is not found.

## TB33 · The menu is a module, `Menu`, and Customize tmux is back in its place (2026-11-28)

The code review's MA12 names the menu among its modules: its items, the
box and its paints are pure over the settings, the recent connections
and a `Menu`. `app/src/Menu.geng` holds them, and a key or a press on the
menu answers what it picks (`Moved`, `Chosen`, `Closed`), as
`SshScreen.key` does; Main's `menuKey` and `menuPress` are a line each,
and `menuDo` stays, since it opens tabs and starts programs.

**A bug the split found.** Under `tmux -CC` the pop-up puts **Customize
tmux…** after the local window's item (docs/tmux.md TM62). It found the
place by the item's words, "New window", and a91c21a (SG15, 11-14) renamed
the item "New local window". Since then the search found nothing and the
fallback put the item at the end, after every host. `Menu.popup` finds
the place by what the item does (`Starts [ "shell" ]`), which a new label
does not move.

Five app tests: the recent connections before the settings' hosts, each
once; Customize tmux after New local window under -CC and not there
without it; Up and Down round the ends, Enter, any other key; a press on
an item, on the box's edge, outside it and with another button; a menu
near the corner kept on the screen.

## TB34 · The shell text for a pasted picture is a module, `HostCommand` (2026-11-28)

MA12 asked for the shell quoting of a pasted picture in "its own tested
module: it builds commands a host runs". `app/src/HostCommand.geng`
holds it: `folderWord` (the paste folder inside double quotes, `~` the
host's home, none the cache's), `underSh` (a script under `sh -c`
whatever the user's shell), `folder` and `upload` (docs/sftp.md FT13,
FT15, FT16), `doubleQuoted`, and `pastedPath`, the path pasted into a
local tab, in double quotes when it has a space.

One change. `upload` wrote the file's name into its double quotes as it
was. puritty's names are `puritty-paste.` and ten hex digits, so nothing
went wrong, but the name was the one word of the script not quoted; it
is `doubleQuoted` now, which leaves those names as they are.

Five app tests pin the text. Each command they pin was also run through
`sh` as written: the folder with a `'` in it comes back whole; the
upload writes its file at mode 0600, removes a day-old
`puritty-paste.*` and keeps the user's own day-old file beside it, and
run again refuses to replace the file and exits 1; a name with a `$`
stays as it is.

## TB35 · The frame's pacing and the cursor's blink are a module, `Frame` (2026-11-28)

The last of MA12's small pure groups. `app/src/Frame.geng` holds `due`,
when the next frame is drawn (none while nothing waits; a frame held by
synchronized output, mode 2026, at its timeout; an urgent change at
once; else a frame's time after the last), and `blinks`, whether the
cursor blinks (only where it is seen, MA16). Each is over a record of what
it reads, so Main's `frameAt` and `blinking` read the model into one and
hand it in. `nextAt`'s eight nested `Clock.soonest` calls over nine
times are `Clock.soonestOf` over an array of them.

Five app tests: none, a frame's time and at once; a held frame waiting
for its timeout, urgent or not; a frame due across the clock's start
over; each of the seven things that stop a blink; `soonestOf` passing
over the times that are none.

## TB36 · How puritty starts is a module, `Start`; the rest of MA12 splits `Model` by sub-record (2026-11-29)

**The plan for what is left** (Gilbert, 2026-11-29). The groups still in
`Main` read and write the model, so each is split with the part of the
model it owns: a sub-record per module (`m.notices : Notices.State`, say),
with the module's functions pure, the state and what they read in, the
new state and a list of effects out, which `Main` carries out, as
`SshScreen.Keyed` and `Menu.Picked` are. A module gives back its whole
sub-record, so `Main` replaces the field and needs no nested update. Not
chosen: `Model` left flat with each function typed by an extensible
record, since nearly every function left takes the model (`taken m :
Model`) and `taken` is refused on a type-parameter record (TB30); and
`Model` cut into window, session and dialogs as whole types, a rewrite.
The order: Start, Notices, Saving, DiagLog, the rest of PicturePaste,
Drops, Tabs. Tabs is last, holding the tabs' builders; it stays in the
plan unless trying it shows it costs more than it gives. The dialogs stay
as `dialogUp` chooses them: several can wait at once, a window's and a
tab's, so one `Maybe Dialog` would lose one. Each step is measured on the
checks' baseline, `inplace` and the app's suites.

**Start.** `app/src/Start.geng` is the command line (`cli`), the settings
window's process (`settingsMain`), `terminalMain` with the settings read,
the host list, the saved window claimed and the settings it starts with,
the window opened, and the first tab's backend (`sshBackend`,
`ptyBackend`, `controlled`, `userMaster`, `spawnFirst`). None of it
touches the model: `begin` ends by calling `Main`'s `run`, which makes
one, and since `Start` cannot import `Main`, `run` is handed down as a
`Run` from `main`, which stays in `Main` and only says which start a
command line asks for. `Starter`, `Restoring` and `Mode` move with it,
and `say`, `pixelsOf`, `stateFolder` and `purittyVersion`, which `Main`
uses too, are `Start`'s. The text sent to a host or read from one in the
tab's character set (`inHostCharset`, `fromHost`, `charsetName`) is
`HostCommand`'s. `Main` is 9,394 lines, from 10,273; `Start` 880. A
move: no test is new, and the gates that start puritty every way hold
it: the unit gate 21 of 21, checks 0 new and 0 gone; `hosts` 13 of 13
(the host list, `--host`), `sshwindow` 35 of 35 (the built-in client),
`settings` 20 of 20 (`puritty settings`), `reopenfail`, and
`bench/tabs/restore.py` (saved windows, `puritty restore` with none
waiting).

## TB37 · The bell, the tabs' states and the desktop notifications are a module, `Notices`, with its own part of the model (2026-11-29)

The first of TB36's sub-records. `Model`'s `bellsHeard`, `statusSeen`,
`attentionAsked` and `noticeAt` are `notices : Notices.State`, 72 fields
from 75. `app/src/Notices.geng` decides and `Main` does:

- `bells` takes every terminal's total of bells this turn, which `Main`
  adds up over the tabs and their tmux panes, and says whether the bell
  rings; `closed` and `reopened` take a tab's bells out of what was heard
  and put them back (MB14, TB17).
- `noticed` takes each tab's OSC 7501 state, with whether the window has
  the focus and which tab is shown, and answers `Ask` the first tab come
  to wait, finish or fail, `Release` or `Unchanged`; `Main` asks the
  window for attention, rings, and logs.
- `shown` takes the notifications `Main` took from the terminals, and
  answers `NoneCame`, `Off`, `Show` the newest with how many older are
  dropped, or `TooSoon`, 3 s after the last, across the clock's start
  over (MA13).
- `statusMark` and `keySound`, the key's sound as a number or none.

`Main` replaces the sub-record whole (`{ m | notices = looked.state }`)
and changes none of its fields itself. Seven app tests, 727. **Checked
against the binary before**: a scratch script on Xvfb has a hidden tab
send two notifications at once, a third 1 s later, OSC 7501 `blocked`
twice, a fourth notification after 3 s, `done` and two bells; the
diagnostic log's `notice`, `status` and `bell` lines are the same, line
for line, from the binary built before this change and after it, and the
same over two runs of each.

## TB38 · When the tabs are saved, and what becomes of them, is a module, `Saving` (2026-11-29)

The second of TB36's sub-records. `saving` is `Saving.State`, which takes
in `maximized` and `normalSize` (WP8): `Model` has 70 fields, from 72.
`byButton` stays the model's, since the window's closing sets it, and is
handed in. The files are still `Main`'s (`Restore`, `LastWindow`); what
`Saving` answers:

- `took` (a saved window claimed, or files made new: due at once),
  `forgotten`, `target` (the state directory and the files, while the
  window has both), `due` (five seconds after the last look, across the
  clock's start over) and `saved` (what a look wrote, or the text
  before when it wrote nothing);
- `windowState`, the saved window from its host, the shown tab's place
  and each tab's name, color and directory, which `Main` reads from the
  backends; `lastWindow`, `LastWindow`'s text; `resized`, the normal size
  kept while the window is maximized;
- `atEnd`: `SaveAgain` a lost window, `SaveIfLast` one closed by its
  button, `Forget` one whose tabs ended, `NoneSaved`; and `turned`, for
  `[tabs] restore` turned on or off.

The state directory and the window's files hold the system's handles
(`Os.Path`, `Restore.Window`'s lock), and the app's suites run on node
too, so they are type parameters of `Saving.State` (the premise is
wrong, TB44, but the parameters keep the module free of the system): `Main` holds
`Saving.State Path.Path Restore.Window`, and the tests strings. Eight app
tests, 735. `bench/tabs/restore.py` holds every path of it on Xvfb (a
killed window restored, one closed by its button kept or forgotten, two
windows, a host window), and `maximized` the normal size.

## TB39 · puritty's state folder is asked for, not cut from another path (2026-11-29)

MA12's last point: the state folder was found by cutting a word off
another folder's path, in three places that had to agree, `Start`'s
`stateFolder` dropping `logs` from the logs folder,
`Platform.logDirectory` dropping `windows` from the restore folder and
putting `logs` in its place, and `RecentFile.folder` dropping `windows`.
Each platform's `Platform` now answers `stateFolder`
(`$XDG_STATE_HOME/puritty` or `~/.local/state/puritty`;
`%LOCALAPPDATA%\puritty`), and `stateDirectory` (the saved windows) and
`logsIn` (the logs) are made from it. `Start` hands the state folder to
`Main`'s `run`, and the model keeps it, `stateDir`, where it kept the
logs folder; `RecentFile.folder` and `Platform.logDirectory` are gone.
The paths are the same strings as before on both systems.

**Found on the way:** `app/build-windows.sh` and `scripts/prerelease.sh`
read `purittyVersion` out of `app/src/Main.geng` by a pattern, and TB36
moved it to `Start.geng`: the Windows build had stopped since then
(`docs/releasing.md` RL14). Both read `Start.geng`; the built
`puritty.exe`'s version resource says 0.2.1 again.

## TB40 · What the diagnostic log says of the window is `Diag`'s, and the events' lines are `DiagEvents` (2026-11-29)

MA12's DiagLog. The log's part of the model was already a module, `Diag`,
pure and tested; what was left in `Main` moves into it, so its
sub-record is `diag : Diag.Log`, which takes in the tab it last said was
shown (`loggedTab`): `Model` has 69 fields, from 70.

- `Diag.turned` (`Begin`, `End`, `Same`, as `[debug] log` turns),
  `fileName` (`puritty-YYYY-MM-DD_HHMMSS-mmm.log` and the day, from the
  local date and time `Main` reads), `monthNumber`, `begin` (the first
  lines, what `[debug] only` keeps, the header, the tab taken as said),
  `header`, `windowState` over a summary record `Main` fills (what
  MA12 asked for, where it read the whole model), `mark`, `tabShown`
  (once for each change), `heard` (`probe` and `ignore` lines),
  `ready` (lines due, or forced) and `pruned` (which of the folder's files
  go: puritty's logs beyond the newest nineteen).
- `DiagEvents`: `eventLine`, `sshLine`, `sideLine`, a window's events
  and an ssh session's notices as lines. They take the window's and
  ssh's types, which build only natively, so they are apart from `Diag`,
  whose suite runs on node too; their tests are native, TB44.

`Main` reads the clock, the date and the folder, and writes and removes
the files. Eight app tests, 743. **Checked against the binary before**: a
scratch script on Xvfb starts puritty with 22 old logs and a file of the
user's in the logs folder, opens a tab, switches back and forth, types a
command that asks DA1, and marks the log; the log is the same line for
line from both binaries once the X server's times and how the shell's
output was split into reads are taken out, and both leave the user's file
and the newest nineteen old logs.

## TB41 · A pasted picture is a module, `PicturePaste`, with its own part of the model (2026-11-29)

MA12's PicturePaste, the rest of it (TB34 took its shell text).
`imagePaste` (the pieces as they come) and `pasteAsk` (the question) are
`picture : PicturePaste.State`: `Model` has 68 fields, from 69. `uploads`
stays the window's, since it numbers every side channel (drops and the
folder chooser's too), and each tab keeps its own `upload`, the channel
being that tab's. What `PicturePaste` answers:

- `piece` (gathered until the last, then whole), `dropped`;
- `route` (`NoPicture`, `Denied`, `BySide`, `ByOpenSsh`, `Local`) and
  `sending` (`Busy`, `NotConnected`, `SendNow`, `AskFolder`), which
  `Main` turns into its notes and channels; `localName`;
- `told`, the upload over a channel's events: `Main` reads ssh's
  `Connection.Event` into `PicturePaste.Told`, so that the module and
  its tests need no ssh; `Kept` or `Done`, kept to `mostAnswer` (MA25);
- `finished`: `AskWith` the question naming the file, `PastePath`, or
  `Failed` and why, the host's text read in the tab's character set
  through a function `Main` hands in, as is ssh's `statusText`;
- `box` and `answer` (`No`, `TabGone`, `WriteLocal`, `SendToHost`).

`sizeText`, `wrapPath` and `chunked`, which the drop question uses too,
are `Dialog`'s. Eight app tests, 751. `sshwindow`'s eight picture cases
hold the host's side (allowed, OpenSSH's tab, denied, a folder, asked
and answered yes and no, EUC-KR, an endless answer). **Checked against
the binary before** for a local tab, which no gate covered: a scratch
script on Xvfb pastes the clipboard's picture with `paste_images` allowed,
asked and answered Enter, and asked and answered Esc; the files written
(the same bytes as the picture), what was sent to the program and the
log's lines are the same from both binaries.

## TB42 · Files dropped are a module, `Dropping`, with their part of the model (2026-11-29)

MA12's Drops. `dropGather` (the list as it comes), `dropAsk` (the
question), `pendingSend` (the files whose folder is known), `picking`
and `pickerPlaces` (the folder picker's working model and its places)
and `folders` (the recent folders and bookmarks) are `drops :
Dropping.State`: `Model` has 63 fields, from 68. A tab's own batch and
chooser stay the tab's (`sending`, `choosing`; `Sending`, `PickerSftp`,
already modules). What `Dropping` answers:

- `gathered`, the list once its last piece has come; `ask`, `answered`,
  `pend`, `pending` (taken once), `sent`, and `withPicking`,
  `withPlaces`, `withFolders`, which `Main` replaces the sub-record by;
- `onHost`: `Denied`, `IntoPicked` (the folder under the drop in the
  chooser), `SendNow` or `AskFirst` (a folder found, by
  `drop_uploads`), and with none found `ByOpenSsh`, `ChooserOpen` or
  `OpenChooser`;
- `box` and `answer` (`No`, `TabGone`, `Send`);
- `local`, what a drop on a tab comes to once `Main` has checked each
  file is there: `NotAFile`, `Missing`, `ForHost`, `NotInCharset`, or
  `PastePaths`, quoted for the shell, a name not UTF-8 read in the tab's
  character set.

`hostName`, a local file's name as the host's, is `HostCommand`'s, with
the rest of the text a host is sent. `dropWhere`, which `sshDropped`
bound and never read, is gone. Seven app tests, 758. The window gates
hold what reaches a window: `drop` 28 of 28 (Nemo and Dolphin dropping
on a local tab, what is pasted and what the log says), `pickerfield`,
`pointer` 56 of 56 and `sshwindow` 35 of 35, its three drop cases among
them.

## TB43 · The tabs not shown, their order and the shown place are a module, `Tabs` (2026-11-29)

MB19's Tabs, and MA12's last: TB36 left it to be tried, and dropped if it
cost more than it gave. It did not: `tabs`, `order`, `shown` and
`nextTabId` are `tabs : Tabs.State Tab`, so `Model` has 60 fields, from
63. The shown tab stays `Main`'s `session`, and `showTab`, `swapTab`,
`atTab`, `openTabWith`, `dropShownFrom` and `endTab` stay `Main`'s,
since they exchange the session and touch the window's shadow, menu and
note; what they did to the slots and the order by hand is `Tabs`':

- `init`, `count`, `shownAt`, `neighborAt`, `neighborId`;
- `take` (the tab by its id out of its slot, in one walk, VC69), `put`
  (into a slot, or one more past the last), `slotOf`, `freeSlot`;
- `showing` (the shown place following an id), `opened` (the next id
  into the order, shown), `reordered` (an order and place `TabOrder`
  made);
- `foldl`, `updateEach` (each tab changed, with what each gives) and
  `map`, where `Main` walked the slots itself (the notifications taken
  from each tab, the cell size told to each).

`shown` keeps its refinement, `0 <= shown && shown < Array.length
order`, now on `Tabs.State`, and every function there keeps it; the
model's functions that promised it of `m.order` promise it of
`m.tabs.order` (`tabCount`, `shownAt`, `neighborAt`, `dropShownFrom`'s
two tabs or more). Two things the checker needed, found by trying:
`Tabs.opened` takes the tabs, so the new tab's id is read before it,
from `nextId`; and a refinement does not pass through `.state` of a
call's answer, so the cell size goes through `Tabs.map`, which answers
the state itself. `State` is over any type of tab, given how to read its
id, so the five app tests (763) use a record for one; they make their
tabs with a function annotated as answering a `Tabs.State`, since a
let's unannotated function's answer does not carry the refinement. The
fold for a free slot matches the slot's tab, so that the empty slot is a
`meant` fallback, as the check holds. `takeTab`, `slotOf`, `freeSlot`,
`noticesFrom` and `tabsSized` are gone from `Main`, which is 8,529
lines. The window gates over tabs pass: `reopenfail`, `hiddenbell`,
`tabpaste`, `closedterm`, `screens`, and `bench/tabs/show.py`,
`keys.py`, `reopen.py` and `color.py`.

## TB44 · Native-only unit tests for the ssh screen, the log's event lines and a side channel's events (2026-11-29)

TB32, TB38, TB40 and TB41 said a module over ssh's or the window's types
could not have unit tests, since the app's suite runs on node. That was
wrong, and Gilbert asked. The suite runs three ways (`harness/units.py`:
`app node`, `app linux`, `app windows`), and the two native builds
already take `app/tests/native/src` (`windows` takes it too) with the
ssh, os and window packages, where `FileSuite` has long held the tests
that need them; node's build takes `app/tests/stub` instead, the same
tests passed over, so that the three count the same.

`SshSuites` is a second such pair. `sshScreen`, thirteen tests over
`SshScreen`, which only `sshwindow` held before (Xvfb and a local sshd,
minutes): status and banner lines, what cannot be shown as `?`, the last
200 kept; a login shell's exit ending the session, a command's status
other than 0 keeping the screen with why, a drop or a failure kept to
reconnect; a host key remembered, trusted once or declined, and a changed
one never trusted by Enter; a password typed, taken back, given or
declined; two prompts answered; the remember checkbox reached by Tab,
ticked by Space, and kept at the login; R, Enter and Escape with no
question; reconnecting. `diagEvents`, three: the window's events and the
session's notices as the log says them, and a side channel's events as a
picture's upload reads them, which moves out of `Main` into `SideEvents`
to be tested, every event named, so that a new one is a compile error
there and not an event quietly passed over. 779 app tests.

On node these sixteen pass without running, as `FileSuite`'s do: only
the Linux and Windows runs hold them, and a name changed in one file and
not the stub's still counts the same. **Checked that they run**: one
expectation broken on purpose (R after a failure answered as a close)
failed Linux and Windows, 778 of 779, and passed node, 779.


## TB45 · A bar of more tabs than fit: the names cut to one width, and the bar moved to the shown tab (2026-11-29)

The code review's MB8. The tabs were laid out from the bar's left, each
as wide as its name (to 400 pixels) and a cell either side, with no
regard for the window's width: an 80-column window with a dozen tabs
named by their shells drew the tabs from the sixth on outside it, the
shown one among them after Ctrl+Shift+T, which could then be neither
seen nor clicked.

`TabBar.place` takes the bar's width. When the tabs do not fit, every
name wider than one cap is cut to it with "…", the cap the widest that
makes them fit (the short names kept whole), never less than six cells;
and when even that does not fit, the bar is moved left so that the shown
tab is wholly in it. The tabs past an edge are drawn there, cut off by
it, and `TabBar.at` finds a press where they are drawn. Two app tests,
781: three names in 300 pixels, a short one kept and two cut to 22
characters; six that do not fit even cut, the shown last one moved to
87-148 of 150, and a press at 100 on it. On Xvfb, an 80-column window
with twelve tabs titled `user@host: ~/projects/dirN`: every name cut to
`user@ho…`, and the shown tab at the bar's right.

## TB46 · A key binding on a character made with Shift, a letter on a layout that is not Latin, a `+` alone, and the keypad's keys (2026-11-29)

The code review's MA24. A chord matched a key with exactly its
modifiers and the same keysym, or the same unshifted character:

- `Ctrl+Plus` never matched, since `+` is Shift and `=` on a US layout:
  the key came with Shift held, or as `=`. A chord naming a printable
  character that is not a letter now matches the key making it with
  Shift, when the key's Shift went into the character (`consumed`).
- A letter chord, `Ctrl+Shift+C` (copy) among them, never matched on a
  Russian or a Greek layout, whose keys make no Latin letters. A letter
  chord now matches, when the key made no Latin letter, the key where
  that letter is on a US layout, read from its keycode
  (`Vt.KeyTables.codepoint` of `evdevKey`). A key that made a Latin
  letter is matched by that letter alone, so that on AZERTY `Ctrl+Q` is
  the key marked Q and not the one where US has it.
- `"+"` alone was two empty names, refused; it is the plus key.
- The keypad's Enter, Home, End and Delete are the main block's, as its
  Insert, PageUp and PageDown were.

Four app tests, 785. On Xvfb with `setxkbmap -layout ru`, Ctrl+Shift and
the key where US has T (Cyrillic ie): the build before opened no tab,
this one opens the second.

## TB47 · The shown tab's backend is read from the model, never carried beside it; the ssh screen's questions are written once (2026-11-29)

**MA18, MB15.** `loop`, `race`, `step`, `flush`, `handle`, `handleOne`,
`owned`, `key`, `sshKey` and `windowToo` took the shown tab's backend as
a parameter beside the model, which holds it (`m.session.remote`). Most
callers passed `next.session.remote` after a step that could change the
shown tab; the menu's four passed the old one, and `menuDo` can open a
tab. A menu's "New tab" and a second key in the same take of events
went to the new tab's ssh screen with the old tab's backend, so an
answer, a password among them, or `R` would have gone to the other tab's
session. The parameter is gone from all ten, 103 calls; `race`, `flush`
and `sshKey`, the three that use the backend, read it from the model
they are given (`race` at the start of its turn, which nothing in it can
change before a read is fed). `step`'s was never used.

**MB17.** `SshScreen.asTerm` wrote each question and failure on the own
screen, about ninety lines with their own cursor handling, and `draw`
never showed them: `dialog` boxes every question. The two had drifted
("Esc: skip this key" in the box, "do not use this key" on the screen).
One case was live: a keyboard-interactive round with no prompt left,
which servers use to show a message, had no box, so only the screen
showed it. It has a box now, the server's name and words and "Enter: go
on", and the screen writes the heading and what has happened, nothing
of the question. One native test, 786, which on its first run failed on
Linux and Windows and passed on node (the stub): the box's lines were
cleaned before they were split, so a server's line break showed as `?`.
They are split first.

**MA21, left.** While a program holds a synchronized update (mode 2026),
puritty's own frames (the menu, the search bar, a scroll back) wait for
it too, at most `sync_timeout_ms`. A frame draws the terminal's screen
as it is, half updated under 2026, so drawing at once would show what
2026 asks a terminal not to show, under the menu. The wait is kept.

## TB48 · The bar's text is three quarters of the row (2026-12-02)

Gilbert found the tabs' names "a bit too small to read comfortably". They
were three fifths of the cell's height, 10 pixels in the default font's
17-pixel row at 96 dpi; they are three quarters (`TabBar.textSize`), 12
there, as the menu over the file view is. The row is as high as it was, so
the terminal loses nothing; names are wider by as much, and many tabs are
cut to one width (TB45) sooner. The text sits a pixel higher (`ch // 2 + size // 3`),
since at the old place the tails of `jpgy` touched the tab's edge. Looked
at on Linux, at the default size only.

## TB49 · Windows closed at once keep one, and the restore files model-checked (2026-12-03)

TB10's rule is that closing the last window keeps it. Windows closed by
their buttons at once each found the others' locks held and forgot their
own tabs, so none was kept: on Xvfb, 3 windows sent `WM_DELETE_WINDOW` in
one burst (a taskbar's "Close all windows") kept nothing in 5 trials of 5.
TLC found this first, on a TLA+ model of the restore files
(`harness/tla/Restore.tla`), with two other faults: a new window's lock
file taken from under it after a pause of ten seconds (TB26's rule), and
a lock file made again by `waiting` after its window forgot its files.
`docs/tla.md` has the model, the traces and the changes.

Now a window ending holds the state directory's `ending.turn` while it
decides what to keep, so the last of windows ending at once is kept: 1
kept in 5 trials of 5, with 2 windows and with 3 (`bench/tabs/closeall.py`).
A new window's lock file is made as `ID.lock.new`, locked, and moved into
place. Looking at a lock never makes one. `review.md` RV5 asks whether all
the windows closed at once should come back instead.


## TB50 · A new tab is puritty's under `tmux -CC` too (2027-01-01)

Gilbert, 2027-01-01, having tried it for the first time: "i was surprised it
opened a new tmux pane ... I would have thought \"new tab\" would open a puritty
tab". TB13 had it do what Ctrl+Shift+T does, which under `-CC` is tmux's new
window.

It opens a tab of puritty's now, wherever it is chosen; over ssh that is
another session to the host. The tabs of other shells
(`windows.md` WS46), left out under `-CC` because "New tab" was tmux's, are
there too. So does Ctrl+Shift+T (Gilbert, the same day: it "should also always
open a puritty tab"), whatever chord `new_tab` is. The bar's `+` and tmux's own
keys make a tmux window; Ctrl+PgUp and Ctrl+PgDn still go between tmux's, and
Ctrl+Alt+PgUp and Ctrl+Alt+PgDn between puritty's.

**Tested.** `harness/tmuxmap.py`: the item, and the key, under `-CC`, each run
puritty's program in another tab, and tmux has as many windows as before. The build
before fails it.

# A graphical settings window (2026-11-10)

Gilbert, using puritty on Windows for the first time (2026-11-10): the
settings window being text-based "like this" is not what he wants; it
should look modern, not be in a monospaced font, show an arrow pointer,
and have better widgets, the font picker first. Of the three options put
to him (puritty's own drawn widgets, a web page in a WebView, native
controls), he chose **puritty's own drawn widgets**, "to see what it ends
up looking like", and asked for the window's text in **American English
and Korean**, chosen as the system's language is: Korean on beelink1,
English on his work computer. Sections are SG1, SG2, and so on.

## SG1 · What is kept

The settings window's logic is kept whole: `SettingsWindow`'s model, its
pages, its rows, typing and its checks, undo, the hosts page and its form,
and every effect it asks `SettingsProgram` for (a write, a connect, a
host put, deleted or renamed), with `SettingsFile`'s edits that keep a
file's comments. What changes is how the model is drawn and how a click
finds what it is on: today a `Vt.Term` of the window's cells fed VT bytes,
then a drawn window of boxes and proportional text.

## SG2 · Drawing: the renderer takes two more records

puritty's renderer (`packages/text`, `puritty_text.c`) is shared by the
X11 and Windows windows and draws through two calls a platform gives it:
a fill, and glyph masks drawn in a color (`pt_glyphs_draw`). Both are
enough for a modern flat look, so the platforms need no new drawing:

- **Text at a pixel**, in the *interface font* at a size and a color:
  shaped by HarfBuzz and rasterized by FreeType as the terminal's text is,
  each code point the interface font lacks found by the same fallback
  (`pt_fallback_file`), so Hangul comes from the system's Korean font.
  The interface font is Segoe UI on Windows and the system's `sans-serif`
  on Linux (fontconfig's choice), loaded beside the terminal's.
- **A rounded rectangle** in a color, filled: its middle by fills and its
  four corners by a glyph mask the renderer makes for each radius, so its
  edges are smooth with nothing new from the platform.
- **A clip** for what follows, so a scrolled list draws only in its box.

And one question the Geng side asks before it lays a page out: **a text's
width** in the interface font at a size (`Window.measure`), answered by the
same shaping. A frame of the settings window is drawn whole each time, as
it is small: no shadow, no ink.

## SG3 · Widgets

In Geng (`app/src/Ui.geng`), each widget a function from its state to
draw records and the boxes a click lands in: a side bar of pages, a
search field, rows of a setting's name, its description beneath in a
lighter color, and its value on the right: a **switch** for on and off,
a **number field** with steps, a **text field** with a caret, a **choice**
that drops a list, a **color swatch** with its hex, and a reset button
when the value is not the default. The **font picker** is a field that
opens a list of the system's fonts, each name drawn in its own font where
the system has it, the monospaced ones first and marked, filtered as one
types, with a line of sample text. Keys work as they do today (Tab,
arrows, Enter, Escape, Ctrl+Z); the mouse finds what it is on by the
boxes.

## SG4 · Two languages

The window's own words and every setting's label and description come
from one table (`app/src/Words.geng`): English, with American spelling
(*color*, not *color*, in what the window shows; the file's keys, such as
`[colors]`, are the file format's and do not change), and Korean. The
language is the one puritty already reads from the system for its font
fallback (`Platform.locale`): on Windows the head of the user's language
list (WS21), on Linux `LANG` and `LC_*`. A language that starts `ko` is
Korean; any other is English. A setting the table has no Korean for falls
back to its English, so a new setting never shows nothing.

*Since SG36 three:* a language that starts `th` is Thai.

## SG5 · Steps

1. The renderer's records and `measure`, on both platforms, held by the
   pixels gate's new cases (text in the interface font, Hangul in it,
   rounded boxes, a clip).
2. `Ui`: the widgets, laid out and drawn; a picture of each.
3. The settings window drawn with them, and the mouse by their boxes; the
   settings gate's cases kept passing, since they drive keys and hold the
   file, not the picture.
4. `Words`, English and Korean; a picture of a page in each.
5. The font picker.

## SG6 · Where it stands (2026-11-10)

Steps 3 and 4 are done, with the widgets in `app/src/SettingsGui.geng`
rather than a separate `Ui` module; steps 1, 2 and 5 are not.

- **Drawn.** Pictures were taken on Xvfb, English and Korean, and on
  beelink1, which shows Korean in Segoe UI with Hangul from the system's
  fallback. The header is three lines tall, the search field centered in
  it, so the list starts on the window's fourth line. `SettingsWindow`'s
  `bodyRows` is the window's rows less five, which keeps scrolling in step
  with what is drawn. A label or description too long for its column
  ends in "…", cut at the longest prefix that fits by `Text.width`.
- **The name `sans-serif`.** fontconfig's name syntax reads `-` as the
  start of a size, so `sans-serif` parses as the family `sans`. It works
  on a desktop only because the system's own configs alias `sans`. The
  Linux name is therefore `sans\-serif`. The gates' `fonts.conf`
  (`harness/pixels.py`) aliases `sans-serif` to DejaVu Sans, so a drawn
  window under the gates is in a proportional face.
- **The mouse.** A click finds what it is on by the boxes `paint` returns
  (`SettingsWindow.Hit`). The settings and hosts gates click at pixels of
  the drawn window, no longer at cells. `start-hosts`'s sampled background
  is the window's own `#1f1f1f`, no longer the terminal's `#1d1f21`.
- **Still the text screen.** `SettingsWindow.view` and the cell-based
  `Click` are left from the window that was a terminal. The program no
  longer uses them; the app tests read the model through them. Their
  header has the drawn window's three lines. They are to give way to tests
  that read the model and click through `Hit`.
- **Then:** a check's message came from `SettingsWindow` in English
  only, and the font list showed its names in the interface font. SG7
  covers both.

## SG7 · The words as gren-i18next's tables, and the font list (2026-11-10)

**The words.** At Gilbert's suggestion, his gren-i18next is ported to
Geng (geng-lang `vendor/gilramir/gren-i18next`, `docs/releasing.md`
Dnene43), and `Words` uses it:

- **The tables.** There are two `Translations`, `english` and `korean`,
  built in Geng with `I18Next.fromTree` rather than read from JSON. They
  are compiled in with no file to find at run time, and a quote needs no
  escape. A window word is `window.<name>`, a page `page.<name>`, a
  message `message.<name>` or `problem.<name>`, and a setting's Korean
  `setting.<its key>.label` and `.description`. English for a setting is
  the schema's own, so `english` does not repeat it, and
  `Schema.tableKey` gives a setting's key in the tables. A text is said
  with `I18Next.trf [korean, english]`, so a key without Korean is said
  in English.
- **Messages.** What the window says is a `Words.Message`, a key plus
  the values its `{{name}}` placeholders take. Schema's checks of typed
  text (`fromText`) and every message of `SettingsWindow` and
  `SettingsProgram` are messages, said in the window's language only
  where they are drawn. A reason the system gives (a write that failed)
  is `Words.plain`, said as it is in every language.
- **What stays English.** The file's reports go to the terminal with
  the file's line numbers, so they stay English: `Schema.read` says the
  shared checks' messages in English (`inEnglish`). Its spelling is now
  American throughout ("colors", "a color as #rrggbb"), with the file's
  keys (`[colors]`) unchanged. Two of the app tests' expected reports
  changed only in that spelling.
- **The tests.** The app tests' `Words` suite holds that:
  - Korean has every English key, and English has every key of Korean's
    own words;
  - every setting has a Korean label and description;
  - every setting Korean names exists;
  - a message's values are put into its text in both languages;
  - English is American.

  A key missing from a table would show the key itself, which these
  checks catch. The app tests are 97.

**The font list.** SG3 planned "the monospaced ones first and marked".
Both platforms' lists hold only monospace fonts (`puritty_x11_fonts`,
`puritty_win32_fonts`; a proportional font is no terminal's font), so
there is nothing to mark. What changed:

- **Each name in its own font.** A new renderer record, 9, is text in a
  named font: as record 7, with the font's name (its length a byte)
  before the text. The renderer finds the face once per name through
  the platform's `pt_font_file`. The face is used only for the characters
  it has; the rest come from the interface font's faces and fallback. A
  face loaded for a name is marked `named`, so it is never a fallback for
  the interface's own text. Up to 128 faces.
- **A sample line** under the list ("Ab 0O 1lI {}[] 한글") is drawn in the
  font Up and Down picked, or in the typed name before a pick.
- **Every font is offered** while the field's name is as it was when
  typing began. The list used to be filtered by the current font's own
  name, so it showed one font until that name was erased. The list also
  used to stop at eight fonts, so a ninth could not be picked. It is now
  ten at a time and scrolls with the pick. The text view the tests read
  keeps its eight.
- **No color fonts on Linux.** fontconfig calls Noto Color Emoji
  monospace, and it was listed, its names drawn with emoji-width spaces.
  Color fonts are now left out, as Windows' list already left them out.
- **The keypad's keys.** The keypad's arrows, Home, End, Page Up and
  Down, and Delete (as NumLock off gives them) work as the main keys do.
  This was found when keys sent to beelink1 by `WScript.Shell.SendKeys`
  arrived without the extended flag, as the keypad's Down (0xFF99), and
  did nothing.

Pictures were taken on Xvfb in English and Korean (the list in DejaVu
Sans Mono and Fira Code), and on beelink1 in Korean (BatangChe, Cascadia,
Consolas, Courier New and the rest, each in its face; the sample in
Cascadia Code).

Still open: the pixels gate has no cases for records 6 to 9 (SG5 step 1),
and the app tests read the model through the old text screen (SG6).

## SG8 · A window's shape, and the host list first on Windows (2026-11-10)

Gilbert: at 100 by 30 cells the settings window "looks like yet another
terminal"; it should be a bit narrower and taller. And on Windows,
`puritty` with nothing after it should first ask where to connect,
with the built-in client (the Windows default since SC12).

**The shape.** The window opens at 84 by 38 cells. At the gates' DejaVu
Sans Mono 11 pt that is 756 by 646 pixels, a ratio of 1.17 where it was
1.76. To fit the narrower width:

- The side bar is 190 pixels, and the value column the smaller of 260
  pixels and 45% of the list.
- A setting is four lines tall (`SettingsWindow.linesPerRow`), so its
  description wraps to two lines (`wrapTwo`, broken at spaces, the second
  line ending in "…" when the rest does not fit). The label and the
  description are centered in the row (`labeled`).
- The wheel moves one setting a step.
- The text view the app tests read has four lines a row too, and its
  tests' line numbers moved with it.
- The settings and hosts gates click at the new positions.

**The host list first.** `start`'s default is now `Platform.start`:
"hosts" on Windows and "shell" on Linux, said in the setting's
description in both languages. The host list opens typing in Quick
connect, so `user@host:port` and Enter connect at once. Down (or Up)
leaves the field for the hosts under it. A key typed on Quick connect
or New host begins typing it. While typing, the footer says what to do
(`window.hintQuick`). A host's line under its name ("from the
settings", "through X", "from ~/.ssh/config") is now a message, said in
the window's language too.

The app tests are 100. The settings and hosts gates pass, 19 and 13.

## SG9 · The pixels gate holds the drawn window; kerning on X (2026-11-10)

SG5's first step. A pixels case whose first line says `ui` is a list of
the settings window's records, a line each, in pixels:

- `box X Y W H RADIUS #rrggbb` (record 6);
- `text X BASELINE PX #rrggbb TEXT` (7);
- `clip X Y W H` and `noclip` (8);
- `textin "FONT" X BASELINE PX #rrggbb TEXT` (9).

`harness/pixels.py` encodes them, and `core-pixels` draws them as one
frame, with `ui_font=` (DejaVu Sans by default, the gate's own) as the
interface font. Five cases:

- `ui-boxes`: corners at radii 0 to 20, a field, a switch;
- `ui-text`: sizes, colors, kerning pairs, an ellipsis;
- `ui-hangul`: Hangul from the Korean fallback beside Latin;
- `ui-clip`: text and a box cut, then not;
- `ui-textin`: names in their own fonts, Hangul from the fallback in a
  sample.

A name that no font has is left out of `ui-textin`. fontconfig answers
its nearest font for one, while the Windows driver, which reads its
fonts from a directory, finds none and uses the interface font.

**Kerning was lost on X.** Drawn on beelink1 (`--windows`), three cases
differed from Linux by a pixel or a few, in the lines with kerning pairs
("AVATAR", "Wo", "Va"). Both platforms shaped the same: the same
DejaVuSans.ttf, the same sizes, and the same kerned advances, printed
from each. The difference was in the drawing. X's server moves its pen
by the advance a glyph was uploaded with, which is unkerned, and the X
side starts a new element only where a glyph's place differs from the
place it predicts. The interface text gave it the kerned advance as the
prediction, so kerned pairs came out apart on X. It now gives the
uploaded advance (kept beside the glyph's id), and X starts a new
element wherever kerning moves a glyph. Windows places every glyph
where it is told and was right already. The settings window on Linux
is now kerned as it is on Windows.

Pixels gate: 41 of 41 on Linux, and the five `ui` cases on beelink1.

## SG10 · The text screen retired (2026-11-10)

SG6 left `SettingsWindow.view` and the cell-based `Click` in place, used
only by the app tests, which read the model through the terminal text
they drew. Now the tests read the model itself:

- what the window says at its foot (`m.message` in English);
- the setting with the focus;
- the rows listed, as `key = value`;
- whether a row differs from its default;
- the pages' counts;
- the fonts offered;
- the hosts listed, with their lines in English.

They click through the targets the drawn window's boxes give
(`Hit { target, count }`). `view` and its screen, rows, header, footer,
cursor and cell widths are gone, with `Click`, `clickOn` and the
column constants, and SettingsWindow is 1,252 lines where it was about
1,870. One test went with it: "a narrow window still draws every row"
counted the text screen's lines. The wheel's test reads the scroll
(one setting, `linesPerRow`). The app tests are 99. The settings, hosts
and sshwindow gates pass, 19, 13 and 8.

## SG11 · The host list's window becomes a terminal's size (2026-11-11)

*Gilbert, 2026-11-11, trying the Windows build:* after typing `nene` in
the host list, the session ran in a window of the settings window's shape
(84 by 38 cells, narrower than tall, SG8). With no size remembered, a
session's window should be a terminal's, wider than tall.

The window packages had no way to size their window from the program:
`Window.resize { cols, rows }` is new in both. On Windows it adds the frame
for the window's style and resolution (`AdjustWindowRectExForDpi`) and calls
`SetWindowPos` where the window is, leaving a maximized window alone; on X11
it configures the window's width and height, which the window manager may
adjust. Either way the platform reports the new size, as a user's resize.
When a host is chosen in the host list, `Main.hostList` sizes the window to
the session's `[window] columns` and `rows`, 80 by 24 unless set, before the
session begins. puritty remembers no window size of its own yet; the
settings' size is the one it has.

**Checked** in the hosts gate, whose cases that drive a window now pin its
size from its picture: `host-list`, Enter on a host, ends at 720 by 408
pixels, 80 by 24 cells of the gate's font, where it was 756 by 646, the
host list's 84 by 38; `start-hosts`, the list opened and nothing chosen,
stays 756 by 646.

## SG12 · A setting's description is never cut (2026-11-11)

*Gilbert, 2026-11-11:* on the Mouse & selection page, "Copy the selection
to the clipboard"'s description was cut off. Descriptions are not to be
hidden.

A row was `linesPerRow` (4) lines tall and its description at most two
lines, the second ending in "…" (`wrapTwo`). Now a description wraps into
as many lines as it takes (`SettingsGui.wrapAll`; only a single word too
wide for a line is still cut), and a row is as tall as its label and
description need with 8 pixels above and below at the gate's font, never
fewer than 4 lines. The drawing measures the rows (`SettingsGui.measure`,
which needs text widths) and the program hands the counts to the window
(`SettingsWindow.withRowLines`) before each input and each frame, so the
wheel's limit and keeping the focused row in view count the rows as drawn
(`rowLines`, `rowTop`); a window never measured, as in the app tests,
counts 4 lines a row as before.

**Measured** at the settings gate's font (17-pixel lines): every
description that fit in two lines keeps its 68-pixel row; the color
scheme's, five lines at that width, takes 119. The gate's two click cases
aim at "bold is bright", which is below it and moved from 425 to 476.
Settings 19 of 19, app tests 102.

## SG13 · A choice drops its list (2026-11-11)

*Gilbert, 2026-11-11, on the color schemes:* "I wish the widget acted
more like a pop-up menu. I can't see all the choices at once; I can only
click one by one."

The design above had a choice "that drops a list"; what was built made
Enter and a click step to the next choice, which is no way to choose among
sixteen schemes. Now Enter or a click on a choice's field opens its list
(`SettingsWindow.choosing`), the pick on the value it has:

- **Keys:** Up and Down move the pick, Home and End go to the ends, Page Up
  and Down by ten, the wheel by one. Enter or Space take the pick, Escape
  leaves the value as it was, and either closes the list. Any other key,
  Ctrl+Z among them, does nothing while it is open.
- **Mouse:** a click on a choice takes it; a click anywhere else only
  closes the list.
- **Drawing** (`SettingsGui.choiceList`): the font picker's list box, under
  the field or over it where there is more room, as many 26-pixel items as
  the room holds, the pick in the accent color and the value it has
  ticked. A list longer than the room scrolls with the pick and shows ▴ and
  ▾ where there is more. An optional choice lists "the default" first.

**Checked:** app tests 104. The test "Enter goes round a choice" is
replaced by three: Down and Enter take the next choice, Escape changes
nothing, and a click on a choice takes it where a click off the list only
closes it. In the settings gate `search-and-choice` presses Down and Enter
in the list. The new `choice-list-open` case leaves the color scheme's
list open for its picture: 10 of the 18 schemes at the gate's 38 rows,
"puritty" ticked. Settings 20 of 20.

## SG14 · Recent connections, and quick connect with a command (Dnene59, decided 2026-11-14; not built)

Gilbert, using the host list on Windows: it should remember the last hosts
connected to, so one is a click away; and a connection is more than a
host, a user over the host's or a command instead of the shell. The host
list already has the whole of a connection in a saved host (`[hosts."name"]`:
host, user, port, identity, jump, command, charset, colors, font), but
quick connect forgets what was typed, and "New host…" did not say that it
makes one of those.

**Dnene59, Gilbert's answers:**

1. **A Recent section at the top of the list**, the last **8**
   connections made, newest first. One is the whole connection: user,
   host, port and command; the same connection again moves to the top.
   Kept in a state file beside the restore directory, not in the settings
   file; a setting for how many, 0 for none. No password or passphrase is
   ever kept.
2. **Quick connect takes a command after a space**, as `ssh` does:
   `gilbert@build tmux -CC attach` connects as gilbert and runs `tmux -CC
   attach`. **The screen says so** (Gilbert: the user has to know it is
   possible): the empty field shows a grayed example,
   `user@host:port command`, and the footer while typing says that what
   follows a space is the command to run, in both languages.
3. **A recent made from a saved host names the saved host**, so later
   changes to it apply; a recent made by quick connect keeps what was
   typed.
4. **Save… on a recent** opens the saved host's form filled in from it;
   Delete removes a recent.
5. **A saved host's second line says what it does**, `user@host ·
   command`, besides where it came from.
6. **"New host…" is "New connection…"** on the screen; the file keeps
   `[hosts."name"]`.

Same window on Linux and Windows, so both get it.

**Built (2026-11-14).** `Recent` (pure: the two kinds, the file's lines,
`added`, `forgotten`) and `RecentFile` (the file, `recent.txt` in
puritty's state folder beside `logs`, written whole and moved into
place; `recent.toml`, an array `[[connections]]`, since `docs/sftp.md`
FT33). The host list's rows are Quick connect, New connection, the recent
connections, then the saved hosts; a recent row's second line says it is
one ("a recent connection · Right saves it"), a quick one's value "by
quick connect". Enter connects as it was made; Delete forgets it (the
saved host stays); Right on a quick one saves it as a host named for its
address, its user, port and command kept, and opens the form, and on a
saved one opens that host's form. Remembered by the window a connection
becomes: `puritty ssh`, `--host`, `start = "host:NAME"` (`Main.recentOf`),
and the host list when it becomes the session; `[connections] recent`
(default 8, 0 for none). `Hosts.quick` takes a command after the first
space; the field shows its grayed example, `user@host:port command`,
until a key is typed, and the footer says it. A saved host's line says its
command after `user@host:port`.

**Checked:** app tests 180 (five new: the rows, Enter on each kind, Delete,
Right saving, the command parsed); settings gate 20 of 20; and run:
`puritty ssh` twice wrote `recent.txt` newest first, and `puritty hosts`
listed both above the saved hosts, its field grayed with the example.

A host's name, where it is from and where it goes are cut with "…" to
their columns: a saved host's command ran off the window's edge.
`docs/images/host-list.png`, the home page's picture of the built-in ssh
client, is the host list with made-up hosts.

**Found, not this work's:** `harness/hosts.py` fails three cases
(`menu-connects`, `double-click-host`, `settings-connects`) at the commit
before this work too: in each, one puritty starts another, which runs no
ssh. The gate is not in the unit gate; left to look into. *Fixed
2026-11-15:* the cases' positions were stale, not puritty: the menu had
gained New tab, Rename tab…, Tab color… and Reopen closed tab, so six Downs
chose "Reopen closed tab" where "Connect to bastion" is now the eighth
item; and the host list's local shell (SG15) is its third row, so the two
settings cases opened a shell where they meant the first host. With the
cases moved, 13 of 13 pass.


## SG15 · The local shell in the host list (2026-11-14)

Gilbert, on Windows, where puritty opens on the host list: nothing in it
said how to open a session on this computer instead, which puritty calls
the **local shell** (`puritty shell`, `start = "shell"`). The list's third
fixed row is now "Local shell", "A shell on this computer, not over ssh",
"this computer"; Enter or a click opens it, in the host list's own window
(`SettingsProgram.LocalShell`, which `Main.becomeSession` begins as it
begins a host's) or, from the settings window of a terminal, in a window of
its own (`puritty shell`). The hosts are a row lower. The terminal's menu
says "New local window" where it said "New window".

The quick connect and new connection fields now take Home, End and Delete,
which they had not (Gilbert).

**Checked:** app tests 183 (the local shell's Enter, and Right and Delete
doing nothing on it; the host tests a row lower); the settings gate 20 of
20 and the hosts gate's `host-list`, a row lower; and run: `puritty hosts`,
Down, Down, Enter became a shell, which ran what was typed.

## SG16 · The settings window's page, kept while puritty runs (2026-11-14)

Gilbert: having set the bell on the Sound page and closed the settings
window, Ctrl+, opened it again on the first page; it should open where it
was, during the same session, not at a new start. Asked whether "the
session" is one puritty window's or all of them, he chose all of them: the
page is kept until the last puritty window closes.

**Why it needs a file.** The settings window is a process of its own each
time it opens (`puritty settings`), so nothing of it outlives its close,
and puritty's windows are separate processes too.

**What is built:**

- **`SessionFile`**, in puritty's state folder: `open/ID`, an empty file
  for each puritty window running, named by its process's id, and
  `settings-page.txt`, the page's name (`Sound`, `Hosts`).
- **A window starting** (`Main.run`) lists `open/`, takes away the marks
  whose processes no longer run (a window that crashed), and, when no
  other window runs, forgets the page: a new session. Then it marks
  itself. **A window ending** (`Main.finish`) takes its mark away.
- **The settings window** opens on the kept page (`withPageNamed`), unless
  it is the start screen, which opens on the hosts as before, and keeps
  the page each time it moves to another (`SettingsProgram.input`).
- **Geng's `os` gains** `Process.currentId` and `Process.isRunning`
  (Linux: `getpid`, `kill(id, 0)` with EPERM counting as running;
  Windows: `GetCurrentProcessId`, `OpenProcess` and no exit code yet).

**Left:** an id is reused once its process has ended, so a mark left by a
crashed window whose id another program now has keeps the session: the
page is remembered one start too long. Nothing worse follows.

**Checked** under Xvfb with a state folder of its own: a window's mark
made (`open/4078341`); the settings window moved to Sound kept `Sound`;
another opened on the Sound page; a window killed by a signal (no
`finish`) left its mark, and the next window, finding no process with that
id, took it away and forgot the page.

## SG17 · "Connecting to" said once the window is opened (2026-11-14)

Gilbert, on Linux: a host connected from the settings window's Hosts page
worked, but the bottom of the settings window kept saying "Connecting to
nene" in blue, even after the session's window was closed.

**Why.** From the settings window a session runs in a puritty window of its
own, another process (`connect`), so the settings window never hears how
the connection goes: it said "Connecting to" before starting that window,
and nothing replaced it.

**What changed.** Once the window's process has started, the settings
window says what it knows: "Opened nene in a new window" (`message.opened`),
or for the local shell "Opened a local shell in a new window"
(`message.openedLocal`), each in Korean too; a window that cannot start
says why, as before (`message.notStarted`). The start screen, which
becomes the session itself, is not changed.

## SG18 · Plainer descriptions, examples in empty boxes (2026-11-14)

Gilbert's review of the settings window's wording, page by page:

- **Appearance.** The font's "More in the Fonts guide" now gives its
  address, gilramir.github.io/puritty/guide/fonts. The palette says
  what its 16 colors are (0 to 15, black to white, then the bright forms)
  and how to type them: hex colors separated by commas, from color 0;
  "as many as given" is gone. Cursor blink, in ms, says what the number
  is: how long a blinking cursor stays shown and then hidden, so 500 is one
  blink a second.
- **Text & language.** Fallback language says what it does (the language
  preferred when another font lends a glyph the font lacks) and that it
  matters most for Han characters. It is now a list to pick from, `ko`,
  `ja`, `zh-cn` and `zh-tw`, each named in the description, where it took
  any text before.
- **Keys.** Each description is a sentence of what the key does, and the
  common ending is "Leave it empty for no key." ("Empty: the program gets
  the key" before); the box's grayed example shows how a key is written.
  Where a key is not taken (one tab, the log off), it "goes to the program
  like any other key". Mark the diagnostic log is last, as the least used.
- **Clipboard.** Its one setting, whether programs may read the clipboard
  (OSC 52), is on the Advanced page, and the page is gone. A
  `settings-page.txt` naming it (SG16) is a name no page has, so the
  window opens as it does with none kept (`withPageNamed`).

**Examples in empty boxes.** A box whose form is not plain words shows an
example, grayed, from the moment it is opened until a key is typed, as
quick connect does (SG14): `#000000, #cd0000, #00cd00, …` for a palette,
`#1e1e1e` for a color, `Ctrl+Shift+T` for a key.

Each changed text is changed in Korean too (`Words.geng`).


## SG19 · Recent connections in the menu and the jump list (2026-11-15)

SG14's recent connections were offered only by the host list. Now:

- **The menu** (Ctrl and the right button; on Windows also the title bar's
  system menu) lists "Connect to …" for each recent connection, newest
  first, then the saved hosts not among them, so a saved host is there
  once. Chosen, one starts puritty as the host list does: `--host NAME`
  for a saved host, `ssh TEXT` for what quick connect was given
  (`Recent.arguments`). A window reads `recent.txt` as it starts and again
  when it gains the focus, so that another window's connection is offered
  too; the system menu is made again when they changed.
- **The taskbar's jump list** on Windows: a category, "Recent
  connections", of links to puritty itself with those arguments, each named
  as the menu names it (`Window.jumpList`, `ICustomDestinationList`; on X11
  it does nothing). It is made as every window starts, which is when a
  connection is made and remembered, and again when the host list
  remembers or forgets one. A link the user took off the list is not put
  back (Windows refuses a category that has one). Windows takes no list
  when it is set not to show recently opened items; the window's
  diagnostic log then says so with Windows' reason (`HRESULT 0x80070005`).
  A link's arguments are one command line, quoted as the C runtime splits
  it (`Recent.commandLine`, as `Os.Process` quotes a child's).

**Checked:** app tests 246 (two new: a recent's arguments and name, and
the command line's quoting, empty arguments, quotes and trailing
backslashes among them). On Linux under Xvfb, with `build-box` and a quick
connection recent and `build-box` and `other` saved, Ctrl and the right
button showed "Connect to build-box", "Connect to me@example.com tmux -CC
attach", then "Connect to other". On beelink1, puritty run from a folder of
its own with its state folder there too (Gilbert's own untouched), started
as a local shell: Windows wrote the jump list's file, which holds "Recent
connections", the titles, and the links' arguments `--host build-box` and
`ssh "me@example.com tmux -CC attach"` to that `puritty.exe`. Opened by a
right-click on its taskbar button, the list showed "Recent connections",
then build-box and the quick connection (its name cut by Windows), each with
puritty's icon, above Windows' own items. The probe, its folder and its
jump list's file were removed after.


## SG20 · Text boxes that behave, and a connection edited before it is made (2026-11-18)

Gilbert, connecting from the host list on Windows with a long quick
connect line, `HOST tmux -CC attach -t main`, which needed `tmux`'s full
path (the remote zsh puts it on `PATH` in a file a command's shell does
not read):

- **The box did not scroll.** It is drawn from its first character and
  cut at its right edge, so the caret ran off it and what was typed could
  not be seen.
- **Ctrl+V did nothing.** `quickKey` drops every key with Ctrl held, and
  no box reads the clipboard.
- **A recent connection could not be edited**, only connected to, so
  changing `tmux` to its full path meant typing the whole line again.

**Decided** (Gilbert, 2026-11-18, "I agree; go ahead"):

1. **Every text box** of the host list and the settings window (they
   share the drawing): the text scrolls to keep the caret in view, a faint
   `…` at an end that is cut; Ctrl+V, Shift+Insert and the paste mouse
   button paste, the lines of a paste joined by spaces; Ctrl+Left and
   Right move by a word, Ctrl+Backspace deletes one; Shift with the arrows,
   Home and End selects, Ctrl+A selects all, Ctrl+C and Ctrl+X copy and
   cut, and what is typed replaces a selection.
2. **F2 on a row** (a recent connection or a saved host) puts its
   connection line into quick connect, the caret at its end, and connects
   to nothing; Enter on a row still connects. A small pencil on the row
   chosen does the same with the mouse. → is not used for it: on a recent
   connection it already saves it as a host (SG14).
3. **Up in quick connect while it is empty** brings back the recent
   connections one at a time, newest first, as a shell's history does;
   Down goes back towards the newest, and from it into the list as now.
4. **Delete on a recent** forgets it, as SG14 built, so the wrong line can
   go once the right one has been used.

With it, a session whose program fails says so (`docs/ssh-client.md`
SC29): the line that was wrong is then seen, not only logged.

**Built.** `TextEdit` (new, pure) takes a box's keys and says what they
did: the text or the caret changed, a copy, a paste asked, or a key not
its own (Enter, Esc, Tab, Up, Down), which the box's own handling keeps.
A word's separators are blanks and `/ \ @ : . , ; =`, so Ctrl+Left stops
inside `user@host:/path`; Ctrl+Right goes to the next word's start, as
Windows' boxes do. `Typing` gains the selection's other end (`anchor`)
and `recall`, Up's place among the recents. The window asks the program
for a paste (`PasteAsked`: the clipboard, through `Window.paste`; the
middle button clicks the box under it, then pastes the primary
selection) and gets its text as `Pasted`, made one line (`oneLine`);
Ctrl+V or Shift+Insert where nothing is typed yet pastes into the search,
or into quick connect or a new host's name. A copy is `Copy` (`Window.select`).
`typingField` draws the selection and scrolls: the text from its start
until the caret would pass the right edge, then moved left to keep the
caret there, a dim `…` at an end that is cut. It holds for every typed
box (quick connect, a new host, a setting's value, a font), the search
field aside, which takes a paste but is not typed with a caret.

F2 on a host row, or the chosen row's pencil (`✎`, `OnEdit`), puts its
line in quick connect: a recent quick connection's own; a saved host's
`user@host:port` and command (`Hosts.spec`, now exposed); an alias of
~/.ssh/config's, its name. A saved host's other settings (key, jump host,
colors) are not in a quick line, and a connection made from it is a quick
one. The hints at the foot say F2 and Up (English and Korean), and the
user guide's host list says the keys.

**Measured**: six tests in the app suite (408, from 402): a word left and
a selection typed over; Ctrl+Backspace and Ctrl+Delete by words; Ctrl+V
and Shift+Insert asking a paste and its two lines joined; Ctrl+A with
Ctrl+C, and Ctrl+X; F2 on a recent and on a saved host, connecting to
nothing until Enter, and an edited line connected to; Up and Down through
two recents and back to empty. On Xvfb, `puritty hosts`: a 96-character
line scrolled to its end with the dots at the left, a selection drawn,
a real Ctrl+V of two lines set by xclip pasted as one, the pencil on the
chosen row, and F2 filling quick connect. Not yet seen on Windows.

## SG21 · PuTTY's saved sessions in the host list (2026-11-18, Dnene62)

The Windows product's third item (`feature-plan.md`, "The Windows
product"): bring in the hosts a PuTTY or MobaXterm user already has.
`~/.ssh/config`'s are listed already (V63). This section is PuTTY's;
MobaXterm's waits on a real MobaXterm (below).

**Where PuTTY keeps them**, read from its source (`vendor/putty`):

- **Windows**: a registry key a session under
  `HKCU\Software\SimonTatham\PuTTY\Sessions`
  (`windows/storage.c`). The key's name is the session's name
  %-escaped (`windows/utils/escape_registry_key.c`: space, `\ * ? %`,
  control characters, bytes past `~`, and a leading `.`) in the **ANSI
  code page**, so a Korean name is CP949 bytes, not UTF-8. A string is
  `REG_SZ`, a number `REG_DWORD`.
- **Linux**: a file a session in PuTTY's folder (`unix/storage.c`'s
  `make_filename`): `$PUTTYSESSIONS`, else `$PUTTYDIR/sessions`, else
  `$XDG_CONFIG_HOME/putty/sessions` when that folder exists, else
  `~/.putty/sessions`. The file's name is the session's escaped with an
  opt-in list (letters, digits, `+ - . @ _`), its lines `Key=Value`.
- **Every setting is written**, so a session is whole without "Default
  Settings" (`settings.c`'s save loop), which is itself a session of that
  reserved name.

**What a host takes** (`app/src/Putty.geng`):

| PuTTY | host |
|---|---|
| `HostName` (may be `user@host`) | `host`, and `user` when it has one |
| `UserName` | `user`, when `HostName` has none |
| `PortNumber` | `port`, unless 22 |
| `Protocol` | only `ssh` is listed (telnet, serial, raw, rlogin, supdup are not); a session with none is ssh, Default Settings' default |
| `RemoteCommand` | `command` |
| `ProxyMethod` 6 ("SSH to proxy and use port forwarding", 0.77 on), `ProxyHost`, `ProxyPort`, `ProxyUsername` | `jump`: the session's name when `ProxyHost` names one, as `proxy/sshproxy.c` tries first, else `user@host:port`. PuTTY's other proxies (SOCKS, HTTP, telnet, a local command, `ProxyMethod` 1 to 5, 7, 8) are not jump hosts and are not taken |
| `LineCodePage` | `charset`: "Use font encoding" with a Hangul font (`FontCharSet` 129) is `cp949`, since PuTTY on Windows refuses a multi-byte code page by name (`decode_codepage` answers −3); UTF-8 and the rest are left unset |
| `Colour0`, `Colour2`, `Colour6`–`Colour21` (`r,g,b`) | `foreground`, `background`, and the sixteen (each normal, then bold) as `palette`; each only where it differs from PuTTY's defaults, so a session that kept PuTTY's look takes puritty's |
| `Font`, `FontHeight` | `font` unless Courier New (Windows' default) or a `server:` font (Linux's); `points` unless 10 |
| `WinTitle` | `title` |
| `PublicKeyFile` | **not taken**: a `.ppk`, which neither OpenSSH nor the built-in client reads (`ssh-crypto` loads `openssh-key-v1` only). A PuTTY user's keys are usually in Pageant, which the built-in client uses (SC19) |

Port forwardings, X11 and agent forwarding, keepalives, terminal modes,
logging and the rest of PuTTY's 200-odd settings have no host field and
are not taken.

**Decided** (Dnene62, mine; for Gilbert's review): PuTTY's sessions are
**listed, not imported**. They join the host list after the settings'
own and `~/.ssh/config`'s, marked "from PuTTY", skipping a name either
already has; the list reads them each time it opens. Enter on one makes
it a host of the settings (`PutHost`) and connects; → makes it one and
opens its form; Delete says it is PuTTY's and changes nothing; F2 puts
its line in quick connect. A session it jumps through is made a host
with it, so the `jump` names a host. The other way, an "Import" that
copies every session once, would put sessions nobody uses into
`config.toml` and need a step and a dialog; listed, PuTTY's sessions
work at once, and only those used become puritty's. A user done with
PuTTY who wants them gone removes them in PuTTY (or deletes the
registry key); a setting to hide them can come if anyone asks.

**Built.** `Putty` (pure): `unescape`, `parseFile` (Linux's files),
`parseSessions` (Windows' text), `hosts`. Windows reads the registry in
C (`puritty_win32_puttySessions`, `packages/win32`'s new `Registry`
module): each key unescaped and read in the ANSI code page
(`MultiByteToWideChar` in the machine's code page, below), its values as `[name]` and `Key=Value`
lines in UTF-8, a control character in a name or value made a space.
`app/linux/src/PuttyStore.geng` and `app/windows/src/PuttyStore.geng`
read each platform's place; `SettingsProgram` reads them as the window
opens, beside `~/.ssh/config`; `SettingsWindow`'s rows gain `putty`, the
host a session becomes; `fromPutty` makes it and its jump chain hosts.
English and Korean words for "from PuTTY" and the two messages; the user
guide's Hosts section says what is taken.

**Measured**: twelve tests in the app suite (420, from 408): names
unescaped (a space, a dot, UTF-8, a `%` that is not an escape); the
registry's text; a host's address, user, port, command and title;
`UserName` and port 22; telnet, serial, an empty host and Default
Settings left out; a jump by a session's name, by `user@host:port`, and
a SOCKS proxy not taken; CP949 from "Use font encoding" and a Hangul
font; default and changed colors and font; the rows listed after the
hosts, without a name the settings have; Enter saving the session and its
jump host, then connecting; Delete; Right.

**On beelink1** (Windows 11, its ANSI code page 1252), six sessions
written to the registry as PuTTY writes them (`Default%20Settings`,
`prod%20web`, `Caf%E9`, `bastion`, `inner` through `bastion`, and
`router`, telnet) and `puritty.exe hosts` opened: five hosts listed after
`~/.ssh/config`'s two, "PuTTY의 세션", Default Settings and the telnet one
left out. The first build showed `Caf�`: Geng's manifest makes the
process's ANSI code page UTF-8 (`activeCodePage`, geng-lang
`runtime/windows/geng_sys.c`), so `CP_ACP` in puritty is not the code
page PuTTY wrote the name in. The name is now read in the machine's
(`Nls\CodePage\ACP` in the registry, else the system locale's), and
showed `Café`. The registry key and the probe's files were removed after.

**MobaXterm, not built.** Its sessions are lines of `[Bookmarks]` and
`[Bookmarks_N]` sections (`SubRep` the folder): `name=#109#0%host%port%user%…`,
`%`-separated groups after `#`. MobaXterm does not document the format;
third parties' readings agree on the first fields (type, host, port,
user) and give a key file and jump host further on, but disagree on
where, and on where the installed edition keeps the file (`MobaXterm.ini`
beside the program, under `%APPDATA%\MobaXterm`, or the registry). Not
built until it is read against what a real MobaXterm writes.


## SG22 · A row under the header takes none of its clicks (2026-11-23)

The code review's PS5. The list is drawn clipped to its box, under the
header with the search field and the "Modified only" switch, but each
row's hit boxes were pushed whole, and, drawn after the header, they came
first. On a page taller than the window, with the first row shown cut by
two lines or more (as Down to the last row leaves it), a click on the
search field or the switch was the row's, or its value's: the list jumped
and a switch nobody could see was flipped.

Now `Drawn` has `hitClip`, set to the list's box while the rows, the
suggestions and the choice list are drawn: `target` cuts each box to it,
and leaves out one that is all outside.

Test (the app's SettingsWindow suite): the middle of the search field and
of the switch, the list scrolled 0 to 6 lines. Before, scrolled 2, 3 and
6 lines, they landed on `OnRow 0`, `OnValue 0` and `OnRow 1`; now on the
field and the switch every time.


## SG23 · What is typed stays the setting's it was typed into (2026-11-23)

The code review's PS3. What was being typed held no setting: each key
asked `focused m`, the row with the focus, again. Under Modified only the
rows listed depend on the settings, which typing itself changes, and
Ctrl+M changed the list (row 0) without ending the typing, so the next
keys went into another setting's value: a font size of 25 written while
the cursor blink was being typed, and Esc then setting that other
setting to blink's old value. Ctrl+F and Ctrl+Z also dropped the typing
without the undo entry Enter makes, so what it wrote could not be
undone.

Now `Typing` keeps the key of the setting typed into, and `typedOn`
writes, reverts (Esc) and ends (Enter) through that setting whatever row
has the focus. Ctrl+Z, Ctrl+M and Ctrl+F end the typing as Enter does
(`endTyping`), its change undoable, before they act.

Test (the app's SettingsWindow suite): with Fira Code set, Font size
typed to 114, then Ctrl+M and Ctrl+Z. Before, the typing went on into
the row now first and Ctrl+Z undid nothing (`font.size = 114` alone);
now Ctrl+Z writes `font.size = 11` back.


## SG24 · Undoing a change to the hosts undoes that change only (2026-11-23)

The code review's PS10. Ctrl+Z after a change to the hosts put back each
host of the snapshot that was not in the hosts now (`PutHost`, the
window's fields) and deleted every host now the snapshot did not name.
A rename, done with `renameTable`, which keeps the table whole, was
undone as a new bare table under the old name and the renamed one
deleted, its `bookmarks` (FT33), comments and sub-tables gone; and a host
added to the file by hand, or by another window, after the change was
deleted by its undo.

Now the undo entry keeps what the change did (`HostsWere { hosts, did
}`) and Ctrl+Z undoes only that: a rename is renamed back (the table
kept), a host the change wrote is put back as it was or taken out if the
change made it, a host it took out is put back; nothing else is touched.
`Schema.writeHost` writes a host's `bookmarks` too, which no field of the
window shows.

Left: a host removed and put back by Ctrl+Z is written from its fields,
so comments inside its table are not kept.

Test (the app's SettingsWindow suite): a host renamed and Ctrl+Z. Before,
`put build-box` and `delete box2`; now `rename box2 to build-box`. And a
host with bookmarks written whole keeps them; before, they were lost.

## SG25 · The recent and folder files changed one window at a time (2026-11-26)

The code review's MB12. The recent connections (SG14), the hosts' folders
(FT26) and the settings window's page are small files in the state
folder that several puritty processes change: a restore starts its
windows at once, each a process, and two `puritty --host` started
together both remember a connection. Each change read the file, changed
it and wrote it through one shared `NAME.new`, then moved that into
place: two at once lost one change, and two writes to the one `.new` at
once could leave a file that was not TOML, which reads as empty, so the
next change wrote a list of one and the history was gone, with nothing
said. `FileChange` now holds `NAME.lock` beside the file across a read,
change and write (`File.tryLock`, tried for two seconds, the change made
anyway past that), and each process writes through `NAME.PID.new`, a
name of its own.

**Tested** (the app's native suite, 632): twenty connections remembered
at once (`Task.concurrent`) are all in the file after. Before, one was.

## SG26 · A paste or a commit gives a field its printable characters (2026-11-27)

The code review's PS21. A key's text goes into a field only when it is
printable, but a paste (joined into one line by `oneLine`) or an input
method's commit was inserted as it came: ESC, NUL, BEL, C1 controls and
the bidirectional overrides went into a title, a host's name, a command
or the quick connect line, were written to `config.toml`, shown in the
lists, and given to the puritty quick connect starts. `Typed`, which
both arrive as, now keeps only what `TextEdit.printableText` keeps: no C0,
DEL or C1, and no bidirectional embedding, override or isolate.

**Tested** (the app suite, 674): `a ESC [2J b BEL c U+202E d` committed
into the title writes `a[2Jbcd`. Before, the controls went in.

## SG27 · A command's words with quotes in them come back whole (2026-11-27)

The code review's PS15. The settings window shows a command
(`[program] command`, a host's) as its words with spaces between, a word
holding a space in quotes, and reads the text back the same way. A
quote inside a word was written as it was and read as quoting:
`["sh", "-c", "echo \"a b\""]` came back as `sh`, `-c`, `echo a`, `b`
after any edit, and a word such as `a"b` made every edit fail ("quote
not closed"). Now `wordText` writes a `"` as `\"`, and a `\` as `\\`
where a quote or a backslash follows it or the word ends, and quotes a
word holding a space, a tab, a quote or a backslash; `words` reads `\"`
and `\\`, and a backslash before anything else as itself, so a Windows
path such as `C:\Users\me\x.exe` reads as it is typed.

**Tested** (the app suite, 675): five commands go to the window's text
and back unchanged: a quoted argument, a lone quote, a Windows path, a
word ending in a backslash, an empty word and a tab. Before, the first
came back as four words and the second did not come back at all.

## SG28 · A text record's text held to 65,535 bytes (2026-11-27)

The code review's PS14. The settings window's and the picker's drawing
is a list of records for the renderer (`SettingsGui`); a text record
writes its text's length in two bytes. A text past 65,535 bytes (a
setting's value of 70 KB in `config.toml`, a large paste into quick
connect) had its length written modulo 65,536: the renderer took that
many bytes as the text and read the rest as records, drawing garbage and
dropping what came after. `recordText` now cuts the text at the last
character within 65,535 bytes, for both kinds of text record; nothing
that long can be seen.

**Tested** (the app suite, 676): 70,000 `a` and 30,000 `한` (90,000
bytes) each make a record of 11 bytes and 65,535 of text. Before, 70,011
and 90,011.

## SG29 · The terminal's scrollbar over millions of rows (2026-11-27)

The code review's PS23. The scrollbar's thumb and a press on it come of
products of a pixel count (up to some two thousand) and a row count, and
`scrollback.lines` goes to ten million: past about a million rows of
history the product passed 2^31, so the thumb was drawn in the wrong
place and a press jumped to a wrong row. Both are now worked in `Float`
(`Dialog.scrollbar`, `scrollbarHit`).

**Tested** (the app suite, 677): five million rows; a press at the
track's top is all the way back, at its middle about halfway, at its
bottom none. Before, the press at the bottom gave 4,271,222 rows back,
on node and natively.

## SG30 · The file read again: settled, its problems shown, a stale error cleared (2026-11-27)

The code review's PS20. When `config.toml` changed from elsewhere the
settings window read it at once, so an editor's save in several writes
could be read half written: "… is not TOML" went to the foot, and the
good read that followed did not clear it. A read that decoded with
problems (an unknown key, a value out of range) was kept in the model and
shown nowhere, where the terminal puts it on its title. Now the window
waits `SettingsSource.reloadDelayMs` (50 ms, the terminal's) before
reading; a failed read's message is marked the file's (`unread`); a read
with problems says them at the foot, as the window's start does
(`reportsMessage`); and a clean read clears a message that was the
file's, leaving any other (a write that failed) as it is.

**Tested** (the app suite, 678): a failed read then a clean one leaves
the foot empty; a read with a problem shows it; a write's failure stays
after a clean read. Before, the first kept "not TOML" and the second
showed nothing. The wait is not tested: no test makes an editor's
writes.

## SG31 · What names a host follows its rename (2026-11-27)

The code review's PS25. Renaming a host in the settings window renamed
its table and nothing that named it: another host's `jump = "old"`,
`start = "host:old"` and the recent connection `old` were left pointing
at a name no host had, and Enter on that recent row ran `--host old`.
Now the rename (`renamedAround`) writes again each host that jumped
through it, with the new name, rewrites `start` when it named the host,
and renames its recent row, in the window and in the recents file
(`RecentFile.rename`, under the file's lock, MB12) with the jump list
after. Ctrl+Z puts all of them back: the jumping hosts as they were,
`start`, and the recents, the file's too, since undo's rename back goes
through the same effect.

**Tested** (the app suite, 679): `build-box` renamed `box2` where `web`
jumps through it, `start` is `host:build-box` and `build-box` is a
recent: the rename writes `web` and `start`, and all three follow; Ctrl+Z
brings all three back. Before, only the table was renamed. The recents
file's rename is not tested.

## SG32 · A dialog's lines wrapped, held to the window, and cleaned (2026-11-27)

The code review's PS22. A dialog (`Dialog`: a question, a confirmation,
an upload's) cut each line at its box's width with `…`, so the end of a
long path or file name, where paths differ, was not shown; its height
grew with its lines without bound, so enough of them put the hint and the
buttons below the window, answerable by key only; and its text was drawn
as given, the controls in a name a host or a dropped file supplied with
it. Now `layout` wraps each line to the box as the settings window wraps
its descriptions (`SettingsGui.wrapAll`, after a path's slashes too),
keeps as many lines as the window has room for, the last of them `…` when
some are left out, and drops C0, DEL, C1 and bidirectional controls from
the title and the lines (`shownText`). A piece with no space or slash
wider than the box (a fingerprint) is still cut at its end.

**Tested** (the app suite, 683): a dialog naming an 86-character path
shows its `ending.tar.gz`; one of 200 lines in a window 20 rows high has
its button somewhere on the window; ESC in a line is not drawn. Before,
none of the three.

## SG30 · The settings window measures once a change and finds a row's place at once (2026-11-27)

The code review's PS17. One key was three `SettingsGui.measure` passes,
each wrapping every listed row's description word by word: before the
update, after it, and again in `draw`. The paint then found each row's
place by adding up the lines of every row above it (`rowTop`, O(i), three
times a row). On the Hosts page it also made the host list again for each
row drawn (`hostRows`, O(aliases × hosts)). And every event in the
settings file's folder was a whole frame, including the `.bak`, the
`.new` and the rename of the window's own write, which `ours` already
knew were not the file.

- `SettingsGui.measureKey` is what `measure` reads: its sizes and each
  listed row's description and note. `SettingsProgram.measured` measures
  again only when the key differs from the one the window was measured
  for (`measuredFor`). Otherwise it keeps the lines and clamps the scroll
  to them, as before.
- `withRowLines` keeps the lines' running sums (`tops`), so `rowTop` reads
  a row's line, and a row past the measured ones adds `linesPerRow` each.
- `paint` takes the host list and the row count once a frame.
- `waitTurn` waits past a change in the folder to another file
  (`changeOf`) without drawing.

**Measured** natively (a scratch program over `SettingsWindow` and
`SettingsGui`, 600 `~/.ssh/config` aliases, the Hosts page, 120 by 40
cells): 200 Down keys, each measured and painted, took 194 to 196 ms
before and 18 to 19 ms after, three runs each, with the same 274,080
bytes of frames. The measure skipped by the key is not in that number,
since the probe measures once a step on both sides, and the Hosts page
measures nothing. The app suites pass (683), and so do
`harness/settings.py` (20) and `harness/reload.py` (20).

`harness/hosts.py` failed 9 of 13 before this, at `HEAD` too: since
85f5b61 a host goes to ssh after `--`, and the pins did not have it. They
were written again, and the diff is that `--` alone. 13 of 13 pass.

## SG33 · Korean particles chosen for their word, and the Korean read over (2026-12-01)

A Korean message whose value comes before a particle wrote the pair,
`{{name}}을(를)`, `은(는)`, `이(가)`, `(으)로`, `(이)라는`: right, but the mark of
software that did not choose. `Josa.resolve` now chooses, once the values
are in (`Words.say` for Korean), by how the word before the particle ends:

- a Hangul syllable by its final consonant, exactly, ㄹ taking 로;
- a number as it is read, by its last digit (일 칠 팔 ㄹ; 이 사 오 구 a
  vowel; 삼 육 영 a consonant) or by its zeros (십 백 천 만 억; 조 a vowel);
- a Latin word only where its reading is plain: `l` (ㄹ), `m`, `n`, `ng`
  a consonant; a vowel letter, `r`, `s`, `x`, `z`, `f`, `v`, `h`, `j`,
  `w`, `y` a vowel (서버, 박스); `k`, `t`, `p`, `b`, `c`, `d`, `g`, `q`,
  which Korean reads either way (북, 메이크), keep the pair;
- anything else keeps the pair. Quotes and brackets after the value are
  looked through.

The Korean was read over too, for what read as translated:

- "보이는 탭" (the shown tab) is 현재 탭, as Korean software says it;
- "비워 두면 키가 없습니다" is "비워 두면 단축키를 쓰지 않습니다";
- "돌고 있으면" (running) is 실행 중이면;
- descriptions that ended in a fragment or a spoken 요 end in -니다, and a
  message that tells the user what to do says it as one ("그 파일에서
  바꾸세요", "Delete를 누르세요");
- some phrases said what they did not mean: the tab color's "물을 수
  있습니다" (the user "asks"), the frame interval's "최대 이 간격으로" (it
  is a floor: "이 간격보다 자주 그리지 않습니다"), the launch error's "와
  호스트 이름" ("`host:` 뒤에 호스트 이름을 붙인 것"), "수정한 때" (수정한
  날짜, as Windows' Explorer has it).

Tests: particles for Hangul, numbers and Latin words, a pair kept where
the reading could go either way, and two messages as the window says them.

## SG34 · A line before the menu's connections (2026-12-02)

*Gilbert, 2026-12-02:* the "Connect to …" items are another kind from those
before them, so a line stands between. It is an item that does nothing
(`Menu.Divides`): drawn in the box, the keys pass it by, a press on it
leaves the menu up. On Windows it is the system's own separator, in the
pop-up and the title bar's menu, which take an item `-` as one. With no
connections there is no line.

**Tested.** The app suite, and pictures of the drawn menu on Linux.
Windows' menus are built by code that had the separator, and not looked at.

## SG35 · An unset choice named for what it means (2026-12-03)

Gilbert, 2026-12-03: on the Advanced page, **Diagnostic log keeps only**
offered "The system's", which makes no sense there. Every optional choice
showed its unset entry so, a name right for `[window] language`, `[font]
language` and `[terminal] charset`, whose unset value is the system's
language or its locale's character set, and wrong for `[debug] only`,
whose unset value keeps everything.

`Schema.unsetLabel` names an optional choice's unset entry: `Named` where
it is not the system's, `TheSystems` for the rest (a type of its own, not
a `Maybe`, since the system's is a case and not a fallback, which `geng
checks` would list as one that runs: VC85); the field and the open list show it
(`SettingsGui.unsetText`), and the Korean comes from `unset.KEY`, as a
choice's does from `choice.KEY.VALUE`. `[debug] only` reads
**Everything** unset, and its two values by what they keep, where they
were shown as the file's words: `probes` **Questions and answers**, `app`
**Questions, answers and ignored** (Korean 전부, 질문과 응답, 질문, 응답,
무시한 시퀀스). The file keeps `probes` and `app`.

Tested: an app test holds the three English names, the three Korean, and
the languages' and character set's unset entry staying the system's.

## SG36 · Thai, and a line too wide broken between its characters (2026-12-05)

Gilbert, 2026-12-05: a Thai translation. `Words.thai` has a text for
every key Korean has, 359 with the language's own name, from the English
(the schema's labels and descriptions, the window's own words), not from
the Korean: what the window says, every setting's label and description,
the pages, the choices, the folder picker and the file view. `[window]
language` takes `th`, and a system language that starts `th` (`th_TH.UTF-8`)
is Thai. There is no particle to choose (SG33), so `Words.say` puts the
values in and nothing more; the fallback is English, as Korean's is.

**Thai writes no space between words**, only between phrases and
sentences, and `wrapAll` broke a line at spaces (and an address after its
slashes, SG18), cutting with "…" a piece still too wide. A Thai phrase is
often wider than a description's line, so it would have been cut, which
SG12 forbids. Now a piece too wide for a line is broken between its
grapheme clusters (`String.graphemes`, UAX #29), and two Thai rules keep a
syllable whole where a cluster boundary is not one: a vowel written before
its consonant (เ แ โ ใ ไ) stays with what follows it, and a vowel written
after one (ะ า ำ ๅ) or ๆ with what comes before. This is not word breaking,
which for Thai needs a dictionary (ICU's); a long phrase can still be
broken inside a word, though never inside a syllable's cluster. The Thai
text puts a space at each phrase boundary, as Thai typesetting does, so
most lines end at one. The same rule now wraps a fingerprint or another
piece with no space or slash, in a description or a dialog (SG32), where
it was cut at its end; nothing is hidden.

Tested (the app suite, 937): Thai has every English key and every key
Korean has, every setting has a Thai label and description and every one
it names is a setting, a Thai message takes its values, a system's `th`
is Thai and `[window] language = "th"` chooses it, a Thai description at
a narrow width wraps with nothing cut, nothing lost and no vowel parted
from its consonant, and a fingerprint wraps whole.
The settings gate, 21 of 21. Looked at on Xvfb with the system's Noto
Sans Thai (the pixels gate's fonts have no Thai, so no picture is
pinned): marks stacked by HarfBuzz, and on the Appearance and Sound pages
every description's lines end at a phrase's space.

## SG37 · The search finds what the window shows, in its language (2026-12-05)

Gilbert, 2026-12-05: search needs to work on the displayed language. The
search matched a setting's English label and description, its name in the
file and its English search words (`words`), whatever the window spoke,
so Korean or Thai typed into it found nothing, and English found settings
whose shown text did not have it.

Now `SettingsWindow.matches` takes the window's language and matches the
label and the description as the window shows them (`labelIn`,
`descriptionIn`, the table's, else the schema's English, which
`SettingsGui` draws with too), and the setting's name in the file
(`font.size`, `bold_is`), which no language changes. The English search
words are matched only in English, since they are English's synonyms
for its labels. The page counts beside the page names count the same
way. The window knows its language itself: its model holds the system's
language, and `SettingsWindow.speaking` is the settings' `[window]
language` over it, which `SettingsProgram` now asks instead of keeping a
copy.

Tested (the app suite, 938): in Thai "ตัวหนา" finds **Bold is bright**,
"bold is" does not, and "bold_is" does; with the settings' language
Korean over a Thai system, "굵은 글자" finds it and the Thai does not; in
English "bold is" finds it and the Thai does not. Before, the Thai and
Korean queries found nothing.

The settings gate's `language-chosen` case found the language setting in
a Korean window by typing "english", which matched only through the
English search words; it types `window.language`, the setting's name in
the file, now. 21 of 21.

## SG38 · Thai broken where a word ends, found by ICU beforehand (2026-12-05)

Gilbert, 2026-12-05, after SG37: do the ICU word breaks for Thai. SG36
broke a Thai phrase too wide for a line between any two grapheme
clusters, so a line could end inside a word (หน้าจ / อ, in the screen's
picture). Applications usually find Thai's word ends as they lay a line
out, with a dictionary: ICU's line breaker in browsers and Android,
libthai under Pango and Qt, Windows' and macOS's own. puritty's words are
fixed, so they are found once, beforehand, and kept with the text.

- **`app/words/th.txt`** holds the Thai, a key, a tab and the text, with
  `|` between two Thai characters where a word ends. It is what a
  translator edits and a Thai reader reviews; the marks show where a line
  may break.
- **`app/words/gen-thai.py`** writes `app/src/WordsThai.geng` from it,
  each `|` a U+200B; `--check`, in the unit gate as `thai-words`, fails
  when the two differ, and a `|` anywhere but between two Thai characters
  is an error. `--segment` marks a line that has none with ICU's Thai line
  breaker (PyICU, ICU 74.2 here), and `--icu` lists where `th.txt`'s marks
  differ from ICU's. The gate needs no ICU, so it gives the same answer on
  every machine whatever ICU it has.
- **ICU's dictionary lacks the loanwords** a terminal's settings are full
  of, and breaks inside them (แท็|บ, โปร|แก|รม, จะบัน|ทึก), and then
  misreads the words beside them (เสีย|ง|บี๊ป, วา|งบน, ต่อว่า|งอ|ยู่).
  `gen-thai.py`'s `WHOLE` keeps 43 words whole and marks their edges;
  ว่าง is kept only with อยู่, since ระหว่าง holds it. Every one of the 302
  marked lines' pieces was then read as a word.
- **The marks are drawn nowhere and searched nowhere.** `Words.lookup` and
  `Words.say` take them out; `Words.lookupBreaking` keeps them, and only
  a setting's description is drawn through it, into `SettingsGui.wrapAll`,
  which breaks at a mark as at a space without one, and takes the marks
  out. A word wider than a line still falls to SG36's clusters. A message
  in a dialog (SG32) is said without marks and wraps as SG36 does; none
  of the Thai messages is long enough to need more.

Tested (the app suite, 940): no Thai text looked up or said holds a mark;
a Thai description at a narrow width breaks only where `th.txt` marks a
word's end or has a space, draws no mark, and loses nothing. Without
`wrapAll`'s step at the marks, the second fails: a line ends inside a
word, and the marks are drawn.
Settings gate 21 of 21. Looked at on Xvfb as in SG36: a description's
lines now run to the width and end between words inside a phrase
(หากต้องการเพิ่ม / ฟอนต์ของคุณเอง), where SG36's ended at the phrase's space
before it, and no mark is drawn.

## SG39 · Delete on a PuTTY session hides it (2026-12-12)

Gilbert, 2026-12-12, testing on beelink1: one of his PuTTY sessions is a
bad entry, and the host list gave no way to remove it. Delete on a PuTTY
row said "inner is PuTTY's; it is removed in PuTTY" and did nothing,
since SG21 only reads PuTTY's store. That leaves a user who has moved off
PuTTY needing PuTTY to tidy puritty's list.

**Decided** (Gilbert, asked between hiding it in puritty, deleting it from
PuTTY, or a choice each time): hide it in puritty. PuTTY's registry key
or session file is never written.

- **`[connections] hidden_putty_sessions`**, a list of names (a new kind,
  `Schema.Names`: a TOML array of strings, typed in the window as
  `Command` is, a name with a space in quotes). The host list leaves out a
  session it names. Its default is empty, shown as "None".
- **Delete** on a PuTTY row adds the name and says "inner is hidden from
  the list · Ctrl+Z puts it back; PuTTY keeps it". It is a setting's
  write, so Ctrl+Z is the ordinary undo, and the setting on the Program
  page brings back any of them later.
- A session that is already a host of the file, or named by
  `~/.ssh/config`, was never listed as PuTTY's, so nothing changes there.

Tested (the app suite, 985): Delete on a session writes the setting with
its name and lists the others; Ctrl+Z writes it empty and lists it again;
a file naming two sessions, one with a space, lists neither, reports
nothing, and gives the names back as the window's text. `scripts/checks.sh`
holds Main with the change.

## SG40 · A row scrolled under the header stays under it (2026-12-31)

Gilbert, on the Chromebook: the list, scrolled, was printed over the
search box. Linux and Windows did it too. A frame has one clip at a time,
so a row's, which keeps its words out of the value beside them, took the
place of the list's, which keeps the rows under the header; a value being
typed did the same with its field's. `clipWithin` clips to the part of the
one inside the other, the list's being in `Drawn.hitClip`, where the clicks
had it already.

`harness/settings.py`'s `header-kept` turns the wheel over the list, then
again with a value being typed, and holds the header's 50 rows of pixels to
what they were. The build before changed them in 10 of 16 pictures. No
picture has a typed value half under the header: the wheel's steps pass it.


### A row scrolled half away covered the next (2026-12-31)

Gilbert, on a Chromebook: a changed setting's bar, and the shade of the row with the focus, stayed at the top as it was scrolled
away, over the next setting. `SettingsGui.box` gave a box that begins above the window the place 0 and its whole height, on
every system. What is above is cut off now; a unit test has it.


## SG41 · puritty's menu in the interface's font (2027-01-01)

*Gilbert, 2027-01-01:* "the pop-up menu is ugly; it uses the monowidth font
instead of the font we use in settings". The menu puritty draws itself was
two: over the file view one in pixels with the interface's font (FT58), on
cells, and everywhere else a box of `│` and `─` painted as the terminal's
text.

It is one now, wherever it opens (`Menu.layout`, `Menu.draw`):

- in the interface's font and with the colors of the settings window's own
  lists, its box as wide as its widest item measures;
- a row a cell and a half high, or less, down to a cell, where the items
  would not fit the window's height;
- the item under the pointer marked, as the keys mark one.

Drawn over everything of the terminal's, it is also there under
`tmux -CC`, where the painted one was not: a frame there is tmux's canvas,
and Ctrl and the right button opened a menu unseen, which took the next key
or press. Over ssh's own screen it is seen too, and has the keys.

**A held Ctrl closed it.** Any key but the arrows and Enter closes the menu,
and a modifier is a key. The Ctrl it was opened with is held still, and a
system may repeat it (Android does, from half a second on). A modifier alone
leaves it up.

Windows' is the system's own menu, as before.

**Tested.** The app suite: where the box goes, from above and from its foot,
the rows when they do not fit, the item under the pointer, a press on an
item, a line and the edge, the modifiers. `harness/tmuxmap.py`, on Xvfb with
a real tmux: the menu over the panes with Ctrl held a second, an item marked
by the pointer, and nothing left after Esc.

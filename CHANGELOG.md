# Changelog

What changed in each numbered release of puritty, newest first. Each
release's downloads and checksums are on its
[GitHub release](https://github.com/gilramir/puritty/releases) page; the
dated previews before and between them are not listed here.

## Unreleased

**The menu**

- Changed: on Linux the Ctrl+right-click menu is drawn in the settings
  window's font and colors, and marks the item under the pointer. Windows
  keeps the system's own menu.
- New: in `tmux -CC`, a **λ** at the start of the tab bar opens the same
  menu with a click.
- Fixed: in `tmux -CC` on Linux, the menu opened but was not drawn.
- Changed: in `tmux -CC`, **New tab** in the menu and Ctrl+Shift+T open a
  tab of puritty's, as they do elsewhere. A new tmux window is the tab
  bar's `+`, or tmux's own keys.

**tmux**

- Fixed: in `tmux -CC`, a new window could begin with its shell's prompt in
  the middle of the line, mostly over a slow connection.

**Files**

- New: Ctrl+V in the file view or the folder picker takes a full path you
  copied, a file's or a folder's, on either side. Enter goes there; for a
  file, to its folder with the file highlighted, ready to copy.
- Changed: Ctrl+L, or a click on the path, selects the whole path, so what
  you type or paste replaces it.

**Windows**

- New: a puritty run as administrator says so: "Administrator:" before its
  title, and on Windows 11 an orange title bar and border. `[window]
  admin_color` is the color, and `admin_mark = false` turns it off.

## 0.6.0 — 2026-12-28

Three icons, for a terminal, ssh and SFTP; on Windows, a choice of shell
for new windows and tabs; SFTP straight from the menu or the command line;
and web addresses in the text that open with Ctrl+click, with links
underlined under the pointer.

**Icons and installing**

- New: three icons in the Start menu and the desktop's menu: **puritty**, a
  terminal on this computer; **puritty ssh**, the list of your hosts; and
  **puritty SFTP**, a host's files. The MSI and the `.deb`s add them.
- New: the Windows `.zip` has `install-shortcuts.cmd`, and the `.tar.gz`
  `install-desktop.sh`, which add the same three for you alone, and take
  them away again with `-Remove` and `--remove`.
- New: ssh and SFTP windows show their own icon in the taskbar or the dock,
  each kind under a button of its own. On Linux their window class is
  `Puritty-ssh` or `Puritty-sftp`, which a window manager's rule for
  exactly `Puritty` no longer matches.
- Changed: on Windows the Start menu's **puritty** opens a terminal on this
  computer. It used to open the host list, which is **puritty ssh** now;
  running `puritty.exe` itself still opens the list.
- New: `puritty terminal`, what the first icon runs: your shell, whatever
  `start` says.

**Shells on Windows**

- New: **Command** on the settings' Program page lists the shells this
  computer has: PowerShell 7, Windows PowerShell, the Command Prompt, each
  WSL distribution and Git Bash. **Other…** types a command, as before.
- New: the menu opens a new tab with any of them, beside a tab of another.
  A tab opened so keeps its shell when it is reopened or restored.

**The file view**

- New: **Open SFTP…** in the menu asks for a host and opens its files in a
  window of their own.
- Changed: on an ssh tab, the menu's **Files on this host** shows that
  host's files over the connection you have. It was called Files of this
  host.
- New: a round × at the top right of the files beside an ssh session closes
  them alone. The ssh tab stays.
- Fixed: on Windows, the menu of the title bar's icon has the same items as
  the one Ctrl and the right button open. It left out those for the tab
  shown, such as the host's files.
- New: `puritty sftp` opens the host list, and the host you choose with its
  files showing; `puritty sftp HOST` goes straight to one, by its name in
  the settings or as `user@host:port`.

**Links**

- New: a web address written in the text, `http://` or `https://`, opens
  with Ctrl+click as programs' own links do (Ctrl+Shift+click where a
  program has the mouse), in tmux panes too. The period or bracket after
  it is left off. On by default; `[links] find = false` turns it off.
- New: a link is underlined while the pointer is on it. With Ctrl held the
  pointer turns to a hand and the address it opens shows in the window's
  corner, since a link's text can say something else. `[links] show =
  "ctrl"` keeps all of it until Ctrl is held; `"never"` turns it off.
- New: `[links] open_https`, `open_http`, `open_mailto` and `open_file`
  open that kind of link with a program of your choosing, such as a
  browser that isn't your default: `open_https = ["firefox", "--new-tab",
  "{url}"]`. The link is one argument of its own, never read by a shell.

**Clipboard**

- New: **Copied** shows in the middle of the window for a moment when a
  program copies to your clipboard (OSC 52, as tmux and nvim do over
  ssh), and **Copy blocked** when puritty refuses one. `[clipboard]
  copy_flash = false` turns it off.
- New: under `tmux -CC`, what a program in a pane of the window shown
  copies reaches your clipboard. It used to be lost.

**tmux integration (`tmux -CC`)**

- Changed: in **Customize tmux…**, a double click on a heading such as
  Server Options opens or folds it. It asked for a new option's name, as
  tmux does; Enter on the heading still does.
- Changed: the line at the foot of that screen names the keys of the row
  you're on: how to open a heading, change an option, and find one.
- New: `[tmux] ctrl_overlap_ms`, off by default. Set to, say, 200, a key
  typed that soon after the prefix with Ctrl still down from it goes
  without the Ctrl when only the plain key is bound there, so `prefix [`
  typed quickly enters copy mode instead of sending `prefix Ctrl+[`,
  which does nothing.

**Pictures**

- New: `[images] read_shared_memory`, off by default. Turned on, a
  program on this computer may send Kitty's pictures through shared
  memory, as programs built with PixelGUI send every frame; puritty
  then spends about a third of what frames sent in the output cost it.
- Faster: the checksum of a picture sent compressed (Kitty's `o=z`, and
  PNG) takes several times less, so an animated PixelGUI window sent the
  ordinary way costs puritty about 40% less.

## 0.5.1 — 2026-12-13

A fix release for `tmux -CC`: a click on another window's tab no longer
waits behind a pane's fast output on a slow display, and `prefix ←` then
`prefix →`, typed quickly, both move the focus.

**tmux integration (`tmux -CC`)**

- Fixed: `prefix ←` then `prefix →`, typed quickly, moves the focus
  left and then right. The second key used to be typed into the pane,
  unless you waited half a second between them.
- Fixed: on a slow display, such as a remote desktop with no GPU, a
  click on another window's tab while a pane prints quickly (a
  `tar xvf`) shows that window at once, with puritty's own ssh client.
  It used to wait behind everything the pane had printed, often for
  many seconds, while puritty drew it a line at a time.

## 0.5.0 — 2026-12-12

Built from commit `fc1c8161`. Adds a key to the ssh agent from the passphrase box, a volume for the
bell and key sounds, and hiding PuTTY's sessions from the host list.
Copy mode and scrolled-back panes under `tmux -CC` hold still, and
saved windows are restored more safely.

**tmux integration (`tmux -CC`)**

- Fixed: copy mode holds still while output comes in. It used to follow
  the live screen at the bottom and slide a row per line when scrolled
  back.
- Fixed: a pane scrolled back stays scrolled back when the window loses
  the focus and gets it again, and the focus report is no longer typed
  into a pane in copy mode.
- Fixed: `prefix ;` typed quickly, with Ctrl still held, changes panes;
  it used to be dropped.
- Fixed: after tmux pauses a pane that puritty fell behind on, a
  fragment of an escape sequence the pause cut (`le` of a window title)
  could be drawn as text until the program redrew that row. The pane is
  now fetched once more from tmux when its output goes quiet.
- New: a ◳ in the tab bar makes a floating pane (tmux 3.8 and later).
- New: the map of sessions has a round × that closes it.

**The host list**

- New: Delete on one of PuTTY's sessions hides it from the list
  (`[connections] hidden_putty_sessions`); PuTTY's own copy is not
  changed, and Ctrl+Z brings it back. It used to say to remove it in
  PuTTY.

**The ssh client**

- New: a host whose only host key is ECDSA P-384
  (`ecdsa-sha2-nistp384`) can be reached; it used to fail with "no host
  key algorithm both sides have".
- New: when the ssh agent or Pageant is running, the passphrase box can
  add the unlocked key to it ("Add the key to the agent"). The key goes
  to the agent from puritty's C code, never through its other memory, and
  only to an agent run by you, the system or the administrators.

**Restoring windows**

- Fixed: a saved window whose state can't be read once is tried again at
  the next start, not forgotten with its tabs.
- Fixed: a window being forgotten can't be claimed by a puritty starting
  at the same moment, and a window that fails to start removes its lock
  file.

**Sounds**

- New: `[sound] volume`, 0 to 100, for the bell and the key sounds. The
  settings window plays the bell at the volume as you type it.

**Everything else**

- Less memory for long sessions: the core keeps fewer dead arrays, at a
  few more full collections.

## 0.4.1 — 2026-12-08

Built from commit `91f3a060`. Fixes a freeze over ssh and how puritty
reports a program's exit status.

- **A window over ssh no longer freezes while tmux still takes your
  keys.** A read of the ssh connection could be lost when another event
  arrived at the same moment, and a tmux reply whose end was lost held
  every later line of tmux back. Neither loses output now.
- **puritty's own exit status** is the shell's or the remote's when that
  is 0 to 255, and 1 otherwise. A negative status could become 0, a
  success.
- The Claude Code guide says why an answer repeats in the scrollback
  after a resize, and what helps.

## 0.4.0 — 2026-12-05

Built from commit `0aa7ae7`. Adds a file view for copying files with a
host, a map of tmux's sessions, and more for Claude Code under
`tmux -CC`. It also has an installer for Windows, and the settings
window speaks Thai.

**Windows**

- **An installer.** `puritty-0.4.0-windows-x64.msi` installs puritty for
  you alone, with no administrator rights, or for everyone who uses the
  computer. It adds a Start menu entry and, if you choose, puts puritty
  on PATH. Settings, Apps removes it, and a later version's MSI replaces
  it. The zip is still there.

**The file view**

- **Ctrl+Shift+E opens a tab with two panes**: this computer's files on
  the left, the host's on the right, over the ssh tab's own SFTP
  connection. There's no second login.
- **Copy and move both ways**, files and whole folders, with F5 and F6
  or by dragging from one pane to the other. Rename, delete and make
  folders on either side. A name that's already there is asked about,
  and nothing is lost or overwritten without asking.
- The copy goes on while you work in the terminal. The host's bookmarks
  are kept, Tab completes a path, and files dropped from your file
  manager land in the pane you drop them on.

**tmux**

- **The map** (Ctrl+Shift+M) shows every session, window and pane. Go to
  one, or drag a pane or window somewhere else: before you let go, it
  shows where it lands and the tmux command it will run, and `u` undoes
  it. Moves were measured on every tmux from 2.7 to 3.8.
- **Search**: Ctrl+Shift+F searches the active pane. Press it again to
  search every pane of the session.
- **The keys after the prefix**: press your prefix and wait a second to
  see the keys that can follow it and what they do.
- What tmux says under `-CC` stands out. A paste that starts with `-`
  reaches the pane, a key name tmux doesn't know is sent as its bytes,
  and synchronized output in a pane holds the window's frame.

**Claude Code**

- **Under `tmux -CC` each pane shows its Claude Code's state**: ◔
  working, ◉ waiting on you, ✓ done. Its tmux tab and puritty's tab show
  the most pressing one. A Claude Code hook reports the state: see the
  guide.
- **Ctrl+Shift+J goes to the next pane or tab waiting on you.**
- **Desktop notifications from tmux's panes are shown.** Before this
  release they never were.

**Languages**

- **The settings window speaks Thai**, as well as English and Korean.
  Thai lines break between words, though Thai writes no space between
  them. Search finds settings in the language the window shows.

**Everything else**

- The side padding is 4 points by default, as above and below, and the
  tab bar's names are larger.
- The folder picker's times are right on the other side of a change to
  or from summer time.
- Restoring windows and tabs, and tmux control mode, were explored state
  by state with a TLA+ model and a checker written in Geng. What they
  found is fixed: windows closed at the same time keep one, and a
  `config.toml` written as a window starts is read.

## 0.3.0 — 2026-12-01

Built from commit `a4c642b`. The release of two reviews: a code review
of every part of puritty and the libraries it is built on, and then a
security review of what a program, a host or a file name can make it
do. What they found is fixed, and the guides say what changed for you.

**Security**

- **puritty's own ssh client refuses a server that lets you in without
  checking anything** (no key, no password, no answer). Such a server can
  then ask for your passphrase in the terminal as if puritty did. A host
  that is meant to work so can be allowed with `trivial_login = "allow"`.
- **Programs copy to your clipboard (OSC 52) only from the tab you are
  looking at, while the window has focus**, so something in a background
  tab can't swap what you copied before you paste it. `osc52_write =
  "deny"` turns programs' copies off.
- **A forged tmux reply is caught**: under `tmux -CC`, a program that
  prints a line looking like the end of one of tmux's replies makes
  puritty leave tmux and say why, rather than read what follows as tmux's.
- **A dropped file's name is quoted for every shell**, fish and
  PowerShell included, so a name can't run a command.
- **A mail link that carries more than an address is shown first**, as a
  file link is, before a second Ctrl+click opens it.
- On Linux, **input another X client sends to the window is ignored**, as
  xterm ignores it; the ssh client makes `~/.ssh` private, and its first
  key exchange after a timeout avoids the cipher Terrapin attacks.
- Limits on what a program can make puritty keep: tmux panes, Kitty
  image placements and images, and font lookups for characters no font
  has.

**tmux**

- tmux's modes stack as tmux stacks them, the newest taking the keys.
- The session tree and lists page by what they show, and a kill question
  takes Y, as tmux's do.
- A window name tmux's prompt completes is quoted where tmux would read it
  as commands.
- Many smaller fixes from the code review: paste over tmux 2.x, nested
  `tmux -CC`, the status line before tmux 3.2, a clock in a window not
  shown, and more.

**Everything else**

- The folder picker speaks Korean, as the settings window does, and
  Korean messages use the right particle for the name before them.
- The tab bar cuts names when there are more tabs than fit, and key
  bindings match shifted characters, non-Latin layouts and the keypad.
- Dead keys and the Compose key work without an input method.
- On Windows: the clipboard, fonts named in other languages, a mapped
  network drive never touched for a remote program's picture, and the
  exe carries a version resource.
- Pastes of 40 MB arrive in a third of the time, frames with many images
  are ten times cheaper, and image decoding uses less than half the
  memory.
- File transfers: SFTP's failures are told apart and can be cancelled,
  uploads read a file in pieces, and the shell fallback works where a host
  turns SFTP off.

## 0.2.1 — 2026-11-19

Built from commit `76a427b`.

**Windows**

- Fixed: minimizing puritty and opening it again from the taskbar no
  longer empties the screen; the text that was there stays. 0.1.0 to
  0.2.0 all had this.

Linux builds are the same as 0.2.0's but for the version they say.

## 0.2.0 — 2026-11-19

Built from commit `07a9d0b`. The first builds for RHEL 10 and Debian 13.

**Pictures in the terminal**

- New: programs can show pictures: plots from `gnuplot`, photos from
  `chafa` or `timg`, previews in `yazi`, images in Neovim with
  snacks.nvim, and ratatui-image's programs. The user guide has a page
  on pictures, saying which programs need telling.
- New: all three ways of sending one: Kitty's graphics (with its
  Unicode placeholders), Sixel, and iTerm2's images (PNG, JPEG, and a
  GIF's first frame).
- New: under `tmux -CC`, pictures in a pane are drawn in that pane and
  cut to it.
- New: a program may ask the terminal's size in pixels.
- Pictures follow their text when the window is resized, and text written
  over a picture erases it there.
- With no picture on the screen, text and scrolling are as fast as
  before.
- A picture a program on this computer names by file (Kitty's `t=f`) is
  read only when you turn on *Pictures from files* (`[images] read_files
  = true`); it's off by default.

**Claude Code**

- New: a tab shows what the program in it is doing (◔ working, ◉ waiting
  on you, ✓ done, ✗ failed), from the Program Status Protocol.
- New: desktop notifications from programs (OSC 9, 777 and 99), with a
  setting to turn them off.
- New: links (OSC 8) open with Ctrl+click.
- The user guide has a page for using Claude Code in puritty.

**Passwords and passphrases (Windows)**

- New: puritty can remember an ssh password or a key's passphrase in
  Windows' Credential Manager, if you tick *Remember it* when asked. On
  Linux nothing is saved.

**The host list**

- New: PuTTY's saved sessions are listed in the host list.
- New: F2 edits a connection; the host list's text boxes scroll, paste,
  select, and move by words.

**The window**

- New: a little space between the text and the window's edges
  (*Padding at the sides* and *Padding above and below* in the settings).
- New: a session whose command fails keeps its window open, saying why.
- Fixed: reconnecting resets the old session's modes and keeps its
  screen.

**tmux integration (`tmux -CC`)**

- Fixed: a tmux client killed without saying `%exit` ends control mode.
- Fixed: the cursor stays where tmux puts it after a Kitty picture.
- Programs in a pane that ask the terminal questions through tmux's
  passthrough get their answers.

## 0.1.1 — 2026-11-17

Built from commit `5787464`.

**tmux integration (`tmux -CC`)**

- Fixed: a burst of output, such as bringing Claude Code back with `fg`,
  no longer scrolls past line by line; it's drawn once it ends.
- Fixed: a selection no longer stays highlighted after the program in
  the pane redraws (starting nano, for example).
- Fixed: detaching with `prefix d` no longer types a stray
  `display-message` command into your shell.
- Fixed: reconnecting (R) after a dropped connection reaches your new
  shell, not the old tmux screen.
- Fixed: pasting several lines into tmux keeps the line breaks, from
  Windows and with tmux 2.x.
- Fixed: leaving copy mode shows the live screen at once, not the page
  you'd scrolled back to.
- Fixed: after tmux control mode ends, the next `tmux -CC` in the same
  shell starts clean.
- Fixed: switching to another session shows a pane that's already in
  copy mode as copy mode.
- New: the mouse works in tmux's tree, buffer and customize modes,
  with their right-click menus.
- New: Tab completes at tmux's command prompt as your tmux version
  does, with a menu of matches where tmux shows one.
- New: Up and Down at the prompt go through tmux's own history
  (tmux 3.3 and later).
- New: bells follow tmux's `bell-action`, `visual-bell` and
  `monitor-bell`.
- New: `status-keys vi` at tmux's prompt.
- Alt-B, Alt-F and Ctrl-W at the prompt stop at the same places as
  tmux's.
- Copy mode shows the top line's time, as tmux 3.6 and later do.

**The terminal**

- Fixed: after zooming (Ctrl+=) or changing the font size, a program
  that asks for the cell size gets the new one.
- More of the esctest2 conformance suite passes: 410 of 567, up
  from 392.

**Windows**

- `puritty.exe` is signed by "Open Source Developer Gilbert Ramirez".

## 0.1.0 — 2026-11-16

Built from commit `e0d0a73`. The first release of puritty, a terminal
for Linux and Windows, written in [Geng](https://geng-lang.org). The
guide: https://gilramir.github.io/puritty/

- **tmux control mode**: `tmux -CC` and tmux's panes, floating and modal
  ones included, are drawn as puritty's own, with tmux's windows as
  tabs, the mouse on panes, and tmux's prompt, menus, session tree, copy
  mode and options editor drawn by puritty. Adapts to each tmux from 2.7
  to 3.8.
- **Fast over remote X11**: a renderer of its own sends the X server
  text and only what changed.
- **Korean, Chinese, Japanese and Thai**: input methods, wide
  characters, Thai's marks, Han characters' regional forms, and EUC-KR
  and CP949 built in.
- **Windows**: a host list with quick connect and its own ssh client
  (jump hosts, keys, the Windows agent and Pageant), recent connections
  in the taskbar's jump list.
- **Tabs**, search in the scrollback, both of X's clipboards and OSC 52,
  color schemes, your own keys, bells and key sounds, and a settings
  window in English and Korean.

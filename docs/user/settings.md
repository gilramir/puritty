# Settings

puritty reads `~/.config/puritty/config.toml` (on Windows
`%APPDATA%\puritty\config.toml`). Every key is optional. A change to the
file is taken by every open window at once, except the window's size and
the program, which new windows take.

A key puritty doesn't know, or a value a setting doesn't take, is reported
with its line and the nearest setting's name (`font.sise`: did you mean
`font.size`?) rather than silently ignored, and puritty goes on with the
rest. The report is on standard error, at the top of a new window, and on
the title until the file is fixed.

## The settings window

`puritty settings`, or Ctrl+Comma in any window, opens a window that changes
the settings without editing the file: search, a page of settings at a time,
each change written to the file and taken by every open window as you make
it, Ctrl+Z to undo, with the keys or the mouse. It edits the file in place
and keeps your comments. Its Hosts page adds, changes, copies, renames and
removes hosts. It speaks English, or Korean or Thai when your language is
one of those; `[window] language` chooses one over your system's.
A new window opens as the last one closed: maximized if it was, and
otherwise at its size; `[window] columns` and `rows` are the size of the
first. On its Sound page, the bell plays as you move through its list, and a key
clicks as you turn key sounds on, so you hear what you are choosing.

## The file

The settings most people change, not all of them: the rest are below
under [More settings](#more-settings), and the settings window's search
finds every one, with what it takes. A number outside its range is said
in the window's title and the setting's default used.

```toml
[window]
columns = 120
rows = 36
title = "puritty"           # while the program has set none
padding = 4                 # points between the text and the window's
                            # left and right edges, 0 to 72; 0 for none
padding_vertical = 4        # the same above and below
admin_mark = true           # Windows: puritty run as administrator says
                            # so in its title, and colors its title bar
admin_color = "#f28c28"     # that color, on Windows 11
language = "en"             # puritty's own words: "en", "ko" or "th"; your
                            # system's language when left out

[font]
family = "Fira Code"        # DejaVu Sans Mono when left out,
                            # Cascadia Mono on Windows; a font of your
                            # own: see fonts.md
size = 11                   # points, 4 to 200
language = "ko"             # the forms Han characters are drawn in:
                            # "ko", "ja", "zh-cn", "zh-tw" or "zh-hk"
ligatures = true            # the font's, as Fira Code's != and ->; the
                            # cell under the cursor is always drawn alone

[sound]
bell = "none"               # what Ctrl-G (BEL) sounds like: "none",
                            # "system" (the desktop's own beep), or a
                            # classic computer's: "apple2", "ibm-pc",
                            # "atari-st", "bbc-micro", "x11"
keys = false                # a click for each key typed, another for Enter
volume = 100                # 0 (silent) to 100; 50 is about half as loud.
                            # The "system" bell keeps the desktop's volume

[colors]
foreground = "#c5c8c6"
background = "#1d1f21"
palette = ["#1d1f21", "#cc6666", "#b5bd68", "#f0c674"]   # the 16 named colors, from 0

[terminal]
charset = "utf-8"           # or "euc-kr", "cp949"

[scrollback]
lines = 25000               # 0 to 10,000,000; 0 keeps none

[program]
command = ["htop"]          # what a new window runs, and its arguments;
                            # your shell when left out; on Windows the
                            # Program page lists the shells you have

[selection]
word_boundaries = " \t'\"│`|:;,()[]{}<>$"
copy_to_clipboard = true    # a selection goes to the clipboard too;
                            # true on Windows, false on Linux

[mouse]
paste_button = "middle"     # or "right"

[links]
find = true                 # web addresses in the text open with Ctrl+click
show = "hover"              # a link is underlined under the pointer; "ctrl":
                            # only with Ctrl held; "never": not at all
open_https = ["firefox", "--new-tab", "{url}"]
                            # a program for a scheme's links; [] for the
                            # desktop's (open_http, open_mailto, open_file)

[clipboard]
osc52_read = "deny"         # or "allow"
copy_flash = true           # "Copied" for a moment when a program copies
                            # to the clipboard, "Copy blocked" when refused

[files]
drop_uploads = "ask"        # files dropped on an ssh tab sent to its
                            # host: "ask" first, "allow", or "deny"
upload_through_shell = false  # true: where a host has SFTP turned
                            # off, an upload may run sh, cat and mv
                            # there instead; off, since it runs
                            # commands on your behalf (see
                            # Sending files to a host)

[images]
read_files = false          # true: a program on this computer may
                            # show a picture by naming its file
                            # (Kitty's graphics, Claude Code's mods)
read_shared_memory = false  # true: ... or by naming a shared memory
                            # object (PixelGUI's programs)

[debug]
log = false                 # true: a diagnostic log for each window,
                            # see the diagnostic log guide
drift = false               # true, with log: tmux panes that stop
                            # matching tmux are written in it
```

## More settings

These are kept as they are by nearly everyone, and named here so that
every setting is somewhere; their defaults are shown.

```toml
[font]
glyph_cache_mb = 8          # the glyphs drawn kept for reuse, 4 to 1024 MB;
                            # doubled, up to 16 times, while glyphs let go
                            # are drawn again

[colors]
bold_is_bright = false      # true: bold text in one of the first eight
                            # colors is drawn in its bright one

[cursor]
blink_ms = 500              # how long a blinking cursor is shown, then
                            # hidden, 0 to 10,000 ms; 0 never blinks

[frames]
every_ms = 16               # output is drawn at most this often, 1 to
                            # 1000 ms
sync_timeout_ms = 150       # how long a program may hold a frame back
                            # (mode 2026), 0 to 10,000 ms

[clipboard]
paste_folder = ""           # where a picture pasted into an ssh session
                            # is put on the host, ~/ its home there;
                            # empty: ~/.cache/puritty/paste

[keys]
mark_log = "Ctrl+Alt+Shift+M"  # while [debug] log is on, writes a
                            # numbered mark into the log; "" for none

[connections]
recent = 8                  # the connections made last the host list
                            # offers, 0 to 50; 0 keeps none
```

## Color schemes

`scheme` under `[colors]` copies another terminal's colors:

| `scheme` | from |
|---|---|
| `puritty` | puritty's own, the default |
| `ghostty`, `alacritty`, `putty`, `xterm` | those terminals' defaults |
| `campbell`, `vintage` | Windows Terminal's default, and the old Windows console's |
| `one-half-dark`, `one-half-light` | One Half |
| `solarized-dark`, `solarized-light` | Solarized |
| `tango-dark`, `tango-light` | Tango |
| `dark-plus` | VS Code's Dark+ |
| `green-screen`, `amber-screen` | the green and amber phosphor screens of early terminals |

```toml
[colors]
scheme = "solarized-dark"
background = "#001820"     # wins over the scheme's
```

A `foreground`, `background` or `palette` you write beside it wins over
the scheme's, wherever it is in the file.

## Hosts

Hosts are kept in the same file. `puritty --host NAME` connects to one, in
the host's own colors and font:

```toml
[hosts."build-box"]
host = "build.example.com"
user = "gilbert"
port = 22                        # left out: 22
identity = "~/.ssh/id_ed25519"   # left out: ssh's own choice
jump = "bastion"                 # another host, or user@host:port
command = "tmux -CC new -A -s main"
charset = "euc-kr"               # this host's, over the one above
bookmarks = ["/srv/www", "~/notes"]   # the folder picker's, on this host
title = "build"                  # the window's title; the host's name
                                 # when left out
paste_folder = "~/pasted"        # over [clipboard] paste_folder

[hosts."build-box".colors]
background = "#2a1010"
tab = "#c62828"                  # its tabs' color in the bar
foreground = "#e0e0e0"           # over the settings'
palette = ["#2a1010", "#ff6666"] # the named colors, from 0, over the
                                 # settings'

[hosts."build-box".font]
family = "Cascadia Mono"         # over the settings'
size = 12                        # points, 4 to 200
```

A name the file doesn't have is looked up in `~/.ssh/config`, so your
aliases work as they are.

`bookmarks` are the folders the folder picker offers on the host, which it
writes when you bookmark one there ([file-transfer.md](file-transfer.md)).

**PuTTY's saved sessions** are in the host list too, marked "from PuTTY",
after your own hosts and `~/.ssh/config`'s, so there is nothing to
import. Connecting to one (Enter), or opening it with Right, makes it a
host of your file first, with the session's host, user, port, command,
jump host ("SSH to proxy and use port forwarding"), title, and its colors
and font where you changed them from PuTTY's. From then on it is yours to
change; PuTTY's copy is left as it was. Sessions that are not ssh
(telnet, serial) are not listed. PuTTY's key files (`.ppk`) are not read
yet: if you log in with one, keep it in Pageant, which puritty uses.

To take a PuTTY session out of the list, choose it and press Delete. It is
hidden in puritty only; PuTTY keeps it. Ctrl+Z undoes it at once, and
`[connections] hidden_putty_sessions` (on the Program page, "PuTTY
sessions not listed") holds the names hidden, to bring one back later.

The host list's **Local shell** opens a shell on this computer instead of
a host (on Windows, PowerShell). It offers the connections you made last first (eight, or as
many as `[connections] recent` says; 0 for none): Enter makes one again,
Delete forgets it, and Right saves a quick one as a host. In quick connect,
anything after a space is a command to run there, as with `ssh`:
`gilbert@build tmux -CC attach`. To change a connection before making
it, choose its row and press F2 (or click its pencil): its line goes into
quick connect, where you can edit it and press Enter. Up in an empty quick
connect brings back your recent connections one at a time, as a shell's
history does. The boxes take Ctrl+V and Shift+Insert to paste (a paste of
several lines comes as one, joined by spaces), Ctrl+C and Ctrl+X to copy
and cut, Ctrl+A to select everything, Shift with the arrows to select,
and Ctrl with the arrows and Backspace to move and delete by a word. The same recent connections are in the
menu (Ctrl and the right button, and on Windows the title bar's menu), as
"Connect to …" before your saved hosts, and on Windows in the taskbar's
jump list: right-click puritty's button, under **Recent connections**. If
the jump list stays empty, Windows is set not to show recently opened
items (Settings, Personalization, Start). `start = "hosts"` at the top of the file makes
plain `puritty` open the host list, and `start = "host:build-box"` connect
straight there; `puritty shell` still opens a local shell.

**On Windows** puritty connects with its own ssh client: no OpenSSH and no
pseudo console between the host and the terminal. It checks host keys
against `~/.ssh/known_hosts` and asks before trusting a new one, uses your
keys and the Windows ssh agent or Pageant, asks for a passphrase or a
password in the window, and goes through jump hosts as `ProxyJump` does.
When it asks for a key's passphrase and an agent is running, the box has
a checkbox "Add the key to the agent": ticked, the unlocked key is given
to the agent, and the next connection needs no passphrase.
On Linux puritty runs OpenSSH, unless a host says `client = "built-in"`.

puritty's own client refuses a server that lets you in without checking
anything: no key, no password, no answer to a question. Such a server can
then show a prompt for your passphrase in the terminal, looking just like
puritty's own, and read what you type. puritty ends the connection and
says why. For a host that is meant to work that way (some routers and
public services do), allow it for that host only:

```toml
[hosts.router]
host = "192.168.1.1"
trivial_login = "allow"
```

puritty then logs in, and says in its own strip, which a server cannot
draw, that the server let you in with nothing proved.

When the window asks for a password or a key's passphrase on Windows,
Tab checks "Remember it in Windows' Credential Manager", and the next
connection logs in without asking. Remembered ones are listed in Control
Panel's Credential Manager under "Generic credentials", named
`puritty:ssh:…` and `puritty:key:…`, where you can remove them; one the
server refuses is asked for again. `remember_secrets = "never"` under
`[connections]` turns the offer off. Nothing is remembered on Linux.

On Android the same box says "Remember it in Android's secure storage":
the password is kept in puritty's own files, encrypted by a key that
Android holds and gives to no one. There is no list of them: one that is
refused is asked for again, and Android's "Clear storage" for puritty
removes them all, with the settings and the keys.

When the network ends a session of puritty's own ssh, `reconnect` under
`[connections]` says what happens. `"ask"`, the default on Linux and
Windows, waits for you to press R. `"auto"`, the default on Android,
connects again by itself, after a second and then less and less often for
about an hour, and at once when you come back to the window; Enter
connects now and Esc stops it. It also asks the server every 30 seconds
whether it is still there, unless `ServerAliveInterval` in
`~/.ssh/config` says otherwise. You get a new shell, so what was running
in the old one is gone: run tmux on the host to keep it. A host whose
command is anything but tmux is not started again by itself.

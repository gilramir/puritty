+++
title = "puritty"

[extra]
headline = "A terminal that's fast, and just does things right"
lede = "puritty runs on Linux and Windows. It has deep integration with tmux, carries its own ssh client on Windows, and is quick on the desktop and over remote X11."
status = "**0.6.0.** puritty is its author's daily terminal. It is published now in source and binary form, but nobody but the author can build it until [Geng](https://geng-lang.org), the language it is written in, is published."
hero_image = "tmux-on-windows.png"
hero_alt = "puritty on Windows 11 with three colored tabs, the first connected to Linux with puritty's own ssh client and attached to tmux 3.8 by tmux -CC: git history in the left pane, two Chinese poems and a table in the right one, and Thai in a floating pane over them"
hero_caption = "On Windows 11, connected to Linux with puritty's own ssh client, running `tmux -CC attach`: tmux's panes and a floating pane, with Chinese and Thai, drawn by puritty, and three tabs of puritty's own."

[[extra.features]]
kicker = "tmux, natively"
title = "tmux's panes are managed by puritty"
body = """
Run `tmux -CC` and puritty draws tmux's panes itself, each a full terminal
of its own, with tmux 3.8's **floating and modal panes** in boxes over the
tiled ones and tmux's windows as tabs. You can move and resize panes with your mouse.
Your prefix and key bindings work
as in tmux, and tmux's own screens (its prompts, menus, session tree,
copy mode, even its options editor) are drawn by puritty too.

**The map** (Ctrl+Shift+M) shows every session, window and pane at once.
Drag a pane onto another's edge to put it beside it, onto its middle to
swap them, or between windows to give it a window of its own; drag a
window by its name. Before you let go, the map shows where it lands and
the tmux command it will run, and `u` puts it back.

**Search every pane** of the session with Ctrl+Shift+F twice, and press
your prefix and wait a second to **see the keys that can follow** and
what they do.

The session lives on the server. Close the window or lose the connection,
run `tmux -CC attach` again, and the same panes come back. Until now only
iTerm2 on macOS did this well.
"""
link = "@/guide/tmux.md"
link_text = "tmux in puritty"

[[extra.features.images]]
image = "tmux-panes.png"
alt = "puritty attached to tmux 3.8 with tmux -CC, in Ghostty's colors: two panes side by side, English in bold, italic, curly, dotted and dashed underlines and 24-bit color on the left, a Korean poem and table on the right, a floating pane of git history over both, and tmux's windows as tabs"
caption = "tmux's panes, a floating one over them, and tmux's windows as tabs."

[[extra.features.images]]
image = "tmux-map.png"
alt = "The map of tmux's sessions: three rows, database, release and work, each with its windows and their panes in their own shapes, the program's name and a few lines of each. In work's editor window, Claude Code's pane is picked up and held at the left edge of the logs window's pane, which is lit blue, and the line at the bottom reads: claude to window logs, join-pane -d -h -b -s '%0' -t '%3'"
caption = "The map: Claude Code's pane on its way to the logs window."

[[extra.features]]
kicker = "Pictures"
title = "Plots and pictures, right in the terminal"
body = """
Programs draw pictures where they put them, in the three ways
terminals know: **Sixel**, **Kitty's graphics** (its Unicode
placeholders too) and **iTerm2's images** (PNG, JPEG and GIF).
gnuplot, chafa, timg, yazi's previews and ratatui-image work as they do
in the terminals they were written for.

They work in a plain shell, through tmux, and in the panes of
`tmux -CC`, where each pane keeps its own pictures as you split, zoom
and resize.
And on Windows, through puritty's own ssh client.
"""
image = "seashell.png"
alt = "puritty in Ghostty's colors: the command gnuplot seashell.gp, under it a lit spiral seashell drawn by gnuplot in purple, red, orange and yellow, and the prompt below it"
script = "seashell.gp"

[[extra.features]]
kicker = "Claude Code"
title = "Built for Claude Code"
body = """
Claude Code asks the terminal what it can do, and puritty has the
answers.

- **Each tab shows what Claude is doing.** puritty speaks the new Program
  Status Protocol, and marks a tab ◔ working, ◉ waiting on you, ✓ done or
  ✗ failed. When a tab you aren't watching needs you, the window asks for
  your attention. Under `tmux -CC` each pane is marked too, and
  **Ctrl+Shift+J** goes to the next one waiting on you.
- **Desktop notifications**, in all three forms terminals send.
- **Pictures** that mods draw in the conversation.
- **Links** you open with Ctrl+click, plain web addresses too. Hold Ctrl
  over one to see where it really goes.
- **Shift+Enter** for a new line, no flicker, and the mouse in pixels for
  the fullscreen view, which works in `tmux -CC` panes too.

Run several sessions in tabs and see at a glance which one is waiting on
you.
"""
link = "@/guide/claude-code.md"
link_text = "Claude Code in puritty"
image = "claude-code.png"
alt = "puritty with three tabs, each running Claude Code: the first marked ✓ done, the second ◔ working, the third, shown, ◉ waiting on you. In it, a seashell plot that a mod drew in the conversation, and Claude Code asking permission to run a git command"

[[extra.features]]
kicker = "Local and remote X11"
title = "Fast over remote X11, and at home on your desktop"
body = """
GPU terminals draw every frame with OpenGL. Run one on a remote host and
the whole window crosses the network as pixels, about **4.9 MB a frame**.

puritty draws with a renderer of its own for X11. It sends the X server
text and small instructions, only what changed, and moves scrolled text
with one copy on the server. It's the same renderer on your own desktop
and over `ssh -X`. Measured over `ssh -X`:

| what you're doing | what crosses the network |
|---|---|
| scrolling in vim | about 500 bytes a line |
| `tail -f` on a log | about 420 bytes a line |
| `htop` updating | about 8–10 KB a second |

On a Wayland desktop, such as GNOME or KDE Plasma, puritty runs through
Xwayland, as X11 programs do there. A native Wayland window is on the
[roadmap](@/roadmap.md).
"""

[[extra.features]]
kicker = "Every script"
title = "Thai, Korean, Chinese, and Japanese, done properly"
body = """
- **Input methods work**, drawn at the cursor as you compose, tested over
  six IME setups: fcitx5-hangul, ibus-hangul, Mozc and pinyin among them.
- **Wide characters and grapheme clusters** take the cells they should,
  and copy back out as the characters you see.
- **Thai's vowel and tone marks stay with their letters.** What a Thai
  reader sees as one character is often several pieces stacked together:
  a consonant, a vowel mark above or below it, and a tone mark on top.
  puritty draws it as it's meant to look.
- **Han characters** take your language's regional forms. Some Han
  characters are drawn differently in Simplified Chinese, Traditional
  Chinese, Japanese and Korean, and puritty draws the forms your language
  expects.
- **EUC-KR and CP949 are built in**, both ways, for the hosts that still
  run `ko_KR.euckr`. No `luit`, no wrapper.
- **puritty speaks Korean and Thai**: its settings window, host list,
  folder picker and file view, searched in the language they're shown in,
  and Thai lines broken between words, though Thai writes no space between
  them.
"""
image = "multilingual.png"
alt = "puritty showing file names, a table and git commit messages in Korean, Japanese, Chinese and Thai, with every column lined up"

[[extra.features]]
kicker = "SSH"
title = "A terminal with the ssh client built in"
body = """
puritty keeps a list of your hosts, from its settings and your
`~/.ssh/config`, with a quick-connect field. The connections you made last
come first, and quick connect takes a command to run, as `ssh` does. Each
host can have its own colors, font and tab color.

**puritty has an ssh client of its own.** It talks to the host directly,
checks host keys against `known_hosts`, uses your keys and your ssh agent,
asks for a passphrase or a password in the window, and goes through jump
hosts. It takes host keys of Ed25519, ECDSA P-256 and P-384
(`ecdsa-sha2-nistp384`), and RSA with SHA-2.

- **On Windows** it's the default, with no OpenSSH and no console layer
  between you and the host. puritty opens on the host list, and uses the
  Windows ssh agent or Pageant. You can still open a local shell.
- **On Linux** puritty runs your system's OpenSSH, unless you choose its
  own client for a host. `puritty hosts` opens the list.
"""
link = "@/guide/settings.md"
link_text = "Hosts in the settings"
image = "host-list.png"
alt = "puritty's host list: a quick-connect field with the example user@host:port command, New connection, two recent connections, two saved hosts (one through a jump host, one running tmux -CC attach) and two hosts from ~/.ssh/config"

[[extra.features]]
kicker = "Copying files"
title = "Drop files onto an ssh tab, or use the SFTP interface"
body = """
Both use the tab's own connection, on Linux and Windows: no second login,
and no `scp` to type.

**Drag files or folders** from your file manager onto an ssh tab, and they
land on the host.

- **They go where you are.** When your shell says which folder it's in,
  the files go there. Under `tmux -CC`, the pane you drag over says which
  folder it would drop into.
- **Otherwise a folder picker opens** on the host, with your recent
  folders and your bookmarks for that host. Type to filter, type a path,
  make a new folder, or drop the files straight onto a folder in the list.
- **Korean file names arrive intact**, on EUC-KR hosts too.

**Press Ctrl+Shift+E** for a tab with two panes: this computer's files on
the left, the host's on the right, over SFTP.

- **Copy and move both ways**, files and whole folders: F5 and F6, or
  drag from one pane to the other.
- **Rename, delete and make folders** on either side, with the keys or the
  mouse.
- **The copy goes on** while you work in the terminal; the panes are a tab
  of their own, beside it.

Either way, a name that's there already is asked about, and a progress
line shows the speed and time left.
"""

[[extra.features.links]]
to = "@/guide/file-transfer.md"
text = "Sending files to a host"

[[extra.features.links]]
to = "@/guide/file-view.md"
text = "The file view"

[[extra.features.images]]
image = "drop-picker.png"
alt = "Three files, logo.png, notes.txt and report-2026-11.pdf, dragged from the Nemo file manager onto puritty, where the folder picker is open on the host at /srv/www/site: the shell's folder, home, recent folders and a bookmark at the left; assets, css, img, a link to /var/releases and three files in the list, logo.png marked same name; the assets row lit with Drop into assets/, and the button Send to /srv/www/site/"
caption = "Files dragged from the file manager, over a folder on the host."

[[extra.features.images]]
image = "file-view.png"
alt = "puritty's file tab, web1 · files: on the left This computer, laptop, at Pictures/holiday, ten pictures selected; on the right Host, me@demo-host, at /srv/www/site/img; below them the copy under way, IMG_1007.jpg, 6 of 10, 14 MB of 23 MB, 8.0 MB/s, a progress bar and Cancel, and the buttons Copy, Move, Rename, New folder and Delete"
caption = "The file tab: ten pictures on their way to the host."

[[extra.features]]
kicker = "Correct, and checked"
title = "Written in a memory-safe language with compile-time constraint checking"
body = """
The terminal core is tested against libghostty-vt on recorded sessions,
fuzzed, and run against the `esctest2` conformance suite, where it passes
410 of 567 tests; Ghostty 1.4 passes 388. Every buffer a remote program can
fill has a limit.

puritty is written in [Geng](https://geng-lang.org), whose compiler proves
array and byte reads in range before it builds the program. 88% of
puritty's own code is Geng; the C is a thin layer (6,400 lines) for the
window, text drawing and ssh crypto.
"""
image = "geng-code.png"
alt = "puritty's EUC-KR decoder, written in Geng, shown in an editor"

[extra.nostalgia]
title = "A nod to nostalgia"
body = """
The phosphor screens of early terminals are two color schemes away:
`green-screen` and `amber-screen`. And the bell can sound like the
computers many of us learned on, each worked out from its ROM:
"""
caption = "`CHRGET`, the routine that hands Microsoft BASIC for the 6502 each character of your program, from version 1.1 (1978). © Microsoft Corporation, [MIT License](https://github.com/microsoft/BASIC-M6502)."
after = "Pick one in Settings → Sound, or use a WAV file of your own."

[[extra.nostalgia.shots]]
image = "green-screen.png"
alt = "puritty in the green-screen color scheme, bright green text on black: cat chrget.asm, a 6502 assembly routine from Microsoft BASIC with its comments"

[[extra.nostalgia.shots]]
image = "amber-screen.png"
alt = "The same listing in the amber-screen color scheme, amber text on black"

[[extra.nostalgia.bells]]
name = "Apple II"
detail = "934.5 Hz for 0.103 s, from the Monitor ROM's `BELL1`"
file = "apple2.wav"

[[extra.nostalgia.bells]]
name = "IBM PC AT"
detail = "896 Hz for 0.218 s, from the 1984 BIOS"
file = "ibm-pc.wav"

[[extra.nostalgia.bells]]
name = "Atari ST"
detail = "the \"ping\", 2,404 Hz fading over 0.52 s, from TOS"
file = "atari-st.wav"

[[extra.nostalgia.bells]]
name = "BBC Micro"
detail = "516 Hz for 0.3 s, from the MOS's bell settings"
file = "bbc-micro.wav"

[[extra.nostalgia.bells]]
name = "X11"
detail = "400 Hz for 0.1 s, X's default bell"
file = "x11.wav"

[[extra.small]]
title = "Copy and paste that make sense"
body = "Double-click a word, triple-click a line. A wrapped line copies back as one. Hold Shift to select in programs that take the mouse."

[[extra.small]]
title = "No terminfo to copy"
body = "`TERM=xterm-256color`, which every host knows, so ssh to a fresh server just works."

[[extra.small]]
title = "Settings, live"
body = "Edit `config.toml` or use the settings window: every open window takes a change at once, and your comments stay."

[[extra.small]]
title = "Jump between prompts"
body = "Ctrl+Shift+Up and Down move between shell prompts, for shells that mark them."

[[extra.small]]
title = "Paste safely"
body = "Bracketed paste, so a block of commands pasted into a shell waits for you."

[[extra.small]]
title = "Your clipboard is yours"
body = "Programs can copy to it with OSC 52, as tmux and nvim do over ssh, but only from the tab you are looking at. Reading it is denied unless you allow it."
[[extra.small]]
title = "Reviewed for security"
body = "What a program, a host or a file name can make puritty do was reviewed line by line: a server that lets you in without checking anything is refused, a forged tmux reply is caught, and a dropped file's name is quoted for every shell."

+++

## Try it

puritty 0.6.0 is out for Windows, with an installer, and Linux:
[download it](https://github.com/gilramir/puritty/releases/latest) from
GitHub. [Getting started](@/guide/getting-started.md) says which file to
take, and the [roadmap](@/roadmap.md) what comes next.

Why is it called puritty? Because it's written in
[Geng](https://geng-lang.org), which is a pure functional programming
language.

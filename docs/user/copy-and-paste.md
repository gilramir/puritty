# Copy and paste in puritty

*Status: this guide describes phase 3's design as decided on 2026-11-03
([`../phase3-select.md`](../phase3-select.md) §10–§11), and all of it is
built (§12–§16 there).*

Copy and paste in a terminal on Linux is confusing because there are **two
clipboards**, not one, and because the programs running inside the terminal
can want the mouse and the clipboard for themselves. This guide explains
each piece and then gives a quick reference at the end.

---

## 1. The two clipboards

X, the window system puritty runs on, has two places text can be copied
to. Every X program shares them.

| | **the selection** (X calls it PRIMARY) | **the clipboard** (X calls it CLIPBOARD) |
|---|---|---|
| how text gets there | **just by selecting it**. No key needed | an explicit copy: Ctrl+Shift+C in puritty, Ctrl+C in most other programs |
| how you paste it | the **middle mouse button** (or the right one, if you choose, §3), or Shift+Insert | Ctrl+Shift+V in puritty, Ctrl+V in most other programs |
| what replaces it | selecting anything else, in any program | the next copy, in any program |
| what it is for | quick copying of something you can see | the copy-and-paste you know from other systems |

They are independent. Selecting text does not change the clipboard, and a
Ctrl+Shift+C does not change the selection. So you can keep something on
the clipboard for later while you select and middle-click other things.

**On Windows** there is only the clipboard, which every Windows program
shares. Selecting text copies it to the clipboard when you let go of the
button, as PuTTY and MobaXterm do, so the selection and the clipboard are
the same thing both ways: paste it in puritty with a middle click,
Shift+Insert or Ctrl+Shift+V, and in other programs with Ctrl+V; and what
you copy in another program is what a middle click or Shift+Insert pastes
in puritty. If you would rather copy
only when you ask, set `copy_to_clipboard = false` under `[selection]`
(the settings window's "Mouse & selection" page); then selecting text
makes it what a middle click or Shift+Insert pastes in puritty alone, and
Ctrl+Shift+C copies it to the clipboard. Ctrl+Shift+C and Ctrl+Shift+V
are Windows' clipboard, as Ctrl+C and Ctrl+V are in other programs.

**On Android** it is as on Windows. What a finger selects on the screen is
copied only by the bar's Copy.

**On Linux** the same setting is off by default. Turned on, a selection
goes to the clipboard as well as to the selection.

**Why Ctrl+Shift, not Ctrl?** In a terminal, Ctrl+C interrupts the running
program and Ctrl+V tells the shell to take the next key literally. puritty
must pass those to the program, so its own copy and paste keys add Shift,
as most Linux terminals do.

**When puritty exits.** X keeps no copy of either one: the text stays in
the program it was copied from, which hands it over when someone pastes.
When puritty closes, what it put in the selection is gone. Most desktops,
Mint's among them, run a clipboard manager that keeps the *clipboard* after
its program exits; nothing keeps the *selection*.

---

## 2. Selecting text

- **Drag** with the left button to select from one point to another.
- **Double-click** to select a word, **triple-click** to select a line.
  Keep the button down after a double or triple click and drag to select
  more words or lines. (Thai text has no spaces between words; until
  puritty learns Thai word breaks, a run of Thai is selected as one word.)
- To select into the history that has scrolled away, scroll back first
  (the wheel, Shift+PgUp, Shift+Home). A selection can also span more than
  a screen: press the button, move the view with Shift+PgUp, Shift+PgDn,
  Shift+Home or Shift+End while holding it, and let go where it ends.
  Dragging past the window's edge does not scroll the view yet.

### What counts as a word

A word is a run of characters that are all *word boundaries* or all not.
The boundaries are tab, space and ``'"│`|:;,()[]{}<>$`` (Ghostty's list),
so a double click on `path/to/file.txt` takes all of it, on `a=b` all three
characters, and on `===` the three `=`. Everyone draws this line
differently, so it is yours to set in `~/.config/puritty/config.toml`:

```toml
[selection]
# the default, with "=" added: a double click on a=b now takes "a" or "b"
word_boundaries = " \t'\"│`|:;,()[]{}<>$="
```

Write the whole list: the setting replaces the default rather than adding
to it.

What you selected goes into the selection (PRIMARY) **when you let go of the
button**. puritty reads the text out then:

- a long line the terminal wrapped onto several rows is copied as one line;
- spaces at the end of each line are left out;
- a wide character (Chinese, Japanese, Korean) is copied once, not twice.

**What happens to the highlight.** It stays while you scroll. It goes away
when the program writes over the selected rows, when the window is
resized, or when you select something in another program. The text you
copied stays copied: a middle-click still pastes what you selected, even
after the screen has changed.

### When a program has the mouse

Some programs ask the terminal for the mouse: **nvim** does by default,
**tmux** does with `set -g mouse on`, and so do htop, mc and many others.
Then a click or drag goes to the program, not to puritty. tmux selects into
its own copy buffer, nvim moves its cursor or starts a visual selection.

**Hold Shift** to make puritty select instead, whatever the program wants.
Shift+drag, Shift+double-click and Shift+triple-click work as above.

---

## 3. Pasting

| keys | pastes |
|---|---|
| middle button | the selection (PRIMARY) |
| Shift+Insert | the selection (PRIMARY) |
| Ctrl+Shift+V | the clipboard (CLIPBOARD) |

**Middle or right button.** xterm and most Linux programs paste with the
middle button; PuTTY pastes with the right one. Choose in
`~/.config/puritty/config.toml`:

```toml
[mouse]
paste_button = "right"    # the default is "middle"
```

The other button does nothing. When a program has the mouse (nvim, tmux
with `mouse on`), the paste button goes to the program; hold Shift to
paste with it anyway.

puritty sends the pasted text to the program as if typed, with three
changes, the same ones xterm makes:

1. **Control characters that could act are turned into spaces**: NUL,
   backspace, ESC, delete, and the keys that interrupt, suspend or edit a
   line (Ctrl+C, Ctrl+Z, Ctrl+\\, Ctrl+U, Ctrl+W and a few more). A paste
   cannot send a signal or an escape sequence.
2. **If the program asked for bracketed paste**, the text is wrapped in
   markers that tell it "this was pasted, not typed". Shells (bash 5.1 and
   later, zsh, fish), vim, nvim and most editors ask for it. A shell then
   puts a multi-line paste on its command line **without running it** until
   you press Enter.
3. **If it did not ask**, each newline is sent as Enter.

> **Careful:** puritty does not ask before a paste. Pasting several lines
> into a program that has not asked for bracketed paste (an old shell, a
> shell with it turned off, `cat`, some remote shells) runs each line as you
> paste it, exactly as if you had typed it with Enter after each.

Large pastes work: the text goes to the program as fast as it reads it,
and the window keeps drawing meanwhile. 10 MB takes a fraction of a second
into an editor or shell, about a second into a plain `cat`, and about a
second more to arrive over `ssh -X`.

**A pane set to EUC-KR or CP949** sends a paste in that character set, as it
does typed text. A character the set does not have is sent as `?`.

### Pasting a picture

When the clipboard holds a picture and no text, as it does after a
screenshot, Ctrl+Shift+V pastes the picture **as a file's name**. Claude
Code, and the other programs that accept a picture's path, take that as
the picture itself. puritty puts the file on the computer where the tab's
program runs, and **asks you first**: a box names the file, with its whole
path, and nothing is written until you say yes (Enter or Paste; Escape or
Don't paste writes nothing).

- **In a tab connected with puritty's own ssh** (the built-in client, the
  default on Windows), the picture goes to the host over the tab's own
  connection, with no second login, to
  `~/.cache/puritty/paste/puritty-paste.XXXXXXXXXX.png`, readable only by
  you, or to a folder you choose (below). puritty's pictures there older
  than a day are removed the next time you paste one. A note at the
  bottom right says when it's being sent and where it went.
- **In a tab on this computer on Linux**, the file goes to
  `$XDG_RUNTIME_DIR/puritty/paste/` (or `~/.cache/puritty/paste/`).
- **In a tab on this computer on Windows**, puritty sends an empty
  bracketed paste, as Windows Terminal does. Claude Code running in WSL
  takes that as the cue to read the Windows clipboard itself. Nothing is
  written, so nothing is asked.
- **In a tab that runs OpenSSH's `ssh`** (`client = "openssh"`, the
  default on Linux), the same, through the tab's connection by OpenSSH's
  `ControlMaster` (see [Sending files to a host](file-transfer.md)). On
  Windows, whose OpenSSH has no masters, a note says it can't.

Any screenshot works on Windows: the Snipping Tool (Win+Shift+S or the
Print Screen key) puts a PNG on the clipboard, which goes as it is;
Alt+Print Screen and Win+Print Screen leave a bitmap, which puritty
turns into a PNG first.

When the clipboard holds text as well as a picture, the text is pasted.

**Asking, or not.** `paste_images` says whether puritty may write the
file:

```toml
[clipboard]
paste_images = "ask"     # the default: ask before each picture
# paste_images = "allow" # write it without asking
# paste_images = "deny"  # never write a pasted picture anywhere
```

With `"deny"`, a picture on the clipboard pastes nothing, and a note says
why.

**Choosing the folder on the host.** `paste_folder` says where the
pictures go, for every host or, in a host's entry, for that one host,
which comes first. `~/` is your home on the host; the folder is made if
it isn't there:

```toml
[clipboard]
paste_folder = "~/tmp/screenshots"

[hosts.build]
host = "build.example.com"
paste_folder = "/scratch/me/paste"
```

Treat it as a temporary place. Each paste removes puritty's own pictures
there (the files named `puritty-paste.*`) that are more than a day old.
It removes nothing else, not in subfolders and no file of yours, so any
folder is safe to choose.

A host whose `charset` is `euc-kr` or `cp949` gets the folder's name in
that character set, as it gets what you type, so a Korean folder name
works there. A character that set has no form for stops the paste, with
a note saying so, rather than making a folder under a wrong name.

---

## 4. Programs that copy for you: OSC 52

A program inside the terminal can put text on your clipboard by sending the
terminal an escape sequence, OSC 52. This is how copying works **from a
remote machine over ssh**, where the program cannot reach your X display:

- **tmux**: with `set -g set-clipboard on`, anything copied in tmux's copy
  mode lands on your clipboard.
- **nvim 0.10 and later**: `"+y` copies to your clipboard through OSC 52
  when nvim has no other clipboard (over ssh, for instance).
- other programs and scripts that say they support OSC 52.

puritty puts it on **the clipboard** (CLIPBOARD), unless the program asks
for the selection (PRIMARY) instead. Paste it with Ctrl+Shift+V as usual.
Up to about 6 MB of text is taken; a larger copy is ignored.

puritty takes a copy only from the tab you are looking at, while its
window has focus. A program in a tab in the background, or in a window you
are not in, cannot replace what you copied: something you `cat`, or a
server you left running, could otherwise swap your clipboard for a command
just before you paste it into a shell. To turn programs' copies off
altogether:

```toml
[clipboard]
osc52_write = "deny"
```

### Seeing that a copy got through

When a program's copy reaches your clipboard, puritty shows **Copied** in
the middle of the window for a moment. When it refuses one (the tab isn't
the one shown, the window doesn't have focus, or `osc52_write = "deny"`),
it shows **Copy blocked** instead, if that tab is the one you're
looking at. So after copying in tmux or nvim over ssh, you know at once
whether it worked. Copies you make yourself in puritty (a selection or
Ctrl+Shift+C) don't show it. To turn it off:

```toml
[clipboard]
copy_flash = false
```

Under `tmux -CC` the same holds for a program in a pane of the tmux
window shown. A copy from a pane of another tmux window is refused, and
nothing shows.

### Reading the clipboard is off

OSC 52 can also *ask* the terminal for your clipboard, and the terminal
answers by typing it to the program. puritty **does not answer**, because
the question can come from anything that prints to your screen: a remote
server you are logged in to, or a file you `cat`. If you had just copied a
password, the asker would get it. Alacritty, WezTerm and Windows Terminal
do the same.

What this costs: nvim's `"+p` and tmux's `get-clipboard` cannot read your
clipboard through the terminal. Paste with Ctrl+Shift+V instead; nvim and
tmux receive it as a bracketed paste. If you want programs to read it
anyway, set:

```toml
[clipboard]
osc52_read = "allow"
```

puritty never asks you about it either way.

---

## 5. With tmux and nvim

| you want to | in tmux with `mouse on` | in nvim |
|---|---|---|
| select on screen for a middle-click paste elsewhere | Shift+drag | Shift+drag |
| copy to the clipboard | Shift+drag, then Ctrl+Shift+C; or tmux's copy mode with `set-clipboard on` | Shift+drag, then Ctrl+Shift+C; or `"+y` (nvim 0.10+ over ssh through OSC 52, or locally through xclip or xsel) |
| paste the clipboard | Ctrl+Shift+V | Ctrl+Shift+V (in insert mode it arrives as a bracketed paste) |
| paste the selection | Shift+middle button (tmux takes the middle button itself), or Shift+Insert | Shift+middle button (nvim takes the middle button itself), or Shift+Insert |

A Shift+drag in tmux selects what is on puritty's screen. That includes
tmux's status line and the borders of other panes, because puritty does
not know about tmux's panes. To select within one pane, use tmux's own copy
mode.

---

## 6. Opening links

**Ctrl+click** a web address to open it in your browser. puritty finds
any `http://` or `https://` address written in the text, and opens the
links programs make themselves (OSC 8, as `ls --hyperlink` and Claude Code
make them) the same way. Where a program has the mouse, as in the table
above, hold Shift too: **Ctrl+Shift+click**.

A link is underlined in blue while the pointer is on it. Hold **Ctrl** and
the pointer turns to a hand, and the address the click will open shows in
the window's corner. Look at it when the link came from someone else: a
program can put any address behind any text, another address included. The
site's name is the bright part. A link puritty won't open is not underlined.

To see this only while Ctrl is held, or never:

```toml
[links]
show = "ctrl"       # or "never"
```

An address ends at a space, a quote, `<`, `>` or a pane's border. A `.`,
`,`, `)` or similar right after it is left off, so a sentence's period
or the bracket around a Markdown link is not opened with it, though a
bracket the address opens itself, as Wikipedia's do, is kept. An address
puritty wrapped at the window's edge is read across the break; one a
program broke onto a second line itself (nvim, a pane in plain tmux) is
read to the line's end only.

To leave the text's addresses alone and open only programs' own links:

```toml
[links]
find = false
```

Links open with your desktop's default (`xdg-open` on Linux, the shell's
choice on Windows). To open a kind of link with another program, give the
program and its arguments for its scheme, with `{url}` where the link
goes; without `{url}` the link is added after the arguments:

```toml
[links]
open_https = ["firefox", "--new-tab", "{url}"]
open_http = ["firefox", "--new-tab", "{url}"]
open_mailto = ["thunderbird", "-compose", "{url}"]
open_file = ["code"]
```

The link is always one argument on its own, never read by a shell, so
an address with spaces or `;` in it cannot become a command. Which links
open at all does not change: web and mail links, and files on this
computer from a local tab, after a second Ctrl+click for a file or a
mail link that carries more than an address.

---

## 7. Quick reference

| action | how |
|---|---|
| select | drag; double-click a word; triple-click a line |
| select when a program has the mouse | hold Shift |
| copy the selection to the clipboard | Ctrl+Shift+C |
| paste the clipboard | Ctrl+Shift+V |
| paste the selection | middle button (or right, `[mouse] paste_button`), or Shift+Insert |
| paste a screenshot to a program on the host | Ctrl+Shift+V with a picture on the clipboard: the file's name is pasted, after you say yes (`[clipboard] paste_images`, `paste_folder`) |
| let programs read the clipboard | `[clipboard] osc52_read = "allow"` (off by default) |
| open a link or a web address | Ctrl+click; Ctrl+Shift+click when a program has the mouse |
| open web links in another browser | `[links] open_https = ["firefox", "{url}"]`, and `open_http` |

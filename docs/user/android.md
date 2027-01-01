# On Android and a Chromebook

puritty on Android is the same terminal, for ssh and SFTP alone: Android
gives an app no shell of its own to open. It is made for a real keyboard and
a mouse or touchpad, as a Chromebook has. On a touchscreen fingers do too:
see [Without a real keyboard](#without-a-real-keyboard).

## The first connection

puritty opens on its list of hosts. Type `user@host` and press Enter, or save a host with its own colors and settings. The first time,
it shows the host's key: `A` trusts and remembers it, `O` trusts it once.

**A private key.** Choose "Bring in a key…" in the list, and the key's file on
Android's page, which opens at Downloads. It has to be an OpenSSH key, as
`ssh-keygen` makes: a PuTTY `.ppk` is refused, with how to convert it. puritty
keeps a copy, and tries it for every host. The original stays in Downloads, so
delete it there if you don't want it lying about.

**Passwords.** Check "Remember it in Android's secure storage" when puritty
asks for one, or for a key's passphrase, and it isn't asked for again. See
[Settings](settings.md).

## Without a real keyboard

Tap the terminal, and Android's keyboard comes up with a row of keys above it:
Esc, Tab, Ctrl, Alt, the arrows, ☰ for puritty's menu, and ⌨. Drag the row to the
left for `/`, `-`, `|`, `~`, Home, End and the page keys. Tap Ctrl or Alt once for the
next key, or twice to hold it until you tap it again.

The keyboard makes room for what is only tapped, like a question, the menu or
the file view, and comes back after it. ⌨ shows or hides it at any time, for
example to find a file by typing part of its name.

- **Drag** up or down to scroll, or flick.
- **Swipe** to the left for the next tab, to the right for the one before. In
  tmux's control mode it is tmux's next window.
- **Hold** a finger on a word to select it, and drag for more. A small bar
  offers Copy, Paste and the menu. Drag the round handle at either end to change
  what is selected; tap elsewhere to let go of it. In the file view and tmux's
  map there is no text to select: hold what you want to move, then drag it.
- **Two fingers** apart or together make the text larger or smaller.
- **Tap** to click, in a program that uses the mouse. With Ctrl from the row, a
  tap opens a link; or hold a finger on the link, and choose Open or Copy link.
- **Questions**, like the one about a host's key, are answered by a tap on
  their words.

On a phone's narrow screen the pages of the settings are behind the button at
the top left, and the file view shows one side at a time: tap a side's name to
change to it.

The tab bar is two rows high, for a finger, unless the window has few rows.

tmux's map (the **⊞** at the end of tmux's bar) has two windows beside each other. Tap one
twice to go there; hold a pane or a window's name, and drag it to move it.

Held sideways, a phone shows nearly 100 columns, and eight rows with the
keyboard up. Android's bar at the top is hidden to make room: drag down from the
top edge to see it.

## Leaving it in the background

While a session is open puritty shows a notification, and Android leaves it
running. Tap it to come back; "Close…" asks before it ends anything. Android
asks once whether puritty may show notifications. If you say no, sessions are
kept all the same, but nothing shows that they are.

Android requires that notification of any app it leaves running. To hide it
alone, turn off "Open sessions" among puritty's notifications in Android's
settings: sessions are kept as before, and programs' own notifications and the
question about a closed window still come.

When the network drops, or the lid was shut for a while, puritty connects
again by itself. What you get is a new shell, so run tmux on the host if work
has to survive: with `tmux new -A -s main` as the host's command, you are
back where you were. `reconnect` in [Settings](settings.md) turns this off.

After the lid was shut, a Chromebook may leave its Android apps without a
network for some minutes, while Chrome and Terminal have theirs. puritty says
so when it happens and connects by itself once the network is back. Turning
Wi-Fi off and on may bring it back sooner, or else restarting the Chromebook.

## Files

Ctrl+Shift+E opens the [file view](file-view.md): the host on one side and
your files on the other. The first time, puritty asks to see the device's
files, and Android's own page has the switch. On a Chromebook, `Download` is
the Downloads of its Files app.

puritty's own folder, with its settings and keys, is not seen by other apps. To get
a file out of it, or put one in, choose **puritty's folder** in the list of
places: **▾** at the end of the path on your side, or Ctrl+P.

Or [drag files from another app](file-transfer.md), such as the Files app,
onto the terminal: they are sent to the host. It works for files puritty is
not allowed to see otherwise, which are copied first, so a large one needs
the room; stay on the tab until it asks.

A Chromebook's Linux files are not visible to Android's apps. Share a folder
between the two: in the Files app, right-click Downloads and choose "Share
with Linux", and Linux finds it under `/mnt/chromeos`.

## Windows

The tabs of a window are all one host's. Another host gets another window,
from "Hosts…" in the menu, and there can be four. With `restore = true` under
`[tabs]`, they are all opened again the next time.

## What is different

- **The settings** are in puritty's own storage. Ctrl+Comma opens their
  window; there is no file to edit from another app. Removing puritty, or
  "Clear storage", removes them, with the keys and passwords, and nothing is
  backed up.
- **Some keys are Android's**: on Android 16, Ctrl+Space never reaches
  puritty.
- **The font** is one of Android's own, and it has few of fixed width:
  `monospace`, which is Droid Sans Mono, and Cutive Mono, which looks like a
  typewriter's. To add your own, such as Fira Code, choose "Bring in a font…"
  at the end of the font's list in the settings, and the font's `.ttf` or
  `.otf` files; choose its bold together with the regular. Open a `.zip` in
  the Files app first. The fonts of ChromeOS or its Linux are not seen.
- **Pasting**: the middle mouse button pastes the clipboard, and so do
  Ctrl+Shift+V and Shift+Insert. On a touchpad with no middle button, choose
  the right one in the settings ("Paste button"): a tap of two fingers is it.
  Selecting with the mouse copies. Ctrl+V goes to the program, as in every
  terminal.
- **Closing the window** with a session open brings it back to ask whether to
  end it. Where Android does not let it come back, a notification asks. To have
  the window back instead, choose "Ask in the window…" there, and allow puritty
  on the page that opens, "Display over other apps". puritty draws over none:
  it is how Android lets an app open its window again.
- **ChromeOS's auto-correction** changes words typed in puritty too, and an
  app cannot refuse it. Turn it off for the physical keyboard, in the settings
  of each input method, under ChromeOS's settings for inputs. Korean and other
  input methods work without it.

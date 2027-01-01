# The file view

*Status: this guide describes what is built as of 2026-12-02
([`../sftp.md`](../sftp.md) FT55 to FT57).*

An ssh tab's files, and this computer's beside them, in a tab of their
own: copy, move, rename, delete and make folders, with the keys or the
mouse, the way Norton Commander, Midnight Commander and WinSCP's Commander
work.

---

## Opening it

On an ssh tab, press **Ctrl+Shift+E**, or choose **Files on this
host** in the menu (Ctrl and the right button, or on Windows the title
bar's icon). A tab named after the host
(`web1 · files`) opens after it, over the same connection: no second login.
With puritty's own ssh that is more channels on its connection; with
OpenSSH's `ssh` it goes through the tab's master connection, as dropped
files do ([file-transfer.md](file-transfer.md)). On Windows, whose
OpenSSH has no masters, the file view needs puritty's own ssh, the default
there.
Press Ctrl+Shift+E again, or go to the ssh tab, for the terminal;
Ctrl+PageUp and Ctrl+PageDown go between them as between any tabs.
The **×** at the view's top right closes the file tab alone, as
**Ctrl+Shift+W**, a middle click on the tab or **Close this tab** in its
menu does; the ssh tab stays.

**Open SFTP…** in any tab's menu opens the list of your hosts in a window
of its own, and the host you choose there opens with its files showing, over
a connection of its own. Close that window as any other: the files there
have no **×** beside the window's. `puritty sftp` does the same from a
command line, and `puritty sftp web1` or `puritty sftp user@host:port` goes
straight to a host. The host's terminal is the tab before the files.

With **Restore tabs** on ([tabs.md](tabs.md)), a file tab comes back with
its ssh tab once that has connected, its host's side at the home.

The key is `[keys] files` in the settings ([tabs.md](tabs.md)). On a tab
of this computer there is no file view, since its files are already this
computer's; the key says so.

## The two sides

**This computer at the left, the host at the right.** Each side's head
says whose it is: `This computer` and the computer's name, in green;
`Host` and `user@host`, in amber. The side with the keys is lit; **Tab**
goes to the other, as does a click in it.

The host's side opens at the folder the shell is in when puritty knows it
(see OSC 7 in [file-transfer.md](file-transfer.md)), else at the home;
this computer's at your home. On Windows, the drives are folders of `/`:
`/C:/Users/me` is `C:\Users\me`, and `/` lists the drives.

Each side is the folder picker's list: the path at the top, which you can
click or type (`/`, `~` or Ctrl+L), and **▾** at its end, or **Ctrl+P**,
for the places: home, `/`, Desktop, Documents and Downloads here, and on
Android puritty's own folder; the
shell's folder, recent folders and the folder picker's bookmarks on the
host.

A long list scrolls with the wheel, or by dragging the bar at its right; a
click on the bar above or below its handle goes there.
Typing any other character filters the list; Esc lets go of the filter.

**A full path you have copied**, a file's or a folder's: press **Ctrl+V**
on the side it is on, then Enter. A folder is opened; for a file, its
folder is opened with the file highlighted, so **F5** copies it to the
other side. It works on both sides, so to download a file whose path you
copied in the shell: Ctrl+V, Enter, F5, Enter. Quotes around the path are
dropped, and a Windows path (`C:\Users\me\report.pdf`, or Explorer's "Copy
as path") is understood. A name pasted without a `/` filters the list.
Ctrl+L, or a click on the path's empty end, selects the whole path, so what
you type or paste replaces it.

## Choosing

| | mouse | keys |
|---|---|---|
| highlight a row | click | Up, Down, PageUp, PageDown, Home, End |
| select one more | Ctrl+click | Space or Insert |
| select a range | Shift+click | Shift+Up, Shift+Down |
| select all, none | | Ctrl+A; Esc |
| go into a folder | double-click | Enter |
| go up | `..`, or a part of the path | Backspace |

What an action works on is the **selected** rows, or the highlighted row
when none is selected.

## What you can do

| | button | keys |
|---|---|---|
| copy to the other side | Copy | F5 |
| move to the other side | Move | F6 |
| rename | Rename | F2 |
| new folder | New folder | F7 |
| delete | Delete | F8, Delete |

**A copy goes to the folder the other side shows**, never to a row
highlighted there. F5 and F6 ask first, naming what goes where, with the
destination's path, which you can change (Tab completes a folder's name
there, as in the path at the top); **dragging** rows onto the other
side, or onto a folder row in it, asks nothing (Shift while dragging
moves). Folders are copied with all they hold.

**Files dragged from your file manager** onto the host's side are copied
there, to the folder under the pointer, as a drag between the sides
copies; dropped on this computer's side they stay as they are.

**A name already there** brings one question for the copy: Replace, Keep
both (the copy is named `name (2).ext`), Skip, or Replace if newer.

**A move** removes a file or folder only once all of it arrived, and then
only the files it copied and the folders they leave empty; what failed,
was skipped or can't be copied stays where it was, and so does a file that
came meanwhile. A link to a folder is copied as the folder it leads to,
when you choose it, and the link stays.

**A name that can't be one here** (`..` from a host that means harm, or on
Windows a `:` or `\`) is not copied, and said. Nor is the second of two
names that would be one file here.

**Delete always asks**, and when a folder is among what you chose, the
question says what they hold, counted while you read it: how many files,
in how many folders, and their size. It can't be undone: SFTP has no wastebasket, and
for one rule on both sides this computer's side does not use it either.

**While a copy runs** the strip above the buttons shows the file, how many
of how many, how much of how much, the rate and the time left, and a
**Cancel**. Copies run one at a time; one asked for meanwhile waits its
turn. The file tab's name starts with `↕` while one runs, and the file tab
can't be closed until it ends or is cancelled; closing its ssh tab, or the
window, asks first. A file is written under a
name of its own (`.name.puritty-part`) and renamed when it is whole, so a
copy that stops leaves no half file under the real name. Times are kept.

## What it can't do yet

- Copy within one side.
- Keep a bookmark made on this computer's side: the host's are kept (☆,
  Ctrl+D), as the folder picker keeps them, in the host's table of the
  settings for a saved host.
- Open a file: Enter on one says that comes with editing remote files.

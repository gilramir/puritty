+++
title = "Roadmap"
+++

puritty is at 0.6.0: its author's daily terminal, with builds for
Windows, RHEL 8, 9 and 10, Ubuntu 24.04 (and Linux Mint), and Debian 13. This is where it
stands, and what comes next.

## Done

- **The terminal core**, tested against libghostty-vt, fuzzed, and run
  against `esctest2`; a renderer of its own for X11 that is fast over the
  network.
- **Input methods** through XIM, with Korean, Japanese and Chinese tested.
- **EUC-KR and CP949** built in.
- **tmux control mode**: run `tmux -CC` and tmux's panes, floating and
  modal panes included, are drawn as puritty's own, with tmux's windows as
  tabs, the mouse on panes, scrollback and selection in each pane, and
  tmux's own screens (its prompt, menus, session tree, copy mode and
  options editor) drawn by puritty, in its look or tmux's, with vi keys
  and tmux's own history at its prompt, completion of commands, options
  and targets, the mouse in its session tree and options editor, and
  tmux's `bell-action` and `visual-bell`; a map of every session, window
  and pane to go to one or drag it elsewhere, a search of every pane, and
  the keys that can follow the prefix shown. It adapts to each tmux from 2.7
  to 3.8, is checked against every release between, and is tested with
  the server killed, the client cut off and other ways a session goes
  wrong.
- **Inline images**: Sixel, Kitty graphics (Unicode placeholders too) and
  iTerm2 images, in a shell, through tmux and in the panes of `tmux -CC`.
- **Tabs**: colors of your own or per host, renaming, reopening a closed
  tab, and your tabs opened again when puritty starts.
- **Search** in the scrollback, and in every pane of a tmux session.
- **The file view**: this computer's files beside the host's, over the
  tab's own SFTP connection, to copy, move, rename and delete on either
  side.
- **Claude Code**: each tab, and each pane under `tmux -CC`, marked
  working, waiting on you or done, and a key to go to the next one
  waiting.
- **Copy and paste** with both of X's clipboards, and OSC 52 for programs
  that copy for you.
- **Links**: a program's own, and web addresses in its text, opened with
  Ctrl+click, underlined under the pointer, with the address shown first.
- **The settings window** and the folder picker, in English, Korean and Thai, with every change taken
  by every open window at once: fonts, color schemes, your own keys,
  bells and key sounds and their volume.
- **Hosts**: a host list with quick connect, hosts kept in the settings and
  read from `~/.ssh/config` and PuTTY's saved sessions (any of which you
  can hide), and your recent
  connections in the menus and Windows' taskbar.
- **Windows**: the same terminal, with the ssh client built in, jump hosts,
  keys and agents (a key unlocked by its passphrase can be added to the
  agent), a changed host key asked about, and passwords and
  passphrases remembered in Windows' Credential Manager when you ask, and
  a choice of shell, PowerShell, the Command Prompt, WSL or Git Bash, for
  each tab.
- **Three icons** in the Start menu and the desktop's: a terminal, ssh, and
  SFTP.
- **The diagnostic log**, to see what a program sent when something looks
  wrong.
- **Builds** for Windows, an installer or a zip (signed with the author's
  code-signing certificate), RHEL 8 (which also runs on any later x86-64
  Linux), RHEL 9 and 10, and `.deb`s for Ubuntu 24.04 and Linux Mint 22
  and for Debian 13.
- **A code review and a security review** of every part, from the
  terminal core to the ssh client, with what they found fixed: the ssh
  client refuses a login with nothing proved, a forged tmux reply ends
  control mode, and programs copy to the clipboard only from the tab you
  are looking at.
- **Model checking**: restoring windows and tabs, and tmux control mode,
  explored state by state with a TLA+ model and a checker written in Geng,
  with what they found fixed.

## Next

Not in a fixed order:

- **A scrollbar.**
- **A native Wayland window**, in place of running through Xwayland on a
  Wayland desktop.
- **Tabs**: dragging to reorder them, and typing into several at once.
- **1.0.0**, with the first alpha of [Geng](https://geng-lang.org), the
  language puritty is written in.

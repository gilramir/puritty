# Claude Code in puritty

![puritty with three tabs, each running Claude Code: the first marked ✓ done, the second ◔ working, the third, shown, ◉ waiting on you. In it, a seashell plot that a mod drew in the conversation, and Claude Code asking permission to run a git command](../images/claude-code.png)

*Three Claude Code sessions in one window. The tabs show which one is
done (✓), which is still working (◔), and which is waiting on you (◉).
The seashell in the shown tab is a picture a mod drew in the conversation.*

Claude Code asks the terminal what it can do when it starts, and puritty
answers. Most of what follows works with nothing set.

## What works by itself

- **Each tab shows what Claude Code is doing.** Claude Code reports its
  state (the Program Status Protocol, OSC 7501), and puritty marks the tab
  and the window's title: ◔ working, ◉ waiting on you (a permission
  question, say), ✓ done, ✗ failed. When a tab you aren't looking at
  comes to wait on you, finishes or fails, the window asks for your
  attention (the taskbar flashes or the window is marked urgent) and the
  bell sounds, once.
- **Shift+Enter starts a new line** in Claude Code's prompt, and the
  other keys Claude Code reads are told apart, through the kitty keyboard
  protocol.
- **No flicker**: Claude Code draws each frame whole, with synchronized
  output.
- **The mouse in pixels**, for Claude Code's fullscreen view
  (`CLAUDE_CODE_NO_FLICKER=1`). It works in the panes of `tmux -CC` too.
- **Pasting a screenshot** works over ssh: with a picture on the clipboard,
  Ctrl+Shift+V puts it in a file on the host, once you say yes to the
  file it names, and pastes the file's name, which Claude Code shows as
  `[Image #1]` (see
  [pasting a picture](copy-and-paste.md#pasting-a-picture)). Claude Code
  alone can't: over ssh it reads the host's clipboard, which holds
  nothing. Paste it into a regular prompt: a `/btw` side question shows
  `[Image #1]` too, but Claude answered it that it could not see the
  image (seen 2026-11-20; Claude Code's doing, not puritty's, since the
  same paste in a regular prompt reached it).
- **Links**: puritty tells Claude Code it can show links
  (`FORCE_HYPERLINK=1`, set for every program it starts), and Ctrl+click
  opens one, in the fullscreen view too. A link to a file on this computer,
  or a mail link that carries more than an address (`?subject=`, `?body=`,
  `?attach=`, which some mail programs take as a file to attach), is shown
  first in a line of puritty's own, and a second Ctrl+click opens it.

## What to turn on

Claude Code decides some things by the terminal's name, and it doesn't
know puritty's name yet. A few settings tell it what puritty can do.

**Pictures.** Claude Code's *mods*, add-ons that change its screen (a
panel, a status line, a theme), can draw pictures, and puritty shows them
with Kitty's graphics. Claude Code sends them only to terminals it knows
can draw, so tell it puritty can: set this in your shell's startup file
(`~/.zshrc`, `~/.bashrc`) before you start Claude Code:

```sh
export CLAUDE_CODE_FORCE_TERMINAL_IMAGES=1
```

That's enough for a mod that sends the picture itself. A mod can instead
name the picture's file and leave reading it to the terminal. puritty
reads such files only with "Pictures from files" turned on, on the
settings window's Advanced page, since it's off by default (see
[pictures from files](images.md#pictures-from-files) for why). In
`config.toml`:

```toml
[images]
read_files = true
```

Without it, such a mod's picture stays blank, and Claude Code's debug
log says the terminal refused its source.

**Desktop notifications.** Claude Code can tell you it's waiting through
the desktop's notifications. In `~/.claude/settings.json`, choose one of
the three kinds puritty shows:

```json
{ "preferredNotifChannel": "ghostty" }
```

`"iterm2"` and `"kitty"` work as well. puritty shows at most one
notification every 3 seconds. To have none, turn off "Desktop
notifications" on the settings window's Program page, or set it in
`config.toml`:

```toml
[notifications]
desktop = false
```

On Linux, puritty shows notifications with `notify-send`, which most
desktops have; on Windows, as a toast. Under `tmux -CC` they come from
tmux's panes too, with nothing to set in `tmux.conf`. One without a
title of its own is named for its tmux window.

## Leave TERM_PROGRAM alone

Don't set `TERM_PROGRAM` to another terminal's name to get its features.
Claude Code would then believe it's in that terminal, and use the ways
that terminal does things, some of which puritty doesn't share. puritty
answers Claude Code's questions itself.

## Status under tmux -CC

Under `tmux -CC` puritty marks each of tmux's tabs with the state of the
Claude Code in it (◔ working, ◉ waiting on you, ✓ done), and puritty's own
tab with the most pressing of them. In a window of several panes, the
pane's own mark is in its top right corner, or before its title when tmux
shows titles on the borders (`pane-border-status`). A window you aren't looking at that
comes to wait on you, or finishes, asks for your attention as a tab does.
**Ctrl+Shift+J** (`[keys] next_waiting`) goes to the next pane waiting on
you, round the session's windows, or without one to the next tab that
waits.

Claude Code doesn't tell it by itself inside tmux, so a hook tells it. On
the machine where Claude Code runs, save
[`puritty-status.sh`](https://github.com/gilramir/puritty/blob/main/assets/claude-code/puritty-status.sh)
as `~/.claude/puritty-status.sh`, make it runnable
(`chmod +x ~/.claude/puritty-status.sh`), and add this to
`~/.claude/settings.json` (merge it with a `"hooks"` you already have):

```json
{
  "hooks": {
    "UserPromptSubmit":  [{ "hooks": [{ "type": "command", "command": "~/.claude/puritty-status.sh UserPromptSubmit" }] }],
    "PreToolUse":        [{ "hooks": [{ "type": "command", "command": "~/.claude/puritty-status.sh PreToolUse" }] }],
    "PostToolUse":       [{ "hooks": [{ "type": "command", "command": "~/.claude/puritty-status.sh PostToolUse" }] }],
    "PermissionRequest": [{ "hooks": [{ "type": "command", "command": "~/.claude/puritty-status.sh PermissionRequest" }] }],
    "Stop":              [{ "hooks": [{ "type": "command", "command": "~/.claude/puritty-status.sh Stop" }] }],
    "SessionEnd":        [{ "hooks": [{ "type": "command", "command": "~/.claude/puritty-status.sh SessionEnd" }] }]
  }
}
```

The script does nothing outside tmux, where Claude Code tells puritty
itself. Inside tmux it asks tmux for its pane's terminal and writes the
state there, which tmux passes on to puritty. In plain tmux, in another
terminal, tmux drops it.

## Under tmux and on Windows

- **Inside tmux**, `tmux -CC` too, Claude Code asks tmux what the
  terminal can do, not puritty, and tmux decides the rest. tmux doesn't
  answer its status question, so Claude Code reports no state there by
  itself. Under `tmux -CC` a hook can report it for it: see below.
- **Claude Code run on Windows itself** goes through Windows' console,
  which drops synchronized output, pictures and the mouse in pixels on the
  way. Claude Code run on another machine, through puritty's own ssh
  client, has all of them.

## Text repeated in the scrollback after a resize

Scroll back in Claude Code's history after its pane or window changes
width, and you may find part of the conversation twice or more: a block
at the old width and the same block again at the new one, a table drawn
three times. That's Claude Code, not puritty. When the width changes,
Claude Code draws its answer again, but the part that had already
scrolled into history is out of its reach, so the old copy stays above
the new one. tmux's own history of the pane has the same copies (seen
2026-12-05 in Claude Code 2.1.337, after zooming its tmux pane). It's
reported to Claude Code many times, for example
[#49086](https://github.com/anthropics/claude-code/issues/49086) and
[#53248](https://github.com/anthropics/claude-code/issues/53248).

What helps:

- **Claude Code's fullscreen view** (`/tui fullscreen` in a session, or
  `CLAUDE_CODE_NO_FLICKER=1` before you start it) draws on the alternate
  screen, so a redraw never reaches the scrollback. You scroll inside
  Claude Code then, with the wheel, which puritty passes on.
- **Don't resize Claude Code's pane** while you want its history whole.
  Under tmux, zooming a pane, splitting its window or closing a pane
  beside it are all resizes.
- **Clearing the history** (`tmux clear-history` in tmux) takes the
  copies away, along with everything else that was there. Ctrl+L redraws
  only the screen.

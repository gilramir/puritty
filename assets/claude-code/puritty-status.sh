#!/bin/sh
# Claude Code's state, told to puritty from inside tmux (puritty
# docs/user/claude-code.md, docs/tmux.md TM163).
#
# Outside tmux Claude Code tells the terminal itself (OSC 7501). Inside
# tmux it asks tmux instead, which does not answer, so it says nothing. A
# hook can: it has no terminal of its own, but tmux names its pane's, and
# what is written there reaches puritty under `tmux -CC` as the pane's
# output.
#
# Installed as a hook for these events, each passing its own name:
# UserPromptSubmit, PreToolUse, PostToolUse, PermissionRequest, Stop,
# SessionEnd.

[ -n "$TMUX_PANE" ] || exit 0
cat > /dev/null

case "$1" in
    UserPromptSubmit | PreToolUse | PostToolUse) state="state=working" ;;
    PermissionRequest) state="state=blocked:kind=permission" ;;
    Stop) state="state=done" ;;
    SessionEnd) state="state=clear" ;;
    *) exit 0 ;;
esac

tty=$(tmux display-message -p -t "$TMUX_PANE" '#{pane_tty}' 2>/dev/null) || exit 0
[ -c "$tty" ] || exit 0
printf '\033]7501;%s:app=claude-code\033\\' "$state" > "$tty" 2>/dev/null
exit 0

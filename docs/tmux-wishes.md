# What people want of a tmux UI: a survey

Gilbert, 2026-12-02: under `tmux -CC` puritty draws the UI, so look for
complaints and suggestions about tmux's, and what puritty might do. He
chose the first three of what came back (agent status, search, key
hints), and added one of his own: moving panes between windows, which he
has bindings for and cannot remember, by dragging them on a picture of
the whole session.

Votes are thumbs-up on 2026-12-02 from GitHub's and GitLab's APIs, stars
likewise. Where a claim rests on a search engine's summary of a thread not
read here, it says *summary*. Nothing useful came from Reddit.

## TW1 · What is asked for

| wish | evidence |
|---|---|
| control mode at all | Ghostty #1935, 518 votes, open; WezTerm #336, 97, open |
| agents' state, by pane | tmux tools: cli-agent-orchestrator 1,832 stars, opensessions (a sidebar) 1,246, Codeman 856, agent-viewer 403, tmux-agent-status 294, recon 268, tmux-agent-indicator 105; agent-sidebar, agent-status, overmind, pane-tree (*summary*) |
| scrollback like a terminal's | the complaint met most often (HN 11284568, 13548019, 40670341, *summary*) |
| keys that can be found | the reason most given for Zellij (jpk.io, tech-insider, *summary*); tmux-which-key 333 stars, tmux-menus 548 |
| tabs and panes dragged | WezTerm #549, 133 votes, open; Zellij #1656 (tabs), 35, open; #3612 (panes), 8, open; tmux #5762, a status-line reordering workaround that broke |
| panes between windows | Zellij #196, 4 votes, closed; #4541, 0, closed; tmux #2176, 10 comments, closed |
| a switcher | tmux-fzf 1,527 stars; sesh (*summary*); Ghostty #3358 (*summary*) |
| hide a pane, keep it | Zellij #694, 77 votes, open |
| tab colors and groups kept over a reattach | iTerm2 #4898, #13069, #13167, 1 or 2 votes each |

iTerm2's own `-CC` reports are mostly hangs, crashes, sizes and slowness.
One to try here: #13013, "unusably slow in 3.7.0".

Moving panes has few votes, against 133 for WezTerm's drag. The wish is
Gilbert's own, and the map answers the drag too.

## TW2 · Agent status: measured

A probe client on `tmux -CC`, tmux 3.8 and 3.4:

- A pane's `OSC 7501` report, its query, `OSC 133` and `OSC 9` are in
  `%output` as written. **tmux drops none of them for a control client**,
  so `docs/user/claude-code.md`'s "tmux doesn't pass the status on" is
  wrong for `-CC`.
- `send-keys -H` of the query's answer reaches the program.
- **Claude Code 2.1.333 still says `programStatus=no`**, answered or not:
  it takes the answer only before DA1's reply, and tmux answers DA1 itself
  at once. Its `--debug-file` says "probe: no reply to OSC 7501 ; ?". Its
  strings have no variable that forces it, as there is for images.

So what is left is for Claude Code's **hooks** to write the report
themselves, which the tmux tools above do in their own forms.

**To measure next:** whether a hook can write to its pane's terminal; what
the title says in each state without `programStatus` (CL3: it keeps its
glyph there), which would need no setup; and 2.7 to 3.3.

**Measured 2026-12-02**, Claude Code 2.1.333/2.1.334 in a tmux 3.8 pane
(not `-CC`), a hook on every event writing `OSC 7501` to the pane:

- A hook has **no `/dev/tty`**; the pane's terminal is
  `tmux display-message -p -t "$TMUX_PANE" '#{pane_tty}'`, and what is
  written there reaches the pane's output, every event's.
- Events seen: `SessionStart`, `UserPromptSubmit`, `PreToolUse`,
  `PermissionRequest` (when it asked), `PostToolUse`, `Stop`, `SessionEnd`.
  `Notification` did not fire in two short sessions.
- **The title says nothing of the state**: `✳ Claude Code`, then the
  conversation's subject after `✳`, working or not.

So working is `UserPromptSubmit`, waiting is `PermissionRequest`, done is
`Stop`, and the report is the hook's `printf` to the pane's tty.

**Built 2026-12-02**: TM163.

*Leaning:* a mark on tmux's window tabs and on each pane, as ordinary tabs
have; a key for the next pane that waits; the report taken from any
program, and Claude Code's hooks given in the guide.

## TW3 · Search

Ctrl+Shift+F does nothing under `-CC` (`isSearchKey ... not (TmuxMode.isOn
...)`); tmux's copy mode searches. Each pane has a `Vt.Term` with its own
history here, so the bar can search the active pane as it does a tab.

*Leaning:* the active pane first; then every pane of the session, as a list
to choose from.

**The active pane, done 2026-12-02 (TM160).** A pane's history here is
1,000 rows, so that is as far as it finds. *Gilbert, 2026-12-02:* no deeper
for now. **Every pane, done 2026-12-03 (TM167)**, as deep.

## TW4 · Keys shown after the prefix

puritty follows tmux's key tables already. *Leaning:*
the prefix pressed and nothing after it for a second, a box lists that
table's keys and what they do, `-N` notes where tmux has them; any key goes
on as it would, and the box is gone. Off by a setting. It must never take
or delay a key.

**Built 2026-12-02**: TM162.

## TW5 · The map

One screen of the session: each window a box with its name, its panes
inside in their shape, each with its command and a picture of its text as
the tree's preview has (TM35).

| dragged | onto | tmux |
|---|---|---|
| a pane | another pane's edge | `join-pane -s -t`, `-h` or `-v`, `-b` before it |
| a pane | another pane's middle | `swap-pane -s -t` |
| a pane | between windows, or the empty end | `break-pane -s -t` |
| a window | between windows | `move-window`, or `swap-window` |

- A click selects, a double click or Enter goes there and closes the map
  (Gilbert, 2026-12-02), and a press that moves more than about 5 pixels
  is a drag. He has two sessions at most: each is a row, none folded.
- A mock-up he has dragged and likes:
  claude.ai/artifact/BrR23Tg7ZKUPKY9hpa8xkn.
- Where it would land is drawn before it is let go, and Esc puts it back.
- By keys too, since Gilbert drives tmux by keyboard: the arrows choose, a
  key picks up, the arrows say where, Enter puts it down.
- A window's last pane dragged away closes that window, which is said.
- Nothing is changed but by tmux's answer to its command.

**Measured, 2026-12-02**: each move by `-d`, run on all 25 releases from
2.7 to 3.8 (the builds of `app/tests/tmux-versions`), and the panes read
back.

| move | releases |
|---|---|
| `join-pane -h`/`-v`, `-b` too, from another window or session | all |
| `join-pane` within one window | 3.2 on; before, "can't join a pane to its own window" |
| the last pane of a window, or of a session, joined elsewhere: the window, or the session, closes | all |
| `swap-pane` across windows and sessions | all |
| `break-pane -t` a free index, or another session | all but 3.7 |
| `break-pane -a`, `-b` | 3.2 on |
| `break-pane` with no `-n` | **ends the server on 3.7** (tmux #5295, fixed in 3.7a); with `-n` it does not |
| `move-window -t` a free index; `swap-window` | all |
| `move-window -a` | **ends the server on 2.7 and 2.8** within one session; moves nothing on 2.9 to 3.1c; 3.2 on |
| `move-window -b` | 3.2 on |
| a join undone: `break-pane` back, then `select-layout` with the layout from before | all but 3.7, whose `break-pane` here had no `-n` |
| a join onto a zoomed window | all; it is unzoomed |

So:

- **A command that ends a server is never sent.** `break-pane` has `-n` on
  3.7, and `move-window -a` and `-b` are for 3.2 on.
- Before 3.2 a window is put in its place by `swap-window`s along the row,
  a broken-out pane likewise after `break-pane -t` a free index, and panes
  of one window can be swapped and not joined: no edge lights up there.
- **Undo** is the command back and then the layouts from before, of each
  window touched. A window or a session that a move closed is made again
  by `break-pane` or is gone: no Undo is offered for a session.

**Measured as it was built (TM161):** `break-pane -n` stops the window's
automatic rename on 2.7, 3.0a, 3.1c, 3.2, 3.6, 3.7a and 3.8 and not on
3.7, so on both 3.7s it is unset after; before 3.2 (3.1c seen) a
`join-pane -b` goes before on the screen and after in tmux's list, which
`select-layout` goes by. **Not measured:** a move of a floating pane, which
the map refuses, and of a window linked in two sessions, which it refuses
only onto a session that has it. The notifications are not relied on: the
map asks tmux again after its own moves, and at a notice.

**Built 2026-12-02**: TM161.

*Gilbert, 2026-12-02:* a key and a button in the tab bar; and all the
sessions.

## TW6 · Order

Search, since the bar is built; the map; keys after the prefix; agent
status, once the hooks are measured.

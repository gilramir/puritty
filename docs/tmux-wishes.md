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
for now.

## TW4 · Keys shown after the prefix

puritty follows tmux's key tables already. *Leaning:*
the prefix pressed and nothing after it for a second, a box lists that
table's keys and what they do, `-N` notes where tmux has them; any key goes
on as it would, and the box is gone. Off by a setting. It must never take
or delay a key.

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

**To measure:** what each tmux from 2.7 takes of these; floating, modal and
zoomed panes; panes of another session; a window linked in two.

*Gilbert, 2026-12-02:* a key and a button in the tab bar; and all the
sessions.

## TW6 · Order

Search, since the bar is built; the map; keys after the prefix; agent
status, once the hooks are measured.

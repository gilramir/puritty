# TLA+: the restore files, model-checked

Gilbert, 2026-12-03, having read about TLA+: can puritty be analyzed with
it, or does tmux's conversation have too many states? The answer given was
that the tmux conversation already has an explicit-state explorer
(`tmux-checks.md` TK10), and TLA+ pays most on a protocol between
processes. This is a trial on one such protocol, chosen for that reason:
how each window's process keeps its tabs to restore (`tabs.md` TB10,
`app/src/Restore.geng`). Section numbers are TL*n*.

---

## TL1 · Why this protocol

One window is one process, and there is no process over them. Each window
holds `ID.lock` locked for its life and writes `ID.toml`; a starting
puritty claims a gone window's tabs by taking its lock; a window closed by
its button keeps its tabs only when it finds no other window's lock held;
a restored window starts `puritty restore` for the next. Every step is a
file operation, every process runs its steps when it runs, and any of
them may be killed between two. Nothing orders the steps of two
processes, so a test that runs them once sees one order of thousands.
That is the shape model checking is for, and TLC, TLA+'s checker, tries
every order.

The tmux conversation (TK10) is one process talking to one tmux, its
order set by the pipe; TK10's explorer runs the real `TmuxMode` and needs
no separate spec. TLA+ was not used there.

## TL2 · The model

`harness/tla/Restore.tla`. Each file operation in `Restore.geng` and
`Main.savedAtEnd` is one step: `File.open`, `tryLock`, `exists`,
`remove`, `move`, a directory listing. A process is the step it is at, as
a program counter, and the next-state relation is any process taking its
next step, any process killed, or time passing.

- **Locks are flock**, as on Linux (`m3-os.md` OS35): a lock belongs to the
  file as opened (an inode), not to its path. So a lock file is an inode
  number at a path, and removing the path leaves a lock held on an inode
  no one can open again. A second open in one process is refused like
  another's. Windows' `LockFileEx` is not modeled.
- **Time** is one action: a lock file turns ten seconds old (the young
  rule as built). It can happen at any point, so a pause of any length
  between two steps is allowed.
- **Ids** are 8 random bytes, so a fresh window takes an id no process
  has met. A collision (MB11's five tries) is left out.
- **The scenario's first windows end** (by their button, lost, or their
  last tab), and windows started in it run on. That bounds the search,
  since a window restored, ended and restored again is a loop.

What should hold:

| property | says |
|---|---|
| `OneWindowEach` | never two windows of one id that may still write its state |
| `HoldsItsLock` | a running window holds the lock at its own lock file's path |
| `OnlyOwnerForgets` | a saved state is removed only by its own window (an action property) |
| `AllRestored`, `EventuallyAllRestored` | once everything settles, no saved window is left unrestored; and as a temporal property, under weak fairness |
| `LastCloseKeeps`, `AtMostOneKept` | windows all closed by their buttons keep exactly one's tabs, the rule TB10 states |
| `NoStrayLock` | no lock file is left with no state and no window |

Eight scenarios (`MC_*.tla`, `MC_*.cfg`): two and three windows closing
(`close2`, `close3`); a window ending any way while a plain start claims a
saved one (`mixed`, and `mixedcrash` with kills); two windows ending and a
start with kills (`crash`); one start and three saved windows, the rest
restored through the `puritty restore` chain (`restore1`), and two starts
at once (`restore2`); and the stray lock check (`stray`).

`harness/tla/run.sh` runs each scenario twice, as built (`Fixed = FALSE`)
and with TL4's changes (`Fixed = TRUE`), and holds each answer to
`expect.tsv`. TLC 2.19 comes from the nixpkgs revision `devbox.json` pins
its other tools from. All sixteen runs take 15 s on 32 cores; the largest
is `crash` fixed, 82,605 distinct states.

**Checked that the properties can fail.** `EventuallyAllRestored` was run
against the model with the restored window's spawn of `puritty restore`
taken out. With two starts it still held, since two starts can claim both
saved windows. With one start it failed, so `restore1` is the scenario
that tests the chain.

## TL3 · What TLC found

Four ways the files go wrong, each with its shortest trace. The first was
then confirmed on the real program, by a trial written for it.

1. **Windows closed at once keep none.** Each window closed by its button
   asks whether another runs, finds the other's lock still held, and
   forgets its own tabs. Every one does, so nothing is kept. TLC's
   shortest trace is two windows and 18 steps (`close2`). Inside it was a
   second way to lose: window B listed A's lock file just before A removed
   it. B then asked the age of a file that was gone, `others` takes a gone
   file as made just now, and B counted the departed A as a window starting.

   **On the real program**, `bench/tabs/closeall.py` (Xvfb; N windows with
   `[tabs] restore = true`, each saved; then `WM_DELETE_WINDOW` to all of
   them in one burst on one X connection, as a taskbar's "Close all
   windows" sends): with 2 windows, 0 kept in 2 of 5 trials; with 3
   windows, **0 kept in 5 of 5**.

2. **A new window's lock file taken from under it** (`crash`, 21 steps).
   `fresh` makes `ID.lock`, then locks it. TB26 (the code review's MB11)
   guards the gap between the two with the young rule: a lock file with
   no state, made in the last ten seconds, is a window starting. TLC found
   the trace where the gap lasts ten seconds, as a suspend or a machine
   swapping hard can make it. A window closing then takes the new lock
   file for a gone window's and removes it. The new window locks a file
   no one can find, its `.toml` has no lock, and a later start claims its
   tabs while it runs (`HoldsItsLock`, and then `OneWindowEach`). The guard
   rests on a timing assumption.

3. **A lock file made by a look** (`stray`, 14 steps). `waiting` lists a
   window's `.toml`. The window forgets its files, and then `waiting`'s
   open (`CreateIfMissing`) makes `ID.lock` again, takes it, and lets it
   go: a lock file with nothing beside it. As built, `others` counts it as
   a window starting for ten seconds, so a window closed in those ten
   seconds forgets its tabs.

4. **The restore chain holds.** `restore1` and `restore2`: every saved
   window is restored, with every interleaving of the starts, the claims
   and the chain, as built.

## TL4 · The changes, checked first in the model

Each change was written into `Restore.tla` (the `Fixed` branches) and held
to every property before the code changed:

- **`ending.turn`.** A window ending, however it ends, locks the state
  directory's `ending.turn` before it decides what to keep, waiting for it
  (`Restore.ending`, 20 ms tries, five seconds at most). It lets go of its
  own lock once what it keeps is written, then of `ending.turn`, and only
  then ends its tabs' programs. So windows ending at once take turns, and
  the last of them finds the others gone and is kept. A window holds the
  turn for milliseconds. One that does not let go in five seconds (a disk
  that does not answer) is waited for no longer, and the window decides
  without it, as before. The model waits without a limit.
- **A new window's lock file is locked before it is in place.** `fresh`
  makes `ID.lock.new` (`ExpectMissing`), locks it, and moves it to
  `ID.lock`; a lock moves with its file on Linux, and Windows' handles are
  opened with `FILE_SHARE_DELETE`. No window ever finds a new lock file
  unlocked, so the young rule and its ten seconds are gone. A lock file
  that can be taken with no state beside it is a gone window's, and it is
  removed.
- **A look makes no lock file.** `waiting` and `others` open with
  `ExpectExisting` and tell three answers apart: taken, held, and gone
  (`Restore.probe`). A lock file gone since the listing is passed over,
  not counted as a window. A claim still makes one if it is missing, and
  removes it again when the state is gone too.

TLC, fixed: every property holds in every scenario (`expect.tsv`). The
model as built still fails exactly as TL3 says, so `run.sh` keeps both
answers.

**On the real program** (`bench/tabs/closeall.py`): 2 windows closed at
once, **1 kept in 5 of 5** trials; 3 windows, **1 kept in 5 of 5**.
`bench/tabs/restore.py`'s six steps answer as TB10 records. The one
difference is `ending.turn`, an empty file, left in the state directory
once made.

## TL5 · What the model could not see

The first build of TL4 kept **nothing** in 10 trials of 10. The turn was
named `ending.lock`, and `others` lists every `*.lock` file as a window's.
So each window ending found `ending.lock` held, by itself, through a
second open, and took it for another window running. The model has the
turn as a variable of its own, outside the windows' ids, because that is
what it means. The directory listing has no such distinction. TLC checked
the protocol as designed, and the bug was in how its file was named.
`closeall.py` found it at once. The turn is now `ending.turn`, which no
listing matches, and the app's native suite holds that a window holding
it finds no other running.

So the model and the trial each found something the other could not.
TLC found orders no trial would hit: a ten-second pause between two
system calls, and a listing taken in the microseconds before a removal.
The trial found the step where the code was not what the model said. A
change to `Restore.geng` should change `Restore.tla` with it, and be run
on `closeall.py`.

## TL6 · What TLA+ added, and what it costs

Against TK10's explorer, which runs the real code:

- **The spec is a second program**, 520 lines, kept in step by hand.
  The explorer cannot drift, and this can. TL5 is that gap's own example.
  Trace validation (puritty's own diagnostic log of these steps, checked
  against the spec by TLC) would close it from the code's side. Not built.
- **Liveness under fairness** (`EventuallyAllRestored`). The explorer checks
  invariants on what it reaches. TLC checked that the chain *eventually*
  restores every window, and that taking the chain out breaks it. In this
  model every behavior ends, so "eventually" came to a check of the end
  states, which the explorer makes too; it adds something only where a
  behavior can loop (geng-lang `m4-model-check.md` §MK5).
- **Kills at any step and pauses of any length** cost one action each.
  In a test they need a harness that kills between system calls.
- **Before code.** Each of TL4's changes was checked before it was written,
  with the same scenarios that found the faults.

The cost was an afternoon for the model and its scenarios; TLC itself
answers all sixteen runs in 15 s. Whether Geng should check such
machines itself, as TK10's explorer does and as geng-lang's register
plans, is that register's item.

## TL7 · How to run

    harness/tla/run.sh                 every scenario, as built and fixed
    harness/tla/run.sh close2 crash    some

A run's whole output and its trace are in `$TMPDIR/puritty-tla/`. Traces
print only what each step changed (`-difftrace`). The real program's
trial:

    devbox run -- python3 bench/tabs/closeall.py [N] [TRIALS]   (after app/build.sh)

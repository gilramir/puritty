# TLA+: the restore files, model-checked

Gilbert, 2026-12-03, having read about TLA+: can puritty be analyzed with
it, or does tmux's conversation have too many states? The answer given was
that the tmux conversation already has an explicit-state explorer
(`tmux-checks.md` TK10), and TLA+ pays most on a protocol between
processes. This is a trial on one such protocol, chosen for that reason:
how each window's process keeps its tabs to restore (`tabs.md` TB10,
`app/src/Restore.geng`). A second, `config.toml` between the processes
that write and read it, follows at TL8. Section numbers are TL*n*.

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

    harness/tla/run.sh                 every scenario, as built and fixed, and the walks (TL13)
    harness/tla/run.sh close2 crash    some
    harness/tla/run.sh traces          only the walks

A run's whole output and its trace are in `$TMPDIR/puritty-tla/`. Traces
print only what each step changed (`-difftrace`). The real program's
trials:

    devbox run -- python3 bench/tabs/closeall.py [N] [TRIALS]   (after app/build.sh)
    devbox run -- python3 harness/startgap.py --at-read [TRIALS]

## TL8 · The second model: `config.toml`

`harness/tla/ConfigFile.tla`, 197 lines, three scenarios (`MC_cfg*`). The
file is written by several of puritty's processes: the settings window,
and any terminal keeping a host's bookmarks or `[tmux] start`
(`SettingsFile.change`). Each takes `config.toml.lock` (never removed,
waited for two seconds, then given up and said), reads the file, sets its
key, and moves a copy over the file. The user's editor writes it too, with
no lock, saving by a rename or in place (truncated, then written).
Terminals and the settings window read it at start, watch its directory
after, and read it again a while after each change (`settings.md` ST3).
The file is the set of edits in it and a version each write moves on.

What should hold: `OneWriter` (one puritty writer between reading and
moving), `NoLostEdit` (an edit in the file stays in it), and
`ReadersCatchUp` (once everything settles, every reader has the file as it
is).

## TL9 · What TLC found, and the change

**A write between a reader's start and its watch is never seen.** A
terminal reads `config.toml` at its start (`Start.geng`, `readSettings`)
and watches the directory later (`watchSettings`), with no read waiting
(`at = -1`). The settings window does the same. A write between the two
wakes nothing, and the window keeps the old settings until the file is
written again. TLC's shortest trace is 10 steps (`cfgwriters`).

Measured with strace on the real program (Xvfb, 5 starts): the read and
the watch are 18 ms apart on a warm start and 409 ms on the first, cold
one. A write at fixed delays from 0 to 1.2 s after the start was seen in 30
of 30 trials, never landing in the gap. `harness/startgap.py --at-read`
writes the moment puritty has read the file (inotify's `IN_CLOSE_NOWRITE`
on it), and the write was **missed in 10 of 10**.

**The change**: once the directory is watched, the file is read once more.
A terminal starts with that read due (`Main.readOnce`, `at` the start's
time); the settings window reads it again before its first turn. A read
that finds nothing changed says nothing: a reload now writes to standard
error only problems the window has not already said. **Seen in 10 of 10**
after; `harness/reload.py` 20 of 20, `harness/settings.py` 21 of 21, and a
file with an unknown key said once at a start, as before.

TLC, fixed: `ReadersCatchUp` holds in every scenario. Among puritty's
own writers, with any of them giving up or killed at any step, no edit is
lost and one writes at a time, as built (`cfgwriters`).

## TL10 · What a lock cannot do: the user's editor

`cfgrename` fails `NoLostEdit` as built and fixed, both ways round. A
puritty writer that read the file before the editor saved moves its copy
over the editor's save; and an editor saves the buffer it loaded over a
key puritty wrote since. The editor takes no lock, so the lock cannot
order them. The second is the editor's to see (Vim's "file has changed
since reading it", Emacs's "changed on disk"). The first could be
narrowed on puritty's side, not closed: the file compared again with what
was read just before the move, and the change made again if it differs,
leaving the time between that comparison and the move. `review.md` RV6
asks whether it is worth doing.

An in-place save (`cfginplace`) gives a reader a half-written file for a
moment. That file does not decode, so the settings in force stay, and the
editor's last write wakes a read of the whole file. TLC holds that every
reader ends with the file as saved.

## TL11 · `Restore` as a step machine, explored with kills (2026-12-04)

TL6 said the spec is a second program, and that the explorer of TK10 runs
the real code where TLC runs a model of it. geng-lang's
`m4-model-check.md` §MK8 step 4 asked for both: `Restore` written so the
real steps can be explored, and `Restore.tla` kept as their design.

- **`RestoreMachine`** is the protocol as a pure step machine. Each file
  operation is an `Op` asked for (`List`, `Open`, `TryLock`, `Close`,
  `Read`, `Write`, `Move`, `Remove`, `Exists`, `MakeDirs`, `DrawId`,
  `Sleep`), and `next` takes its answer and asks for the next, or says how
  it ended. Where it is at is data (a `Pc`, much as the model's `pc`), so
  a search can know a state it has seen. Handles and failures are type
  parameters, and files are named in the directory, so it has no `Os`
  import and runs in the node tests.
- **`Restore`** keeps its interface and runs the machine: one `Task` an
  operation, each name joined to the directory as before. `Main` and
  `Start` are unchanged.
- **`RestoreExplorer`** (app tests, "Restore explored") runs the machine
  in several processes at once, with `Geng.Explore`, against a file
  system of its own: names to inodes, open files, an `flock` per open
  file, a process's handles numbered by the process (a closed
  `File.Handle` is refused, not reused). At each step a process does its
  next operation, a window ends (button, lost, last tab), a running window
  saves, or, where the scenario allows, a process is killed. `Main`'s
  order around the machine (claim, else a fresh window; `waiting` and the
  `puritty restore` chain; at an end the turn, the decision, the two locks
  let go) is the explorer's, as `savedAtEnd` and `Start` have it.

The eight scenarios and the properties are the model's (TL2):
`OneWindowEach`, `HoldsItsLock` and `OnlyOwnerForgets` after every step;
at the end `AllRestored`, `LastCloseKeeps` with `AtMostOneKept`,
`NoStrayLock` and `NoSpawnLost` where the model checks them. A window
waits for `ending.turn` as long as it takes, as in the model; the five
seconds after which it gives up are left out.

| scenario | states |
|---|---|
| close2 | 3,001 |
| close3 | 4,008 |
| mixed | 12,042 |
| mixedcrash | 1,835 |
| crash | 41,033 |
| restore1 | 48 |
| restore2 | 859 |
| stray | 23,388 |

86,214 states, every property held, in 6.4 s on node. **Checked that it
can fail:** with the turn given up at once when held, and `waiting`'s
look opening `CreateIfMissing`, `close2` and `close3` keep nothing and
`stray` leaves a lock file: TL3's first and third faults, in the
scenarios where TLC found them. And with the turn named `ending.lock`
again, `close2` and `close3` keep nothing: TL5's fault, which the model
could not see and the explorer, listing names as the file system does,
does.

**What it costs the program: nothing measured.** `bench/tabs/restoretime.py`
starts puritty under strace with one saved window waiting, then closes it
by its button, and lists the calls on the state directory at start and
at close, 20 trials for each build:

| | before | after |
|---|---|---|
| start: calls, median time first to last | 27, 15.34 ms (14.66–16.18) | 27, 15.42 ms (14.46–16.91) |
| close: calls, median time | 10, 0.21 ms (0.13–0.28) | 10, 0.22 ms (0.14–0.27) |

The two builds' calls are the same, in the same order, with the same
arguments and answers. **What it costs the tests:** the app suite is 906
tests, 6.4 s more on node.

`Restore.tla` stays: a change to the protocol is made there first, as
TL4's were, then in `RestoreMachine`, and the explorer holds the code to
the same properties.

## TL12 · The wait for the turn explored, and what a give-up keeps (2026-12-04)

TL11's explorer had a window wait for `ending.turn` as long as it takes,
as the model does, so `Restore.ending`'s give-up after 250 tries was never
reached. geng-lang `m4-model-check.md` §MK13 explored it, and found that a
window that gives up its turn forgets its tabs while the holder still
runs: windows closed at once keep none, TL3's first fault, whenever a turn
is held past five seconds (review RV7). Gilbert took the change on
2026-12-04.

- **The change.** `Saving.atEnd` takes whether the turn was had: a window
  closed by its button without it keeps its tabs (`SaveAgain`), rather
  than asking whether others run (`SaveIfLast`). It cannot tell whether
  the windows it finds are ending as it is; at worst it brings back one
  window too many. `Main.savedAtEnd` hands `decidedAtEnd` the turn.
- **The explorer waits three ways** (`RestoreExplorer.Wait`). `Blocks`, as
  before, in the model's eight scenarios. `Polls 2`: two tries, then the
  give-up, as `Restore` does it 250 times. `Loops`: at each sleep, the
  window either tries again with its tries as they were
  (`RestoreMachine.triesLeft`, which only the explorer calls) or goes on
  to its last try, so the count is not in the state and the wait is a
  cycle. Where it loops, a process holding the turn may hang, and
  `Geng.Explore.eventually` holds that every window that ends exits, a
  process's own steps weakly fair and the give-up strongly fair: however
  long a turn is held, the five seconds end.
- **`LastCloseKeeps` now allows two** when a window gave up its turn;
  never none.

| scenario | wait | states | holds |
|---|---|---|---|
| close2, giving up | `Polls 2` | 7,131 | `LastCloseKeeps` |
| close3, giving up | `Polls 2` | 57,825 | `LastCloseKeeps` |
| close2, a holder hung | `Loops`, the give-up fair | 11,940 | every window that ends exits |

The eight scenarios of TL11 count the same states as before. **Checked
that each can fail:** with the explorer's window deciding as it did before
the change, both "giving up" scenarios keep nothing; and with the give-up
not taken to come at last, "close2, a holder hung" finds a window trying
for ever behind the hung holder, a test of its own. `crash` with a hung
holder holds too (197,191 states), but takes 15.3 s, 14.2 of them the
search itself, and is left out of the suite.

**On the real program** (`bench/tabs/closeall.py --held 8`: the script
holds `ending.turn` itself while the windows close, so each gives up),
windows kept per trial:

| build | 2 windows | 3 windows |
|---|---|---|
| before | 0, 1, 1; 1, 1, 0, 1, 0 | 0, 1, 1, 1, 1 |
| after | 2, 2, 2, 2, 2 | 3, 3, 3, 3, 3 |

Without the turn held, 3 windows closed at once keep 1 in 5 trials of 5
after the change, as TL4 had it.

**`RestoreMachine`'s tries are refined:** each constructor that counts
tries (`EndingOpening`, `EndingTrying`, `EndingSleeping`, the seven
`Fresh…`) holds `1 <= tries`, and `ending` asks it of its argument. The
refinement checker proves that `next` keeps it for every value; with the
give-up's test moved to `tries <= 0`, it refuses, with the counterexample
`tries = 1` and a lock refused (geng-lang `m4-model-check.md` §MK14).

**What it costs the tests:** "Restore explored" takes 14.3 s on node,
against 6.4 s; the app suite is 910 tests.

## TL13 · The spec held to the code's walks (2026-12-09)

TL11 said a change to the protocol is made in `Restore.tla` first. RV7
(TL12) was made in the code only, so the spec described no give-up a day
after TL11 was written, and nothing said so. geng-lang
`m4-model-check.md` §MK19 surveyed what would catch that. Of what it
tried, checking the spec against the real machine's walks was the one that
did. It is built here.

**The spec, brought back to the code:**
- **`waiting`'s look takes two steps.** It is `GLock`, then `GLet`. The
  code asks `TryLock` and then `Close`, and between the two another process
  finds the lock held. The spec had both in one step ("nothing between"),
  an assumption the code does not make. Every property holds with the
  steps apart: `crash` fixed is 82,855 states, against TL2's 82,605.
- **The give-up is in the spec.** With the constant `GiveUp`, a window
  waiting for `ending.turn` while another holds it may give up its wait
  (`EGiveUp`), at any step its try is refused. The count of tries is left
  out, as in the explorer's loop. As `Saving.atEnd` has it, a window
  closed by its button then keeps its tabs, as a lost one does, and one
  whose last tab ended forgets them. `gaveUp` records it, and
  `AtMostOneKept` excuses a window that gave up: it may keep one too many,
  but `LastCloseKeeps` still holds that it never keeps none. `EUnend` lets
  go of the turn only if the window holds it.
- **Two scenarios:** `close2g` and `close3g` are `close2` and `close3` with
  `GiveUp`. Fixed, every property holds (184 and 29,831 states). Built,
  `LastCloseKeeps` breaks as in close2 and close3. **Checked that they can
  fail:** with a window that gave up deciding as before RV7 (by asking
  whether others run), both break `LastCloseKeeps`. That is TL3's first
  fault, as §MK13.1 found it in the explorer.

**The walks.** `app/tests/src/RestoreWalks.geng` runs the real
`RestoreMachine` through `RestoreExplorer`'s scenarios: 1,000 walks each,
a choice at each step drawn from a fixed seed, so every run writes the same
walks. It writes each state as what the spec can see of the files: per id,
the `.toml` there or not, the `.lock` there or not, and who holds the lock
at that path. `harness/tla/traces.py` builds it as the app's tests are
built. For each scenario it then writes a module `TV` over the scenario's
`MC_` module (`Fixed = TRUE`). `TV` picks a walk and follows it, the spec
taking any number of steps that do not change what it can see. The spec's
own variables (each process's `pc`, `todo`, `cur` and the rest) are TLC's
to find. Every state reached is dumped. A walk is the spec's when some
state has it at its last observation. A walk refused is reported with the
first observation the spec cannot reach.

| scenario | distinct walks | all the spec's |
|---|---|---|
| close2, close3 | 2, 12 | yes |
| mixed, mixedcrash | 22, 10 | yes |
| crash | 36 | yes |
| restore1, restore2 | 1, 8 | yes |
| stray | 120 | yes |
| close2g, close3g (the explorer's "giving up") | 10, 335 | yes |

**Checked that it can fail, from both sides:**
- **The spec changed.** With the give-up deciding as before RV7, 8 of
  close2g's 10 walks and 163 of close3g's 335 are refused. Each is reported
  at a window letting go of its lock while another still holds the turn.
- **The code changed.** With the turn named `ending.lock` again (TL5), 2 of
  2 walks are refused in close2, 15 of 28 in mixed, 1 of 37 in crash, and
  18 of 137 in stray. Mixed breaks none of the properties, but its walks
  are refused: the check sees the code do what the spec does not before
  anything breaks.

**What it costs:** `run.sh` takes 2 min 37 s, against 24 s. About 70 s of
that is building the walker, and the rest is ten TLC runs, close3g's the
largest.

**What it does not do:** it sees the files, not the processes. A change
that alters only what a process remembers is invisible to it until it
changes a file. And it holds the spec to the explorer's code, so faults
the explorer's file system cannot have (an operation failing, an id drawn
twice) are in neither.

## TL14 · The explorer's file system fails, and what a fault costs (2026-12-09)

TL2 left a collision of ids out of the model, and neither the model nor
`RestoreExplorer` ever had an operation fail. geng-lang
`m4-model-check.md` §MK19.3 read `RestoreMachine`'s transitions from Core
and found six that no walk took: `fresh` trying another id, and a probe's
close failing. All six lie behind a failure the file system never gave.

**A fault is a choice.** A scenario may allow a number of faults. While
one is left, a busy process's next operation may fail instead of being
done (`Fail`):
- It does nothing and answers an error.
- A close is the exception. On Linux a close that answers an error has
  still let go of the descriptor, and so of its lock.
- An id drawn fails by colliding: it answers the id of a window whose
  lock file is there.
- A sleep does not fail.

Each of the model's eight scenarios has a copy with one fault. Under a
fault only the rules that keep the windows apart must hold:
`OneWindowEach`, `HoldsItsLock`, `OnlyOwnerForgets`, and that nothing is
left stuck. What a scenario keeps (`LastCloseKeeps`, `AllRestored`,
`NoStrayLock`) can fairly be lost to a disk that fails: a save that
fails keeps nothing.

**What one fault found.** The first run of the copies, each scenario's
own rules still checked, failed 8 of 8:

| what broke | where | why |
|---|---|---|
| two kept (`AtMostOneKept`) | close2, close3 | a failed removal of a closing window's state leaves it saved: one window too many comes back, which RV7 accepts |
| a saved state removed by another (`OnlyOwnerForgets`) | mixed, mixedcrash, crash, restore2 | a read of a gone window's state that fails is forgotten, as one that cannot be decoded is: its tabs are lost |
| `AllRestored` | restore1 | `waiting`'s listing fails, so the chain stops; the rest come back at the next start |
| two windows of `a` (`OneWindowEach`) | stray | see below |

**The fault fixed: a removal that fails no longer lets go of the lock.**
`forget` removes the state, closes the lock and removes the lock file. It
went on after the removal failed. So a starting puritty could take the
lock, read the state that was still there and claim the window. That
happened while the window was still forgetting it, and the window was
about to remove `a.lock`, by then the claimer's lock file. Now:
- A removal that fails is followed by a look (`ForgetChecking`, an
  `Exists`). A state already gone, as when `others` forgets a lock file
  with no state, goes on as before.
- A state still there is not forgotten (`notForgotten`). A window
  forgetting its own keeps its lock until it lets go of it as it ends,
  and its tabs come back at the next start. A process forgetting a gone
  window's state lets go of the lock it took, and that window stays
  saved.
- The one change to what the program does: the extra look is made only
  after a removal fails.

**The explorer was imprecise once, and is fixed.** A window that forgot
its own files still counted as owning its id until it let go of its lock.
So an id drawn by collision at that moment broke `OneWindowEach`, which
no file could. The spec takes the id from such a window (`FUnlink`), and
now so does the explorer.
- **The model's own scenarios count more states:** mixed 12,060,
  mixedcrash 1,847, crash 43,191, stray 24,548, close3 giving up 58,365.
  The key now tells apart a window before and after forgetting; nothing
  new can be reached.
- **Checked that it can fail:** with the old `forget`, four of the copies
  break `OneWindowEach` mid-forget, as above. With the change all eight
  hold:

| with one fault | states |
|---|---|
| close2, close3 | 37,719, 67,705 |
| mixed, mixedcrash | 83,992, 8,061 |
| restore1, restore2 | 190, 3,489 |
| crash, stray (`RestoreExplorer.slow`, not in the suite) | 368,287, 296,620 |

With the six in it, the app suite runs 952 tests in 94 s.

**Left for a decision: a read that fails.** A claim forgets a saved state
it cannot read, as `Restore.claim` has done since TB10. That is right for
a file that cannot be decoded, which will never be read. It is wrong for
a read that fails once (an I/O error, a file system that hiccups), where
it loses a gone window's tabs for good. Reads are left out of the faults
(`canFail`) until it is decided. The change would be: a read that fails
lets go of the lock and passes the window over, so it is tried again at
the next start. A file that can never be read is then left there, read
and passed over at every start: a leak, not a loss.

## TL15 · A state not read is passed over, and a forget that fails says so (2026-12-09)

TL14 left two things open, and both are decided here.

**A read that fails no longer loses a window's tabs.** A claim forgot
any state it could not read, as it forgets one it cannot decode. Now:

- **A state read but not decoded** is forgotten, as before. It never will
  be decoded.
- **A state that is gone** is forgotten too, its lock file with it. A
  read finds this as an error like any other, so the claim asks
  (`Exists`, place `ClaimLooking`) before deciding. This is the case the
  stray scenario met: a window forgetting its files while a start
  claims them.
- **A state that is there and cannot be read**, or one whose look fails,
  is passed over (`ClaimPassing`). Its lock is let go, and its files are
  left to be tried at the next start.
- **The cost.** A state that can never be read stays on disk, read and
  passed over at every start. That is a leak, not a loss. A window's
  `waiting` may start a `puritty restore` for it, which passes it over
  and ends.

The explorer's faults now include reads. All eight one-fault scenarios
hold:

| with one fault | states |
|---|---|
| close2, close3 | 37,479, 67,705 |
| mixed, mixedcrash | 84,461, 8,323 |
| restore1, restore2 | 196, 3,911 |
| crash, stray (`RestoreExplorer.slow`) | 357,228, 288,006 |

**Checked that it can fail.** The explorer as it is now was run with the
claim of 0640eb2 under it. Six of the eight scenarios break
`OnlyOwnerForgets`, each with a read that fails and the state removed
after it.

**`NotForgotten`.** TL14's `notForgotten` ended a window's own forget
with `Done Forgotten`, though its state was still there. It ends with
`NotForgotten` now. `Restore.forget` answers `{}` either way, so what
the program does is unchanged; the outcome says what happened.

The spec has no failures, so it is unchanged but for the comment on
`CRead`. Its walks are all still the spec's (TL13).

## TL16 · A fresh window whose lock fails leaves nothing behind (2026-12-09)

`fresh` makes `ID.lock.new`, locks it with `TryLock` and moves it to
`ID.lock` (TL1). Each way out cleaned up after itself but one. A lock
refused closes the file, removes it and draws another id. A move that
fails closes, removes and says why. A `TryLock` that answered an error
said why at once (`Done (Made (Err e))`). That left the file open until
puritty exited, and `ID.lock.new` on disk for good, since nothing reads
`.lock.new` names and every window draws a new id. The window ran
unsaved, as it should, and only a disk or the system failing could
bring it about. A process asks `fresh` at start and when `[tabs]
restore` is turned on, so this leaked once or twice per process, not
per save.

**The change:** an error from `TryLock` goes the way a failed move
goes. The file is closed and removed, and then the error is said
(`FreshUnmaking { failed = Just e }`). Another id is not tried: the
error comes from the disk or the system, not from the id.

**The explorer now holds it (`FreshLeavesNothing`).** When a process's
`fresh` ends with no window, it holds no file open, and no
`n<proc>-<k>.lock.new` of its own is left. This holds under faults, as
`OneWindowEach` does. The one excuse is a removal of that file that
failed. A process killed never ends its `fresh`.
- **Checked that it can fail:** on the code before the change, 3 of the
  18 scenarios break it: mixed, mixedcrash and restore2, each with a
  fault. The trace is the same in each: a starting process opens
  `n1-0.lock.new`, its `TryLock` fails, and its `fresh` ends holding
  the file.
- With the change, all 18 hold, and so do the two slow ones. Only the
  fault scenarios count more states, by the close and removal after a
  `TryLock` that fails:

| with one fault | TL15 | now |
|---|---|---|
| mixed, mixedcrash | 84,461, 8,323 | 84,467, 8,332 |
| restore2 | 3,911 | 3,913 |
| crash, stray (`RestoreExplorer.slow`) | 357,228, 288,006 | 357,846, 288,093 |

close2, close3 and restore1 with a fault are unchanged (37,479, 67,705,
196). The spec models no failures, and the walks (TL13) have no
faults, so neither changes.

**The checks gate.** `scripts/checks.sh` found four fallbacks new to the
baseline. Two were from TL15: a read that fails, and a removal that
fails, each followed by a look. Two were from TM176: a copy mode's first
answer, with nothing of it kept yet. They are marked `meant`:
`Reason.Refused` for the first two, `Reason.NotYet` for the others.
Those commits had not run it, nor the unit gate, whose count of the app
suite's tests was still 946: TL14's six fault scenarios and TM176's test
on each of six tmux versions make it 958. `harness/units.py -s app` ran all 958
on node, Linux and Windows and every one passed; the count was the only
fault it found.

## TL17 · The session's output, from the server to the window (2026-12-12)

`harness/tla/Outflow.tla`, three scenarios (`MC_out*`). It models the
path behind SC35, SC49, SC51 and SC52 (`docs/ssh-client.md`). The server
sends packets 1..N while it has window. The link carries them in order
and may be reset, which drops what is on it. The session reads them and
tells the window, a notice a packet or grouped as `Ssh.Outflow` groups
them. The window's loop takes a notice a turn, shows it and says
`Taken`, which gives the server its window back. Packet `Reply` stands
for tmux's answer to a click.

Each scenario's "built" is the code before one of the fixes (`Era`), and
"fixed" is the code as it is now:

| scenario | built | TLC, built | TLC, fixed |
|---|---|---|---|
| `outflood`: three packets ahead of the reply, window 4, pieces of 2 | 0.5.0, a notice a packet | `ReplyPrompt` | ok, 217 states |
| `outrace`: the loop's race against the read | before SC49, `Taken` said as a second task, which the race could kill | `InOrder` | ok, 53 states |
| `outreset`: the link reset at any point | SC51 alone | `NoLossOnFail` | ok, 333 states |

What should hold: `InOrder` (what is shown is 1, 2, 3 … with no gap or
repeat), `NoLossOnFail` (once the end is read, every packet the session
read is shown), `Bounded` (no more inside puritty than the window),
`ReplyPrompt` (the reply is shown within `MaxTurns` of the window's turns
of its being read), and `AllShown` (the window reads the end, every
actor fair but the reset).

**What TLC found.** It found each of the three bugs in its era, as a
shortest trace. `outreset`'s: three packets sent; the session reads 1,
tells it, and holds 2; the link is reset; the failed read ends the
session with 2 in `held`, gone; the window shows 1, then reads the end.
The bound in `ReplyPrompt` is 1 + ⌈(Reply − 1) / Chunk⌉: the first packet
goes alone, then the backlog in pieces. It is tight: with `MaxTurns` one
lower, the fixed code breaks it too, in `outflood` and `outreset`. A
larger instance, eight packets in a window of six with a reset, holds in
2,262 states.

**What it leaves out.** The server gets its window back at once on
`Taken`. The code gives it back once half the window is taken
(`Connection.consume`), and the explorer (SC53) has that rule. Each
packet is one unit. A failed write in the middle of a session's turn is
not modelled; SC52 says why it is left.

## TL18 · A session's channels, from the server to what reads them (2026-12-13)

`harness/tla/SideOutput.tla`, three scenarios (`MC_side*`). It models the
path behind SC54 (`docs/ssh-client.md`). On each channel the server
starts the command, sends K data packets, then its EOF and its close.
Its `exit-status` comes at any point after the start and before the close,
or, with `ExitLate`, only after the EOF. The packets of every channel go
on one link, in order. The client may close a side channel. The server
hears that later, sends no more data and closes. What reads a channel
says its output with its status: at the status as built (ssh-tests
before SC54), at the channel's end as fixed.

| scenario | TLC, built | TLC, fixed |
|---|---|---|
| `sidelate`: the session and two side channels, a packet each, the status after the EOF | ok, 216 states | ok, 216 states |
| `sidetwo`: the same, the status at any point | `AllSaid` | ok, 512 states |
| `sideclose`: a side channel of two packets the client may close | `AllSaid` | ok, 381,012 states |

What should hold: `InOrder` (each channel's data told in the order it
was sent), `NoLoss` (once a channel has ended, all its data was told),
`EndLast` (nothing comes on a channel after its end), `AllSaid` (the
output, once said, is all the server sent on the channel), and `AllEnd`
(every channel ends, the server and the client's reads fair).

**What TLC found.** `sidetwo`'s shortest trace: the server starts the
session's command, sends its status, then its data; the output was said
at the status, empty. `sidelate` holds as built: read at the status is
enough only while the status comes last, which OpenSSH does not promise.

**What it leaves out.** Where the client closes nothing, a packet is
read as it is sent: the link keeps the order in which it was sent, and
nothing the client does could come between. Windows, packet sizes and
`Connection`'s own bookkeeping are the explorer's (SC54), which runs the
real `Connection`.


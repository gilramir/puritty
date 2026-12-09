------------------------------- MODULE Restore -------------------------------
(***************************************************************************)
(* How puritty's windows keep their tabs to restore (docs/tabs.md TB10,    *)
(* app/src/Restore.geng), as the processes of several windows meet in the  *)
(* state directory. docs/tla.md says what is checked and what was found.   *)
(*                                                                         *)
(* One window is one process. Window `i` has two files: `i.toml`, its      *)
(* tabs, and `i.lock`, which it holds an flock on for its life. Every file *)
(* operation in Restore.geng is one step here, and the steps of different  *)
(* processes interleave in every order, which is what the real `Task`      *)
(* chains allow, since nothing serializes them.                            *)
(*                                                                         *)
(* The lock is flock on Linux: it belongs to the open file (the inode, as  *)
(* opened), not to the path. So a lock file is an inode number at a path,  *)
(* and unlinking the path leaves a lock held on an inode no one can open   *)
(* again. A second open of the same path in one process is a second open   *)
(* file and is refused like another process's (m3-os.md OS35).             *)
(***************************************************************************)
EXTENDS Naturals, Sequences, FiniteSets

CONSTANTS
    Procs,        \* the processes, each a window, a starting puritty or idle
    Ids,          \* the window ids the scenario can use
    Order,        \* the order Directory.list answers the ids in: a sequence
    MaxInode,     \* the most lock files ever made, to bound the search
    Role,         \* Procs -> {"window", "start", "idle"}: how each begins
    WinOf,        \* Procs -> Ids: the id of each process that begins a window
    Dead,         \* ids whose window ended and left its tabs to restore
    Ends,         \* how a window may end: subset of {"button", "lost", "lastTab"}
    MayCrash,     \* whether any process may be killed at any step
    Fixed,        \* FALSE: Restore.geng as built; TRUE: with docs/tla.md's
                  \* two changes (TL4)
    GiveUp        \* Fixed: whether a window waiting for ending.turn may give
                  \* up its wait while another holds it (Restore.ending's
                  \* five seconds; TL12, review RV7)

None == "none"
Inodes == 1..MaxInode

VARIABLES
    toml,     \* Ids -> BOOLEAN: i.toml exists
    path,     \* Ids -> 0..MaxInode: the inode at i.lock, 0 when there is none
    young,    \* Inodes -> BOOLEAN: made less than ten seconds ago
    holder,   \* Inodes -> Procs \cup {None}: who holds its flock
    nextIno,  \* the next inode number a create gives
    pc,       \* Procs -> the step each process is at
    todo,     \* Procs -> Seq(Ids): what a listing left to look at
    cur,      \* Procs -> the id being looked at
    h,        \* Procs -> the inode of the handle being tried
    winId,    \* Procs -> the id this process is the window of, or None
    winIno,   \* Procs -> the inode of that window's lock
    fId, fIno, back,  \* forget's arguments and where it returns to
    ended,    \* Procs -> how the window ended, or None
    spawnLost, \* a `puritty restore` that had no process to run in
    ending,   \* Fixed: who holds ending.turn, the state directory's one
    gaveUp    \* Procs -> BOOLEAN: the window gave up its wait for the turn

vars == << toml, path, young, holder, nextIno, pc, todo, cur, h, winId, winIno,
           fId, fIno, back, ended, spawnLost, ending, gaveUp >>

-----------------------------------------------------------------------------
(* Helpers *)

\* the ids in Directory.list's order that satisfy a test
Listed(test(_)) ==
    LET pick[k \in 0..Len(Order)] ==
            IF k = 0 THEN << >>
            ELSE IF test(Order[k]) THEN Append(pick[k-1], Order[k]) ELSE pick[k-1]
    IN pick[Len(Order)]

\* every lock p holds let go: the process ended, or was killed
ReleaseAll(p) == [n \in Inodes |-> IF holder[n] = p THEN None ELSE holder[n]]

Release(n) == [holder EXCEPT ![n] = None]

\* File.open (ForWrite CreateIfMissing) on i.lock: the inode there, or a new
\* one made (young). Sets h[p]; the caller says where to go next.
OpenLock(p, i, next) ==
    IF path[i] # 0
    THEN /\ h' = [h EXCEPT ![p] = path[i]]
         /\ pc' = [pc EXCEPT ![p] = next]
         /\ UNCHANGED << path, young, nextIno >>
    ELSE /\ nextIno <= MaxInode
         /\ path' = [path EXCEPT ![i] = nextIno]
         /\ young' = [young EXCEPT ![nextIno] = TRUE]
         /\ h' = [h EXCEPT ![p] = nextIno]
         /\ nextIno' = nextIno + 1
         /\ pc' = [pc EXCEPT ![p] = next]

\* a probe's open: as built, OpenLock (made if missing); Fixed, ExpectExisting,
\* and a lock file that is gone is passed over (`gone`)
ProbeLock(p, i, next, gone) ==
    IF Fixed /\ path[i] = 0
    THEN /\ pc' = [pc EXCEPT ![p] = gone]
         /\ UNCHANGED << h, path, young, nextIno >>
    ELSE OpenLock(p, i, next)

\* call forget on window (i, n), coming back to `ret`
CallForget(p, i, n, ret) ==
    /\ fId' = [fId EXCEPT ![p] = i]
    /\ fIno' = [fIno EXCEPT ![p] = n]
    /\ back' = [back EXCEPT ![p] = ret]
    /\ pc' = [pc EXCEPT ![p] = "f_toml"]

Live(p) == pc[p] = "run"

\* a process not yet ended (an ended one keeps its ids only as history)
Active(p) == pc[p] \notin {"done", "idle"}

-----------------------------------------------------------------------------
(* The start *)

Init ==
    LET start == {p \in Procs : Role[p] = "window"}
        made == {WinOf[p] : p \in start} \cup Dead
        \* each initial lock file its own inode, numbered in Order
        rank(i) == CHOOSE k \in 1..Len(Order) : Order[k] = i
    IN
    /\ toml = [i \in Ids |-> i \in made]
    /\ path = [i \in Ids |-> IF i \in made THEN rank(i) ELSE 0]
    /\ young = [n \in Inodes |-> FALSE]
    /\ holder = [n \in Inodes |->
                    IF \E p \in start : rank(WinOf[p]) = n
                    THEN CHOOSE p \in start : rank(WinOf[p]) = n
                    ELSE None]
    /\ nextIno = Len(Order) + 1
    /\ pc = [p \in Procs |-> CASE Role[p] = "window" -> "run"
                               [] Role[p] = "start" -> "c_list"
                               [] OTHER -> "idle"]
    /\ todo = [p \in Procs |-> << >>]
    /\ cur = [p \in Procs |-> None]
    /\ h = [p \in Procs |-> 0]
    /\ winId = [p \in Procs |-> IF Role[p] = "window" THEN WinOf[p] ELSE None]
    /\ winIno = [p \in Procs |-> IF Role[p] = "window" THEN rank(WinOf[p]) ELSE 0]
    /\ fId = [p \in Procs |-> None]
    /\ fIno = [p \in Procs |-> 0]
    /\ back = [p \in Procs |-> "done"]
    /\ ended = [p \in Procs |-> None]
    /\ spawnLost = FALSE
    /\ ending = None
    /\ gaveUp = [p \in Procs |-> FALSE]

-----------------------------------------------------------------------------
(* A running window: saveNow, and its end (Main.savedAtEnd, Saving.atEnd) *)

\* Restore.save: written beside and moved over, so one step
Save(p) ==
    /\ Live(p)
    /\ toml' = [toml EXCEPT ![winId[p]] = TRUE]
    /\ UNCHANGED << path, young, holder, nextIno, pc, todo, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost, ending >>

\* where an end goes once its files are seen to: the process ends; Fixed,
\* it lets go of its own lock and then of ending.turn first, since the rest
\* of its end (the tabs' programs hung up) can take a while
Ended == IF Fixed THEN "e_release" ELSE "exit"

\* what each end does (Main.savedAtEnd)
Dispatch(p, how) ==
        /\ CASE how = "lost" ->
                    /\ toml' = [toml EXCEPT ![winId[p]] = TRUE]
                    /\ pc' = [pc EXCEPT ![p] = Ended]
                    /\ UNCHANGED << fId, fIno, back >>
             [] how = "button" ->
                    /\ pc' = [pc EXCEPT ![p] = "o_list"]
                    /\ UNCHANGED << toml, fId, fIno, back >>
             [] how = "lastTab" ->
                    /\ CallForget(p, winId[p], winIno[p], Ended)
                    /\ UNCHANGED toml

\* the window ends: lost (SaveAgain), by its button (SaveIfLast), or its
\* last tab ended (Forget)
End(p) ==
    /\ Live(p)
    \* the scenario's windows end; those started in it run on, which bounds
    \* the search (a window restored, ended and restored again is a loop)
    /\ Role[p] = "window"
    /\ \E how \in Ends :
        /\ ended' = [ended EXCEPT ![p] = how]
        /\ IF Fixed
           THEN /\ pc' = [pc EXCEPT ![p] = "e_take"]
                /\ UNCHANGED << toml, fId, fIno, back >>
           ELSE Dispatch(p, how)
    /\ UNCHANGED << path, young, holder, nextIno, todo, cur, h, winId, winIno, spawnLost, ending >>

\* Fixed: ending.turn taken, waiting for it, then the same
EndTake(p) ==
    /\ pc[p] = "e_take"
    /\ ending = None
    /\ ending' = p
    /\ Dispatch(p, ended[p])
    /\ UNCHANGED << path, young, holder, nextIno, todo, cur, h, winId, winIno,
                    ended, spawnLost >>

\* Fixed and GiveUp: the wait for ending.turn given up while another holds
\* it, after Restore.ending's 250 tries (five seconds). The count is left
\* out: a wait may give up at any step it is refused. A window closed by its
\* button then keeps its tabs, as a lost one does, since it cannot tell
\* whether the others it would find are ending with it (Saving.atEnd, RV7);
\* a window whose last tab ended forgets them either way.
EGiveUp(p) ==
    /\ GiveUp
    /\ pc[p] = "e_take"
    /\ ending \notin {None, p}
    /\ gaveUp' = [gaveUp EXCEPT ![p] = TRUE]
    /\ Dispatch(p, IF ended[p] = "button" THEN "lost" ELSE ended[p])
    /\ UNCHANGED << path, young, holder, nextIno, todo, cur, h, winId, winIno,
                    ended, spawnLost, ending >>

\* Fixed: its own lock closed (forget closed it already), then ending.turn
ERelease(p) ==
    /\ pc[p] = "e_release"
    /\ holder' = IF winIno[p] # 0 /\ holder[winIno[p]] = p THEN Release(winIno[p]) ELSE holder
    /\ pc' = [pc EXCEPT ![p] = "e_unend"]
    /\ UNCHANGED << toml, path, young, nextIno, todo, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost, ending >>

EUnend(p) ==
    /\ pc[p] = "e_unend"
    \* a window that gave up its wait holds no turn to let go
    /\ ending' = IF ending = p THEN None ELSE ending
    /\ pc' = [pc EXCEPT ![p] = "exit"]
    /\ UNCHANGED << toml, path, young, holder, nextIno, todo, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost >>

\* the process ends: what it holds is let go
Exit(p) ==
    /\ pc[p] = "exit"
    /\ holder' = ReleaseAll(p)
    /\ ending' = IF ending = p THEN None ELSE ending
    /\ pc' = [pc EXCEPT ![p] = "done"]
    /\ UNCHANGED << toml, path, young, nextIno, todo, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost >>

\* killed at any step: its files stay, its locks go
Crash(p) ==
    /\ MayCrash
    /\ pc[p] \notin {"done", "idle"}
    /\ holder' = ReleaseAll(p)
    /\ pc' = [pc EXCEPT ![p] = "done"]
    /\ ended' = [ended EXCEPT ![p] = "crash"]
    /\ ending' = IF ending = p THEN None ELSE ending
    /\ UNCHANGED << toml, path, young, nextIno, todo, cur, h, winId, winIno,
                    fId, fIno, back, spawnLost >>

-----------------------------------------------------------------------------
(* Restore.others: whether another window runs. anyRunning takes each other *)
(* lock: refused, one runs; taken, with a state, it is a saved window; with *)
(* none, young, a window starting; with none, old, its files forgotten.    *)

OList(p) ==
    /\ pc[p] = "o_list"
    /\ todo' = [todo EXCEPT ![p] = Listed(LAMBDA i : path[i] # 0 /\ i # winId[p])]
    /\ pc' = [pc EXCEPT ![p] = "o_open"]
    /\ UNCHANGED << toml, path, young, holder, nextIno, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost, ending >>

OOpen(p) ==
    /\ pc[p] = "o_open"
    /\ IF todo[p] = << >>
       THEN \* none runs: this is the last window, saved once more and kept
            /\ toml' = [toml EXCEPT ![winId[p]] = TRUE]
            /\ pc' = [pc EXCEPT ![p] = Ended]
            /\ UNCHANGED << todo, cur, h, path, young, nextIno >>
       ELSE /\ cur' = [cur EXCEPT ![p] = Head(todo[p])]
            /\ todo' = [todo EXCEPT ![p] = Tail(todo[p])]
            /\ ProbeLock(p, Head(todo[p]), "o_lock", "o_open")
            /\ UNCHANGED toml
    /\ UNCHANGED << holder, winId, winIno, fId, fIno, back, ended, spawnLost, ending >>

OLock(p) ==
    /\ pc[p] = "o_lock"
    /\ IF holder[h[p]] = None
       THEN /\ holder' = [holder EXCEPT ![h[p]] = p]
            /\ pc' = [pc EXCEPT ![p] = "o_look"]
            /\ UNCHANGED << fId, fIno, back >>
       ELSE \* refused: another window runs, so this one is forgotten
            /\ CallForget(p, winId[p], winIno[p], Ended)
            /\ UNCHANGED holder
    /\ UNCHANGED << toml, path, young, nextIno, todo, cur, h, winId, winIno,
                    ended, spawnLost, ending >>

\* File.exists on the state, File.metadata on the lock's path (gone answers
\* now, so young)
OLook(p) ==
    /\ pc[p] = "o_look"
    /\ LET i == cur[p]
           kept == toml[i]
           isYoung == path[i] = 0 \/ young[path[i]]
       IN IF kept
          THEN /\ holder' = Release(h[p])
               /\ pc' = [pc EXCEPT ![p] = "o_open"]
               /\ UNCHANGED << fId, fIno, back >>
          ELSE IF isYoung /\ ~Fixed
          THEN \* a window starting: one runs, so this one is forgotten
               /\ holder' = Release(h[p])
               /\ CallForget(p, winId[p], winIno[p], Ended)
          ELSE /\ CallForget(p, i, h[p], "o_open")
               /\ UNCHANGED holder
    /\ UNCHANGED << toml, path, young, nextIno, todo, cur, h, winId, winIno,
                    ended, spawnLost, ending >>

-----------------------------------------------------------------------------
(* Restore.forget: the state removed, the lock closed, the lock file       *)
(* removed: whatever inode is at the path by then.                         *)

FToml(p) ==
    /\ pc[p] = "f_toml"
    /\ toml' = [toml EXCEPT ![fId[p]] = FALSE]
    /\ pc' = [pc EXCEPT ![p] = "f_close"]
    /\ UNCHANGED << path, young, holder, nextIno, todo, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost, ending >>

FClose(p) ==
    /\ pc[p] = "f_close"
    /\ holder' = IF holder[fIno[p]] = p THEN Release(fIno[p]) ELSE holder
    /\ pc' = [pc EXCEPT ![p] = "f_unlink"]
    /\ UNCHANGED << toml, path, young, nextIno, todo, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost, ending >>

FUnlink(p) ==
    /\ pc[p] = "f_unlink"
    /\ path' = [path EXCEPT ![fId[p]] = 0]
    /\ pc' = [pc EXCEPT ![p] = back[p]]
    \* a window that forgot its own files has none from now
    /\ IF fId[p] = winId[p]
       THEN /\ winId' = [winId EXCEPT ![p] = None]
            /\ winIno' = [winIno EXCEPT ![p] = 0]
       ELSE UNCHANGED << winId, winIno >>
    /\ UNCHANGED << toml, young, holder, nextIno, todo, cur, h,
                    fId, fIno, back, ended, spawnLost, ending >>

-----------------------------------------------------------------------------
(* Restore.claim, from Start: a plain start, or `puritty restore`. The     *)
(* first saved window whose lock can be taken is claimed; one whose state  *)
(* cannot be read is forgotten. A plain start that claims none makes a     *)
(* fresh window; `puritty restore` that claims none ends.                  *)

CList(p) ==
    /\ pc[p] = "c_list"
    /\ todo' = [todo EXCEPT ![p] = Listed(LAMBDA i : toml[i])]
    /\ pc' = [pc EXCEPT ![p] = "c_open"]
    /\ UNCHANGED << toml, path, young, holder, nextIno, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost, ending >>

COpen(p) ==
    /\ pc[p] = "c_open"
    /\ IF todo[p] = << >>
       THEN /\ pc' = [pc EXCEPT ![p] = IF Role[p] = "start" THEN "n_open" ELSE "done"]
            /\ UNCHANGED << todo, cur, h, path, young, nextIno >>
       ELSE /\ cur' = [cur EXCEPT ![p] = Head(todo[p])]
            /\ todo' = [todo EXCEPT ![p] = Tail(todo[p])]
            /\ OpenLock(p, Head(todo[p]), "c_lock")
    /\ UNCHANGED << toml, holder, winId, winIno, fId, fIno, back, ended, spawnLost, ending >>

CLock(p) ==
    /\ pc[p] = "c_lock"
    /\ IF holder[h[p]] = None
       THEN /\ holder' = [holder EXCEPT ![h[p]] = p]
            /\ pc' = [pc EXCEPT ![p] = "c_read"]
       ELSE /\ pc' = [pc EXCEPT ![p] = "c_open"]
            /\ UNCHANGED holder
    /\ UNCHANGED << toml, path, young, nextIno, todo, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost, ending >>

CRead(p) ==
    /\ pc[p] = "c_read"
    /\ IF toml[cur[p]]
       THEN \* claimed: this process is that window now, and asks whether
            \* another waits (Main: Restore.waiting, then spawnSelf restore)
            /\ winId' = [winId EXCEPT ![p] = cur[p]]
            /\ winIno' = [winIno EXCEPT ![p] = h[p]]
            /\ pc' = [pc EXCEPT ![p] = "g_list"]
            /\ UNCHANGED << fId, fIno, back >>
       ELSE /\ CallForget(p, cur[p], h[p], "c_open")
            /\ UNCHANGED << winId, winIno >>
    /\ UNCHANGED << toml, path, young, holder, nextIno, todo, cur, h, ended, spawnLost, ending >>

\* Restore.fresh: a random id, its lock file made and locked
NOpen(p) ==
    /\ pc[p] = "n_open"
    /\ \E i \in Ids :
        \* 8 random bytes: an id no process has met, here or in a listing
        \* (a collision, which MB11's five tries are for, is left out)
        /\ path[i] = 0 /\ ~toml[i] /\ i \notin Dead
        /\ \A q \in Procs : i \notin {winId[q], cur[q], fId[q]}
        /\ cur' = [cur EXCEPT ![p] = i]
        /\ IF Fixed
           THEN \* i.lock.new: made, not at the path others list
                /\ nextIno <= MaxInode
                /\ h' = [h EXCEPT ![p] = nextIno]
                /\ nextIno' = nextIno + 1
                /\ pc' = [pc EXCEPT ![p] = "n_lock"]
                /\ UNCHANGED << path, young >>
           ELSE OpenLock(p, i, "n_lock")
    /\ UNCHANGED << toml, holder, todo, winId, winIno, fId, fIno, back, ended, spawnLost, ending >>

NLock(p) ==
    /\ pc[p] = "n_lock"
    /\ IF holder[h[p]] = None
       THEN /\ holder' = [holder EXCEPT ![h[p]] = p]
            /\ winId' = [winId EXCEPT ![p] = cur[p]]
            /\ winIno' = [winIno EXCEPT ![p] = h[p]]
            /\ pc' = [pc EXCEPT ![p] = IF Fixed THEN "n_move" ELSE "run"]
       ELSE \* another id is tried
            /\ pc' = [pc EXCEPT ![p] = "n_open"]
            /\ UNCHANGED << holder, winId, winIno >>
    /\ UNCHANGED << toml, path, young, nextIno, todo, cur, h, fId, fIno, back,
                    ended, spawnLost, ending >>

\* Fixed: i.lock.new moved to i.lock, locked
NMove(p) ==
    /\ pc[p] = "n_move"
    /\ path' = [path EXCEPT ![cur[p]] = h[p]]
    /\ pc' = [pc EXCEPT ![p] = "run"]
    /\ UNCHANGED << toml, young, holder, nextIno, todo, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost, ending >>

-----------------------------------------------------------------------------
(* Restore.waiting, in a window just restored: a saved window whose lock   *)
(* can be taken, the lock let go at once; if one, `puritty restore` is     *)
(* started, which claims the next.                                         *)

GList(p) ==
    /\ pc[p] = "g_list"
    /\ todo' = [todo EXCEPT ![p] = Listed(LAMBDA i : toml[i])]
    /\ pc' = [pc EXCEPT ![p] = "g_open"]
    /\ UNCHANGED << toml, path, young, holder, nextIno, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost, ending >>

GOpen(p) ==
    /\ pc[p] = "g_open"
    /\ IF todo[p] = << >>
       THEN /\ pc' = [pc EXCEPT ![p] = "run"]
            /\ UNCHANGED << todo, cur, h, path, young, nextIno >>
       ELSE /\ cur' = [cur EXCEPT ![p] = Head(todo[p])]
            /\ todo' = [todo EXCEPT ![p] = Tail(todo[p])]
            /\ ProbeLock(p, Head(todo[p]), "g_lock", "g_open")
    /\ UNCHANGED << toml, holder, winId, winIno, fId, fIno, back, ended, spawnLost, ending >>

GLock(p) ==
    /\ pc[p] = "g_lock"
    /\ IF holder[h[p]] = None
       THEN \* one waits: taken, then let go in a step of its own, as
            \* Restore.waiting closes the handle it took it by
            /\ holder' = [holder EXCEPT ![h[p]] = p]
            /\ pc' = [pc EXCEPT ![p] = "g_let"]
       ELSE /\ pc' = [pc EXCEPT ![p] = "g_open"]
            /\ UNCHANGED holder
    /\ UNCHANGED << toml, path, young, nextIno, todo, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost, ending >>

\* the lock let go, and `puritty restore` started in an idle process
GLet(p) ==
    /\ pc[p] = "g_let"
    /\ holder' = Release(h[p])
    /\ IF \E q \in Procs : pc[q] = "idle"
       THEN LET q == CHOOSE q \in Procs : pc[q] = "idle"
            IN /\ pc' = [pc EXCEPT ![p] = "run", ![q] = "c_list"]
               /\ UNCHANGED spawnLost
       ELSE /\ pc' = [pc EXCEPT ![p] = "run"]
            /\ spawnLost' = TRUE
    /\ UNCHANGED << toml, path, young, nextIno, todo, cur, h, winId, winIno,
                    fId, fIno, back, ended, ending >>

-----------------------------------------------------------------------------
(* Time passes: a lock file is ten seconds old *)

Age ==
    /\ \E n \in Inodes :
        /\ young[n]
        /\ young' = [young EXCEPT ![n] = FALSE]
    /\ UNCHANGED << toml, path, holder, nextIno, pc, todo, cur, h, winId, winIno,
                    fId, fIno, back, ended, spawnLost, ending >>

-----------------------------------------------------------------------------

Step(p) ==
    \/ Save(p) \/ End(p) \/ EndTake(p) \/ ERelease(p) \/ EUnend(p) \/ Exit(p) \/ NMove(p)
    \/ OList(p) \/ OOpen(p) \/ OLock(p) \/ OLook(p)
    \/ FToml(p) \/ FClose(p) \/ FUnlink(p)
    \/ CList(p) \/ COpen(p) \/ CLock(p) \/ CRead(p) \/ NOpen(p) \/ NLock(p)
    \/ GList(p) \/ GOpen(p) \/ GLock(p) \/ GLet(p)

\* every step but a give-up leaves gaveUp as it was
Next ==
    \/ (((\E p \in Procs : Step(p) \/ Crash(p)) \/ Age) /\ UNCHANGED gaveUp)
    \/ \E p \in Procs : EGiveUp(p)

\* every process keeps taking its steps (a running window may stay running)
Fairness ==
    /\ \A p \in Procs :
        WF_vars(UNCHANGED gaveUp /\ (EndTake(p) \/ ERelease(p) \/ EUnend(p) \/ NMove(p) \/ Exit(p) \/ OList(p) \/ OOpen(p) \/ OLock(p) \/ OLook(p)
                \/ FToml(p) \/ FClose(p) \/ FUnlink(p)
                \/ CList(p) \/ COpen(p) \/ CLock(p) \/ CRead(p) \/ NOpen(p) \/ NLock(p)
                \/ GList(p) \/ GOpen(p) \/ GLock(p) \/ GLet(p)))
    /\ WF_vars(Age /\ UNCHANGED gaveUp)

Spec == Init /\ [][Next]_vars /\ Fairness

-----------------------------------------------------------------------------
(* What should hold *)

\* the processes still doing something are only running windows
Settled == \A p \in Procs : pc[p] \in {"run", "done", "idle"}

\* a window that may still write its state: not one past its last save, whose
\* lock is let go (Fixed) or about to be with the process (as built)
Owns(p) == Active(p) /\ pc[p] \notin {"e_unend", "exit"}

\* never two windows of one id: the lock is what promises it
OneWindowEach ==
    \A p, q \in Procs :
        p # q /\ Owns(p) /\ Owns(q) /\ winId[p] # None => winId[p] # winId[q]

\* a running window holds the lock at its own lock file's path
HoldsItsLock ==
    \A p \in Procs : Live(p) /\ winId[p] # None =>
        /\ path[winId[p]] = winIno[p]
        /\ holder[winIno[p]] = p

\* a saved state is removed only by its own window (never one whose
\* window is gone and waits to be restored)
OnlyOwnerForgets ==
    [][\A i \in Ids : toml[i] /\ ~toml'[i] => \E p \in Procs : Active(p) /\ winId[p] = i]_vars

\* once everything settles, every saved state whose window is gone has
\* been restored: none is left waiting for the next start
AllRestored ==
    Settled => \A i \in Ids : toml[i] => \E p \in Procs : Live(p) /\ winId[p] = i

\* the same as a temporal property: it holds from some point on, for good
EventuallyAllRestored == <>[](Settled /\ AllRestored)

\* closing the last window is quitting, and keeps it: when every window has
\* ended by its button and none was killed, a state is kept
LastCloseKeeps ==
    (Settled /\ \A p \in Procs : Role[p] = "window" => ended[p] = "button")
        => \E i \in Ids : toml[i]

\* and only that one: windows closed one after another come back as the last,
\* unless one gave up its wait for the turn, which may keep one too many
\* (RV7: never none)
AtMostOneKept ==
    (Settled /\ \A p \in Procs : Role[p] = "window" => ended[p] = "button" /\ ~gaveUp[p])
        => \A i, j \in Ids : toml[i] /\ toml[j] => i = j

\* no lock file is left behind with no state and no window
NoStrayLock ==
    Settled => \A i \in Ids : path[i] # 0 =>
        toml[i] \/ \E p \in Procs : Live(p) /\ winId[p] = i

NoSpawnLost == ~spawnLost

=============================================================================

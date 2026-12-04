------------------------------ MODULE ConfigFile ------------------------------
(***************************************************************************)
(* config.toml between processes (docs/settings.md ST3, ST6;               *)
(* app/src/SettingsFile.geng, SettingsSource.geng, Main.noticed and        *)
(* reloadIfDue). docs/tla.md TL8 says what is checked and what was found.  *)
(*                                                                         *)
(* Writers are puritty processes changing a key each (the settings window, *)
(* a terminal keeping bookmarks or `[tmux] start`): config.toml.lock taken *)
(* (it is never removed), the file read, the key set, the result written   *)
(* beside and moved over the file. An editor is the user's, which takes no *)
(* lock: it loads the file and later saves what it loaded with its own     *)
(* edit, by a rename or in place (truncated, then written). Readers are    *)
(* terminals: the file read at start, the directory watched after, and a   *)
(* change seen has the file read again later (the 50 ms delay is any time  *)
(* later here).                                                            *)
(*                                                                         *)
(* The file's content is the set of edits in it, and a version that each  *)
(* write moves on.                                                         *)
(***************************************************************************)
EXTENDS Integers, FiniteSets

CONSTANTS
    Writers,       \* puritty processes changing one key each
    Readers,       \* terminals following the file
    Editor,        \* whether the user edits the file by hand too
    InPlace,       \* the editor saves in place (truncate, then write), else by a rename
    MayGiveUp,     \* a writer may give up waiting for the lock (two seconds)
    MayCrash,      \* a writer may be killed at any step
    Fixed          \* FALSE: as built; TRUE: with TL9's change

None == "none"
Ed == "editor"

VARIABLES
    file,      \* [ver, edits, whole]: whole is FALSE while an in-place save is half done
    lock,      \* who holds config.toml.lock
    applied,   \* every edit that was ever in the file (history, for the check)
    wpc,       \* Writers -> "lock", "read", "move", "done", "failed", "killed"
    wbuf,      \* Writers -> the edits read
    epc,       \* the editor: "open", "save", "half", "done"
    ebuf,      \* the edits the editor loaded
    rpc,       \* Readers -> "start", "gap", "run"
    seen,      \* Readers -> the version applied, -1 none
    watching,  \* Readers -> BOOLEAN
    pending    \* Readers -> BOOLEAN: a change seen, a read to come

vars == << file, lock, applied, wpc, wbuf, epc, ebuf, rpc, seen, watching, pending >>

\* a change in the directory: every reader watching it has a read to come
Notify == [r \in Readers |-> pending[r] \/ watching[r]]

Init ==
    /\ file = [ver |-> 0, edits |-> {}, whole |-> TRUE]
    /\ lock = None
    /\ applied = {}
    /\ wpc = [w \in Writers |-> "lock"]
    /\ wbuf = [w \in Writers |-> {}]
    /\ epc = IF Editor THEN "open" ELSE "done"
    /\ ebuf = {}
    /\ rpc = [r \in Readers |-> "start"]
    /\ seen = [r \in Readers |-> -1]
    /\ watching = [r \in Readers |-> FALSE]
    /\ pending = [r \in Readers |-> FALSE]

-----------------------------------------------------------------------------
(* A puritty writer: SettingsFile.change *)

\* locked: lockWithin's tries, or given up, which is said ("is being written
\* by another program; nothing is written")
WLock(w) ==
    /\ wpc[w] = "lock"
    /\ \/ /\ lock = None
          /\ lock' = w
          /\ wpc' = [wpc EXCEPT ![w] = "read"]
       \/ /\ MayGiveUp /\ lock # None
          /\ wpc' = [wpc EXCEPT ![w] = "failed"]
          /\ UNCHANGED lock
    /\ UNCHANGED << file, applied, wbuf, epc, ebuf, rpc, seen, watching, pending >>

\* changeAt: the file read; one that is not TOML is not written, and said
WRead(w) ==
    /\ wpc[w] = "read"
    /\ IF file.whole
       THEN /\ wbuf' = [wbuf EXCEPT ![w] = file.edits]
            /\ wpc' = [wpc EXCEPT ![w] = "move"]
            /\ UNCHANGED lock
       ELSE /\ wpc' = [wpc EXCEPT ![w] = "failed"]
            /\ lock' = None
            /\ UNCHANGED wbuf
    /\ UNCHANGED << file, applied, epc, ebuf, rpc, seen, watching, pending >>

\* the edit written to config.toml.new-PID and moved over the file, then
\* the lock closed
WMove(w) ==
    /\ wpc[w] = "move"
    /\ file' = [ver |-> file.ver + 1, edits |-> wbuf[w] \cup {w}, whole |-> TRUE]
    /\ applied' = applied \cup {w}
    /\ pending' = Notify
    /\ lock' = None
    /\ wpc' = [wpc EXCEPT ![w] = "done"]
    /\ UNCHANGED << wbuf, epc, ebuf, rpc, seen, watching >>

\* killed at any step: the lock let go with the process, the file as it was
\* (a move is whole or not at all)
WKill(w) ==
    /\ MayCrash
    /\ wpc[w] \in {"lock", "read", "move"}
    /\ lock' = IF lock = w THEN None ELSE lock
    /\ wpc' = [wpc EXCEPT ![w] = "killed"]
    /\ UNCHANGED << file, applied, wbuf, epc, ebuf, rpc, seen, watching, pending >>

-----------------------------------------------------------------------------
(* The user's editor: no lock *)

EOpen ==
    /\ epc = "open"
    /\ file.whole
    /\ ebuf' = file.edits
    /\ epc' = "save"
    /\ UNCHANGED << file, lock, applied, wpc, wbuf, rpc, seen, watching, pending >>

ESave ==
    /\ epc = "save"
    /\ IF InPlace
       THEN \* truncated and partly written: a reader now finds no TOML
            /\ file' = [ver |-> file.ver + 1, edits |-> {}, whole |-> FALSE]
            /\ epc' = "half"
            /\ UNCHANGED applied
       ELSE /\ file' = [ver |-> file.ver + 1, edits |-> ebuf \cup {Ed}, whole |-> TRUE]
            /\ applied' = applied \cup {Ed}
            /\ epc' = "done"
    /\ pending' = Notify
    /\ UNCHANGED << lock, wpc, wbuf, ebuf, rpc, seen, watching >>

EFinish ==
    /\ epc = "half"
    /\ file' = [ver |-> file.ver + 1, edits |-> ebuf \cup {Ed}, whole |-> TRUE]
    /\ applied' = applied \cup {Ed}
    /\ epc' = "done"
    /\ pending' = Notify
    /\ UNCHANGED << lock, wpc, wbuf, ebuf, rpc, seen, watching >>

-----------------------------------------------------------------------------
(* A terminal: read at start (Start.readSettings), watched later           *)
(* (watchSettings), and read again a while after each change seen          *)
(* (Main.noticed, reloadIfDue); a file that does not decode changes        *)
(* nothing                                                                 *)

RStart(r) ==
    /\ rpc[r] = "start"
    /\ seen' = [seen EXCEPT ![r] = IF file.whole THEN file.ver ELSE -1]
    /\ rpc' = [rpc EXCEPT ![r] = "gap"]
    /\ UNCHANGED << file, lock, applied, wpc, wbuf, epc, ebuf, watching, pending >>

\* the watch begun: as built nothing is waiting to be read (`at = -1`);
\* Fixed, one read is
RWatch(r) ==
    /\ rpc[r] = "gap"
    /\ watching' = [watching EXCEPT ![r] = TRUE]
    /\ pending' = [pending EXCEPT ![r] = Fixed]
    /\ rpc' = [rpc EXCEPT ![r] = "run"]
    /\ UNCHANGED << file, lock, applied, wpc, wbuf, epc, ebuf, seen >>

RReload(r) ==
    /\ rpc[r] = "run"
    /\ pending[r]
    /\ pending' = [pending EXCEPT ![r] = FALSE]
    /\ seen' = [seen EXCEPT ![r] = IF file.whole THEN file.ver ELSE seen[r]]
    /\ UNCHANGED << file, lock, applied, wpc, wbuf, epc, ebuf, rpc, watching >>

-----------------------------------------------------------------------------

Next ==
    \/ \E w \in Writers : WLock(w) \/ WRead(w) \/ WMove(w) \/ WKill(w)
    \/ EOpen \/ ESave \/ EFinish
    \/ \E r \in Readers : RStart(r) \/ RWatch(r) \/ RReload(r)

Spec == Init /\ [][Next]_vars

-----------------------------------------------------------------------------
(* What should hold *)

Settled ==
    /\ \A w \in Writers : wpc[w] \in {"done", "failed", "killed"}
    /\ epc = "done"
    /\ \A r \in Readers : rpc[r] = "run" /\ ~pending[r]

\* no edit made is lost from the file: once in it, a whole file keeps it
NoLostEdit == file.whole => applied \subseteq file.edits

\* every terminal ends with the file as it is
ReadersCatchUp == Settled => \A r \in Readers : seen[r] = file.ver

\* one writer at a time between reading and moving
OneWriter == \A w, v \in Writers : w # v => ~(wpc[w] \in {"read", "move"} /\ wpc[v] \in {"read", "move"})

=============================================================================

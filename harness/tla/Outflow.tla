------------------------------- MODULE Outflow -------------------------------
(***************************************************************************)
(* The session's output, from the server to the window (docs/ssh-client.md *)
(* SC35, SC49, SC51, SC52; packages/ssh/src/Ssh/Session.geng tell,         *)
(* release, flushHeld, loopAt; app/src/Backend.geng's read;                *)
(* app/src/Main.geng's race and feed). docs/tla.md TL17 says what is      *)
(* checked and what was found.                                             *)
(*                                                                         *)
(* The server sends packets 1..N, each one unit of our window, while it   *)
(* has window. The link carries them in order, and may be reset, which    *)
(* drops what is on it. The session reads them one at a time and tells    *)
(* the window: each as a notice of its own (as built before SC51), or     *)
(* held while the window has not taken all it was told, then as one       *)
(* notice of at most Chunk packets (SC51). The window's loop takes one    *)
(* notice a turn, shows it, and says Taken, which gives the server its    *)
(* window back. Packet Reply is tmux's answer to a click: what matters    *)
(* about it is how many of the window's turns it waits once it is inside  *)
(* puritty.                                                                *)
(***************************************************************************)
EXTENDS Integers, Sequences

CONSTANTS
    N,         \* packets the server sends
    W,         \* our window, in packets (SC35)
    Chunk,     \* the most packets one notice carries once grouped (outputChunk)
    Reply,     \* the packet that answers the click
    MaxTurns,  \* the window's turns the reply may wait inside puritty
    MayFail,   \* the link may be reset
    Era,       \* what "built" is: "now" (0.5.0), "sc49" (before SC49), "sc52" (SC51 alone)
    Fixed      \* FALSE: Era's code; TRUE: as the code is now

\* the read before SC49 said Taken itself, a second task the loop's race
\* could kill once the read had taken its notice
OldRead == ~Fixed /\ Era = "sc49"
\* SC51: output held while the window has not taken all it was told
Grouped == Fixed \/ Era = "sc52"
\* SC52: a failed read flushes what is held
FlushOnFail == Fixed

Out(d) == [k |-> "out", d |-> d]
End == [k |-> "end", d |-> << >>]
NoNotice == [k |-> "none", d |-> << >>]

VARIABLES
    sent,         \* packets the server has sent
    credit,       \* the server's window left
    net,          \* packets on the link, in order
    linkUp,       \* FALSE once the link is reset
    received,     \* packets the session has read (1..received)
    held,         \* the session's held packets (SC51)
    outstanding,  \* packets told the window and not yet Taken
    inq,          \* the window's Taken, on their way to the session
    sdone,        \* the session has told the window its end
    q,            \* the notices, on their way to the window
    reading,      \* the old read's notice, taken and not yet given back
    shown,        \* what the window has fed, in order
    wend,         \* the window has read the end
    waited        \* the window's turns while the reply was inside puritty

vars == << sent, credit, net, linkUp, received, held, outstanding, inq, sdone, q, reading, shown, wend, waited >>

RECURSIVE Units(_)
Units(s) == IF s = << >> THEN 0 ELSE Len(Head(s).d) + Units(Tail(s))

Min(a, b) == IF a < b THEN a ELSE b

\* the reply read by the session and not yet shown
Inside == received >= Reply /\ Len(shown) < Reply

Init ==
    /\ sent = 0
    /\ credit = W
    /\ net = << >>
    /\ linkUp = TRUE
    /\ received = 0
    /\ held = << >>
    /\ outstanding = 0
    /\ inq = << >>
    /\ sdone = FALSE
    /\ q = << >>
    /\ reading = NoNotice
    /\ shown = << >>
    /\ wend = FALSE
    /\ waited = 0

-----------------------------------------------------------------------------
(* The server and the link *)

Send ==
    /\ linkUp /\ sent < N /\ credit > 0
    /\ net' = Append(net, sent + 1)
    /\ sent' = sent + 1
    /\ credit' = credit - 1
    /\ UNCHANGED << linkUp, received, held, outstanding, inq, sdone, q, reading, shown, wend, waited >>

\* a reset: what is on the link is gone
Fail ==
    /\ MayFail /\ linkUp /\ ~sdone
    /\ linkUp' = FALSE
    /\ net' = << >>
    /\ UNCHANGED << sent, credit, received, held, outstanding, inq, sdone, q, reading, shown, wend, waited >>

-----------------------------------------------------------------------------
(* The session: Session.tell, release, flushHeld, onInput's Taken *)

\* release: the held packets' first Chunk told, if the window has taken
\* all it was told
Release(h, o, qq) ==
    IF Grouped /\ o = 0 /\ h # << >>
    THEN LET k == Min(Len(h), Chunk)
         IN [held |-> SubSeq(h, k + 1, Len(h)), q |-> Append(qq, Out(SubSeq(h, 1, k))), out |-> k]
    ELSE [held |-> h, q |-> qq, out |-> o]

Flush(qq) == IF held # << >> THEN Append(qq, Out(held)) ELSE qq

SRead ==
    /\ linkUp /\ net # << >> /\ ~sdone
    /\ IF Grouped
       THEN LET r == Release(Append(held, Head(net)), outstanding, q)
            IN /\ held' = r.held
               /\ q' = r.q
               /\ outstanding' = r.out
       ELSE /\ q' = Append(q, Out(<< Head(net) >>))
            /\ UNCHANGED << held, outstanding >>
    /\ net' = Tail(net)
    /\ received' = received + 1
    /\ UNCHANGED << sent, credit, linkUp, inq, sdone, reading, shown, wend, waited >>

\* Taken: the server's window given back (SC35, here at once), and what is
\* held released
STaken ==
    /\ inq # << >> /\ ~sdone
    /\ LET n == Head(inq)
           o == IF outstanding > n THEN outstanding - n ELSE 0
           r == Release(held, o, q)
       IN /\ credit' = credit + n
          /\ held' = r.held
          /\ q' = r.q
          /\ outstanding' = r.out
    /\ inq' = Tail(inq)
    /\ UNCHANGED << sent, net, linkUp, received, sdone, reading, shown, wend, waited >>

\* the program done and every packet read: its exit, which has the held
\* output before it, then the end (through's flushHeld)
SEnd ==
    /\ linkUp /\ ~sdone /\ sent = N /\ net = << >>
    /\ q' = Append(Flush(q), End)
    /\ held' = << >>
    /\ sdone' = TRUE
    /\ UNCHANGED << sent, credit, net, linkUp, received, outstanding, inq, reading, shown, wend, waited >>

\* the read fails: LinkFailed flushes (SC52), or the state goes with the error
SFail ==
    /\ ~linkUp /\ ~sdone
    /\ q' = Append(IF FlushOnFail THEN Flush(q) ELSE q, End)
    /\ held' = << >>
    /\ sdone' = TRUE
    /\ UNCHANGED << sent, credit, net, linkUp, received, outstanding, inq, reading, shown, wend, waited >>

-----------------------------------------------------------------------------
(* The window: Main's race, Backend's read, Main.feed *)

\* a notice fed: shown, and Taken said for it; the end read
Feed(n) ==
    IF n.k = "out"
    THEN /\ shown' = shown \o n.d
         /\ inq' = Append(inq, Len(n.d))
         /\ UNCHANGED wend
    ELSE /\ wend' = TRUE
         /\ UNCHANGED << shown, inq >>

Turned == waited' = IF Inside THEN waited + 1 ELSE waited

\* a turn's read, as now: the reader's answer and nothing after it (SC49)
WTurn ==
    /\ ~OldRead /\ q # << >> /\ ~wend
    /\ q' = Tail(q)
    /\ Feed(Head(q))
    /\ Turned
    /\ UNCHANGED << sent, credit, net, linkUp, received, held, outstanding, sdone, reading >>

\* the read before SC49: the notice taken, then Taken said as a second task
WTake ==
    /\ OldRead /\ q # << >> /\ reading = NoNotice /\ ~wend
    /\ reading' = Head(q)
    /\ q' = Tail(q)
    /\ Turned
    /\ UNCHANGED << sent, credit, net, linkUp, received, held, outstanding, inq, sdone, shown, wend >>

WFinish ==
    /\ reading # NoNotice
    /\ Feed(reading)
    /\ reading' = NoNotice
    /\ UNCHANGED << sent, credit, net, linkUp, received, held, outstanding, sdone, q, waited >>

\* a sibling settles while the old read is at work: the race kills it, and
\* the notice it took goes with it
WKilled ==
    /\ reading # NoNotice
    /\ reading' = NoNotice
    /\ UNCHANGED << sent, credit, net, linkUp, received, held, outstanding, inq, sdone, q, shown, wend, waited >>

-----------------------------------------------------------------------------

Next ==
    \/ Send \/ Fail
    \/ SRead \/ STaken \/ SEnd \/ SFail
    \/ WTurn \/ WTake \/ WFinish \/ WKilled

Spec ==
    /\ Init /\ [][Next]_vars
    /\ WF_vars(Send) /\ WF_vars(SRead) /\ WF_vars(STaken) /\ WF_vars(SEnd) /\ WF_vars(SFail)
    /\ WF_vars(WTurn) /\ WF_vars(WTake) /\ WF_vars(WFinish)

-----------------------------------------------------------------------------
(* What should hold *)

\* the window shows the packets in order, none lost before others, none twice
InOrder == shown = [i \in 1..Len(shown) |-> i]

\* once the window has read the end, it has shown every packet the
\* session read (SC52)
NoLossOnFail == wend => Len(shown) = received

\* puritty holds no more than the window lets the server send (SC35)
Bounded == Len(net) + Len(held) + Units(q) + Len(reading.d) <= W

\* the reply is shown within MaxTurns of the window's turns of its coming
\* in (SC51)
ReplyPrompt == waited <= MaxTurns

\* nothing stalls: the window reads the end
AllShown == <>wend

=============================================================================

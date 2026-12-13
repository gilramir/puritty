------------------------------ MODULE SideOutput ------------------------------
(***************************************************************************)
(* A session's channels, from the server to what reads them               *)
(* (docs/ssh-client.md SC54; packages/ssh/src/Ssh/Connection.geng         *)
(* received; packages/ssh/tests/src/SideLines.geng heard).                 *)
(* docs/tla.md TL18 says what is checked and what was found.               *)
(*                                                                         *)
(* On each channel the server starts the command, sends K data packets,   *)
(* then its EOF and its close. Its exit-status comes at any point after   *)
(* the start and before the close: RFC 4254 section 6.10 asks no more,    *)
(* and OpenSSH's sshd sends it when it reaps the command, while the       *)
(* command's last output may still be in its pipe. With ExitLate it comes *)
(* only after the EOF, as ssh-tests had taken for granted. The packets of *)
(* every channel go on one link, in order. The client may close a side    *)
(* channel, which the server hears later and answers with its close,      *)
(* sending no more data. Where it closes nothing, a packet is read as it  *)
(* is sent (Send).                                                         *)
(*                                                                         *)
(* What reads a channel says its output with its exit status: at the      *)
(* exit status, as ssh-tests did before SC54, or at the channel's end, as *)
(* it does now and as puritty's own readers (PicturePaste, ShellTransfer, *)
(* SshScreen) always have.                                                 *)
(***************************************************************************)
EXTENDS Integers, Sequences

CONSTANTS
    C,         \* channels: 0, the session's, and 1 .. C-1 beside it
    K,         \* data packets the server sends on each
    ExitLate,  \* the exit-status only after the EOF
    MayClose,  \* the client may close one side channel
    Fixed      \* FALSE: the output said at the exit status; TRUE: at the end

Channels == 0 .. C - 1

VARIABLES
    srv,     \* the server's side of each channel
    link,    \* the server's packets on their way, in order
    cli,     \* the client's side of each channel
    closes   \* how many side channels the client may still close

vars == << srv, link, cli, closes >>

Init ==
    /\ srv = [c \in Channels |-> [started |-> FALSE, sent |-> 0, exited |-> FALSE, eof |-> FALSE, closed |-> FALSE, heard |-> FALSE]]
    /\ link = << >>
    /\ cli = [c \in Channels |-> [started |-> FALSE, told |-> 0, inOrder |-> TRUE, status |-> FALSE, said |-> -1, closing |-> FALSE, ended |-> FALSE]]
    /\ closes = IF MayClose THEN 1 ELSE 0

Packet(c, kind, i) == [c |-> c, kind |-> kind, i |-> i]

\* what reads a channel, after its event from packet p
Heard(ch, p) ==
    CASE p.kind = "success" -> [ch EXCEPT !.started = TRUE]
      [] p.kind = "data" -> [ch EXCEPT !.told = @ + 1, !.inOrder = @ /\ p.i = ch.told + 1]
      [] p.kind = "exit" -> [ch EXCEPT !.status = TRUE, !.said = IF Fixed THEN @ ELSE ch.told]
      [] p.kind = "eof" -> ch
      [] p.kind = "close" -> [ch EXCEPT !.ended = TRUE, !.said = IF Fixed /\ ch.status THEN ch.told ELSE @]

\* a packet the server sends: on the link, or, where the client closes
\* nothing, read at once, since the link only keeps the order in which it
\* was sent and nothing the client does could come between
Send(p) ==
    IF MayClose
    THEN /\ link' = Append(link, p) /\ UNCHANGED cli
    ELSE /\ cli' = [cli EXCEPT ![p.c] = Heard(cli[p.c], p)] /\ UNCHANGED link

Going(c) == srv[c].started /\ ~srv[c].closed

Start(c) ==
    /\ ~srv[c].started
    /\ srv' = [srv EXCEPT ![c].started = TRUE]
    /\ Send(Packet(c, "success", 0))
    /\ UNCHANGED closes

Data(c) ==
    /\ Going(c) /\ ~srv[c].heard /\ ~srv[c].eof /\ srv[c].sent < K
    /\ srv' = [srv EXCEPT ![c].sent = @ + 1]
    /\ Send(Packet(c, "data", srv[c].sent + 1))
    /\ UNCHANGED closes

Exit(c) ==
    /\ Going(c) /\ ~srv[c].heard /\ ~srv[c].exited
    /\ ExitLate => srv[c].eof
    /\ srv' = [srv EXCEPT ![c].exited = TRUE]
    /\ Send(Packet(c, "exit", 0))
    /\ UNCHANGED closes

Eof(c) ==
    /\ Going(c) /\ ~srv[c].heard /\ ~srv[c].eof /\ srv[c].sent = K
    /\ srv' = [srv EXCEPT ![c].eof = TRUE]
    /\ Send(Packet(c, "eof", 0))
    /\ UNCHANGED closes

Close(c) ==
    /\ Going(c) /\ (srv[c].heard \/ (srv[c].eof /\ srv[c].exited))
    /\ srv' = [srv EXCEPT ![c].closed = TRUE]
    /\ Send(Packet(c, "close", 0))
    /\ UNCHANGED closes

\* the client's close reaches the server
Hear(c) ==
    /\ cli[c].closing /\ ~srv[c].heard /\ ~srv[c].closed
    /\ srv' = [srv EXCEPT ![c].heard = TRUE]
    /\ UNCHANGED << link, cli, closes >>

ClientClose(c) ==
    /\ c # 0 /\ closes > 0 /\ cli[c].started /\ ~cli[c].closing /\ ~cli[c].ended
    /\ cli' = [cli EXCEPT ![c].closing = TRUE]
    /\ closes' = closes - 1
    /\ UNCHANGED << srv, link >>

\* the client reads the link's next packet, and what reads the channel
\* hears its event
Deliver ==
    /\ link # << >>
    /\ cli' = [cli EXCEPT ![Head(link).c] = Heard(cli[Head(link).c], Head(link))]
    /\ link' = Tail(link)
    /\ UNCHANGED << srv, closes >>

Next ==
    \/ Deliver
    \/ \E c \in Channels : Start(c) \/ Data(c) \/ Exit(c) \/ Eof(c) \/ Close(c) \/ Hear(c) \/ ClientClose(c)

Spec ==
    /\ Init /\ [][Next]_vars
    /\ WF_vars(Deliver)
    /\ \A c \in Channels : WF_vars(Start(c) \/ Data(c) \/ Exit(c) \/ Eof(c) \/ Close(c) \/ Hear(c))

\* each channel's data told in the order it was sent
InOrder == \A c \in Channels : cli[c].inOrder

\* once a channel has ended, all its data was told
NoLoss == \A c \in Channels : cli[c].ended => cli[c].told = srv[c].sent

\* nothing comes on a channel after its end
EndLast == \A c \in Channels : cli[c].ended => \A j \in 1 .. Len(link) : link[j].c # c

\* the output, once said, is all the server sent on the channel
AllSaid == \A c \in Channels : cli[c].said # -1 => cli[c].said = srv[c].sent

\* every channel ends
AllEnd == <>(\A c \in Channels : cli[c].ended)
==============================================================================

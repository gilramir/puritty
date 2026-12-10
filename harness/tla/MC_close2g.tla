---- MODULE MC_close2g ----
EXTENDS Restore

CONSTANTS p1, p2, p3, p4, a, b, c, d
\* two windows, both closed by their buttons at about the same time; a window may give up its wait for the turn (TL13)
MCProcs == {p1, p2}
MCIds == {a, b}
MCOrder == << a, b >>
MCMaxInode == 4
MCRole == [p \in MCProcs |-> "window"]
MCWinOf == [p \in MCProcs |-> IF p = p1 THEN a ELSE b]
MCDead == {}
MCEnds == {"button"}
MCMayCrash == FALSE
====

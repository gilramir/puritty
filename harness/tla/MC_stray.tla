---- MODULE MC_stray ----
EXTENDS Restore
CONSTANTS p1, p2, p3, p4, a, b, c, d
\* whether a lock file is left behind with no state and no window, once
\* everything settles: two windows ending and a start, none killed
MCProcs == {p1, p2, p3}
MCIds == {a, b, c, d}
MCOrder == << a, b, c, d >>
MCMaxInode == 7
MCRole == [p \in MCProcs |-> IF p = p3 THEN "start" ELSE "window"]
MCWinOf == [p \in MCProcs |-> IF p = p1 THEN a ELSE b]
MCDead == {}
MCEnds == {"button", "lost", "lastTab"}
MCMayCrash == FALSE
====

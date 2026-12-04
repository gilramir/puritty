---- MODULE MC_crash ----
EXTENDS Restore

CONSTANTS p1, p2, p3, p4, a, b, c, d
\* any process killed at any step: two windows ending, a start
MCProcs == {p1, p2, p3}
MCIds == {a, b, c}
MCOrder == << a, b, c >>
MCMaxInode == 6
MCRole == [p \in MCProcs |-> IF p = p3 THEN "start" ELSE "window"]
MCWinOf == [p \in MCProcs |-> IF p = p1 THEN a ELSE b]
MCDead == {}
MCEnds == {"button", "lastTab"}
MCMayCrash == TRUE
====

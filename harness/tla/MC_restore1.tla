---- MODULE MC_restore1 ----
EXTENDS Restore
CONSTANTS p1, p2, p3, p4, a, b, c, d
\* three saved windows and one plain start: the rest come back only
\* through the `puritty restore` each restored window starts
MCProcs == {p1, p2, p3, p4}
MCIds == {a, b, c, d}
MCOrder == << a, b, c, d >>
MCMaxInode == 7
MCRole == [p \in MCProcs |-> IF p = p1 THEN "start" ELSE "idle"]
MCWinOf == [p \in MCProcs |-> a]
MCDead == {a, b, c}
MCEnds == {}
MCMayCrash == FALSE
====

---- MODULE MC_restore2 ----
EXTENDS Restore

CONSTANTS p1, p2, p3, p4, a, b, c, d
\* two saved windows, two plain starts at once (a login that runs puritty
\* twice), and room for the `puritty restore` each restored window starts
MCProcs == {p1, p2, p3, p4}
MCIds == {a, b, c, d}
MCOrder == << a, b, c, d >>
MCMaxInode == 7
MCRole == [p \in MCProcs |-> IF p \in {p1, p2} THEN "start" ELSE "idle"]
MCWinOf == [p \in MCProcs |-> a]
MCDead == {a, b}
MCEnds == {}
MCMayCrash == FALSE
====

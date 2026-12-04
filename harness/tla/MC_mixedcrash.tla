---- MODULE MC_mixedcrash ----
EXTENDS Restore
CONSTANTS p1, p2, p3, p4, a, b, c, d
\* the mixed scenario with any process killed at any step
MCProcs == {p1, p2, p3}
MCIds == {a, b, c, d}
MCOrder == << a, b, c, d >>
MCMaxInode == 7
MCRole == [p \in MCProcs |-> CASE p = p1 -> "window" [] p = p2 -> "start" [] OTHER -> "idle"]
MCWinOf == [p \in MCProcs |-> a]
MCDead == {b}
MCEnds == {"button", "lost", "lastTab"}
MCMayCrash == TRUE
====

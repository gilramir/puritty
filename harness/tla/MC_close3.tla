---- MODULE MC_close3 ----
EXTENDS Restore
CONSTANTS p1, p2, p3, p4, a, b, c, d
\* three windows closed by their buttons or by their last tabs, in any
\* overlap
MCProcs == {p1, p2, p3}
MCIds == {a, b, c}
MCOrder == << a, b, c >>
MCMaxInode == 5
MCRole == [p \in MCProcs |-> "window"]
MCWinOf == [p \in MCProcs |-> CASE p = p1 -> a [] p = p2 -> b [] OTHER -> c]
MCDead == {}
MCEnds == {"button", "lastTab"}
MCMayCrash == FALSE
====

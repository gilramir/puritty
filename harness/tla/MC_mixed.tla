---- MODULE MC_mixed ----
EXTENDS Restore

CONSTANTS p1, p2, p3, p4, a, b, c, d
\* a window ending any way while a plain puritty starts; a saved window
\* waits; spare processes for `puritty restore`
MCProcs == {p1, p2, p3}
MCIds == {a, b, c, d}
MCOrder == << a, b, c, d >>
MCMaxInode == 7
MCRole == [p \in MCProcs |-> CASE p = p1 -> "window" [] p = p2 -> "start" [] OTHER -> "idle"]
MCWinOf == [p \in MCProcs |-> a]
MCDead == {b}
MCEnds == {"button", "lost", "lastTab"}
MCMayCrash == FALSE
====

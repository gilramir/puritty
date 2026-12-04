---- MODULE MC_cfgrename ----
EXTENDS ConfigFile
CONSTANTS w1, w2, w3, r1, r2
\* two puritty writers and the user saving in an editor by a rename
MCWriters == {w1, w2}
MCReaders == {r1}
====

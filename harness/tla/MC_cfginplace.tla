---- MODULE MC_cfginplace ----
EXTENDS ConfigFile
CONSTANTS w1, w2, w3, r1, r2
\* a puritty writer and the user saving in place: truncated, then written
MCWriters == {w1}
MCReaders == {r1, r2}
====

---- MODULE MC_cfgwriters ----
EXTENDS ConfigFile
CONSTANTS w1, w2, w3, r1, r2
\* three puritty writers at once, any of them giving up or killed, and two
\* terminals starting as they write
MCWriters == {w1, w2, w3}
MCReaders == {r1, r2}
====

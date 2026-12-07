# Negative control for U-35 (2026-12-05)

exit_arrival probe run with Scripts/Runtime/dynamic_exit.gd temporarily restored to HEAD (before the arrival
guard), then the fixed file restored (byte-identical, checked with cmp). EA01-EA03 FAIL: the player bounces
back on every arrival. Zero upstream calls (replay of the archived real opening response).

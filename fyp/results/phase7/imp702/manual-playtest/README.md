# IMP-702 manual playtest sessions

Each launch of `fyp/tests/imp702/start_playtest.zsh MODE` creates `<mode>-<UTC time>/` here
(see `fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md`). Record results in the guide's
checklist (MP-01..MP-12) only after a researcher has played the session.

Status (2026-12-05): the researcher played `b1-20261205T063251Z` (keyboard, cleared) and
`r5-corrected-20261205T063533Z` / `r5-corrected-20261205T063907Z`; r5-archived was not played.
The session directories are kept as written by the launcher. `analysis/` holds the read-only
evidence analysis (`fyp/tests/imp702/analyse_manual_playtest.py`) and copies, with SHA-256, of
the IMP-701 demo interaction logs that Godot wrote to `user://`. MP results: 8 PARTIAL,
4 NOT EXECUTED (Gate G status was NOT EXECUTED).

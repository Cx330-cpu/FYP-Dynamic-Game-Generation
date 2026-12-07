# IMP-702 Supervisor demonstration evidence

Status: **material prepared; no demonstration has been recorded or presented yet.**

- Talk and demo script (English): `fyp/docs/phase7/IMP-702_Supervisor_Demonstration.md`
- Launch commands, verified headless with `--check` (backend health, import, smoke start, zero upstream calls):
  - `fyp/tests/imp702/start_playtest.zsh b1`
  - `fyp/tests/imp702/start_playtest.zsh r5-archived`
  - `fyp/tests/imp702/start_playtest.zsh r5-corrected`
- Automated evidence behind each demo step: `../runtime-tests/summary.json`
  - Steps 1–2: `initial-world/`
  - Steps 3–8: `human-control-full-adventure/` and `dynamic-regions/region_topology.json`
  - Step 9: `human-control-legacy/`
  - Victory and forged-progress controls: `orb-objective/`

A recording made from these commands writes its own run directory under `../manual-playtest/<mode>-<UTC>/`. Record the recording file name next to that directory, then fill in the MP checklist in the playtest guide. Until then, the manual items stay NOT EXECUTED.

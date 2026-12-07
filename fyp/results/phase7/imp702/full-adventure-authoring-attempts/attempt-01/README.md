# B1 fixture authoring attempt 01 (superseded)

First Godot run of the human-authored B1 fixture (`fyp/tests/imp702/fixtures/full_adventure`).
Kept for transparency; it is not the B1 result.

- Responses b1_ash_wastes and b2_tide_caves were validated and committed (S2); the fire orb
  (encounter loot) and the water orb (quest reward) were acquired in play.
- Response b3_wind_highland was rejected by the unchanged Shared Validator with
  `UNRESOLVED_TEMP_ID` (`REJECTED_KEEP_S1`): the authored exit of the new wind region
  targeted `$tmp_tide`, a temporary ID resolved by an earlier response (permanent ID
  `region_gen_tide`). This was an authoring error in the human control output.
- The remaining checks failed as a consequence (no wind region, no victory).

Correction: the exit target was changed to `region_gen_tide` in
`fyp/tests/imp702/author_fixtures.py`; no validator, engine or policy code was changed.
Files: `run_summary.json`, `b1_full_adventure_results.json`, `rejected_b3_audit.json`
(backend audit of the rejected response), `b3_wind_highland_as_authored.json` (raw text as replayed).

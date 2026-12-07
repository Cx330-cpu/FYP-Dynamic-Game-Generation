# IMP-702 Supervisor Demonstration (for Bryan)

- Date: 2026-12-05
- Project: Dependency-aware Multi-Agent Coordination and Conflict Repair for Dynamic Game Content Generation
- Status of IMP-702: PARTIAL — automated acceptance complete; the researcher has now played B1 to victory by hand (see §7); researcher review and the remaining manual checks are still pending
- Real LLM API calls made during IMP-702: 0

## 1. Research environment

The experimental game now uses **a fixed initial world and a fixed terminal objective, with dynamically generated intermediate adventure content.**

- The fixed initial world is the original Arcane Quest sanctuary map with no exits. A short opening states the goal only: collect the Fire, Water, Wind and Earth orbs to save the world. It gives no location, holder, method or order.
- The original fixed levels (Fire, Water, Final, Epilogue) are no longer part of the formal game. They are not loaded, registered or exported in the formal environment profile (`goal_world_v1`). The files are kept, and a separate `legacy_arcane_v1` profile reproduces all historical results.
- Every later map, region connection, NPC, dialogue, quest, item, encounter and world event has to be created through the formal generation pipeline: response → strict JSON → contract → B0 → Shared Validator → HTTP → compare-and-set → staging → atomic commit.
- Progress is counted from the committed inventory. Victory is decided by the engine when four distinct orbs are actually held, never by model text. A single `goal_completed` commit is written, the victory screen follows, and no further content is generated.
- When to generate is decided by one deterministic checkpoint rule shared by all architectures. What to generate is decided entirely by the architecture. The checkpoint never routes content to domains or agents.
- Unchanged: contract v1.2.1, the Shared Validator and `unknown_policy=reject`, the five-layer architecture, and the RQ1/RQ2 designs.

## 2. Single-agent findings (IMP-701, unchanged)

- The single-agent baseline (G1) does produce non-empty dynamic content.
- Across five real rounds, the candidates were rejected for different constraint problems: no update, a dangling reference, a schema-invalid delete form, and a functional result that stayed inconclusive under the reject policy.
- No unmodified real candidate has yet been validated, committed as S2 and played. IMP-701 remains "PARTIAL — Accepted for progression to IMP-801".
- Not every failure can be attributed to the model. The functional validator has known limits: diagnosis attribution (U-21), over-broad relevance of unmodelled mechanics (U-22), non-stackable duplicate rewards (U-23), and orb-definition protection that depends on the reference state (U-25).

## 3. Controlled runtime evidence (IMP-702, automated Godot runs)

The responses were injected at the model-response boundary and went through the unchanged pipeline. They are labelled engineering controls, not model results.

| Question | Result | Evidence |
|---|---|---|
| Can the original Round-5 output's failure be reproduced? | Yes. On the reproduced Round-5 S1 (same state hash as the record), the archived raw text gives `REJECTED_KEEP_S1` with `QUEST_FEASIBILITY_UNMODELLED`, as in the original audit. S1 stays unchanged and play continues. | `fyp/results/phase7/imp702/human-control-legacy/a1-archived/` |
| Does the human-corrected content pass the same pipeline? | Yes. It commits S2 with the same content as the earlier offline counterfactual. The new quest can be accepted and completed through real interaction, and the earlier quest and rewards are preserved. | `.../human-control-legacy/a2-corrected/` |
| Can a full four-orb adventure be completed with legal incremental responses in the new environment? | Yes, in an automated run. There are four authored responses across ten checkpoints: four validated updates and six legal no-updates. | `.../human-control-full-adventure/` |
| Were dynamic regions really created and visited? | Yes. Three generated regions (Ash Wastes, Tide Caves, Wind Highland) are linked by six exits, all with return paths. A revisit shows defeated enemies, the completed quest and NPCs persisting. | `.../dynamic-regions/region_topology.json` |
| Were all four orbs really obtained? | Yes, each by a different mechanism: fire by picking up encounter loot, water as a quest reward, wind by a conditioned dialogue choice, and earth by a world event triggered when an encounter was defeated. | `b1_full_adventure_results.json` (B02, B05, B07, B11) |
| Was the ending really triggered? | Yes. At 3/4 there was no victory. At 4/4 exactly one engine `goal_completed` commit was written and the victory screen was shown. A separate control showed that forged inventory writes, forged victory flags and a dialogue "declaration" of victory are rejected or have no effect. | `b1_...` (B10, B12); `.../orb-objective/` |

Further results:
- The orbs were collected in two different orders in the two runs, so no order is coded.
- All Python tests pass: 703 on Python 3.13 and 703 on 3.14.
- The historical regressions match their baselines.
- 495 protected historical evidence files are unchanged.

Important qualifications:
- The automated probes run the real engine but teleport the player and trigger game nodes directly. **No human had played the adventure at this point** (U-32). The researcher's later manual playtest is reported in §7.
- The full-adventure responses were written by the coding agent under the task brief, not by the researcher (U-31).
- Context growth is a real budget risk. In the full adventure, the estimated model input grew from 25,954 to 36,573 tokens after only four updates, which is 91% of the 40,000-token real limit (U-27).

## 4. Research implications

The human positive control validates part of the runtime architecture. It does not show that every kind of dynamic content will run correctly. Within those limits:

> The runtime architecture can execute valid incremental game-content updates and support a complete goal-oriented adventure under the tested conditions.

At the same time:

> The current single-agent generation process has not yet reliably produced valid and playable updates without human intervention.

This evidence does **not** show that:
- all problems are LLM problems;
- the underlying architecture has no defects;
- multi-agent generation is better;
- the formal RQ1/RQ2 experiments have been done;
- human-control success equals real model success.

Next step: IMP-801, the dependency-aware multi-agent architecture (G4). It plugs into the same generator slot and shares the checkpoint rule, WorldContext, Validator, Applier and victory rule. Decisions needed from the supervisor and researcher:
- the orb-integrity Validator rule (U-25);
- the per-session real-call budget and context growth (U-27, U-29);
- session length against the ethics scope (U-30);
- confirmation of the full-adventure evaluation layer as a supplement to, not a replacement for, the frozen-S1 comparison.

## 5. Demonstration order (about 8–10 minutes)

Run each step from the repository root on macOS with Godot 4.3. No API key is needed and no real call is made.

1. **Initial world.** Run `fyp/tests/imp702/start_playtest.zsh b1`, then choose 开始游戏. Show that only the sanctuary exists, the player has a sword and 0 gold, and the HUD shows 宝珠 0/4 with four dimmed slots.
2. **Goal-only opening.** Walk into the opening and read it. It names the four orbs and nothing else.
3. **First dynamic content.** When the opening ends, the first checkpoint commits the east gate and the guide NPC.
4. **Entering a generated region.** Go through the east gate to the Ash Wastes, defeat the encounter and pick up the fire orb (1/4).
5. **Quest and further updates.** Return, go through the west gate to the Tide Caves, accept and complete 平息潮汐 to get the water orb (2/4), then continue to the Wind Highland.
6. **Multiple dynamic updates.** Choose 我愿意倾听风声 to get the wind orb (3/4). The next checkpoint adds the peak encounter and the earth event. Optionally revisit the Tide Caves to show persistence.
7. **4/4.** Defeat the peak encounter, which triggers the earth event and gives the earth orb.
8. **Deterministic victory.** The victory screen shows the order and method of each acquisition, the play time, the number of updates and the final state hash.
9. **Contrast with the model rejection.** Run `fyp/tests/imp702/start_playtest.zsh r5-archived` and turn in the herb quest: the archived real output is rejected and S1 is kept. Then run `r5-corrected`, where the corrected output commits S2 and a new quest becomes playable. The follow-up has no on-screen guidance, so follow the exact steps in the Manual Playtest Guide §4.1. Do not leave through the original east exit of the prologue: it is one-way.
10. **Limits and next steps.** Show §3's qualifications and the IMP-801 plan.

Route details, coordinates and the checklist are in `fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md`. If time is short, the automated evidence for steps 1–9 is in `fyp/results/phase7/imp702/runtime-tests/summary.json`.

## 6. Recording guide

- Record the game window only, at 1280×720 or higher, with the HUD visible. Add a caption at the start: "Human Output Control (HUMAN_AUTHORED_CONTROL), zero real API calls".
- Keep the terminal visible for a moment at launch so the mode, port and evidence directory are shown.
- After recording, note the evidence directory, `fyp/results/phase7/imp702/manual-playtest/<mode>-<UTC>/`, which holds the backend audits and session telemetry for that run. That run can then be logged against the manual checklist (MP-01..MP-12). Until then the checklist stays NOT EXECUTED.
- Do not present the recording as model-generated gameplay.

## 7. Update after the researcher's manual playtest (2026-12-05)

No real API call was made in this round. IMP-801 was not started.

**B1, the new four-orb environment, played by hand.** The researcher played the B1 adventure with the keyboard in the game window and reached the victory. They described the experience as rough, but the dynamic adventure ran. The session log shows:
- profile `goal_world_v1`, with no original level visited;
- 9 generation checkpoints, of which 4 produced validated updates and 5 were legal no-updates;
- all three generated regions entered;
- each orb obtained by a different mechanism: fire by loot pickup, water as a quest reward, wind by a dialogue choice, earth by a world event after a fight;
- `goal_completed` recorded at 4/4, 90.9 s after the new game started;
- every backend audit labelled as a human-authored control replay, with zero real calls.

This is the complete engineering-feasibility check of the new environment. It does not show the quality of the content (written by the coding agent, U-31), and it does not show that a real model can produce such an adventure. The twelve manual checks were recorded one by one from the evidence: 8 PARTIAL and 4 NOT EXECUTED, none marked PASS merely because the game was cleared.

**R5-corrected, the old environment, played by hand.** The S2 update after the herb quest really was committed. The researcher could not find the follow-up quest. The logs show it was accepted and the key obtained in one session but not handed in. No runtime defect was found. The difficulty comes from three sources:
- the quest text says the key is in the Fire Realm, but it is actually given by Eileen's dialogue;
- the original prologue exit is one-way;
- the old demo gives no guidance after the update.

The automated probe had hidden this, because it selects dialogue options directly. The original model output and all evidence are unchanged. Exact steps are now in the guide, and an optional generic on-screen hint is proposed but not implemented (U-33).

**How to read the two results together.** B1 validates the new four-orb environment end to end. R5-corrected is a human-corrected control of a real model output in the old environment. They are not a controlled same-environment experiment.

**Validator rule now in place.** At the researcher's instruction, the four orbs' definitions are now immutable for every generation source (rule set IMP-702.1). The earlier rule set remains reproducible, and replaying 67 archived audits changed no verdict. After these changes the full re-run passes: 740 Python tests on both versions and 96/96 checks in the eight IMP-702 Godot probes, and the historical regressions match their baselines. The one exception, a shutdown-leak check in the original-game suite, was shown to be nondeterministic.

**Next comparison, prepared and awaiting authorisation.** The next step is a same-environment comparison in the four-orb world between the scripted control (B1) and real single-agent generation. Both sides share the initial world, goal, capabilities, full world context, validator, checkpoint rule and runtime, and B1's authored story is not given to the model. A multi-round "adventure session" mode adds explicit per-session caps on calls and worst-case cost; the single-call diagnostic mode is kept. The offline budget is:
- worst case: about 0.0145 USD per call, so 0.23 USD for a 16-call session;
- expected: about 0.07 USD for a 16-call session, based on earlier real calls.

The 40,000-token input guard may be reached after about four large updates (U-27). The profile, the caps and this guard need the researcher's decision before any real run.

## 8. First real single-agent victory (2026-12-05)

**The single-agent system has now successfully generated a complete playable adventure in the new four-orb environment, without manually correcting its generated content.**

The researcher played a real single-agent session, `real-20261205T120925Z`, with the keyboard, and reached the victory. The model was DeepSeek V4 Flash, called through the development profile with prompt 1.2. The review of that session was done offline: no real API call was made, nothing was re-run, and neither the model output nor the game evidence was changed.

**What the evidence shows**
- All five generated regions trace back to one real model response, the opening one; its provider response ID is recorded. Their names and layouts are not in the request, the initial world, the code, the fixtures or the replay scripts. Only the starting sanctuary is fixed. Checking these IDs against DeepSeek's own usage records is still pending.
- The player entered all five regions, collected all four orbs (wind, water, fire, earth) and reached the engine's goal check at 4/4, 180 seconds after the session started. Nothing in the generated content was edited by hand, and no fix was hidden.
- The opening response alone created the whole adventure structure: the five regions, a guide character, the four-orb quest, and four guardian fights that each drop one orb.
- Six later updates, triggered by the player's actions, passed validation and were committed. They added one new character with dialogue and three atmospheric events, and changed some dialogue and descriptions. None of them changed what was needed to win. Two dialogue-driven updates never reached the model because of a checkpoint defect that has now been registered (U-37).
- Not every generation succeeded. Of 18 generation checkpoints, 7 were committed and 3 were legal "no update" replies. Of the rest:
  - 2 candidates were rejected by the validator. One was a real rule violation: it tried to change a historical character's runtime state. The other was rejected because the validator's search hit its state limit (U-38).
  - 1 output was malformed JSON.
  - 3 requests were cancelled because the player acted while the model was working, which is correct protection.
  - 2 checkpoints were refused before any model call (U-37).
- All four orbs were obtained the same way, by defeating a guardian and picking up its drop. This is an observation, not a rule violation, and we will not force variety.
- Measured usage was 146,862 input and 12,266 output tokens, about 0.037 USD at peak rates. The three cancelled calls have unknown cost, so this is not the final bill.

**How to read it.** This is a successful development case, not a research result. It is one session, so it gives no success rate. Most of the playable structure came from the opening response, so it shows that the chain can produce a winnable adventure, not how well the system adapts to the player. It also does not show that multi-agent generation is better or worse. The earlier IMP-701 result, PARTIAL and accepted for progression, stays as it was. This new evidence comes from the new environment.

**Comparison with the scripted control (B1).** B1 was curated by the developer, so it is a scripted control rather than an independent benchmark. The two sessions differ in content, player behaviour and some budget settings, so this is a description, not a controlled experiment.

| | B1 scripted control | Real single-agent |
|---|---|---|
| Content source | Pre-written replay, 0 real calls | Real model, 16 calls sent |
| Generated regions | 3 | 5, all in the opening response |
| Committed updates | 4 | 7 |
| No-update replies | 5 | 3 |
| Validator rejections / malformed output / cancelled requests | 0 / 0 / 0 | 2 / 1 / 3 |
| Orb mechanisms | 4, designed by the developer | 1 (guardian drop) |
| Orb order played | fire, water, wind, earth | wind, water, fire, earth |
| Manual victory | yes, 90.9 s | yes, 179.7 s |
| Tokens / known cost | 0 / 0 | 146,862 in, 12,266 out / about 0.037 USD, cancelled calls unknown |
| Main limitation | content written by the coding agent | one session; structure mostly from the opening response |

**Evidence index**
- Report: `fyp/docs/phase7/IMP-702_First_Real_Single_Agent_Victory_Report.md`
- Raw session (read-only): `fyp/results/phase7/imp702/single-agent-adventure/real-20261205T120925Z/`
- Archive manifest and hash check: `fyp/results/phase7/imp702/first-real-victory-review/archive_manifest.json`, `archive_verify.json`
- Region provenance: `fyp/results/phase7/imp702/first-real-victory-review/region_provenance.json`
- Full analysis of updates, failures, concurrency and cost: `fyp/results/phase7/imp702/first-real-victory-review/victory_analysis.json`
- Decision and issues: RD-022; U-36 closed; U-37, U-38 and U-39 open

**Recording suggestions**
- No new real run is needed for the demonstration. Show the archived evidence: the opening response in the backend audit, the provenance file, and the session telemetry showing the four orbs and `goal_completed`.
- If a video is wanted, record a new session clearly captioned "real model, new run". Do not present it as the reviewed session, because a new run will generate different content and costs money. Recording requires a separate authorisation.
- In any recording, say clearly that it is a single development session, that the orbs all came from guardian drops, and that the B1 control is scripted.

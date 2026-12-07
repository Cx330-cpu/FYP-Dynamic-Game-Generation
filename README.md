# Arcane Quest

![logo](icon.svg)

## FYP research build (current state, 2026-12-05)

This repository is the research carrier for the dissertation *Dependency-aware Multi-Agent Coordination and Conflict Repair for Dynamic Game Content Generation*. It is built on the original Arcane Quest; the original game's description, credits and licences are kept unchanged below.

- **Formal game (IMP-702, profile `goal_world_v1`, default).** You start in the sanctuary, with a sword and no exits. The goal is fixed: collect the Fire, Water, Wind and Earth orbs to save the world. Everything after the sanctuary is generated at run time through the validated generation pipeline: maps, region connections, NPCs, quests, story, and where and how each orb is obtained. The engine declares victory once four distinct orbs are really held. The original fixed levels are not part of the formal game.
- **Historical environment (profile `legacy_arcane_v1`).** The original five-region world, used only to reproduce earlier results (IMP-401/501/701, the herb-quest diagnostics R1–R5). Historical runners select it automatically.
- **Zero-API playtest entry (Human Output Control, replayed responses).** Run `fyp/tests/imp702/start_playtest.zsh b1` for the full four-orb adventure. Run `r5-archived` or `r5-corrected` for the herb-quest replays. Add `--check` for a headless self-check. No API key is needed and no real model call is made.
- **Single-agent baseline (G1).** Served by the Python backend at `/v1/world/update`. The modes are `mock`, `replay` and `real`; real calls are blocked unless the researcher authorises them (see `backend/README.md`). In the first reviewed real-model victory, the researcher played through five regions generated in the opening response. Seven updates committed without manual correction, and Godot recorded four orbs and victory at world version 34. Later updates in that session did not change the victory requirements. IMP-701 retains its historical PARTIAL acceptance.
- **Multi-agent architecture (G4).** Not implemented yet (IMP-801). It will replace only the generator and share the same environment, checkpoint rule, Validator, Applier and victory rule.
- **Requirements.** macOS, Godot 4.3, and Python 3.13 or 3.14 with `backend/.venv`.
- **Current limits.** The researcher completed both the B1 replay and a real G1 adventure. IMP-702 remains PARTIAL (40 acceptance criteria passed, two partially met). The local input estimate exceeded 40k in the real adventure after world version 24. Generated content cannot place standalone chests or pickups.
- **Documentation.**
  - Current roadmap: `fyp/docs/implementation_roadmap_current.md`.
  - IMP-702 reports: `fyp/docs/phase7/IMP-702_*.md`.
  - Playtest guide: `fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md`.
  - Decisions: `fyp/docs/research_decision_register.md`.
  - Issues: `fyp/docs/development_issue_register.md`.
- **Next task.** Researcher sign-off on the first-victory review precedes IMP-801. U-37 tracks mismatched checkpoint observations and must be addressed before formal IMP-801 runs.

The controls listed below apply to both environments. In the formal game, death respawns you in the sanctuary and you keep your orbs.

## Original game (GitHub GameOff 2024)

Game made in Godot by me for the GitHub GameOff 2024.

> Embark on an epic quest to save the world from the clutches of evil! Dark forces are hunting down four ancient orbs, and whoever controls them will have the power to dominate the world. As the chosen hero, your mission is to track down these mysterious orbs before they fall into the wrong hands.
> Venture through treacherous lands, facing fierce monsters and collecting powerful weapons to aid you on your journey. With every step, you'll uncover secrets, battle evil creatures, and grow stronger. But beware—dark forces lurk around every corner, determined to stop you.
> Your ultimate goal is to collect the orbs, seal the evil forces away, and make a wish that will restore peace to the world. The fate of humanity lies in your hands—are you brave enough to take on this thrilling adventure and defeat the evil that threatens all?

> For those daring enough to take on the challenge, seek out the 99 hidden coins scattered throughout the game. Finding them won’t be easy, but the rewards are worth the effort. The world’s future is waiting for you to save it! 

![cover](Screenshots/cover.png)

```
Controls:

WASD or Arrow Keys to move around (Left Stick on Controller)
Space to interact with the environment (East Button on Controller)
Hold O to use the Bow (North Button on Controller)
Press Enter/Return to use the Sword (West Button on Controller)
Press B to drop bombs (South Button on Controller)
```
Credits:

```
Harsh Narayan Jha - Lead Developer, Game Design

Art Credits
Environment Art "Scribble Dungeons" by "kenney.nl" (CC0)
Pixel Art key by "Frontend Pashtet" on itch.io (CC0)
"monogram" font by "datagoblin" on itch.io
"Osake Font" by "dafonts.com"
"Spinning Pixel Art Coin" by "ThePeeps191" on itch.io
"Pixelarium UI" by "LukeThePolice" on itch.io

Audio/Music Credits
"Free RPG Music Pack" by "Shononoki" on itch.io
"Piano and Strings Music Pack" by "Innlydian" on itch.io
"Happy Loops" by "Goose Ninja" on itch.io
"RPG Music Pack" by JP Soundworks, Pack Published by Platonic Game Studio.
Various SFX by mixkit.io and pixabay.com

Addons/Scripts Credits
ProCam2D by Daz. B Like
Dialogue Manager by Nathan Hoad
Scene Manager by GlassBrick
ScriptIDE by "Maran23"
Some snippets from "Make a 2D Action RPG in Godot 4" series on YouTube by "Michael Game"

And the rest whom I forgot...

Made in Godot Engine (Open Source)

Concept by Harsh Narayan Jha
Originally Made for the GitHub GameOff 2024 on itch.io

Thanks for Playing Arcane Quest
Enjoy! 
```

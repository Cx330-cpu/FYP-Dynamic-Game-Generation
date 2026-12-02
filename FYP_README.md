# Multi-Agent Coordination for Generative Game Content

## Project Information

- University: University of Nottingham Ningbo China
- Programme: BSc Computer Science with Artificial Intelligence
- Project Type: Final Year Project (COMP3050)
- Supervisor: Bryan
- Development branch: `development`
- Current HEAD at the time of this note: `c3f7cabf326efc32ee13f02e4cb84eee86487c1e`

## Research Background

This project studies how several specialised agents can update game content in response to player behaviour. The update has to stay consistent with the existing world and leave the game playable. The game itself is the experimental environment. Building a new game is not the research contribution.

## Research Aim

Investigate dependency-aware multi-agent coordination for incremental game-content updates that respond to player behaviour, while maintaining:

- World-state consistency
- Functional playability

## Research Directions

1. Dependency-aware coordination. Represent the relationship between a player action and the content it affects, then use that representation to coordinate specialised agents.
2. Dependency-aware repair. Use validation results and content dependencies to decide how much generated content must be repaired, while keeping content that is still valid.

## Original Game

- Project: Arcane Quest
- Author: Harsh Narayan Jha
- Repository: https://github.com/HarshNarayanJha/arcane-quest
- FYP repository: https://github.com/Cx330-cpu/FYP-Dynamic-Game-Generation
- Original commit: `b829118e44e770cd7772a2ff0e9a1d835a53c4d9`
- Local tag: `upstream-original` (points at the commit above)
- Engine: Godot 4.3 (`config/features` includes `4.3`)
- Language: GDScript
- Genre: 2D top-down action-adventure
- Original repository license: GNU GPL-3.0. This was checked against the root `LICENSE` file. It does not by itself license every third-party asset. See `THIRD_PARTY_NOTICES.md`.

The original game sources, scenes, dialogues and assets are unchanged by this research setup. `development` adds this file and `THIRD_PARTY_NOTICES.md` on top of `upstream-original`. New research material lives under `fyp/` and is not part of the game.

## Development Environment

Recorded on 1 December 2026:

- macOS 27.2.1, Apple M5 Pro, arm64, 48 GB RAM
- Godot 4.3.stable.official.77dcf97d8 at `~/Downloads/Godot.app`
- Python 3.15.1
- Git 2.56.0
- Remotes: `origin` = this FYP repository, `upstream` = Arcane Quest

Details and the integrity check are in `fyp/docs/phase1/environment_report.md`.

## Planned Research Components

These components are not implemented. They are the intended experimental architecture:

- Architecture A: one LLM agent proposes a content update from the player event, world state and game rules.
- Architecture B: an LLM manager, a rule-based scheduler, a narrative agent, a quest agent, a combat / mechanics agent, a shared world state, an explicit dependency representation, a validator, and a dependency-aware repair step.

Both architectures are intended to share the game client, the world-state representation, the content-update interface, the validation rules and the experiment harness.

## Current Development Status

Phase 1 setup and Phase 2 source analysis are complete as documents and tests. No research runtime has been built.

Done:

- The upstream project is cloned, tagged and running in Godot 4.3.
- Headless functional tests of the original game have been executed from an isolated copy. Accepted results: `fyp/results/phase1/`.
- Upstream attribution and third-party licence notes are recorded.
- The original systems have been analysed from the source and from those test results.

Not done:

- LLM agents, manager, scheduler, validator, repair mechanism
- Shared world-state service, content registry, quest system, experiment backend
- Any change to original gameplay code, scenes, dialogues or assets

## How To Run The Tests

From the repository root, with Godot 4.3 available:

```bash
python3 fyp/tests/original_game/run_tests.py \
  --godot "$HOME/Downloads/Godot.app/Contents/MacOS/Godot" \
  --output fyp/results/phase1-rerun
```

The runner copies `upstream-original` into a temporary directory, imports that copy, and never writes into the game scenes or scripts. Use a new output directory. The accepted run is already stored in `fyp/results/phase1/`. See `fyp/tests/original_game/README.md`.

## Analysis Documents

- Environment and integrity: `fyp/docs/phase1/environment_report.md`
- Test report: `fyp/docs/phase1/original_game_test_report.md`
- Manual checks still required: `fyp/docs/phase1/manual_test_checklist.md`
- Source analysis: `fyp/docs/phase2/source_code_analysis.md`
- As-is architecture: `fyp/docs/phase2/as_is_architecture.md`
- World-state inventory: `fyp/docs/phase2/world_state_inventory.md`
- Event inventory: `fyp/docs/phase2/event_inventory.md`
- Content dependencies: `fyp/docs/phase2/content_dependency_analysis.md`
- Reuse decisions: `fyp/docs/phase2/reuse_adapt_implement_matrix.md`
- Technical feasibility: `fyp/docs/phase2/technical_feasibility_report.md`
- Input to the next phase: `fyp/docs/phase2/phase3_recommendations.md`

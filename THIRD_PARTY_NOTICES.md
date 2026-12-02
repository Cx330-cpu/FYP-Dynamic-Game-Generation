# Third-Party Notices

This file records what this Final Year Project reuses and which licences were actually checked. The root `LICENSE` and `README.md` files are the upstream files and have not been replaced.

The GPL-3.0 licence of the Arcane Quest repository does not imply that every image, sound, font or editor plugin in the tree is GPL-3.0.

## Original Project

- Name: Arcane Quest
- Original author: Harsh Narayan Jha (GitHub: HarshNarayanJha; commit author email recorded by Git as harshnj@proton.me)
- Repository: https://github.com/HarshNarayanJha/arcane-quest
- Commit reused as the game baseline: `b829118e44e770cd7772a2ff0e9a1d835a53c4d9`
- Local tag: `upstream-original`
- Upstream description: GitHub Game Off 2024 game, stated as version v1.0.1 in `project.godot`
- Licence of the repository: GNU General Public License version 3, 29 June 2007. Verified by reading the root `LICENSE` file, which is the standard GPL-3.0 text. No SPDX header was found inside individual game scripts.

## Scope Of Reuse

The whole upstream tree at that commit is kept as the experimental game: GDScript, scenes, dialogues, art, audio, fonts and the four addons. Gameplay code, scenes, dialogues and assets have not been modified for this project. Research tests and documents are added beside the game, under `fyp/`, plus this file and `FYP_README.md`.

GPL-3.0 obligations apply if the game program is distributed further. A public FYP repository that contains the game source should keep this licence, the original copyright notices, and these third-party notices.

## Plugins Found In The Tree

| Component | Path | Version in `plugin.cfg` | Licence evidence | Status |
|---|---|---|---|---|
| ProCam2D, Daz B. Like / Kalulu games | `addons/ProCam2D/` | 1.0 | MIT notice at the top of the addon scripts, including `plugin.gd` and `scripts/procam2d.gd`. Copyright 2024 Daz B. Like / Kalulu games. | Verified from files in this tree. |
| Dialogue Manager, Nathan Hoad | `addons/dialogue_manager/` | 2.44.0 | `addons/dialogue_manager/LICENSE` is the MIT licence, copyright 2022-present Nathan Hoad and contributors. | Verified from the file in this tree. |
| Scene Manager, GlassBrick | `addons/scene_manager/` | 1.1.1 | This checkout has no `LICENSE` file. The upstream project https://github.com/glass-brick/Scene-Manager is published as MIT on the Godot Asset Library (https://godotengine.org/asset-library/asset/1303). The library entry currently describes a later 2.1.0 release. | Upstream licence verified. The licence text is not vendored here. |
| Script-IDE, Marius Hanl | `addons/script-ide/` | 1.4.6 | `addons/script-ide/LICENSE` is the MIT licence, copyright 2023 Marius Hanl. | Verified from the file in this tree. |

All four plugins are enabled in `project.godot` under `[editor_plugins]`. ProCam2D, Dialogue Manager and Scene Manager also have autoloads. Script-IDE is an editor plugin only.

Godot Engine itself is MIT-licensed (https://github.com/godotengine/godot/blob/master/LICENSE.txt). The engine binary is not stored in this repository.

## Assets Named By The Upstream README

The credits block in the upstream `README.md` is the only in-repository attribution for the following works. Individual asset files do not carry their own licence texts. A claim below is "stated by upstream README", not a fresh download of the author's licence page, unless a URL is given.

| Work | Credit in README | Licence status |
|---|---|---|
| Environment art "Scribble Dungeons" | kenney.nl | README says CC0. Kenney's public asset pages use CC0 (https://kenney.nl/assets). No separate licence file is in this tree. |
| Pixel-art key | Frontend Pashtet on itch.io | README says CC0. The itch.io page was not re-fetched. |
| "monogram" font | datagoblin on itch.io | No licence named in the README. Unverified. |
| "Osake" font | dafonts.com, file `Art/Fonts/Osake.otf` | No licence named in the README. dafont.com listings often have their own terms. Unverified. Do not assume GPL-3.0 or CC0. |
| "Spinning Pixel Art Coin" | ThePeeps191 on itch.io | No licence named in the README. Unverified. |
| "Pixelarium UI" | LukeThePolice on itch.io | No licence named in the README. Unverified. |
| "Free RPG Music Pack" | Shononoki on itch.io | No licence named in the README. Unverified. |
| "Piano and Strings Music Pack" | Innlydian on itch.io | No licence named in the README. Unverified. |
| "Happy Loops" | Goose Ninja on itch.io | No licence named in the README. Unverified. |
| "RPG Music Pack" | JP Soundworks, pack published by Platonic Game Studio | No licence named in the README. Unverified. |
| Various sound effects | mixkit.io and pixabay.com | No per-file licence. Both sites have their own terms. Unverified for the specific files. |
| Code snippets | "Make a 2D Action RPG in Godot 4" by Michael Games on YouTube | No licence for the copied snippets was found in the tree. Unverified. The snippets are not isolated as a marked third-party module. |

## Missing Source Files

Three tracked `.import` descriptors have no source file and are not referenced by UID from any `.tscn`, `.tres` or `project.godot` file searched in this checkout:

- `Audio/Music/Level1.wav`
- `Audio/SFX/Minimalist5.wav`
- `Audio/SFX/bow-release-bow-and-arrow-4-101936.mp3`

They look like leftover import metadata. Their absence did not stop the headless playthrough. They still fail a source-integrity check. See `orphan_imports` in `fyp/results/phase1/test_results.json`.

## Attribution And Redistribution

- Keep the GPL-3.0 `LICENSE` with any distribution of the game source.
- Keep the upstream README credits.
- Keep the MIT notices for Dialogue Manager, Script-IDE and ProCam2D.
- Add the MIT licence text for Scene Manager before redistributing that addon, because it is not in this tree.
- Do not treat fonts from dafont, itch.io audio packs, or Pixabay/Mixkit files as GPL-3.0 merely because they sit inside this repository.
- The Osake and monogram fonts, and the unnamed itch.io packs, should be checked on the author's page before the project is published outside the university or before any asset is replaced by generated content that might be confused with the original.

## Modifications

No gameplay source, scene, dialogue or asset has been modified. Later research components must be documented separately and must not be described as part of the original Arcane Quest release.

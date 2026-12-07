class_name WorldProfiles extends RefCounted

## Environment profiles of the research game (IMP-702).
##
## goal_world_v1 is the formal environment: one fixed sanctuary region, the four-orb
## terminal objective and engine-decided victory. legacy_arcane_v1 is the original
## Arcane Quest world, kept unchanged so that IMP-401/501/701 evidence (scene paths,
## object ids, state hashes) stays reproducible. Both share every runtime component;
## a profile only selects the region table, the world config text, the start kit and
## whether the goal objective and the checkpoint policy run.

const GOAL := "goal_world_v1"
const LEGACY := "legacy_arcane_v1"
const DEFAULT := GOAL
const SETTING := "fyp/world/profile"
const ENV := "FYP_WORLD_PROFILE"
const ARG := "--fyp-world="

const ORB_IDS := ["item_orb_fire", "item_orb_water", "item_orb_wind", "item_orb_earth"]

const PROFILES := {
	GOAL: {
		"regions": [
			{"id": "reg_sanctuary", "key": "sanctuary", "scene": "res://Scenes/Levels/sanctuary_start.tscn",
				"name": "序章圣殿", "region_type": "hub",
				"description": "旅程开始的圣殿。圣殿之声在此交代收集四颗宝珠、拯救世界的使命。"},
		],
		"home_region_id": "reg_sanctuary",
		"start_scene": "res://Scenes/Levels/sanctuary_start.tscn",
		"config": {
			"world_id": "world_goal_orbs_001",
			"world_family_id": "wf_arcane_quest",
			"title": "奥术征途：四宝珠",
			"macro_goal": "集齐火之宝珠（item_orb_fire）、水之宝珠（item_orb_water）、风之宝珠（item_orb_wind）与土之宝珠（item_orb_earth），拯救世界。宝珠的位置、持有者、获取方式与收集顺序尚未确定；当玩家的已提交背包中同时拥有这四颗宝珠时，游戏引擎判定胜利。",
			"epoch_unix": 1767225600,
		},
		"start_gold": 0,
		"start_inventory": {"item_sword": 1},
		"item_descriptions": {
			"item_sword": "近战武器，旅程开始时随身携带。",
			"item_bow": "远程武器。",
			"item_bomb": "可放置的炸弹，能炸开可破坏墙。",
			"item_boss_key": "首领钥匙。",
			"item_orb_fire": "四颗远古宝珠之一，拯救世界所需。",
			"item_orb_water": "四颗远古宝珠之一，拯救世界所需。",
			"item_orb_wind": "四颗远古宝珠之一，拯救世界所需。",
			"item_orb_earth": "四颗远古宝珠之一，拯救世界所需。",
		},
		"goal_objective": true,
		"checkpoint_policy": true,
		"respawn_on_death": true,
	},
	LEGACY: {
		"regions": [],
		"home_region_id": "reg_prologue",
		"start_scene": "res://Scenes/Levels/prologue_start.tscn",
		"config": {},
		"start_gold": 0,
		"start_inventory": {},
		"item_descriptions": {},
		"goal_objective": false,
		"checkpoint_policy": false,
		"respawn_on_death": false,
	},
}


## --fyp-world=<id> > FYP_WORLD_PROFILE > project setting fyp/world/profile > goal_world_v1.
static func resolve() -> String:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with(ARG):
			return arg.trim_prefix(ARG)
	var env := OS.get_environment(ENV)
	if env != "":
		return env
	if ProjectSettings.has_setting(SETTING):
		return str(ProjectSettings.get_setting(SETTING))
	return DEFAULT


static func get_profile(id: String) -> Dictionary:
	var p: Dictionary = PROFILES.get(id, {}).duplicate(true)
	if id == LEGACY:
		p.regions = WorldCatalog.REGIONS.duplicate(true)
	return p

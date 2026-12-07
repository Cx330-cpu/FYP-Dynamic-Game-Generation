extends "res://fyp_probe_imp702/goal_probe_base.gd"

# Gate B: legacy_arcane_v1 keeps the original Arcane Quest world for historical
# reproduction (RD-001). Menu Play enters the prologue with its LevelExit; the catalog
# keeps all five regions and the original config; goal objective, checkpoint policy,
# start kit and respawn are inactive; a goal-only profile switch never leaks back.


func run() -> Dictionary:
	check("LI00", "legacy profile selected by FYP_WORLD_PROFILE", WorldRegistry.profile_id, WorldRegistry.profile_id == WorldProfiles.LEGACY)
	check("LI01", "catalog keeps the five original regions", WorldRegistry.catalog.regions.map(func(r): return r.id),
		WorldRegistry.catalog.regions.size() == WorldCatalog.REGIONS.size()
		and WorldRegistry.content_definitions.regions.has("reg_prologue"))
	check("LI02", "original world config", WorldRegistry.config, WorldRegistry.config == WorldRegistry.DEFAULT_CONFIG)
	var entered := await start_from_menu()
	check("LI03", "Play enters the original prologue", get_tree().current_scene.scene_file_path, entered)
	check("LI04", "prologue keeps its LevelExit to Level 1", level().get_node_or_null("LevelExit") != null,
		level().get_node_or_null("LevelExit") != null)
	var ps: Dictionary = snapshot().runtime_state.player_state
	check("LI05", "no start kit in legacy (original empty inventory, 0 gold)", {"inventory": ps.inventory, "gold": ps.gold},
		ps.inventory.is_empty() and int(ps.gold) == 0)
	check("LI06", "goal objective and checkpoint policy are inactive", {"goal": ContentRuntime.goal.active(),
		"policy": ContentRuntime.policy.active(), "respawn": WorldRegistry.profile.respawn_on_death},
		not ContentRuntime.goal.active() and not ContentRuntime.policy.active() and not WorldRegistry.profile.respawn_on_death)
	var hud := level().get_node_or_null("PlayerHUD")
	check("LI07", "HUD has no orb progress label in legacy", hud.get("orb_progress_label") if hud else "no hud",
		hud != null and hud.get("orb_progress_label") == null)
	await move_and_sync({"x": 2, "y": 4})
	check("LI08", "player actions open no automatic generation in legacy", {"results": ContentRuntime.policy.results.size(),
		"active": ContentRuntime.checkpoint.active}, ContentRuntime.policy.results.is_empty() and ContentRuntime.checkpoint.active.is_empty())
	var flags := WorldRegistry.world_flags.keys().filter(func(k): return str(k).begins_with("__goal__"))
	check("LI09", "no goal flags are written in legacy", flags, flags.is_empty())
	artefacts["s1_context"] = WorldRegistry.export_world_context().get("context", {})
	# Selecting the goal profile resets into it; selecting legacy again restores the legacy world.
	WorldRegistry.select_profile(WorldProfiles.GOAL)
	var goal_regions: Array = WorldRegistry.content_definitions.regions.keys()
	WorldRegistry.select_profile(WorldProfiles.LEGACY)
	check("LI10", "profile switching resets the run and is reversible", {"goal": goal_regions,
		"legacy": WorldRegistry.content_definitions.regions.keys().size()},
		goal_regions == ["reg_sanctuary"] and WorldRegistry.content_definitions.regions.has("reg_prologue")
		and WorldRegistry.config == WorldRegistry.DEFAULT_CONFIG and Globals.inventory.sword == false)
	# Death in legacy returns to the main menu (original behaviour).
	SceneManager.change_scene(MENU)
	for i in 600:
		if scene_is(MENU):
			break
		await get_tree().process_frame
	await start_from_menu()
	Globals.player.hurtbox.take_damage(Globals.player.health.health_data.health, Globals.player.global_position + Vector2.LEFT, 0)
	var at_menu := false
	for i in 900:
		if scene_is(MENU):
			at_menu = true
			break
		await get_tree().process_frame
	check("LI11", "legacy death returns to the main menu", get_tree().current_scene.scene_file_path, at_menu)
	return {"profile": WorldRegistry.profile_id}

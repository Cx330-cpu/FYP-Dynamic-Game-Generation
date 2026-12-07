extends "res://fyp_probe_imp702/goal_probe_base.gd"

# Gate B: the fixed initial world of goal_world_v1 (IMP-702 RD-001/RD-002/RD-017).
# Only the sanctuary exists, with no exit; no legacy level is loaded; the start kit is
# the sword, 0 gold and the original HP; S0 is byte-identical across new games; the
# exported WorldContext carries no legacy region; the opening is one recorded action.

const LEGACY_WORDS := ["reg_prologue", "reg_level1", "reg_level2", "reg_level_final", "reg_epilogue", "prologue",
	"Level1", "Level2", "LevelFinal", "epilogue", "火焰之境", "Fireorb"]


func run() -> Dictionary:
	check("IW00", "goal_world_v1 is the default and the active profile",
		{"default": WorldProfiles.DEFAULT, "active": WorldRegistry.profile_id},
		WorldProfiles.DEFAULT == WorldProfiles.GOAL and WorldRegistry.profile_id == WorldProfiles.GOAL)
	var menu_cached := _legacy_cached()
	check("IW01", "main menu loads no legacy level scene", menu_cached, menu_cached.is_empty())
	var entered := await start_goal_game()
	check("IW02", "Play enters the sanctuary, not the prologue", get_tree().current_scene.scene_file_path, entered)
	var cached := _legacy_cached()
	check("IW03", "no legacy level scene is cached after entering the world", cached, cached.is_empty())
	var regions: Array = WorldRegistry.content_definitions.get("regions", {}).keys()
	var exits: Dictionary = WorldRegistry.content_definitions.regions.get("reg_sanctuary", {}).get("exits", {})
	check("IW04", "only reg_sanctuary exists and it has no exit", {"regions": regions, "exits": exits,
		"catalog": WorldRegistry.catalog.regions.map(func(r): return r.id)},
		regions == ["reg_sanctuary"] and exits.is_empty() and WorldRegistry.catalog.regions.size() == 1)
	var exit_nodes := _find_exit_nodes(level())
	check("IW05", "the sanctuary scene contains no LevelExit", exit_nodes, exit_nodes.is_empty())
	var s0: Dictionary = snapshot()
	artefacts["s0_snapshot"] = s0
	var ps: Dictionary = s0.runtime_state.player_state
	check("IW06", "start kit: sword only, 0 gold, original HP; sword in hand",
		{"inventory": ps.inventory, "gold": ps.gold, "hp": ps.get("hp"), "max_hp": ps.get("max_hp"),
		 "sword_in_hand": Globals.player.combat_manager.has_sword if Globals.player.get("combat_manager") else null},
		ps.inventory == {"item_sword": 1} and int(ps.gold) == 0 and ps.get("hp") == ps.get("max_hp")
		and int(ps.get("max_hp", 0)) == Globals.player.health.health_data.max_health)
	check("IW07", "S0 is the baseline v1 with no observation", {"version": s0.world_version, "stage": s0.state_stage,
		"observations": WorldRegistry.observations.size()},
		s0.world_version == 1 and s0.state_stage == WorldRegistry.STAGE_S0 and WorldRegistry.observations.is_empty())
	check("IW08", "macro_goal names the four fixed orb IDs without a location", s0.meta.macro_goal,
		WorldProfiles.ORB_IDS.all(func(o): return str(s0.meta.macro_goal).find(o) >= 0))
	artefacts["sanctuary_free_cells"] = _free_cells("reg_sanctuary")

	var lines := await play_opening()
	artefacts["opening_lines"] = lines
	var text: String = " ".join(PackedStringArray(lines.map(func(l): return str(l.get("text", "")))))
	check("IW10", "opening states the four-orb objective and names no location or order", text,
		text.find("四颗") >= 0 and text.find("火") >= 0 and text.find("水") >= 0 and text.find("风") >= 0 and text.find("土") >= 0
		and not LEGACY_WORDS.any(func(w): return text.find(w) >= 0))
	var obs: Dictionary = WorldRegistry.observations[-1].observation if not WorldRegistry.observations.is_empty() else {}
	check("IW11", "opening end is one committed opening_completed action", obs,
		ContentRuntime.goal.opening_done() and obs.get("action_type") == "opening_completed"
		and obs.get("committed_state_deltas", {}).has("runtime_state.world_flags.__goal__opening_done"))
	var ctx := WorldRegistry.export_world_context()
	artefacts["s1_context"] = ctx.get("context", {})
	var ctx_text: String = CanonicalHash.plain_json(ctx.get("context", {})).get("text", "")
	var hits := LEGACY_WORDS.filter(func(w): return ctx_text.find(w) >= 0)
	check("IW12", "S1 WorldContext exports and mentions no legacy region or scene", {"ok": ctx.get("ok"), "hits": hits,
		"checkpoint_type": ctx.get("context", {}).get("checkpoint_type")}, ctx.get("ok", false) and hits.is_empty())
	var caps: Dictionary = WorldRegistry.engine_capabilities()
	artefacts["engine_capabilities"] = caps
	check("IW13", "EngineCapabilities are derived honestly from the goal profile", caps.valid_enemy_prefabs,
		caps.valid_enemy_prefabs == ["spike_spin"] and caps.valid_tile_themes.size() >= 1)
	var idle := await wait_policy_idle()
	artefacts["policy_results"] = policy().results.duplicate(true)
	artefacts["opening_telemetry"] = telemetry_events()
	check("IW14", "opening completion was served once by the checkpoint policy", {"idle": idle, "results": policy().results.map(
		func(r): return {"code": r.code, "reasons": r.reasons, "base": r.base_world_version})},
		idle and policy().results.size() == 1 and policy().results[0].reasons.has("opening_completed"))

	# Second new game: S0 must be byte-identical.
	SceneManager.change_scene(MENU)
	for i in 600:
		if scene_is(MENU):
			break
		await get_tree().process_frame
	await ticks(2)
	var entered2 := await start_goal_game()
	var s0b: Dictionary = snapshot()
	artefacts["s0_snapshot_second_game"] = s0b
	var a: String = CanonicalHash.plain_json({"c": s0.content_definitions, "r": s0.runtime_state, "m": s0.meta}).text
	var b: String = CanonicalHash.plain_json({"c": s0b.content_definitions, "r": s0b.runtime_state, "m": s0b.meta}).text
	check("IW15", "a second new game starts from a byte-identical S0", {"first": s0.state_hash, "second": s0b.state_hash,
		"generation": WorldRegistry.generation}, entered2 and a == b and s0.state_hash == s0b.state_hash)
	check("IW16", "the opening replays in a fresh game (it is per game, not per install)",
		level().get_node_or_null("DialogueAreaTrigger") != null, level().get_node_or_null("DialogueAreaTrigger") != null)
	check("IW17", "no legacy level scene was loaded during the whole probe", _legacy_cached(), _legacy_cached().is_empty())
	var before := policy().results.size()
	policy().request_manual()
	await wait_policy_idle()
	check("IW18", "the F9 development hotkey is off by default; request_manual is a no-op", {"enabled": policy().hotkey_enabled,
		"new_generations": policy().results.size() - before}, not policy().hotkey_enabled
		and policy().config().manual_hotkey == false and policy().results.size() == before and policy().pending_reasons.is_empty())
	artefacts["telemetry_path"] = policy().telemetry.path
	return {"profile": WorldRegistry.profile_id}


func _legacy_cached() -> Array:
	var out: Array = []
	for spec in WorldCatalog.REGIONS:
		if ResourceLoader.has_cached(spec.scene):
			out.append(spec.scene)
	for p in ["res://Scenes/Levels/prologue_start.tscn", "res://Scenes/Levels/epilogue.tscn"]:
		if ResourceLoader.has_cached(p) and not out.has(p):
			out.append(p)
	return out


func _find_exit_nodes(n: Node) -> Array:
	var out: Array = []
	var script = n.get_script()
	if n.scene_file_path == "res://Scenes/Entities/Interactables/level_exit.tscn" \
			or (script != null and str(script.resource_path).ends_with("level_exit.gd")):
		out.append(str(n.get_path()))
	for c in n.get_children():
		out.append_array(_find_exit_nodes(c))
	return out


func _free_cells(rid: String) -> Array:
	var g: Dictionary = WorldRegistry.catalog.geometry[rid]
	var out: Array = []
	for y in int(g.size.y):
		for x in int(g.size.x):
			if ContentRuntime._cell_free(rid, {"x": x, "y": y}, WorldRegistry.content_definitions):
				out.append({"x": x, "y": y})
	return out

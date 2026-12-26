extends "res://fyp_probe_imp702/g1_opening_probe.gd"


func run() -> Dictionary:
	var started := await start_goal_game()
	check("G4R01", "normal menu gates player controls at spawn", {}, started
		and ContentRuntime.adventure_start.pending and not Globals.player.controls_enabled)
	await _read_dialogue()
	await _wait_for(func(): return policy().telemetry.count("opening_attempt_finished") == 1)
	var rows := telemetry_events().filter(func(row): return row.event == "opening_attempt_finished")
	if rows.is_empty():
		check("G4R02", "opening response arrives", {}, false)
		return {}
	var opening: Dictionary = rows[0].data
	if args.get("variant", "") == "rejected":
		check("G4R05", "persistent specialist failure preserves S1 and the control gate", opening,
			opening.get("code") == "TASK_EXECUTION_FAILED" and WorldRegistry.world_version == 2
			and WorldRegistry.content_definitions.regions.size() == 1 and WorldRegistry.content_updates.is_empty()
			and ContentRuntime.adventure_start.pending and not Globals.player.controls_enabled
			and WorldRegistry.last_committed.state_hash == opening.base_state_hash)
		save_final_state()
		return {}
	check("G4R02", "simulated G4 candidate commits atomically with a witnessed path", opening,
		opening.get("ok", false) and opening.get("s2_hash_verified", false)
		and opening.get("generation_source", {}).get("label") == "MOCK_MULTI_AGENT_OUTPUT"
		and opening.get("generation_source", {}).get("architecture_id") == "G4"
		and not opening.get("opening_path", {}).is_empty() and WorldRegistry.world_version == 3
		and Globals.player.controls_enabled and policy().telemetry.count("player_control_released") == 1)
	if not opening.get("ok", false):
		return {}
	s2_pairs.append({"label": "g4_opening", "candidate": ContentRuntime.checkpoint.last_envelope.candidate_world, "s2": snapshot()})
	track_s2()
	var exit_node: DynamicExit = ContentRuntime.nodes.get("exit:reg_sanctuary:exit_to_crossroads")
	if not opening.opening_path.get("native_steps", []).is_empty():
		var approach: Dictionary = opening.opening_path.native_steps[0].approach
		await _align_axis(1, approach.y)
		await _align_axis(0, approach.x)
		await _move("move_up", 21)
		await _tap("primary")
		await ticks(6)
		await _align_axis(1, approach.y)
	await _walk_towards(exit_node.global_position, "move_up")
	await _wait_for(func(): return scene_is(DYNAMIC) and policy().results.size() > 0)
	var visit: Dictionary = policy().results[0] if not policy().results.is_empty() else {}
	check("G4R03", "actual movement enters the generated region and triggers one manager no-update", visit,
		WorldRegistry.current_region_id == "reg_crossroads" and visit.get("code") == "NO_UPDATE_DECLARED"
		and visit.get("model_usage", {}).get("calls_sent") == 1 and WorldRegistry.content_updates.size() == 1)
	if WorldRegistry.current_region_id != "reg_crossroads":
		return {}
	await _move("move_up", 12)
	await _tap("primary")
	await _wait_for(func(): return balloon() != null)
	await _read_dialogue("接受任务")
	await _wait_for(func(): return WorldRegistry.content_updates.size() == 2)
	var followup: Dictionary = policy().results[-1] if not policy().results.is_empty() else {}
	check("G4R04", "actual quest choice triggers a new bound G4 commit", followup,
		followup.get("ok", false) and ContentRuntime.checkpoint.last_result.get("s2_hash_verified", false)
		and followup.get("generation_source", {}).get("architecture_id") == "G4"
		and followup.get("reasons", []).has("quest_state") and WorldRegistry.content_updates.size() == 2)
	artefacts["events"] = telemetry_events()
	artefacts["content_updates"] = WorldRegistry.content_updates
	save_final_state()
	return {}

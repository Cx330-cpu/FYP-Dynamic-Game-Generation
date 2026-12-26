extends "res://fyp_probe_imp702/g1_opening_probe.gd"

const NPC_ID := "npc_scavenger_lin"
const REGION_ID := "reg_scavenger_gallery"


func run() -> Dictionary:
	# Bundle IDs enter immutable world history. These isolated probes must
	# use the same run ID so the common prefix has an identical state hash.
	ContentRuntime.checkpoint.run_id = "choice_comparison"
	var take_key: bool = args.variant == "key"
	var started := await start_goal_game()
	await _read_dialogue()
	var released := await _wait_for(func(): return policy().telemetry.count("player_control_released") == 1)
	if not check("CHOICE01", "archived opening releases controls from the main menu", snapshot(), started and released):
		return {}
	var entered := await use_exit_node("reg_sanctuary", "exit_sanctuary_east", DYNAMIC)
	if not check("CHOICE02", "the generated gallery can be entered", WorldRegistry.current_region_id,
			entered and WorldRegistry.current_region_id == REGION_ID and await wait_policy_idle()):
		return {}
	var npc: Node2D = ContentRuntime.nodes.get("npc:" + NPC_ID)
	if not check("CHOICE03", "archived NPC is mounted in the gallery", NPC_ID, is_instance_valid(npc)):
		return {}
	place_player(npc.global_position + Vector2(0, 20))
	await ticks(3)
	if not check("CHOICE04", "normal dialogue runtime opens the NPC balloon", NPC_ID, ContentRuntime.talk_to(NPC_ID)):
		return {}
	var line := await wait_line()
	var options: Array = line.get("responses", [])
	var key := "接过钥匙（获得钥匙）"
	var rumor := "遗迹里到底有什么？"
	if not check("CHOICE05", "both model-authored choices are displayed together", options,
			options.has(key) and options.has(rumor)):
		return {}
	var flag := "scavenger_met" if take_key else "scavenger_rumor_heard"
	var selected := key if take_key else rumor
	artefacts["before_choice"] = snapshot()
	artefacts["presented"] = line
	artefacts["selected"] = selected
	var previous_count: int = policy().results.size()
	track_s2()
	var start_ms := Time.get_ticks_msec()
	var picked := await choose(selected)
	var feedback := await wait_line()
	artefacts["feedback"] = feedback
	artefacts["choice_to_dialogue_ms"] = Time.get_ticks_msec() - start_ms
	var captured := WorldRegistry.export_world_context()
	artefacts["choice_context"] = captured.get("context", {})
	if not check("CHOICE06", "choice commits its own flag and becomes the exported observation", captured.get("error", ""),
			picked and captured.ok and captured.context.player_observation.summary.contains(selected)
			and captured.context.world_snapshot.runtime_state.world_flags.get(flag, false)):
		return {}
	if take_key:
		await choose("一定。")
	else:
		await choose("我明白了。")
		await wait_line()
		await choose("离开")
	var result := await wait_generation(previous_count, 15000)
	var ready := await _wait_for(func(): return Globals.player.controls_enabled)
	artefacts["choice_to_play_ms"] = Time.get_ticks_msec() - start_ms
	artefacts["generation"] = result
	artefacts["events"] = telemetry_events()
	artefacts["mounted_nodes"] = ContentRuntime.nodes.keys()
	save_final_state()
	check("CHOICE07", "the selected observation reaches generation after dialogue and controls return", result,
			ready and not result.is_empty() and result.get("observation_id") == captured.context.player_observation.observation_id)
	if args.get("recorded", "") == "yes":
		var expected := "INVALID_MODEL_OUTPUT" if take_key else "NO_UPDATE_DECLARED"
		check("CHOICE08", "verbatim provider response produces its recorded disposition and no S2",
			result, result.get("code") == expected and WorldRegistry.content_updates.size() == 1)
	return {}
